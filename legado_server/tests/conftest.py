"""Test fixtures —— 测试前后自动重置数据库。"""

import os

import pytest


@pytest.fixture(autouse=True)
def _reset_db(tmp_path, monkeypatch):
    """每个测试用例跑在独立的临时数据库里，测试完自动清理。"""
    db_path = tmp_path / "legado.db"
    monkeypatch.setenv("LEGADO_DB_PATH", str(db_path))
    from persistence import db as db_mod
    db_mod.init_db()
    from services.source_seo import seed_rules
    seed_rules()
    yield
