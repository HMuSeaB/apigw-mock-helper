"""服务端书籍引用编码，避免客户端指定外部 URL。"""

import base64
import json
from typing import Dict


class InvalidBookRef(ValueError):
    pass


def issue_book_ref(source_id: str, source_book_ref: str) -> str:
    raw = json.dumps({"v": 1, "source_id": source_id, "source_book_ref": source_book_ref}, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def resolve_book_ref(value: str) -> Dict[str, str]:
    try:
        padded = value + "=" * (-len(value) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except Exception as exc:
        raise InvalidBookRef("bookId 必须是服务端生成的引用") from exc
    if data.get("v") != 1 or not data.get("source_id") or not data.get("source_book_ref"):
        raise InvalidBookRef("bookId 无效")
    return data
