"""AiTokenRouter 插件配置项。

接口地址与密钥只在网页控制台 / 数据库出现，聊天回复里一律不显式输出。
"""

from gsuid_core.utils.plugins_config.models import (
    GSC,
    GsDivider,
    GsIntConfig,
    GsStrConfig,
)

CONFIG_DEFAULT: dict[str, GSC] = {
    "api_divider": GsDivider("令牌接口", ""),
    "api_base_url": GsStrConfig(
        "API 地址",
        "bot 令牌统一使用的 OpenAI 兼容接口地址，填到 /v1 为止。"
        "聊天回复不会显示该地址；需要改在网页控制台插件配置里改。",
        "http://192.168.101.111:3000/v1",
    ),
    "request_timeout": GsIntConfig(
        "请求超时（秒）",
        "用令牌校验与拉取模型列表的超时时间。",
        30,
        max_value=300,
    ),
    "default_model": GsStrConfig(
        "默认模型",
        "绑定令牌后，被令牌计费的会话默认使用这个模型；留空则自动取接口返回的第一个模型。",
        "",
    ),
    "model_divider": GsDivider("模型切换", ""),
    "max_models": GsIntConfig(
        "每页模型数",
        "模型列表图片每页显示的模型数量；超出会分页发送，模型总数不截断。",
        40,
        max_value=60,
    ),
}
