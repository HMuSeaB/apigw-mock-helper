"""受控来源接口与数据结构。"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Protocol


@dataclass(frozen=True)
class SourceConfig:
    source_id: str
    name: str
    description: str
    status: str
    kind: str
    authorization_basis: str
    base_url: str
    allowed_hosts: List[str]
    capabilities: List[str]
    priority: int = 100
    adapter: str = "authorized_api"
    timeout_seconds: float = 5.0
    max_response_bytes: int = 1_048_576
    options: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BookCandidate:
    book_id: str
    source_id: str
    source_book_ref: str
    name: str
    author: str = ""
    cover: str = ""
    intro: str = ""
    latest_chapter: str = ""
    updated_at: str = ""


@dataclass(frozen=True)
class Chapter:
    chapter_ref: str
    name: str
    index: int
    content_ref: str = ""
    chapter_url: str = ""



@dataclass(frozen=True)
class BookInfo:
    book_id: str
    source_id: str
    source_book_ref: str
    name: str
    author: str = ""
    cover: str = ""
    intro: str = ""
    latest_chapter: str = ""
    updated_at: str = ""


class SourceAdapter(Protocol):
    source_id: str

    def search(self, keyword: str) -> List[BookCandidate]:
        ...

    def get_info(self, source_book_ref: str) -> BookInfo:
        ...

    def get_toc(self, source_book_ref: str) -> List[Chapter]:
        ...

    def get_content(self, source_book_ref: str, chapter_ref: str) -> str:
        ...


@dataclass
class SourceHealth:
    failures: int = 0
    last_error: str = ""
    latency_ms: int = 0
    circuit_open: bool = False


@dataclass
class SourceRuntime:
    config: SourceConfig
    adapter: SourceAdapter
    health: SourceHealth = field(default_factory=SourceHealth)

    @property
    def is_available(self) -> bool:
        return self.config.status in {"active", "degraded"} and not self.health.circuit_open


def source_config_from_dict(item: Dict[str, Any]) -> SourceConfig:
    """从 sources.json 校验并构造来源配置。"""
    required = ("id", "name", "status", "kind", "authorization", "capabilities")
    missing = [key for key in required if not item.get(key)]
    if missing:
        raise ValueError(f"来源配置缺少字段: {', '.join(missing)}")

    authorization = item["authorization"]
    if not isinstance(authorization, dict) or not authorization.get("basis"):
        raise ValueError(f"来源 {item.get('id')} 缺少授权依据")

    base_url = str(item.get("baseUrl", ""))
    if base_url and not base_url.startswith("https://"):
        raise ValueError(f"来源 {item.get('id')} 只允许 HTTPS baseUrl")

    return SourceConfig(
        source_id=str(item["id"]),
        name=str(item["name"]),
        description=str(item.get("description", "")),
        status=str(item["status"]),
        kind=str(item["kind"]),
        authorization_basis=str(authorization["basis"]),
        base_url=base_url,
        allowed_hosts=[str(host).lower() for host in item.get("allowedHosts", [])],
        capabilities=[str(capability) for capability in item["capabilities"]],
        priority=int(item.get("priority", 100)),
        adapter=str(item.get("adapter", "authorized_api")),
        timeout_seconds=float(item.get("timeoutSeconds", 5)),
        max_response_bytes=int(item.get("maxResponseBytes", 1_048_576)),
        options=dict(item.get("options", {})),
    )
