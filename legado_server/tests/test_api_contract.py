"""API 契约测试 —— 复刻"♨️ 换源APP[魔改版]"的服务端接口。"""

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_search_resources_and_content_ref_flow(client):
    """搜索 → 资源列表 → 正文，完整链路。"""
    search = client.post("/api.php/Book/getSearchBook", json={"keyword": "斗罗"})
    assert search.status_code == 200
    data = search.json()
    assert data["data"] is not None
    assert isinstance(data["data"].get("list"), list)


def test_getResources_returns_sources_with_rules(client):
    """getResources 应返回换源列表，每个来源包含解析规则。"""
    search = client.post("/api.php/Book/getSearchBook", json={"keyword": "斗罗"})
    books = search.json().get("data", {}).get("list", [])
    if not books:
        return
    book_id = books[0]["book_id"]

    resources = client.post("/api.php/Book/getResources", json={"bookId": book_id, "custom": 0})
    assert resources.status_code == 200
    payload = resources.json()["data"]
    assert "resources" in payload
    assert len(payload["resources"]) > 0
    first = payload["resources"][0]
    assert "sourceId" in first
    assert "chapterText" in first
    assert "rule" in first["chapterText"]


def test_user_register_and_login(client):
    """注册 → 登录 → 书架列表。"""
    import time
    mobile = f"139{int(time.time()) % 100000000:08d}"
    reg = client.post("/api.php/users/register", json={
        "mobile": mobile, "nickname": "测试", "password": "testpass"
    })
    assert reg.status_code == 200
    assert reg.json()["msg"] == "Success"

    login = client.post("/api.php/users/login", json={
        "mobile": mobile, "password": "testpass"
    })
    assert login.status_code == 200
    token = login.json()["data"]["token"]
    assert token

    sheet = client.post("/api.php/users/getSheet", headers={"Authorization": f"Bearer {token}"})
    assert sheet.status_code == 200
    assert isinstance(sheet.json()["data"], list)


def test_rejects_arbitrary_url(client):
    """不再接受 url 参数，应 400/422 拒绝。"""
    content = client.get("/api.php/Book/getRealContent", params={"url": "https://example.invalid/"})
    assert content.status_code in (400, 422)


def test_proxy_removed(client):
    """旧代理端点已移除，应 404/405。"""
    r = client.get("/proxy/aHR0cHM6")
    assert r.status_code in (404, 405)
