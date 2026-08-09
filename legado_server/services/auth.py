"""Token 鉴权。"""

import hashlib
import hmac
import os
import secrets
from typing import Optional

from fastapi import Header

from persistence import db

_SECRET = os.getenv("LEGADO_AUTH_SECRET", "dev-only-change-me")


def hash_password(password: str) -> str:
    """简单加盐哈希，生产环境建议换到 bcrypt/argon2。"""
    salt = os.urandom(16).hex()
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${derived}"


def verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:
        return False
    salt, expected = stored.split("$", 1)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()
    return hmac.compare_digest(derived, expected)


def issue_token() -> str:
    return secrets.token_hex(16)


def resolve_uid(authorization: Optional[str] = Header(None)) -> Optional[int]:
    """从 Authorization: Bearer <token> 或 uid/token 查询参数提取 uid。"""
    if not authorization:
        return None
    token = None
    if "," in authorization:
        for part in authorization.split(","):
            part = part.strip()
            if part.startswith("token="):
                token = part[6:]
    elif authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    if not token:
        return None
    return db.uid_by_token(token)
