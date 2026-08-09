"""来源选择与 Legado custom 变量协议。"""

from typing import List, Optional

from sources.contracts import SourceRuntime


def parse_custom(value: object) -> Optional[int]:
    """解析 Legado 的 custom 变量；非法值返回 None。"""
    text = "" if value is None else str(value).strip()
    if not text.isdigit():
        return None
    return int(text)


def ordered_fallbacks(sources: List[SourceRuntime], custom: object = "0") -> List[SourceRuntime]:
    """将用户首选来源放在首位，其余来源保持确定性优先级。"""
    available = [item for item in sources if item.is_available]
    if not available:
        return []
    selected_index = parse_custom(custom)
    if selected_index is None or selected_index >= len(available):
        selected_index = 0
    selected = available[selected_index]
    return [selected] + [item for index, item in enumerate(available) if index != selected_index]


def selected_source(sources: List[SourceRuntime], custom: object = "0") -> Optional[SourceRuntime]:
    chain = ordered_fallbacks(sources, custom)
    return chain[0] if chain else None
