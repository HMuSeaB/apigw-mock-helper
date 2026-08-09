"""受控来源的聚合、回退和 Legado 响应组装。"""

import logging
import time
from typing import Any, Dict, List, Tuple

from services.book_refs import issue_book_ref, resolve_book_ref
from services.content_refs import issue_content_ref, resolve_content_ref
from services.selection import ordered_fallbacks
from sources.contracts import BookCandidate, BookInfo, Chapter, SourceRuntime
from sources.registry import SourceRegistry

logger = logging.getLogger(__name__)


class SourceService:
    def __init__(self, registry: SourceRegistry) -> None:
        self.registry = registry

    def search(self, keyword: str) -> List[Dict[str, str]]:
        if not keyword.strip():
            return []
        result: List[Dict[str, str]] = []
        seen: set[Tuple[str, str]] = set()
        for runtime in self.registry.available("search"):
            try:
                for item in runtime.adapter.search(keyword.strip()):
                    key = (self._normalize(item.name), self._normalize(item.author))
                    if key in seen:
                        continue
                    seen.add(key)
                    result.append(self._candidate_payload(item))
                self._succeed(runtime)
            except Exception as exc:
                self._fail(runtime, exc)
        return result

    def book_info(self, book_id: str, custom: object = "0") -> Tuple[Dict[str, str], List[SourceRuntime]]:
        ref = resolve_book_ref(book_id)
        chain = self._eligible_chain("info", ref["source_id"], custom)
        for runtime in chain:
            try:
                info = runtime.adapter.get_info(ref["source_book_ref"])
                self._succeed(runtime)
                return self._info_payload(info), chain
            except Exception as exc:
                self._fail(runtime, exc)
        raise RuntimeError("所有可用来源均无法返回书籍详情")

    def resources(self, book_id: str, custom: object = "0") -> Dict[str, Any]:
        ref = resolve_book_ref(book_id)
        stable_chain = list(self.registry.available("toc"))
        fallback_chain = self._eligible_chain("toc", ref["source_id"], custom)
        resources = [self._resource_payload(runtime, False, index) for index, runtime in enumerate(stable_chain)]
        chapters: List[Dict[str, str]] = []
        selected_source_id = ""
        for runtime in fallback_chain:
            try:
                raw_chapters = runtime.adapter.get_toc(ref["source_book_ref"])
                chapters = [self._chapter_payload(book_id, runtime, ref["source_book_ref"], chapter) for chapter in raw_chapters]
                selected_source_id = runtime.config.source_id
                self._succeed(runtime)
                break
            except Exception as exc:
                self._fail(runtime, exc)
        if not selected_source_id:
            raise RuntimeError("所有可用来源均无法返回目录")
        for item in resources:
            item["selected"] = item["sourceId"] == selected_source_id
        return {"chapters": chapters, "resources": resources, "selectedSourceId": selected_source_id}

    def content(self, content_ref: str) -> str:
        ref = resolve_content_ref(content_ref)
        chain = self._eligible_chain("content", ref["source_id"], "0")
        for runtime in chain:
            try:
                content = runtime.adapter.get_content(ref["source_book_ref"], ref["chapter_url"] or ref["chapter_ref"])
                self._succeed(runtime)
                return content
            except Exception as exc:
                self._fail(runtime, exc)
        raise RuntimeError("所有可用来源均无法返回正文")

    def _eligible_chain(self, capability: str, primary_source_id: str, custom: object) -> List[SourceRuntime]:
        candidates = self.registry.available(capability)
        primary = [item for item in candidates if item.config.source_id == primary_source_id]
        remaining = [item for item in candidates if item.config.source_id != primary_source_id]
        ordered = primary + remaining
        return ordered_fallbacks(ordered, custom)

    def _candidate_payload(self, item: BookCandidate) -> Dict[str, str]:
        return {
            "book_id": issue_book_ref(item.source_id, item.source_book_ref),
            "book_name": item.name,
            "book_author": item.author,
            "book_pic": item.cover,
            "book_intro": item.intro,
            "book_lastchapter": item.latest_chapter,
            "categoryName": item.source_id,
        }

    @staticmethod
    def _info_payload(item: BookInfo) -> Dict[str, str]:
        return {
            "book_id": issue_book_ref(item.source_id, item.source_book_ref),
            "book_name": item.name,
            "book_author": item.author,
            "book_pic": item.cover,
            "book_intro": item.intro,
            "book_lastchapter": item.latest_chapter,
            "book_uptimeStr": item.updated_at,
        }

    @staticmethod
    def _resource_payload(runtime: SourceRuntime, selected: bool, index: int) -> Dict[str, Any]:
        return {
            "sourceId": runtime.config.source_id,
            "sourceName": runtime.config.name,
            "sourceDesc": runtime.config.description or runtime.config.authorization_basis,
            "sourceIndex": index,
            "status": runtime.config.status,
            "priority": runtime.config.priority,
            "selected": selected,
        }

    @staticmethod
    def _chapter_payload(book_id: str, runtime: SourceRuntime, source_book_ref: str, chapter: Chapter) -> Dict[str, Any]:
        content_ref = issue_content_ref(
            book_id, runtime.config.source_id, source_book_ref, chapter.chapter_ref,
            chapter_url=chapter.chapter_url,
        )
        return {
            "name": chapter.name,
            "path": chapter.chapter_url or f"/api.php/Book/getRealContent?contentRef={content_ref}",
            "index": chapter.index,
            "sourceId": runtime.config.source_id,
        }

    @staticmethod
    def _normalize(value: str) -> str:
        return "".join(value.lower().split())

    @staticmethod
    def _succeed(runtime: SourceRuntime) -> None:
        runtime.health.failures = 0
        runtime.health.last_error = ""
        runtime.health.circuit_open = False

    @staticmethod
    def _fail(runtime: SourceRuntime, exc: Exception) -> None:
        runtime.health.failures += 1
        runtime.health.last_error = type(exc).__name__
        if runtime.health.failures >= 3:
            runtime.health.circuit_open = True
        logger.warning("来源 %s 调用失败: %s", runtime.config.source_id, runtime.health.last_error)
