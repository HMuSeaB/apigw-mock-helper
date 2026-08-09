"""来源规则注册与查询。

每种来源都有一份静态规则，描述:
  - 目录页 beat
  - 章节 URL / 章节名正则
  - 正文提取 + 净化正则
客户端拿到规则后直接用，不用自己再解析。
"""

from typing import Any, Dict, List

from persistence import db


DEFAULT_RULES: Dict[str, Dict[str, Any]] = {
    "ibiquges": {
        "source_name": "爱笔趣阁",
        "base_url": "https://www.ibiquges.org",
        "last_chapter_path": "/bqg/\\d+/",
        "chapter_page_beat": r'<dl class="listfooter".*?>([\s\S]*?)</dl>',
        "chapter_url_rule": r'<dd><a\s+href="([^"]+)"[^>]*>',
        "chapter_name_rule": r'<dd><a\s+href="[^"]+"[^>]*>([^<]+)</a></dd>',
        "chapter_text_rule": r'<body[^>]*>([\s\S]*?)<table',
        "chapter_text_replace": "全本小说网=>=>.alpha=>=>.readpage=>=>.index=>=>.obj=>=>.net=>=>.top=>=>.block=>=>.chapter-content=>=>.content",
        "origins": ["https://www.ibiquges.org"],
    },
    "xbiquge": {
        "source_name": "新笔趣阁",
        "base_url": "https://www.xbiquge.la",
        "last_chapter_path": "/\\d+/",
        "chapter_page_beat": r'<div id="list">([\s\S]*?)</div>',
        "chapter_url_rule": r'<dd><a\s+href="([^"]+)"[^>]*>',
        "chapter_name_rule": r'<dd><a\s+href="[^"]+"[^>]*>([^<]+)</a></dd>',
        "chapter_text_rule": r'<div id="content">([\s\S]*?)</div>',
        "chapter_text_replace": "xbiquge.la=>=>请记住:小说网址=>=>一秒记住",
        "origins": ["https://www.xbiquge.la"],
    },
    "bqg78": {
        "source_name": "笔趣阁78",
        "base_url": "https://www.bqg78.com",
        "last_chapter_path": "/book/\\d+/",
        "chapter_page_beat": r'<dl class="listfooter".*?>([\s\S]*?)</dl>',
        "chapter_url_rule": r'<dd><a\s+href="([^"]+)"[^>]*>',
        "chapter_name_rule": r'<dd><a\s+href="[^"]+"[^>]*>([^<]+)</a></dd>',
        "chapter_text_rule": r'<body[^>]*>([\s\S]*?)<table',
        "chapter_text_replace": "笔趣阁78=>=>www.bqg78.com",
        "origins": ["https://www.bqg78.com"],
    },
    "shuba69": {
        "source_name": "书吧69",
        "base_url": "https://www.69shuba.com",
        "last_chapter_path": "/\\d+/",
        "chapter_page_beat": r'<div class="catalog".*?>([\s\S]*?)</div>',
        "chapter_url_rule": r'<a\s+href="([^"]+)"[^>]*>',
        "chapter_name_rule": r'<a\s+href="[^"]+"[^>]*>([^<]+)</a>',
        "chapter_text_rule": r'<div class="txtnav".*?>([\s\S]*?)</div>',
        "chapter_text_replace": "69书吧=>=>www.69shuba.com",
        "origins": ["https://www.69shuba.com"],
    },
    "biquge": {
        "source_name": "笔趣阁",
        "base_url": "https://www.xbiquge.la",
        "chapter_page_beat": r'<div id="list">([\s\S]*?)</div>',
        "chapter_url_rule": r'<dd><a\s+href="([^"]+)"[^>]*>',
        "chapter_name_rule": r'<dd><a\s+href="[^"]+"[^>]*>([^<]+)</a></dd>',
        "chapter_text_rule": r'<div id="content">([\s\S]*?)</div>',
        "chapter_text_replace": "xbiquge.la",
        "origins": ["https://www.xbiquge.la"],
    },
}


def seed_rules() -> None:
    """幂等写入/更新默认规则库。"""
    for source_id, rule in DEFAULT_RULES.items():
        db.upsert_rule(source_id, rule["source_name"], rule["base_url"], rule)


def get_rule(source_id: str) -> Dict[str, Any]:
    rule = db.get_rule(source_id)
    if not rule:
        rule = DEFAULT_RULES.get(source_id)
    if not rule:
        return {}
    return rule


def list_source_descs() -> List[Dict[str, Any]]:
    return [
        {"sourceId": sid, "sourceName": r["source_name"], "sourceDesc": r["source_name"], "baseUrl": r["base_url"]}
        for sid, r in DEFAULT_RULES.items()
    ]


def build_resources(book_id: str, book_name: str, author: str = "") -> List[Dict[str, Any]]:
    """为书籍生成换源列表（N 个来源）。字段名与客户端 ruleBookInfo.init 中 JS 对齐。"""
    items: List[Dict[str, Any]] = []
    for source_id, rule in DEFAULT_RULES.items():
        # chapterPageUrl: 实际的目录页 URL（带 Referer 伪装需要）
        base = rule["base_url"]
        items.append(
            {
                "sourceId": source_id,
                "sourceName": rule["source_name"],
                "sourceDesc": f"{base} · {rule['source_name']}",
                "baseUrl": base,
                "sourceLastChapter": "",
                "sourceLastChapterUpdate": "",
                "encoded": "utf-8",
                "chapterPageUrl": f"{base}/",
                "chapterPageBeat": {"rule": rule.get("chapter_page_beat", "")},
                "chapterUrl": {"rule": rule.get("chapter_url_rule", "")},
                "chapterName": {"rule": rule.get("chapter_name_rule", "")},
                "chapterText": {"rule": rule.get("chapter_text_rule", "")},
                "chapterText_replace": rule.get("chapter_text_replace", ""),
                "selected": False,
            }
        )
    return items
