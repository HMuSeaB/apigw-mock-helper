"""短期正文引用：客户端只拿到服务端签发的 opaque token。"""

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Any, Dict


class InvalidContentRef(ValueError):
    pass


def _secret() -> bytes:
    value = os.getenv("LEGADO_CONTENT_REF_SECRET", "dev-only-change-me")
    return value.encode("utf-8")


def issue_content_ref(book_id: str, source_id: str, source_book_ref: str, chapter_ref: str, ttl: int = 900, chapter_url: str = "") -> str:
    payload = {
        "v": 1,
        "book_id": book_id,
        "source_id": source_id,
        "source_book_ref": source_book_ref,
        "chapter_ref": chapter_ref,
        "chapter_url": chapter_url,
        "exp": int(time.time()) + ttl,
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    signature = hmac.new(_secret(), raw, hashlib.sha256).digest()
    # 分别对 payload 与签名 urlsafe base64 后再拼接，避免 padding 被破坏
    payload_part = base64.urlsafe_b64encode(raw).decode("ascii")
    signature_part = base64.urlsafe_b64encode(signature).decode("ascii")
    return f"{payload_part}.{signature_part}"


def resolve_content_ref(value: str) -> Dict[str, Any]:
    if not value or "://" in value:
        raise InvalidContentRef("正文必须使用服务端 contentRef")
    try:
        payload_part, signature_part = value.split(".", 1)
        raw = base64.urlsafe_b64decode(_pad(payload_part))
        signature = base64.urlsafe_b64decode(_pad(signature_part))
        expected = hmac.new(_secret(), raw, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise InvalidContentRef("正文引用签名无效")
        payload = json.loads(raw.decode("utf-8"))
    except InvalidContentRef:
        raise
    except Exception as exc:
        raise InvalidContentRef("正文引用格式无效") from exc
    if payload.get("v") != 1 or int(payload.get("exp", 0)) < int(time.time()):
        raise InvalidContentRef("正文引用已过期")
    required = ("book_id", "source_id", "source_book_ref", "chapter_ref")
    if any(not payload.get(key) for key in required):
        raise InvalidContentRef("正文引用字段不完整")
    return payload


def _pad(value: str) -> str:
    return value + "=" * (-len(value) % 4)
