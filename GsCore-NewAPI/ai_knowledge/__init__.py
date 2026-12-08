"""NewAPI 的 AI 知识库：插件加载时注册，供 RAG 检索。"""

from gsuid_core.ai_core.configs.ai_config import ai_config

if ai_config.get_config("enable").data:
    from gsuid_core.ai_core.models import KnowledgePoint
    from gsuid_core.ai_core.register import ai_entity

    _PLUGIN = "GsCore-NewAPI"

    def _kp(kp_id: str, title: str, content: str, tags: list[str]) -> None:
        ai_entity(
            KnowledgePoint(
                id=kp_id,
                plugin=_PLUGIN,
                title=title,
                content=content,
                tags=tags,
            )
        )

    def register_knowledge() -> None:
        _kp(
            "newapi_overview",
            "NewAPI 数据看板",
            """# NewAPI 数据看板

NewAPI 插件查询 NewAPI 站点的额度与消耗，把额度余额、历史消耗、请求次数、Tokens 消耗、消耗分布柱状图、模型调用次数圆环图、消耗排行合成一张图发出。命令前缀 `newapi` / `new-api`。

## 两种视角
- **主人**：用配置里的管理员令牌看全站数据，排行按用户。
- **普通用户**：绑自己的系统访问令牌，看自己的数据；个人视图没有全站用户排行，底部换成模型消耗排行。

## 数据来源
- 余额/历史消耗/请求次数：`/api/user/self`
- 额度单位与显示货币：`/api/status`
- 消耗分布、模型调用次数、Tokens：全局 `/api/data/`，个人 `/api/data/self`
- 全局用户排行：`/api/data/users`

## 规则
- 个人令牌最多查询 30 天，NewAPI 限制时间跨度不能超过 1 个月。
- 全局看板与用户排行需要主人的管理员令牌；普通用户必须先绑定自己的令牌。
- 令牌以 secret 形式保存，聊天与日志不回显；绑定后建议撤回带令牌的消息。
- 没有额外建库，只建一张 `NewAPIBind` 绑定表。
- 插件只读 NewAPI 数据，不消费额度、不跑模型。""",
            [
                "NewAPI",
                "数据看板",
                "newapi",
                "额度",
                "消耗",
                "Tokens",
                "令牌",
                "排行",
            ],
        )
        _kp(
            "newapi_commands",
            "NewAPI 命令速查（前缀 newapi）",
            """# NewAPI 命令速查（前缀 newapi / new-api）

- `newapi看板`：主人看全站；普通用户看自己（需先绑定）。
- `newapi看板 30`：最近 30 天；个人令牌最多 30 天。
- `newapi看板 我的` / `newapi我的`：强制查看自己的看板（主人也可用）。
- `newapi绑定 <令牌> <用户ID>`：绑定自己的系统访问令牌；用户 ID 在 NewAPI 控制台「个人设置」查看，必须与令牌账号一致。
- `newapi解绑`：删除自己的绑定。
- `newapi帮助` / `newapi菜单` / `newapi help`：查看帮助。

## 注意
- 只给令牌、不给用户 ID 无法绑定；绑定会调用 `/api/user/self` 校验，失败不落库。
- 令牌是敏感信息，不要在群聊里回显或替用户转发。
- 个人的模型消耗排行是「按模型」，不是全站用户排行；不要混称。""",
            [
                "NewAPI",
                "命令",
                "newapi看板",
                "newapi绑定",
                "newapi解绑",
                "令牌",
                "30天",
            ],
        )

    register_knowledge()
