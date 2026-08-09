"""服务端 SEO 解析引擎：用来源规则库的代抓外站 HTML。"""

import re
from html import unescape
from typing import Any, Dict, List, Optional

import httpx

from persistence import db

_CLIENT = httpx.Client(
    follow_redirects=True,
    timeout=8,
    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; rv:46.0) Gecko/20100101 Firefox/46.0"},
)


def fetch(url: str, referer: Optional[str] = None) -> str:
    headers = {}
    if referer:
        headers["Referer"] = referer
    response = _CLIENT.get(url, headers=headers)
    response.raise_for_status()
    response.encoding = response.apparent_encoding or "utf-8"
    return response.text


def parse_chapters(rule: Dict[str, Any], chapter_page_url: str) -> List[Dict[str, str]]:
    """用规则解析目录页 HTML → [{text, href, full_href}]。"""
    rule.setdefault("origins", [])
    origins = rule.get("origins") or []
    base_host = ""
    base_path = ""
    for origin in origins:
        m = re.match(r"(https?://[\w.-]+)(/.*)?$", origin)
        if m:
            base_host = m.group(1)
            base_path = m.group(2) or ""
            break
    if not base_host and chapter_page_url:
        m = re.match(r"(https?://[\w.-]+)(/.*)?$", chapter_page_url)
        if m:
            base_host = m.group(1)
            base_path = m.group(2) or ""

    html = fetch(chapter_page_url)

    beat = rule.get("chapter_page_beat")
    if beat:
        match = re.search(beat, html, re.S)
        content_block = match.group(1) if match else html
    else:
        content_block = html

    name_matches = re.findall(rule.get("chapter_name_rule", ""), content_block)
    href_matches = re.findall(rule.get("chapter_url_rule", ""), content_block)
    min_len = min(len(name_matches), len(href_matches))

    chapters: List[Dict[str, str]] = []
    for i in range(min_len):
        name = _clean(name_matches[i])
        href = href_matches[i]
        if href.startswith("//"):
            href = "https:" + href
        elif href.startswith("/"):
            href = base_host + href
        elif not href.startswith("http"):
            href = base_host + base_path.rstrip("/") + "/" + href
        chapters.append({"text": name, "href": href})
    return chapters


def parse_content(rule: Dict[str, Any], content_url: str) -> str:
    html = fetch(content_url)
    text_rule = rule.get("chapter_text_rule")
    text = ""
    if text_rule:
        match = re.search(text_rule, html, re.S)
        text = match.group(1) if match else ""
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<p\s*/?>", "\n", text)
    text = unescape(re.sub(r"<[^>]+>", "", text))

    text = re.sub(r"[ \t]+", " ", text)
    replace = rule.get("chapter_text_replace", "")
    if replace:
        for piece in replace.split("=>=>"):
            piece = piece.strip()
            if not piece:
                continue
            idx = piece.find("=>")
            if idx == -1:
                continue
            old = piece[:idx].strip().strip('"').strip("'")
            new = piece[idx + 2:].strip().strip('"').strip("'")
            if old:
                text = text.replace(old, new)
    return text


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()
