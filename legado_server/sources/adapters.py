"""本地无网络 fixture 适配器与自有 API 适配器。"""

import json
from pathlib import Path
from typing import Any, Dict, List

from sources.contracts import BookCandidate, BookInfo, Chapter, SourceConfig


class FixtureAdapter:
    def __init__(self, source_id: str, path: Path) -> None:
        self.source_id = source_id
        self.path = path

    def _data(self) -> Dict[str, Any]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def search(self, keyword: str) -> List[BookCandidate]:
        rows = self._data().get("search", [])
        return [self._candidate(row) for row in rows if keyword.lower() in row.get("name", "").lower()]

    def get_info(self, source_book_ref: str) -> BookInfo:
        row = self._book(source_book_ref)
        return BookInfo(
            book_id=row["book_id"], source_id=self.source_id,
            source_book_ref=source_book_ref, name=row["name"],
            author=row.get("author", ""), cover=row.get("cover", ""),
            intro=row.get("intro", ""), latest_chapter=row.get("latest_chapter", ""),
            updated_at=row.get("updated_at", ""),
        )

    def get_toc(self, source_book_ref: str) -> List[Chapter]:
        return [Chapter(row["ref"], row["name"], index) for index, row in enumerate(self._book(source_book_ref).get("chapters", []))]

    def get_content(self, source_book_ref: str, chapter_ref: str) -> str:
        for row in self._book(source_book_ref).get("chapters", []):
            if row.get("ref") == chapter_ref:
                return row.get("content", "")
        raise KeyError("章节不存在")

    def _book(self, source_book_ref: str) -> Dict[str, Any]:
        for row in self._data().get("books", []):
            if row.get("ref") == source_book_ref:
                return row
        raise KeyError("书籍不存在")

    def _candidate(self, row: Dict[str, Any]) -> BookCandidate:
        return BookCandidate(
            book_id=row["book_id"], source_id=self.source_id,
            source_book_ref=row["ref"], name=row["name"],
            author=row.get("author", ""), cover=row.get("cover", ""),
            intro=row.get("intro", ""), latest_chapter=row.get("latest_chapter", ""),
            updated_at=row.get("updated_at", ""),
        )


class AuthorizedApiAdapter:
    """自有 API 适配器骨架；网络实现只允许使用注册表中的固定 HTTPS 地址。"""

    def __init__(self, config: SourceConfig) -> None:
        self.source_id = config.source_id
        self.config = config

    def _not_configured(self) -> None:
        raise RuntimeError(f"自有 API 来源 {self.source_id} 尚未配置接口契约")

    search = get_info = get_toc = get_content = _not_configured


class ManagerAdapter:
    """桥接已有 manager.py 爬虫模块到 SourceService 适配器协议。

    每个实例绑定一个爬虫模块(如 bqg78/ibiquges/shuba69/xbiquge)，
    通过 manager 的 dispatch 逻辑找到 book_id 对应前缀进行请求。
    """

    def __init__(self, source_id: str, manager_module, crawler_module) -> None:
        self.source_id = source_id
        self._manager = manager_module
        self._crawler = crawler_module

    def search(self, keyword: str) -> List[BookCandidate]:
        rows = self._crawler.crawl_search(keyword) if hasattr(self._crawler, "crawl_search") else []
        return [self._to_candidate(row) for row in rows]

    def get_info(self, source_book_ref: str) -> BookInfo:
        info = self._manager.get_book_info(source_book_ref) if hasattr(self._manager, "get_book_info") else {}
        return BookInfo(
            book_id=source_book_ref,
            source_id=self.source_id,
            source_book_ref=source_book_ref,
            name=info.get("book_name", ""),
            author=info.get("book_author", ""),
            cover=info.get("book_pic", ""),
            intro=info.get("book_intro", ""),
            latest_chapter=info.get("book_lastchapter", ""),
            updated_at=info.get("book_uptimeStr", ""),
        )

    def get_toc(self, source_book_ref: str) -> List[Chapter]:
        raw = self._manager.get_toc_chapters(source_book_ref) if hasattr(self._manager, "get_toc_chapters") else []
        chapters = []
        for index, row in enumerate(raw):
            ref = row.get("chapter_ref") or row.get("url") or f"chapter-{index}"
            chapters.append(Chapter(ref=ref, name=row.get("chapter_name", f"第{index + 1}章"), index=index))
        return chapters

    def get_content(self, source_book_ref: str, chapter_ref: str) -> str:
        if hasattr(self._manager, "get_chapter_content"):
            return self._manager.get_chapter_content(source_book_ref, chapter_ref) or ""
        if hasattr(self._crawler, "crawl_chapter"):
            return self._crawler.crawl_chapter(source_book_ref, chapter_ref) or ""
        raise RuntimeError(f"来源 {self.source_id} 未实现正文抓取")

    def _to_candidate(self, row: Dict[str, Any]) -> BookCandidate:
        return BookCandidate(
            book_id=row.get("book_id", ""),
            source_id=self.source_id,
            source_book_ref=row.get("book_id", ""),
            name=row.get("book_name", ""),
            author=row.get("book_author", ""),
            cover=row.get("book_pic", ""),
            intro=row.get("book_intro", ""),
            latest_chapter=row.get("book_lastchapter", ""),
            updated_at=row.get("book_uptimeStr", ""),
        )
