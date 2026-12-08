"""把统计结果拼成聊天文本。"""

from .stats import CallStats


def format_stats(stats: CallStats, rank_limit: int) -> str:
    lines = [
        f"📊 {stats.model} 调用统计",
        f"统计时间：{stats.generated_at:%Y-%m-%d %H:%M}",
        "",
    ]
    for window in stats.windows:
        lines.append(f"{window.label}：{window.count:,} 次")
    lines.append("")
    lines.append(f"👥 近 {stats.rank_days} 天用户排行（共 {len(stats.users)} 人）")
    if not stats.users:
        lines.append("这段时间还没有调用记录。")
    else:
        for index, user in enumerate(stats.users[:rank_limit], 1):
            name = user.username or f"用户 {user.user_id}"
            lines.append(f"{index}. {name}　{user.count:,} 次")
        hidden = len(stats.users) - rank_limit
        if hidden > 0:
            lines.append(f"…… 其余 {hidden} 人未列出")
    return "\n".join(lines)


__all__ = ["format_stats"]
