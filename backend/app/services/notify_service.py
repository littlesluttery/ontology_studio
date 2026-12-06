"""高风险动作的二次确认（8.5）：一次性确认令牌 + 邮件通道。

- 通道未配置时明确 409，不假装已发送；
- ONTOLOGY_CONFIRM_ECHO=1 为离线开发模式：不投递邮件，直接把令牌回显给调用方；
- 令牌一次性、默认 30 分钟过期，校验后立即作废。
"""
from __future__ import annotations

import os
import smtplib
import uuid
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from typing import Any, Dict

from .. import db
from ..auth import audit
from ..core import ApiError

TOKEN_TTL_MINUTES = 30

_DDL = """CREATE TABLE IF NOT EXISTS confirm_token (
  id TEXT PRIMARY KEY, operation_id TEXT NOT NULL, token TEXT NOT NULL, channel TEXT,
  sent_to TEXT, expires_at TEXT, used INTEGER DEFAULT 0, created_at TEXT)"""


def _ensure() -> None:
    db.execute(_DDL)


def channel_status() -> Dict[str, Any]:
    host = os.environ.get("ONTOLOGY_SMTP_HOST")
    echo = os.environ.get("ONTOLOGY_CONFIRM_ECHO", "0") == "1"
    return {"emailConfigured": bool(host), "echoMode": echo,
            "smtpHost": host, "from": os.environ.get("ONTOLOGY_SMTP_FROM"),
            "note": "未配置 SMTP 时确认操作会返回 409；echo 模式仅用于离线联调。"}


def send_email(to: str, subject: str, body: str) -> Dict[str, Any]:
    host = os.environ.get("ONTOLOGY_SMTP_HOST")
    if not host:
        raise ApiError("邮件通道未配置（ONTOLOGY_SMTP_HOST），无法发送二次确认邮件", 409, 409)
    port = int(os.environ.get("ONTOLOGY_SMTP_PORT", "25"))
    user = os.environ.get("ONTOLOGY_SMTP_USER")
    password = os.environ.get("ONTOLOGY_SMTP_PASS")
    sender = os.environ.get("ONTOLOGY_SMTP_FROM") or user or "ontology@local"
    message = MIMEText(body, "plain", "utf-8")
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to
    use_ssl = os.environ.get("ONTOLOGY_SMTP_SSL", "0") == "1"
    client_class = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
    with client_class(host, port, timeout=10) as client:
        if not use_ssl and os.environ.get("ONTOLOGY_SMTP_TLS", "0") == "1":
            client.starttls()
        if user and password:
            client.login(user, password)
        client.sendmail(sender, [to], message.as_string())
    return {"sent": True, "to": to}


def request_confirmation(operation_id: str, to_email: str = "", actor: str = "本") -> Dict[str, Any]:
    _ensure()
    record = db.row("SELECT * FROM execution_record WHERE operation_id=?", (operation_id,))
    if not record:
        raise ApiError("operation_id 不存在：%s" % operation_id, 404, 404)
    if record["status"] in ("executed", "rejected"):
        raise ApiError("该行动已结束（%s），无需确认" % record["status"], 409, 409)
    token = uuid.uuid4().hex + uuid.uuid4().hex[:8]
    token_id = "cfm-" + uuid.uuid4().hex[:8]
    expires = (datetime.now() + timedelta(minutes=TOKEN_TTL_MINUTES)).isoformat(timespec="seconds")
    db.insert("confirm_token", id=token_id, operation_id=operation_id, token=token,
              channel="email", sent_to=to_email, expires_at=expires, used=0, created_at=db.now())
    result: Dict[str, Any] = {"tokenId": token_id, "operationId": operation_id,
                              "expiresAt": expires, "channel": "email", "sentTo": to_email}
    if os.environ.get("ONTOLOGY_CONFIRM_ECHO", "0") == "1":
        result["token"] = token
        result["echo"] = True
        result["note"] = "离线 echo 模式：令牌直接回显，生产环境应关闭"
    else:
        if not to_email:
            raise ApiError("邮件二次确认需要接收人邮箱（toEmail）", 422, 422)
        send_email(to_email, "【本体平台】高风险操作确认",
                   "操作 %s 需要你确认。确认码：%s（%d 分钟内有效，一次性）。"
                   % (operation_id, token, TOKEN_TTL_MINUTES))
        result["sent"] = True
    audit(actor, "request_confirmation", operation_id, "确认令牌已签发至 %s" % (to_email or "echo"))
    return result


def verify_confirmation(operation_id: str, token: str) -> bool:
    _ensure()
    if not token:
        return False
    row = db.row("SELECT * FROM confirm_token WHERE operation_id=? AND token=? ORDER BY created_at DESC",
                 (operation_id, token))
    if not row:
        return False
    if int(row["used"] or 0):
        return False
    if row["expires_at"] and datetime.fromisoformat(row["expires_at"]) < datetime.now():
        return False
    db.update("confirm_token", "id", row["id"], {"used": 1})
    return True
