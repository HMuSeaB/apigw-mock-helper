from fastapi.testclient import TestClient

import main


def test_search_resources_and_content_ref_flow():
    client = TestClient(main.app)
    search = client.post("/api.php/Book/getSearchBook", json={"keyword": "演示"})
    assert search.status_code == 200
    book_id = search.json()["data"]["list"][0]["book_id"]

    resources = client.post("/api.php/Book/getResources", json={"bookId": book_id, "custom": "1"})
    assert resources.status_code == 200
    payload = resources.json()["data"]
    assert payload["selectedSourceId"] == "local-fixture-secondary"
    assert payload["resources"][1]["selected"] is True

    path = payload["chapters"][0]["path"]
    content = client.get(path)
    assert content.status_code == 200
    assert "第二来源测试内容" in content.text


def test_rejects_arbitrary_url_and_old_proxy():
    client = TestClient(main.app)
    content = client.get("/api.php/Book/getRealContent", params={"url": "https://example.invalid/"})
    assert content.status_code == 400
    proxy = client.get("/proxy/example.invalid/chapter")
    assert proxy.status_code == 410
