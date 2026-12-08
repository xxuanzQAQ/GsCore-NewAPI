# GsCore-NewAPI

NewAPI 一体化插件，由三个原先独立的插件合并而来：

| 模块 | 能力 |
|------|------|
| `newapi_*` | NewAPI 数据看板：额度余额、历史消耗、请求与 Tokens、消耗分布、模型占比与用户排行 |
| `aimr_*` | AI 令牌模型路由：用户在 bot 上绑定 OpenAI 兼容令牌，会话级切换模型，可授权群聊共享 |
| `nai_*` | NAI 调用统计：查询本机 NewAPI 中指定模型的调用次数与用户排行 |

## 安装

把整个 `GsCore-NewAPI` 目录放进 `gsuid_core/plugins/`，然后重启 Core，或在聊天里发：

```
core重启
```

## 命令

看板（前缀 `newapi` / `new-api`）：

```
newapi看板              主人看全站；其他人看自己的数据
newapi看板 30           最近 30 天（个人令牌最多 30 天）
newapi我的              强制查看自己的看板
newapi绑定 <令牌> <用户ID>   绑定自己的系统访问令牌
newapi解绑              删除自己的绑定
newapi帮助              本说明
```

令牌路由（前缀 `core` / `Core` / `CORE`）：

```
core绑定令牌 <密钥>      私聊绑定本 bot 的令牌
core令牌状态            查看本 bot 绑定、群授权与当前会话模型
core对话授权            让当前群所有成员使用令牌（仅绑定者）
core模型列表            查看本 bot 令牌可用模型（仅绑定者）
core切换模型 <序号|模型名>  切换当前会话模型（仅绑定者）
core解绑令牌            解除本 bot 的绑定
core全部令牌            主人查看所有 bot 的绑定
core令牌帮助            本说明
```

NAI 调用统计（无前缀）：

```
nai调用              今天 / 昨天 / 近 7 天 / 近 30 天调用次数 + 用户排行
nai调用 7            排行按近 7 天统计
nai调用帮助          本说明
```

## 触发前缀说明

合并后插件只保留一组触发前缀（`force_prefix=[]` + `allow_empty_prefix=True`），
三套原有前缀改为折进命令字：`newapi看板`、`core绑定令牌`、`nai调用` 等完整命令字与
合并前完全一致，`newapi 看板` 这类带空格的写法照旧命中。NAI 统计的命令字本身就带
`nai`，因此仍然可以不带前缀直接发送。

## 配置

三部分配置各自独立，路径与合并前保持一致，已有的 `data/` 目录无需迁移：

- `data/NewAPI/config.json`：看板的管理员令牌、接口地址、默认天数、排行条数、是否允许个人绑定
- `data/AiTokenRouter/config.json`：令牌接口地址、默认模型、加密盐等；密钥文件为 `data/AiTokenRouter/token.key`
- `data/NAICallStats/config.json`：统计用的接口地址、令牌、模型名与默认排行天数

网页控制台 → 插件 → `GsCore-NewAPI` 可以改权限与上述配置项。

## 数据来源

看板与 NAI 统计都只读 NewAPI 现有接口，不额外建库（只建一张个人令牌绑定表）。
令牌路由另建三张表：bot 绑定、会话模型、群授权。
