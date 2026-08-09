"""受控上游地址策略，禁止来源配置外的网络目标。"""

import ipaddress
from urllib.parse import urlparse

from sources.contracts import SourceConfig


class FetchPolicyError(ValueError):
    pass


def validate_base_url(config: SourceConfig) -> None:
    """校验来源配置中的固定 HTTPS 目标，不接受客户端输入。"""
    if config.kind == "local_fixture":
        return
    parsed = urlparse(config.base_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise FetchPolicyError("自有 API 必须配置 HTTPS baseUrl")
    if parsed.username or parsed.password or parsed.fragment:
        raise FetchPolicyError("baseUrl 不能包含凭证或片段")
    if parsed.port not in (None, 443):
        raise FetchPolicyError("baseUrl 仅允许 HTTPS 默认端口")
    host = parsed.hostname.lower()
    if host not in config.allowed_hosts:
        raise FetchPolicyError("baseUrl 主机必须在 allowedHosts 中登记")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return
    if not address.is_global:
        raise FetchPolicyError("baseUrl 不允许私网、回环或保留 IP")
