# -*- coding: utf-8 -*-
"""换源 APP v2 服务端——复刻"♨️ 换源APP[魔改版]"。"""

import logging
import os
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from services.source_seo import seed_rules
from sources.adapters import ManagerAdapter
from routers.book_routes import router as book_router
from routers.user_routes import router as user_router
from persistence import db

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
SOURCES_FILE = BASE_DIR / "sources.json"
FIXTURE_FILE = BASE_DIR / "tests" / "fixtures" / "source.json"

CRAWLER_MODULES: Dict[str, Any] = {}
for _name in ("bqg78", "shuba69", "ibiquges", "xbiquge"):
    try:
        _mod = __import__(f"sources.{_name}", fromlist=[_name])
        CRAWLER_MODULES[_name] = _mod
    except Exception as _exc:
        logger.warning("爬虫模块 sources.%s 未启用: %s", _name, _exc)

app = FastAPI(title="换源 APP v2")


@app.on_event("startup")
def startup():
    db.init_db()
    seed_rules()
    logger.info("数据库就绪, 来源规则已加载, 爬虫模块: %s", list(CRAWLER_MODULES.keys()))


app.include_router(book_router)
app.include_router(user_router)


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse(
        "<h1>换源 APP v2 服务端</h1>"
        "<p>已复刻「♨️ 换源APP[魔改版]」服务端。</p>"
        "<ul>"
        "<li>POST /api.php/Book/getSearchBook — 搜索</li>"
        "<li>POST /api.php/Book/getBookInfo — 书籍详情</li>"
        "<li>POST /api.php/Book/getResources — 换源列表</li>"
        "<li>GET  /api.php/Book/getChapterPage — 目录页 HTML</li>"
        "<li>GET  /api.php/Book/getContent — 正文</li>"
        "<li>POST /api.php/users/register|login|getSheet|addSheet|sheetSetDelete — 用户系统</li>"
        "</ul>"
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        app,
        host=os.getenv("LEGADO_HOST", "0.0.0.0"),
        port=int(os.getenv("LEGADO_PORT", "8000")),
    )
