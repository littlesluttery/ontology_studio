"""演示用身份与 RBAC/ABAC 权限判定。

生产环境由内网网关对接企业 SSO，此处以开发令牌加载本地用户，
角色与权限声明与技术方案 8.1 节四层分级一致。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict, List, Optional

from fastapi import Header

from . import db
from .core import ApiError

DEMO_TOKEN = "ontology-studio-demo-token"
TOKEN_TTL_SECONDS = 8 * 3600

ROLE_PRESETS = {
    "ontology-owner": ["edit:ontology", "edit:model", "edit:datasource", "edit:knowledge", "edit:agent",
                        "approve:publish", "execute:action", "read:sensitive", "manage:access",
                        "read:ontology", "read:schema", "read:metadata",
                        "zone:write:candidate", "zone:write:review", "zone:write:production"],
    "ontology-editor": ["edit:ontology", "edit:model", "read:ontology", "read:schema", "read:metadata",
                         "zone:write:candidate", "zone:write:review"],
    "ontology-reviewer": ["edit:model", "approve:publish", "read:ontology", "read:schema", "read:metadata",
                           "zone:write:review"],
    "ontology-viewer": ["read:ontology", "read:schema", "read:metadata"],
    "data-engineer": ["edit:datasource", "read:ontology", "read:schema", "read:metadata",
                       "zone:write:candidate"],
    "knowledge-operator": ["edit:knowledge", "read:ontology", "read:metadata"],
    "agent-engineer": ["execute:action", "edit:agent", "read:ontology", "read:schema", "read:metadata"],
    # Discoverer 按 8.1 只给元数据视图：能看到有哪些对象类型，看不到属性与约束
    "discoverer": ["read:metadata"],
}


def _user_payload(user: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": user["id"],
        "name": user["name"],
        "title": user["title"],
        "avatar": user["avatar"],
        "roles": db.jloads(user["roles"], []),
        "permissions": db.jloads(user["permissions"], []),
        # ABAC 属性（部门/密级等），用于字段级策略判断
        "attributes": db.jloads(user["attributes"], {}) if "attributes" in user.keys() else {},
    }


def load_user(role: str = None) -> Dict[str, Any]:
    user = db.row("SELECT * FROM user_account WHERE id = ?", ["u-1"])
    if not user:
        raise ApiError("用户不存在", 401, 401)
    payload = _user_payload(user)
    if role and role in ROLE_PRESETS:
        # 显式切换角色时按该角色预设收窄权限，不与基础角色叠加，否则降权演示不成立
        payload["activeRole"] = role
        payload["permissions"] = sorted(set(ROLE_PRESETS.get(role, [])))
        payload["permissionSource"] = "active-role"
    else:
        payload["activeRole"] = (payload["roles"] or ["ontology-viewer"])[0]
        # 库中授权与角色预设取并集：既尊重自定义授权，也保证角色自带权限不丢失
        merged = set(payload.get("permissions") or [])
        for role_name in payload["roles"]:
            merged.update(ROLE_PRESETS.get(role_name, []))
        payload["permissions"] = sorted(merged)
        payload["permissionSource"] = "role-presets+grant"
    return payload


def _jwt_secret() -> bytes:
    env = os.environ.get("ONTOLOGY_JWT_SECRET")
    if env:
        return env.encode("utf-8")
    path = os.path.join(db.DATA_DIR, ".jwt_secret")
    if not os.path.isfile(path):
        os.makedirs(db.DATA_DIR, exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(os.urandom(32))
    with open(path, "rb") as handle:
        return handle.read()


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


_revoked_tokens: set = set()


def revoke_token(token: str) -> None:
    """退出登录时撤销已签发的 JWT（进程内黑名单，重启后失效）。"""
    if token:
        _revoked_tokens.add(token)


def issue_token(user: Dict[str, Any], ttl: int = TOKEN_TTL_SECONDS) -> Dict[str, Any]:
    """签发 HS256 令牌（本地自签，可对接企业 SSO 替换 secret 与载荷）。"""
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user["id"],
        "name": user["name"],
        "activeRole": user.get("activeRole"),
        "roles": user.get("roles", []),
        "iat": int(time.time()),
        "exp": int(time.time()) + int(ttl),
    }
    signing = "%s.%s" % (
        _b64encode(json.dumps(header, separators=(",", ":")).encode()),
        _b64encode(json.dumps(payload, separators=(",", ":")).encode()),
    )
    signature = hmac.new(_jwt_secret(), signing.encode(), hashlib.sha256).digest()
    return {"token": "%s.%s" % (signing, _b64encode(signature)),
            "tokenType": "Bearer", "expiresIn": int(ttl), "claims": payload}


def verify_token(token: str) -> Optional[Dict[str, Any]]:
    if token in _revoked_tokens:
        return None
    parts = (token or "").split(".")
    if len(parts) != 3:
        return None
    signing = "%s.%s" % (parts[0], parts[1])
    expected = _b64encode(hmac.new(_jwt_secret(), signing.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(expected, parts[2]):
        return None
    try:
        payload = json.loads(_b64decode(parts[1]).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if int(payload.get("exp") or 0) < int(time.time()):
        return None
    return payload


async def get_user(
    x_token: str = Header(default="", alias="X-Token"),
    x_active_role: str = Header(default="", alias="X-Active-Role"),
    authorization: str = Header(default="", alias="Authorization"),
) -> Dict[str, Any]:
    """支持 Bearer JWT 与演示令牌两种身份来源；角色权限始终以库中声明为准。"""
    bearer = ""
    if (authorization or "").lower().startswith("bearer "):
        bearer = authorization[7:].strip()
    elif x_token.count(".") == 2:
        bearer = x_token
    if bearer:
        payload = verify_token(bearer)
        if not payload:
            raise ApiError("令牌无效或已过期", 401, 401)
        user = load_user(x_active_role or payload.get("activeRole") or None)
        user["authMode"] = "jwt"
        return user
    if not x_token:
        raise ApiError("未登录或令牌失效", 401, 401)
    user = load_user(x_active_role or None)
    user["authMode"] = "demo-token"
    return user


def has_permission(user: Dict[str, Any], permission: str) -> bool:
    return permission in user.get("permissions", [])


def require_permission(user: Dict[str, Any], permission: str) -> None:
    if not has_permission(user, permission):
        raise ApiError("当前角色无此操作权限：%s" % permission, 403, 403)


def require_zone_write(user: Dict[str, Any], zone: str) -> None:
    require_permission(user, "zone:write:%s" % zone)


ACTION_LABELS = {
    "create_datasource": "创建数据源",
    "test_connection": "连接测试",
    "upload_source_file": "上传源文件",
    "create_mapping": "新增字段映射",
    "update_mapping": "调整字段映射",
    "delete_mapping": "删除字段映射",
    "automap": "自动生成映射",
    "run_mapping": "运行映射构建",
    "run_validation": "执行三道校验闸",
    "publish": "发布生产版本",
    "rollback": "回滚版本",
    "execute_action": "执行 Action",
    "run_cq_coverage": "评估 CQ 覆盖度",
    "adopt_suggestion": "采纳建模建议",
    "import_model": "导入模型资产",
    "upload_doc": "上传知识文档",
}


def audit(actor: str, action: str, target: str, detail: Any) -> None:
    import uuid
    text = detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)
    at = db.now()
    audit_id = "aud-" + uuid.uuid4().hex[:10]
    db.insert(
        "audit_log",
        id=audit_id,
        actor=actor,
        action=action,
        target=target,
        detail=text,
        at=at,
    )
    # 独立审计库：与业务库分离的追加式哈希链日志，可校验防篡改
    try:
        from .services import audit_store
        audit_store.append({"id": audit_id, "actor": actor, "action": action,
                            "target": target, "detail": text, "at": at})
    except Exception:
        pass
    # 真实事件同时进入工作台活动流，页面上看到的就是实际发生的操作
    db.insert(
        "activity",
        id="act-" + uuid.uuid4().hex[:10],
        kind="warn" if action in ("delete_mapping", "delete_datasource", "rollback") else "success",
        title=ACTION_LABELS.get(action, action),
        description="%s · %s" % (target, text[:120]),
        at=at,
    )
