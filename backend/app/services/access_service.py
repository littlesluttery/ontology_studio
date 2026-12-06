"""资源级授权与字段级 ABAC（8.1 第二、三层）。

- resource_grant：在对象类型/链接/接口/函数/操作上直接授予角色或用户，级别 owner/editor/viewer；
  资源一旦存在授权记录，即按记录收窄，不再只看空间级角色。
- field_policy：按属性声明敏感标签与访问条件（最低权限点、用户属性匹配），
  与 `isSensitive + read:sensitive` 的旧规则叠加生效。
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from .. import db
from ..auth import audit, has_permission
from ..core import ApiError

RESOURCE_TYPES = ("object-type", "link-type", "interface", "function", "action")
ACCESS_LEVELS = {"viewer": 1, "editor": 2, "owner": 3}

_GRANT_DDL = """CREATE TABLE IF NOT EXISTS resource_grant (
  id TEXT PRIMARY KEY, space_id TEXT, resource_type TEXT NOT NULL, resource_id TEXT NOT NULL,
  principal_type TEXT NOT NULL, principal_id TEXT NOT NULL, access TEXT NOT NULL,
  granted_by TEXT, created_at TEXT,
  UNIQUE(resource_type, resource_id, principal_type, principal_id))"""

_POLICY_DDL = """CREATE TABLE IF NOT EXISTS field_policy (
  id TEXT PRIMARY KEY, space_id TEXT, object_type_id TEXT, property_api_name TEXT NOT NULL,
  label TEXT NOT NULL, min_permission TEXT, attr_key TEXT, attr_value TEXT, note TEXT,
  created_at TEXT)"""


def _ensure() -> None:
    db.execute(_GRANT_DDL)
    db.execute(_POLICY_DDL)


def _grant_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": row["id"], "resourceType": row["resource_type"], "resourceId": row["resource_id"],
            "principalType": row["principal_type"], "principalId": row["principal_id"],
            "access": row["access"], "grantedBy": row["granted_by"], "createdAt": row["created_at"]}


# ---------------------------------------------------------------- 资源级授权
def list_grants(resource_type: Optional[str] = None,
                resource_id: Optional[str] = None) -> List[Dict[str, Any]]:
    _ensure()
    sql = "SELECT * FROM resource_grant"
    params: List[Any] = []
    clauses = []
    if resource_type:
        clauses.append("resource_type=?")
        params.append(resource_type)
    if resource_id:
        clauses.append("resource_id=?")
        params.append(resource_id)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY resource_type, resource_id, principal_type, principal_id"
    return [_grant_dict(r) for r in db.rows(sql, tuple(params))]


def grant(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    _ensure()
    resource_type = (payload.get("resourceType") or "").strip()
    if resource_type not in RESOURCE_TYPES:
        raise ApiError("resourceType 仅支持 %s" % " / ".join(RESOURCE_TYPES), 422, 422)
    resource_id = (payload.get("resourceId") or "").strip()
    if not resource_id:
        raise ApiError("resourceId 必填", 422, 422)
    principal_type = payload.get("principalType") or "role"
    if principal_type not in ("role", "user"):
        raise ApiError("principalType 仅支持 role / user", 422, 422)
    principal_id = (payload.get("principalId") or "").strip()
    if not principal_id:
        raise ApiError("principalId 必填", 422, 422)
    access = payload.get("access") or "viewer"
    if access not in ACCESS_LEVELS:
        raise ApiError("access 仅支持 viewer / editor / owner", 422, 422)
    existing = db.row("SELECT * FROM resource_grant WHERE resource_type=? AND resource_id=?"
                      " AND principal_type=? AND principal_id=?",
                      (resource_type, resource_id, principal_type, principal_id))
    if existing:
        db.update("resource_grant", "id", existing["id"], {"access": access, "granted_by": actor})
        grant_id = existing["id"]
    else:
        grant_id = "grt-" + uuid.uuid4().hex[:8]
        db.insert("resource_grant", id=grant_id, space_id=payload.get("spaceId"),
                  resource_type=resource_type, resource_id=resource_id,
                  principal_type=principal_type, principal_id=principal_id, access=access,
                  granted_by=actor, created_at=db.now())
    audit(actor, "grant_resource", "%s:%s" % (resource_type, resource_id),
          "%s=%s → %s" % (principal_type, principal_id, access))
    row = db.row("SELECT * FROM resource_grant WHERE id=?", (grant_id,))
    return _grant_dict(row)


def revoke(grant_id: str, actor: str = "本") -> Dict[str, Any]:
    _ensure()
    row = db.row("SELECT * FROM resource_grant WHERE id=?", (grant_id,))
    if not row:
        raise ApiError("授权记录不存在：%s" % grant_id, 404, 404)
    db.delete("resource_grant", "id", grant_id)
    audit(actor, "revoke_resource", "%s:%s" % (row["resource_type"], row["resource_id"]),
          "%s=%s 授权已撤销" % (row["principal_type"], row["principal_id"]))
    return {"id": grant_id, "deleted": True}


def _principals(user: Dict[str, Any]) -> List[Any]:
    """当前生效主体：用户级授权 + 当前生效角色（切换角色后不再叠加基础角色）。"""
    pairs: List[Any] = [("user", user.get("id"))]
    active = user.get("activeRole")
    if active:
        pairs.append(("role", active))
    else:
        pairs.extend(("role", role) for role in (user.get("roles") or []) if role)
    return pairs


def effective_level(user: Dict[str, Any], resource_type: str, resource_id: str) -> str:
    _ensure()
    rows = db.rows("SELECT * FROM resource_grant WHERE resource_type=? AND resource_id=?",
                   (resource_type, resource_id))
    if not rows:
        return "none"
    principals = set(_principals(user))
    best = 0
    level = "none"
    for row in rows:
        if (row["principal_type"], row["principal_id"]) not in principals:
            continue
        rank = ACCESS_LEVELS.get(row["access"], 0)
        if rank > best:
            best, level = rank, row["access"]
    return level


def require_resource(user: Dict[str, Any], resource_type: str, resource_id: str,
                     level: str = "editor") -> None:
    """资源上有授权记录时按其收窄；没有记录则回落到空间级权限（由调用方前置校验）。"""
    if has_permission(user, "manage:access"):
        return
    granted = effective_level(user, resource_type, resource_id)
    if granted == "none":
        if db.row("SELECT id FROM resource_grant WHERE resource_type=? AND resource_id=? LIMIT 1",
                  (resource_type, resource_id)):
            raise ApiError("当前身份在该资源上没有授权（需要 %s）" % level, 403, 403)
        return
    if ACCESS_LEVELS.get(granted, 0) < ACCESS_LEVELS.get(level, 0):
        raise ApiError("该资源上的授权级别为 %s，不足 %s" % (granted, level), 403, 403)


# ---------------------------------------------------------------- 字段级 ABAC
def _policy_dict(row: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": row["id"], "objectTypeId": row["object_type_id"],
            "property": row["property_api_name"], "label": row["label"],
            "minPermission": row["min_permission"], "attrKey": row["attr_key"],
            "attrValue": row["attr_value"], "note": row["note"], "createdAt": row["created_at"]}


def list_policies(object_type_id: Optional[str] = None) -> List[Dict[str, Any]]:
    _ensure()
    if object_type_id:
        rows = db.rows("SELECT * FROM field_policy WHERE object_type_id IS NULL OR object_type_id=?"
                       " ORDER BY label, property_api_name", (object_type_id,))
    else:
        rows = db.rows("SELECT * FROM field_policy ORDER BY label, property_api_name")
    return [_policy_dict(r) for r in rows]


def upsert_policy(payload: Dict[str, Any], actor: str = "本") -> Dict[str, Any]:
    _ensure()
    prop = (payload.get("property") or "").strip()
    label = (payload.get("label") or "").strip()
    if not prop or not label:
        raise ApiError("property 与 label 必填（property 可用 * 表示该类型全部字段）", 422, 422)
    object_type_id = payload.get("objectTypeId") or None
    if object_type_id:
        from . import model_service
        model_service.get_object_type(object_type_id)
        if prop != "*" and not db.row("SELECT id FROM property_def WHERE object_type_id=? AND api_name=?",
                                      (object_type_id, prop)):
            raise ApiError("该对象类型下不存在属性：%s" % prop, 422, 422)
    if payload.get("attrKey") and payload.get("attrValue") in (None, ""):
        raise ApiError("声明 attrKey 时必须同时给出 attrValue", 422, 422)
    policy_id = payload.get("id") or "fp-" + uuid.uuid4().hex[:8]
    existing = db.row("SELECT id FROM field_policy WHERE id=?", (policy_id,))
    values = {
        "space_id": payload.get("spaceId"), "object_type_id": object_type_id,
        "property_api_name": prop, "label": label,
        "min_permission": payload.get("minPermission"), "attr_key": payload.get("attrKey"),
        "attr_value": payload.get("attrValue"), "note": payload.get("note"),
    }
    if existing:
        db.update("field_policy", "id", policy_id, values)
    else:
        db.insert("field_policy", id=policy_id, created_at=db.now(), **values)
    audit(actor, "upsert_field_policy", policy_id,
          "%s / %s 标签=%s" % (object_type_id or "全局", prop, label))
    return _policy_dict(db.row("SELECT * FROM field_policy WHERE id=?", (policy_id,)))


def delete_policy(policy_id: str, actor: str = "本") -> Dict[str, Any]:
    _ensure()
    if not db.row("SELECT id FROM field_policy WHERE id=?", (policy_id,)):
        raise ApiError("字段策略不存在：%s" % policy_id, 404, 404)
    db.delete("field_policy", "id", policy_id)
    audit(actor, "delete_field_policy", policy_id, "删除字段策略")
    return {"id": policy_id, "deleted": True}


def _policy_allows(policy: Dict[str, Any], user: Dict[str, Any]) -> bool:
    if policy["min_permission"] and not has_permission(user, policy["min_permission"]):
        return False
    if policy["attr_key"]:
        attributes = user.get("attributes") or {}
        return str(attributes.get(policy["attr_key"])) == str(policy["attr_value"])
    return True


def denied_fields(object_type_id: str, user: Dict[str, Any]) -> List[str]:
    """返回该对象类型下当前身份不可见的属性名：敏感字段兜底 + 字段策略。"""
    _ensure()
    props = db.rows("SELECT * FROM property_def WHERE object_type_id=?", (object_type_id,))
    names = [p["api_name"] for p in props]
    denied = set()
    if not has_permission(user, "read:sensitive"):
        denied.update(p["api_name"] for p in props if int(p["sensitive"] or 0))
    for policy in list_policies(object_type_id):
        if _policy_allows(policy, user):
            continue
        target = policy["property"]
        if target == "*":
            denied.update(names)
        elif target in names:
            denied.add(target)
    return sorted(denied)
