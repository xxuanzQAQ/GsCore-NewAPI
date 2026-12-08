"""合并后本插件只有一个 ``Plugins()``，原三套触发前缀只能折进命令字。

折进命令字与「前缀 + 关键字」在匹配上等价：``Trigger`` 的 ``_consume_keyword``
允许关键字内部带空白，``newapi 看板`` 这类写法照旧命中，``ev.text`` 也一致。
"""

NEWAPI_PREFIXES = ("newapi", "new-api")
CORE_PREFIXES = ("core", "Core", "CORE")


def fold(keywords: tuple[str, ...], prefixes: tuple[str, ...]) -> tuple[str, ...]:
    """把每套前缀展开到每个命令字上，得到最终注册的完整命令字。"""
    return tuple(f"{prefix}{keyword}" for prefix in prefixes for keyword in keywords)


__all__ = ["CORE_PREFIXES", "NEWAPI_PREFIXES", "fold"]
