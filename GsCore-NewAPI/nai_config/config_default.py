"""NAI 调用统计的配置项。"""

from gsuid_core.utils.plugins_config.models import (
    GSC,
    GsDivider,
    GsIntConfig,
    GsStrConfig,
)

CONFIG_DEFAULT: dict[str, GSC] = {
    "api_divider": GsDivider("NewAPI 连接", ""),
    "newapi_url": GsStrConfig(
        "NewAPI 地址",
        "站点根地址，不要带 /v1。例如 http://192.168.101.111:3000",
        "http://192.168.101.111:3000",
    ),
    "access_token": GsStrConfig(
        "管理员访问令牌",
        "系统访问令牌，需要管理员权限。控制台 → 个人设置 → 生成访问令牌。",
        "",
        secret=True,
    ),
    "admin_user_id": GsIntConfig(
        "令牌所属用户 ID",
        "令牌对应账号的用户 ID，填进 New-Api-User 请求头。管理员通常是 1。",
        1,
    ),
    "stats_divider": GsDivider("统计口径", ""),
    "model_name": GsStrConfig(
        "模型名",
        "要统计的模型，精确匹配 NewAPI 的 model_name。",
        "nai-diffusion-5-full",
    ),
    "timezone": GsStrConfig(
        "时区",
        "按自然日切分「今天 / 昨天」用的时区。",
        "Asia/Shanghai",
    ),
    "rank_days": GsIntConfig(
        "默认排行天数",
        "指令不带天数时，用户排行按最近多少天统计。",
        30,
        max_value=365,
    ),
    "rank_limit": GsIntConfig(
        "排行显示条数",
        "用户排行最多显示多少条。",
        10,
        max_value=50,
    ),
    "cache_seconds": GsIntConfig(
        "结果缓存（秒）",
        "同一模型、同一排行天数的结果复用时间；0 表示不缓存。",
        120,
        max_value=3600,
    ),
}
