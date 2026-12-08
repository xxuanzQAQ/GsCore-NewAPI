"""NewAPI 数据看板的配置项。"""

from gsuid_core.utils.plugins_config.models import (
    GSC,
    GsDivider,
    GsIntConfig,
    GsStrConfig,
    GsBoolConfig,
)

CONFIG_DEFAULT: dict[str, GSC] = {
    "api_divider": GsDivider("New API 连接", ""),
    "api_base_url": GsStrConfig(
        "New API 地址",
        "New API 服务根地址，不带路径，例如 http://127.0.0.1:3000。",
        "http://127.0.0.1:3000",
    ),
    "access_token": GsStrConfig(
        "系统访问令牌",
        "New API 控制台 → 个人设置 → 系统访问令牌。读取全站数据和用户排行需要管理员账号的令牌。",
        "",
        secret=True,
    ),
    "admin_user_id": GsIntConfig(
        "令牌所属用户 ID",
        "作为 New-Api-User 请求头发送，必须与令牌所属账号一致。管理员账号通常是 1。",
        1,
        max_value=999999,
    ),
    "request_timeout": GsIntConfig("请求超时（秒）", "单次请求 New API 的超时时间。", 20, max_value=120),
    "dashboard_divider": GsDivider("看板显示", ""),
    "default_days": GsIntConfig("默认统计天数", "指令不带天数时统计最近多少天。", 7, max_value=365),
    "top_models": GsIntConfig(
        "单独列出的模型数", "消耗分布和模型占比中单独列出的模型数量，其余合并为「其他」。", 6, max_value=12
    ),
    "top_users": GsIntConfig(
        "排行榜显示条数",
        "用户消耗排行（全局）或个人模型消耗排行（个人）最多显示多少条。",
        8,
        max_value=20,
    ),
    "show_user_ranking": GsBoolConfig(
        "显示用户消耗排行",
        "关闭后不请求 /api/data/users，只保留自己账号的额度数据。",
        True,
    ),
    "user_bind_enabled": GsBoolConfig(
        "允许用户绑定个人令牌",
        "开启后普通用户可发送 newapi绑定 绑定自己的系统访问令牌，查看自己的看板；关闭后只有主人能用全局令牌查询。",
        True,
    ),
    "cache_seconds": GsIntConfig(
        "结果缓存（秒）", "同一时间范围内复用上次结果，避免连续刷屏；0 表示不缓存。", 60, max_value=3600
    ),
}
