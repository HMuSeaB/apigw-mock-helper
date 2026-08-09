# -*- coding: utf-8 -*-
"""受控自有 API 的 Legado 兼容服务端。"""

import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from services.book_refs import InvalidBookRef
from services.content_refs import InvalidContentRef
from services.source_service import SourceService
from sources.adapters import FixtureAdapter, ManagerAdapter
from sources.registry import SourceRegistry

_IMPORT_CRAWLERS = {}
for _name in ("bqg78", "shuba69", "ibiquges", "xbiquge"):
    try:
        _mod = __import__(f"sources.{_name}", fromlist=[_name])
        _IMPORT_CRAWLERS[_name] = _mod
    except Exception as _exc:
        logger.warning("爬虫模块 sources.%s 未启用: %s", _name, _exc)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
SOURCES_FILE = BASE_DIR / "sources.json"
FIXTURE_FILE = BASE_DIR / "tests" / "fixtures" / "source.json"

app = FastAPI(title="Legado 受控多源 API")


def build_source_service() -> SourceService:
    registry = SourceRegistry()
    adapters = {
        "local_fixture_primary": FixtureAdapter("local-fixture-primary", FIXTURE_FILE),
        "local_fixture_secondary": FixtureAdapter(
            "local-fixture-secondary", BASE_DIR / "tests" / "fixtures" / "source-secondary.json"
        ),
    }
    try:
        import sources.manager as _manager
    except Exception as _exc:
        logger.warning("sources.manager 未启用: %s", _exc)
        _manager = None
    _CRAWLER_MAP = {
        "bqg78": "bqg78",
        "shuba69": "shuba69",
        "ibiquges": "ibiquges",
        "xbiquge": "xbiquge",
    }
    for _said, _cname in _CRAWLER_MAP.items():
        _cmod = _IMPORT_CRAWLERS.get(_cname)
        if _cmod is None:
            continue
        adapters[_said] = ManagerAdapter(_said, _manager, _cmod)
        logger.info("已绑定真实爬虫适配器: %s (adapter=%s)", _said, _cname)
    registry.load(SOURCES_FILE, adapters)
    return SourceService(registry)


try:
    source_service = build_source_service()
except Exception as exc:
    logger.error("来源注册表加载失败: %s", exc)
    source_service = SourceService(SourceRegistry())


async def request_json(request: Request) -> dict:
    try:
        payload = await request.json()
        return payload if isinstance(payload, dict) else {}
    except Exception:
        return {}


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse("<h1>Legado 受控多源 API</h1><p>仅支持已注册的自有来源。</p><p><a href=\"/test\">→ 打开测试页面</a></p>")


