from pathlib import Path

from sources.adapters import FixtureAdapter
from sources.contracts import source_config_from_dict
from sources.registry import SourceRegistry


def test_registry_loads_only_active_registered_adapter(tmp_path):
    config_file = tmp_path / "sources.json"
    config_file.write_text(
        '{"schemaVersion":2,"sources":[{"id":"fixture","name":"本地测试","status":"active",'
        '"kind":"local_fixture","authorization":{"basis":"test_fixture"},'
        '"capabilities":["search"],"adapter":"fixture"},'
        '{"id":"disabled","name":"禁用","status":"disabled",'
        '"kind":"local_fixture","authorization":{"basis":"test_fixture"},'
        '"capabilities":["search"],"adapter":"fixture"}]}',
        encoding="utf-8",
    )
    registry = SourceRegistry()
    registry.load(config_file, {"fixture": FixtureAdapter("fixture", Path(__file__).parent / "fixtures" / "source.json")})
    assert [item.config.source_id for item in registry.all()] == ["fixture"]
