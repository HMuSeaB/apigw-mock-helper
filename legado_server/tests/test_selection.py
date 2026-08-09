from pathlib import Path

from sources.adapters import FixtureAdapter
from sources.contracts import source_config_from_dict
from sources.registry import SourceRegistry
from services.selection import ordered_fallbacks, parse_custom


def runtime(source_id, priority):
    config = source_config_from_dict({
        "id": source_id, "name": source_id, "status": "active",
        "kind": "local_fixture", "authorization": {"basis": "test_fixture"},
        "capabilities": ["search", "info", "toc", "content"],
        "priority": priority,
    })
    registry = SourceRegistry([config])
    return registry.get(source_id)


def test_parse_custom_rejects_invalid_values():
    assert parse_custom("0") == 0
    assert parse_custom("12") == 12
    assert parse_custom("") is None
    assert parse_custom("-1") is None
    assert parse_custom("source:x") is None


def test_ordered_fallbacks_moves_selected_index_first():
    sources = [runtime("a", 1), runtime("b", 2), runtime("c", 3)]
    assert [item.config.source_id for item in ordered_fallbacks(sources, "1")] == ["b", "a", "c"]
    assert [item.config.source_id for item in ordered_fallbacks(sources, "999")] == ["a", "b", "c"]


def test_fixture_adapter_reads_without_network():
    fixture = Path(__file__).parent / "fixtures" / "source.json"
    adapter = FixtureAdapter("fixture", fixture)
    books = adapter.search("演示")
    assert books[0].source_book_ref == "fixture-book-ref"
    chapters = adapter.get_toc("fixture-book-ref")
    assert chapters[0].name == "第1章 开始"
    assert adapter.get_content("fixture-book-ref", "ch-2").startswith("这是第2章")