@app.get("/test", response_class=HTMLResponse)
async def test_page():
    return HTMLResponse("""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>Legado API 测试</title>
<style>
body{font-family:sans-serif;max-width:800px;margin:24px auto;padding:0 16px;background:#f5f5f5}
h1{font-size:20px;margin-bottom:4px}
.card{background:#fff;border:1px solid #ddd;border-radius:8px;padding:16px;margin:12px 0}
button{background:#1677ff;color:#fff;border:none;padding:8px 16px;border-radius:4px;cursor:pointer}
button:hover{background:#4096ff}
input{padding:8px;border:1px solid #d9d9d9;border-radius:4px;width:200px}
pre{background:#1e1e1e;color:#d4d4d4;padding:12px;border-radius:4px;overflow:auto;max-height:300px;font-size:12px}
.row{display:flex;gap:8px;align-items:center;margin:8px 0}
a{color:#1677ff;text-decoration:none}
a:hover{text-decoration:underline}
.muted{color:#999;font-size:12px}
</style>
</head>
<body>
<h1>🧪 Legado API 一键测试</h1>
<p class="muted">服务正常！下面测试 search → resources → content 完整链路。</p>

<div class="card">
<h3>1. 搜索</h3>
<div class="row">
<input id="keyword" value="演示" placeholder="输入关键词">
<button onclick="doSearch()">搜索</button>
</div>
<pre id="search-result">点击「搜索」查看结果</pre>
</div>

<div class="card" id="book-card" style="display:none">
<h3>2. 书籍详情 & 目录</h3>
<p class="muted">custom=0 用主来源，custom=1 用第二来源（变量换源测试）｜已选来源：<span id="selected-source">（未选）</span></p>
<div class="row">
<button id="btn-resources" onclick="doResources()">获取目录</button>
<select id="custom">
<option value="0">custom=0（来源 A）</option>
<option value="1">custom=1（来源 B）</option>
</select>
<a id="book-link" href="#" target="_blank">单独打开 getResources</a>
</div>
<pre id="resources-result">点击「获取目录」查看结果</pre>
</div>

<div class="card" id="content-card" style="display:none">
<h3>3. 正文</h3>
<div class="row">
<button id="btn-content" onclick="doContent()">获取第一章正文</button>
<a id="content-link" href="#" target="_blank">直接访问正文页</a>
</div>
<pre id="result-content">点击「获取正文」查看结果</pre>
</div>

<script>
let currentBookId='',currentChapterPath='';
async function doSearch(){
const kw=document.getElementById('keyword').value;
const r=await fetch('/api.php/Book/getSearchBook',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({keyword:kw})});
const d=await r.json();
document.getElementById('search-result').textContent=JSON.stringify(d,null,2);
if(d.data?.list?.length){
currentBookId=d.data.list[0].book_id;
document.getElementById('book-card').style.display='block';
document.getElementById('btn-resources').textContent='获取目录('+d.data.list[0].book_name+')';
}
}
async function doResources(){
const custom=document.getElementById('custom').value;
const r=await fetch('/api.php/Book/getResources',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({bookId:currentBookId,custom})});
const d=await r.json();
document.getElementById('resources-result').textContent=JSON.stringify(d,null,2);
document.getElementById('book-link').href='/api.php/Book/getResources?bookId='+currentBookId+'&custom='+custom;
if(d.data?.chapters?.length){
currentChapterPath=d.data.chapters[0].path;
document.getElementById('content-card').style.display='block';
document.getElementById('content-link').href=currentChapterPath;
document.getElementById('selected-source').textContent=d.data.selectedSourceId||'(无)';
}
}
async function doContent(){
if(!currentChapterPath)return;
const r=await fetch(currentChapterPath);
document.getElementById('result-content').textContent=await r.text();
}
</script>
</body>
</html>""")


@app.post("/api.php/Book/getSearchBook")
async def get_search_book(request: Request):
    body = await request_json(request)
    keyword = str(body.get("keyword", "")).strip()
    return JSONResponse({"msg": "Success", "code": 0, "data": {"list": source_service.search(keyword)}})


@app.post("/api.php/Book/getBookInfo")
async def get_book_info(request: Request):
    body = await request_json(request)
    try:
        info, _ = source_service.book_info(str(body.get("bookId", "")), body.get("custom", "0"))
    except (InvalidBookRef, KeyError, RuntimeError) as exc:
        return JSONResponse(status_code=400, content={"msg": str(exc), "code": -1})
    return JSONResponse({"msg": "Success", "code": 0, "data": {"info": info}})


@app.api_route("/api.php/Book/getResources", methods=["GET", "POST"])
async def get_resources(request: Request):
    body = await request_json(request) if request.method == "POST" else dict(request.query_params)
    try:
        resources = source_service.resources(str(body.get("bookId", "")), body.get("custom", "0"))
    except (InvalidBookRef, KeyError, RuntimeError) as exc:
        return JSONResponse(status_code=400, content={"msg": str(exc), "code": -1})
    return JSONResponse({"msg": "Success", "code": 0, "data": resources})


@app.api_route("/api.php/Book/getRealContent", methods=["GET", "POST"])
async def get_real_content(request: Request):
    body = await request_json(request) if request.method == "POST" else dict(request.query_params)
    if body.get("url"):
        return JSONResponse(status_code=400, content={"msg": "不再接受任意 url，请使用 contentRef", "code": -1})
    try:
        content = source_service.content(str(body.get("contentRef", "")))
    except (InvalidContentRef, KeyError, RuntimeError) as exc:
        return JSONResponse(status_code=400, content={"msg": str(exc), "code": -1})
    if request.method == "GET":
        return HTMLResponse(f"<div id=\"content\">{content}</div>")
    return JSONResponse({"msg": "Success", "code": 0, "data": {"content": content}})


@app.api_route("/proxy/{path:path}", methods=["GET", "POST"])
async def removed_proxy(path: str):
    return JSONResponse(status_code=410, content={"msg": "旧代理已移除", "code": -1})


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("LEGADO_HOST", "0.0.0.0"),
        port=int(os.getenv("LEGADO_PORT", "8000")),
    )
