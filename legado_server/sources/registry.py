"""来源注册表：只暴露经过配置审核的来源。"""

import json
import logging
from pathlib import Path
from typing import Dict, Iterable, List

from sources.contracts import SourceAdapter, SourceConfig, SourceRuntime, source_config_from_dict
from sources.policy import validate_base_url

logger = logging.getLogger(__name__)


class SourceRegistry:
    def __init__(self, configs: Iterable[SourceConfig] = ()) -> None:
        self._sources: Dict[str, SourceRuntime] = {}
        self._adapters: Dict[str, SourceAdapter] = {}
        for config in configs:
            self.register(config, self._unavailable_adapter(config.source_id))

    def register(self, config: SourceConfig, adapter: SourceAdapter) -> None:
        if config.source_id in self._sources:
            raise ValueError(f"来源 ID 重复: {config.source_id}")
        if config.status not in {"active", "degraded", "disabled", "pending_review"}:
            raise ValueError(f"来源 {config.source_id} 状态无效: {config.status}")
        self._sources[config.source_id] = SourceRuntime(config=config, adapter=adapter)
        self._adapters[config.source_id] = adapter

    def get(self, source_id: str) -> SourceRuntime:
        return self._sources[source_id]

    def all(self, capability: str = "") -> List[SourceRuntime]:
        sources = list(self._sources.values())
        if capability:
            sources = [item for item in sources if capability in item.config.capabilities]
        return sorted(sources, key=lambda item: (item.config.priority, item.config.source_id))

    def available(self, capability: str = "") -> List[SourceRuntime]:
        return [item for item in self.all(capability) if item.is_available]

    def load(self, path: Path, adapters: Dict[str, SourceAdapter]) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("schemaVersion") != 2:
            raise ValueError("sources.json schemaVersion 必须为 2")
        for raw in data.get("sources", []):
            config = source_config_from_dict(raw)
            validate_base_url(config)
            if config.status not in {"active", "degraded"}:
                logger.info("忽略未启用来源: %s", config.source_id)
                continue
            adapter = adapters.get(config.adapter)
            if adapter is None:
                raise ValueError(f"来源 {config.source_id} 未注册适配器: {config.adapter}")
            self.register(config, adapter)

    @staticmethod
    def _unavailable_adapter(source_id: str) -> SourceAdapter:
        class UnavailableAdapter:
            def __init__(self) -> None:
                self.source_id = source_id

            def _fail(self):
                raise RuntimeError(f"来源 {self.source_id} 尚未绑定适配器")

            search = get_info = get_toc = get_content = _fail

        return UnavailableAdapter()
