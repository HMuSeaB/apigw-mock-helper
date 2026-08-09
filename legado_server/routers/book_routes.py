"""Legado 书源 API v2 —— 复刻"换源APP[魔改版]"服务端。"""

import logging
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from services import auth
from services.content_refs import InvalidContentRef, resolve_content_ref
from services.seo_engine import parse_chapters, parse_content
from services.source_seo import build_resources, get_rule
from persistence import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api.php/Book", tags=["book"])


# ---------- 请求模型 ----------
class SearchBody(BaseModel):
    keyword: str
    page: int = 1


class ResourcesBody(BaseModel):
    bookId: str
    custom: int = 0


class ListBody(BaseModel):
    cid: int = 0
    sort: str = "allvisit"
    status: int = 0
    size: int = 0
    page: int = 1
    action: str = "category"


def _search_all(keyword: str) -> List[Dict[str, str]]:
    """全部爬虫搜一遍并去重入库。"""
    from main import CRAWLER_MODULES
    from sources.adapters import ManagerAdapter

    results: List[Dict[str, str]] = []
    seen: set = set()
    for source_id, mod in CRAWLER_MODULES.items():
        try:
            adapter = ManagerAdapter(source_id, None, mod)
            rows = adapter.search(keyword)
            for row in rows:
                key = (row.get("book_name", ""), row.get("book_author", ""))
                if key in seen or not row.get("book_id"):
                    continue
                seen.add(key)
                results.append(row)
        except Exception as exc:
            logger.warning("搜索 [%s] 失败: %s", source_id, exc)
    for row in results:
        db.upsert_book(
            row["book_id"],
            name=row.get("book_name", ""),
            author=row.get("book_author", ""),
            cover=row.get("book_pic", ""),
            intro=row.get("book_intro", ""),
            lastchapter=row.get("book_lastchapter", ""),
            category=row.get("categoryName", ""),
        )
        row.setdefault("book_uptimeStr", time.strftime("%Y-%m-%d %H:%M", time.localtime()))
        row.setdefault("book_size", "")
        row.setdefault("sheetId", "")
    return results


# ---------- Book 接口 ----------
@router.post("/getSearchBook")
def search_book(body: SearchBody, uid: Optional[int] = Depends(auth.resolve_uid)):
    if not body.keyword.strip():
        return {"data": {"list": []}, "msg": ""}
    rows = _search_all(body.keyword.strip())
    return {"data": {"list": rows}, "msg": f"搜索 {body.keyword} 返回 {len(rows)} 条"}


@router.post("/getBookInfo")
def book_info(bookId: str):
    book = db.get_book(bookId)
    if not book:
        return {"data": {"info": {"book_name": "未知", "book_author": "", "book_pic": "", "book_intro": "", "book_lastchapter": ""}}, "msg": "书籍未入库，请先搜索"}
    info = {
        "book_id": bookId,
        "book_name": book["name"],
        "book_author": book["author"],
        "book_pic": book["cover"],
        "book_intro": book["intro"],
        "book_lastchapter": book["lastchapter"],
        "book_size": "",
        "book_uptimeStr": time.strftime("%Y-%m-%d %H:%M", time.localtime()),
    }
    return {"data": {"info": info}, "msg": ""}


@router.post("/getResources")
def resources(body: ResourcesBody):
    book = db.get_book(body.bookId)
    resources_list = build_resources(body.bookId, book["name"] if book else "未知", book.get("author", "") if book else "")
    if 0 <= body.custom < len(resources_list):
        resources_list[body.custom]["selected"] = True
    return {"data": {"resources": resources_list}, "msg": ""}


@router.get("/getResources")
def resources_get(bookId: str, custom: int = 0):
    return resources(ResourcesBody(bookId=bookId, custom=custom))


@router.get("/getChapterPage")
def chapter_page(url: str):
    """直接返回外站目录页 HTML（由客户端自带 cookie/token）。"""
    if "://" not in url:
        raise HTTPException(400, detail="URL 必须完整")
    from services.seo_engine import fetch
    try:
        return fetch(url)
    except Exception as exc:
        raise HTTPException(502, detail=str(exc))


@router.get("/getContent")
def chapter_content(url: str):
    """用(url隐含来源对应的)规则解析外站正文页。"""
    if "://" not in url:
        raise HTTPException(400, detail="URL 必须完整")
    from urllib.parse import urlparse
    host = urlparse(url).netloc
    rule = None
    from services.source_seo import DEFAULT_RULES
    for sid, r in DEFAULT_RULES.items():
        if host in r.get("base_url", ""):
            rule = r
            break
    if not rule:
        raise HTTPException(400, detail=f"未找到 {host} 的解析规则")
    try:
        return parse_content(rule, url)
    except Exception as exc:
        raise HTTPException(502, detail=str(exc))


@router.post("/getList")
def category_list(body: ListBody):
    from main import CRAWLER_MODULES
    from sources.adapters import ManagerAdapter
    source_id = list(_CRAWLER_MODULES.keys())[0] if _CRAWLER_MODULES else None
    if not source_id:
        return {"data": {"list": []}, "msg": "无可用来源"}
    try:
        adapter = ManagerAdapter(source_id, None, _CRAWLER_MODULES[source_id])
        rows = adapter.search("")
    except Exception:
        rows = []
    for row in rows:
        row.setdefault("book_uptimeStr", time.strftime("%Y-%m-%d %H:%M", time.localtime()))
        row.setdefault("book_size", "")
        row.setdefault("categoryName", "")
        row.setdefault("sheetId", "")
    page_rows = rows[(body.page - 1) * 20:body.page * 20]
    return {"data": {"list": page_rows}, "msg": f"返回 {len(page_rows)} 条"}


@router.get("/getRealContent")
def real_content(contentRef: str):
    """从 contentRef 还原正文。"""
    try:
        ref = resolve_content_ref(contentRef)
    except InvalidContentRef as exc:
        raise HTTPException(400, detail=str(exc))
    chapter_url = ref.get("chapter_url") or ref.get("chapter_ref")
    if not chapter_url:
        raise HTTPException(400, detail="正文引用缺少 URL")
    source_id = ref.get("source_id", "")
    rule = get_rule(source_id)
    if not rule:
        return f"(未找到来源 {source_id} 的正文规则，无法解析)"
    try:
        return parse_content(rule, chapter_url)
    except Exception as exc:
        return f"正文抓取失败: {exc}"


@router.get("/debug")
def debug_crawlers(keyword: str = "斗罗大陆"):
    """逐个诊断爬虫：成功数 / 错误原因 / 依赖是否安装。"""
    from main import CRAWLER_MODULES
    from sources.adapters import ManagerAdapter
    try:
        from curl_cffi import requests as _r
        curl_cffi_ok = True
    except ImportError:
        curl_cffi_ok = False
    try:
        from Crypto.Cipher import AES
        crypto_ok = True
    except ImportError:
        crypto_ok = False

    results = {}
    for source_id, mod in CRAWLER_MODULES.items():
        info = {"status": "ok", "count": 0, "error": None, "sample": None}
        try:
            adapter = ManagerAdapter(source_id, None, mod)
            rows = adapter.search(keyword)
            info["count"] = len(rows)
            if rows:
                info["sample"] = rows[0]
        except Exception as exc:
            info["status"] = "error"
            info["error"] = str(exc)
        results[source_id] = info

    return {
        "dependencies": {"curl_cffi": curl_cffi_ok, "pycryptodome": crypto_ok},
        "results": results,
    }
