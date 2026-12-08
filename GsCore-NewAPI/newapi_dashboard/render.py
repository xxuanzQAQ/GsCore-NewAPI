"""NewAPI 数据看板图（PIL 手绘，单张图承载全部指标）。"""

from math import ceil
from datetime import date
from dataclasses import dataclass
from urllib.parse import urlparse

from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageFilter

from gsuid_core.pool import to_thread
from gsuid_core.utils.fonts.fonts import core_font
from gsuid_core.utils.image.convert import convert_img

from ..newapi_core import Currency, DashboardData, DashboardStats, build_stats

SCALE = 2
WIDTH = 1100
HEIGHT = 1620
PAD = 40
RIGHT = WIDTH - PAD

BG_TOP = (15, 20, 28)
BG_BOTTOM = (7, 10, 15)
CARD = (20, 27, 38)
BORDER = (38, 51, 66)
GRID = (33, 44, 58)
TRACK = (28, 37, 49)
TEXT = (234, 240, 247)
MUTED = (146, 163, 181)
DIM = (104, 121, 139)
ACCENT = (91, 143, 249)
TEAL = (97, 221, 170)
AMBER = (246, 189, 22)
PURPLE = (114, 98, 253)
CYAN = (120, 211, 248)
ORANGE = (246, 144, 61)
PINK = (240, 139, 180)
VIOLET = (150, 97, 188)
SKY = (158, 208, 255)
PEACH = (255, 157, 77)
GRAY = (94, 107, 122)
MODEL_COLORS = [ACCENT, TEAL, AMBER, PURPLE, CYAN, ORANGE, PINK, VIOLET, SKY, PEACH]
RANK_COLORS = [AMBER, (192, 199, 209), (208, 138, 78)]

_FONTS: dict[tuple[float, float], ImageFont.FreeTypeFont] = {}


def _px(value: float) -> int:
    return int(round(value * SCALE))


def _font(size: float, weight: float = 600) -> ImageFont.FreeTypeFont:
    key = (size, weight)
    if key in _FONTS:
        return _FONTS[key]
    font = core_font(int(round(size * SCALE)), weight)
    _FONTS[key] = font
    return font


def _text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    content: str,
    size: float,
    weight: float = 600,
    fill: tuple[int, int, int] = TEXT,
    anchor: str = "la",
) -> None:
    draw.text((_px(xy[0]), _px(xy[1])), content, font=_font(size, weight), fill=fill, anchor=anchor)


def _text_width(draw: ImageDraw.ImageDraw, content: str, size: float, weight: float = 600) -> float:
    return draw.textlength(content, font=_font(size, weight)) / SCALE


def _fit_text(
    draw: ImageDraw.ImageDraw,
    content: str,
    size: float,
    weight: float,
    max_width: float,
) -> str:
    if _text_width(draw, content, size, weight) <= max_width:
        return content
    ellipsis = "…"
    available = max_width - _text_width(draw, ellipsis, size, weight)
    if available <= 0:
        return ellipsis
    low, high = 0, len(content)
    while low < high:
        middle = (low + high + 1) // 2
        if _text_width(draw, content[:middle], size, weight) <= available:
            low = middle
        else:
            high = middle - 1
    return content[:low] + ellipsis


def _rect(draw: ImageDraw.ImageDraw, box: tuple[float, float, float, float], fill: tuple[int, int, int]) -> None:
    draw.rectangle((_px(box[0]), _px(box[1]), _px(box[2]), _px(box[3])), fill=fill)


def _round_rect(
    draw: ImageDraw.ImageDraw,
    box: tuple[float, float, float, float],
    radius: float,
    fill: tuple[int, int, int] | None,
    outline: tuple[int, int, int] | None = None,
    width: float = 1,
) -> None:
    draw.rounded_rectangle(
        (_px(box[0]), _px(box[1]), _px(box[2]), _px(box[3])),
        radius=_px(radius),
        fill=fill,
        outline=outline,
        width=max(1, _px(width)) if outline is not None else 0,
    )


def _group_int(value: int) -> str:
    return f"{value:,}"


def _compact_int(value: int) -> str:
    absolute = abs(value)
    if absolute >= 100_000_000:
        return f"{value / 100_000_000:.2f} 亿"
    if absolute >= 10_000:
        return f"{value / 10_000:.2f} 万"
    return f"{value:,}"


def _amount(quota: int, currency: Currency) -> float:
    if currency.tokens:
        return float(quota)
    return quota / currency.per_unit * currency.rate


def _money(quota: int, currency: Currency, compact: bool = False) -> str:
    if currency.tokens:
        return _compact_int(quota) if compact else _group_int(quota)
    value = _amount(quota, currency)
    if compact:
        absolute = abs(value)
        if value == 0:
            return f"{currency.symbol}0"
        if absolute >= 100_000_000:
            return f"{currency.symbol}{value / 100_000_000:.2f}亿"
        if absolute >= 10_000:
            return f"{currency.symbol}{value / 10_000:.2f}万"
        if absolute >= 100:
            return f"{currency.symbol}{value:,.0f}"
        return f"{currency.symbol}{value:,.2f}"
    return f"{currency.symbol}{value:,.2f}"


def _axis_money(quota: float, currency: Currency) -> str:
    if currency.tokens:
        return _compact_int(int(round(quota)))
    value = _amount(int(round(quota)), currency)
    if value == 0:
        return f"{currency.symbol}0"
    if abs(value) >= 10_000:
        return f"{currency.symbol}{value / 10_000:.1f}万"
    if abs(value) >= 10:
        return f"{currency.symbol}{value:,.0f}"
    return f"{currency.symbol}{value:,.1f}"


def _share(value: int, total: int) -> str:
    if total <= 0:
        return "0.0%"
    return f"{value / total * 100:.1f}%"


def _background() -> Image.Image:
    canvas = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE), BG_BOTTOM)
    draw = ImageDraw.Draw(canvas)
    height = HEIGHT * SCALE
    for y in range(height):
        ratio = y / (height - 1)
        color = (
            int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * ratio),
            int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * ratio),
            int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * ratio),
        )
        draw.line(((0, y), (WIDTH * SCALE, y)), fill=color)
    return canvas.convert("RGBA")


def _glow() -> Image.Image:
    small_width, small_height = WIDTH // 4, HEIGHT // 4
    glow = Image.new("RGB", (small_width, small_height), (0, 0, 0))
    draw = ImageDraw.Draw(glow)
    draw.ellipse(
        (-small_width * 0.05, -small_height * 0.10, small_width * 0.72, small_height * 0.22), fill=(30, 52, 96)
    )
    draw.ellipse((small_width * 0.55, small_height * 0.02, small_width * 1.15, small_height * 0.30), fill=(22, 38, 70))
    draw.ellipse((-small_width * 0.10, small_height * 0.55, small_width * 0.45, small_height * 0.95), fill=(24, 18, 52))
    glow = glow.filter(ImageFilter.GaussianBlur(16))
    return glow.resize((WIDTH * SCALE, HEIGHT * SCALE), Image.Resampling.BICUBIC).convert("RGBA")


def _draw_header(draw: ImageDraw.ImageDraw, data: DashboardData) -> None:
    account = data.account
    host = urlparse(data.base_url).netloc or data.base_url
    _round_rect(draw, (PAD, 34, PAD + 6, 88), 3, ACCENT)
    _text(draw, (PAD + 22, 30), "NewAPI 数据看板", 38, 700, TEXT)
    scope_label = "全局视图" if data.scope == "global" else "个人视图"
    _text(draw, (PAD + 22, 82), f"{host} · {account.display_name} · {scope_label}", 15, 500, MUTED)

    badge = f"近 {data.window.days} 天"
    badge_width = _text_width(draw, badge, 15, 600) + 30
    _round_rect(draw, (RIGHT - badge_width, 32, RIGHT, 68), 18, (24, 35, 50), (39, 57, 81), 1)
    _text(draw, (RIGHT - badge_width / 2, 50), badge, 15, 600, ACCENT, "mm")
    _text(
        draw,
        (RIGHT, 82),
        f"{data.window.start:%Y-%m-%d %H:%M} ~ {data.window.end:%m-%d %H:%M}",
        13,
        500,
        DIM,
        "ra",
    )


@dataclass(frozen=True)
class _StatCard:
    label: str
    value: str
    note: str
    dot: tuple[int, int, int]


def _draw_stat_cards(draw: ImageDraw.ImageDraw, data: DashboardData, stats: DashboardStats) -> None:
    cards = [
        _StatCard("额度余额", _money(data.account.quota, data.currency), "账户剩余额度", TEAL),
        _StatCard("历史消耗", _money(data.account.used_quota, data.currency), "账户累计消耗", AMBER),
        _StatCard("请求次数", _group_int(data.account.request_count), "账户累计请求", ACCENT),
        _StatCard("Tokens 消耗", _compact_int(stats.total_tokens), f"近 {data.window.days} 天 · 全模型", PURPLE),
    ]
    top, bottom = 140.0, 296.0
    gap = 16.0
    card_width = (RIGHT - PAD - gap * 3) / 4
    for index, card in enumerate(cards):
        left = PAD + (card_width + gap) * index
        _round_rect(draw, (left, top, left + card_width, bottom), 16, CARD, BORDER)
        draw.ellipse((_px(left + 22), _px(top + 24), _px(left + 32), _px(top + 34)), fill=card.dot)
        _text(draw, (left + 40, top + 20), card.label, 15, 600, MUTED)
        value = card.value
        size = 32.0
        while size > 22 and _text_width(draw, value, size, 700) > card_width - 44:
            size -= 2
        _text(draw, (left + 22, top + 58), value, size, 700, TEXT)
        _text(draw, (left + 22, top + 116), card.note, 13, 500, DIM)


def _bar_graphics(
    canvas: Image.Image,
    box: tuple[float, float, float, float],
    segments: list[tuple[tuple[int, int, int], float]],
    max_total: float,
) -> None:
    left, top, right, bottom = box
    width_px = max(1, _px(right - left))
    height_px = max(1, _px(bottom - top))
    layer = Image.new("RGBA", (width_px, height_px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cursor = height_px
    for color, value in segments:
        if value <= 0:
            continue
        segment = max(1, int(round(value / max_total * height_px)))
        segment_top = max(0, cursor - segment)
        segment_bottom = cursor - _px(1)
        if segment_bottom - segment_top >= 1:
            draw.rectangle((0, segment_top, width_px, segment_bottom), fill=color)
        cursor = segment_top
    mask = Image.new("L", (width_px, height_px), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        (0, 0, width_px - 1, height_px - 1),
        radius=_px(min(6.0, (right - left) / 2)),
        fill=255,
    )
    layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
    canvas.alpha_composite(layer, (_px(left), _px(top)))


def _day_other(stats: DashboardStats, day: date, top_models: list[str]) -> int:
    model_day = stats.day_model_quota[day]
    other = stats.day_quota[day]
    for model in top_models:
        if model in model_day:
            other -= model_day[model]
    return max(other, 0)


def _draw_consumption(
    canvas: Image.Image,
    draw: ImageDraw.ImageDraw,
    data: DashboardData,
    stats: DashboardStats,
    top_models: list[str],
    model_colors: dict[str, tuple[int, int, int]],
) -> None:
    left, top, right, bottom = PAD, 320.0, RIGHT, 760.0
    _round_rect(draw, (left, top, right, bottom), 18, CARD, BORDER)
    _text(draw, (left + 26, top + 22), "消耗分布", 22, 700, TEXT)
    _text(
        draw,
        (right - 26, top + 28),
        (f"合计 {_money(stats.total_quota, data.currency, compact=True)} · 按日堆叠 · 截至 {data.window.end:%H:%M}"),
        13,
        500,
        DIM,
        "ra",
    )

    chart_left, chart_right = left + 72, right - 26
    chart_top, chart_bottom = top + 100, top + 300
    max_day = max(stats.day_quota.values(), default=0)
    axis_max = max(max_day, 1)
    if max_day > 0:
        for step in range(5):
            ratio = step / 4
            y = chart_bottom - (chart_bottom - chart_top) * ratio
            _rect(draw, (chart_left, y, chart_right, y + 1), GRID)
            _text(
                draw,
                (chart_left - 12, y),
                _axis_money(axis_max * ratio, data.currency),
                12,
                500,
                DIM,
                "rm",
            )
    else:
        _text(
            draw,
            ((chart_left + chart_right) / 2, (chart_top + chart_bottom) / 2),
            "所选范围内暂无消耗数据",
            15,
            500,
            MUTED,
            "mm",
        )

    count = len(stats.days)
    column = (chart_right - chart_left) / max(count, 1)
    bar_width = min(46.0, column * 0.54)
    model_day = stats.day_model_quota
    for index, day in enumerate(stats.days if max_day > 0 else []):
        center = chart_left + column * (index + 0.5)
        bar_left = center - bar_width / 2
        bar_right = bar_left + bar_width
        _round_rect(
            draw,
            (bar_left, chart_top, bar_right, chart_bottom),
            min(6.0, bar_width / 2),
            TRACK,
        )
        segments: list[tuple[tuple[int, int, int], float]] = []
        values = model_day[day]
        for name in top_models:
            segments.append((model_colors[name], values[name] if name in values else 0))
        other = _day_other(stats, day, top_models)
        if other > 0:
            segments.append((GRAY, other))
        _bar_graphics(
            canvas,
            (bar_left, chart_top, bar_right, chart_bottom),
            segments,
            axis_max,
        )

    label_step = 1 if count <= 10 else ceil(count / 8)
    label_indices = {count - 1}
    label_index = count - 1 - label_step
    while label_index >= 0:
        label_indices.add(label_index)
        label_index -= label_step
    for index, day in enumerate(stats.days):
        if index not in label_indices:
            continue
        center = chart_left + column * (index + 0.5)
        label = "今日" if index == count - 1 else f"{day:%m-%d}"
        _text(draw, (center, chart_bottom + 12), label, 12, 500, DIM, "ma")

    other_quota = max(stats.total_quota - sum(stats.model_quota[name] for name in top_models), 0)
    legend = top_models + (["其他"] if other_quota > 0 else []) if stats.model_quota else []
    legend_top = chart_bottom + 58
    for index, name in enumerate(legend):
        row = index // 4
        column_index = index % 4
        x = left + 26 + column_index * 245
        y = legend_top + row * 38
        _round_rect(draw, (x, y + 4, x + 10, y + 14), 3, model_colors[name])
        _text(
            draw,
            (x + 17, y + 9),
            _fit_text(draw, name, 13, 500, 205),
            13,
            500,
            MUTED,
            "lm",
        )


def _draw_donut(
    draw: ImageDraw.ImageDraw,
    data: DashboardData,
    stats: DashboardStats,
    model_colors: dict[str, tuple[int, int, int]],
) -> None:
    left, top, right, bottom = PAD, 780.0, 520.0, 1180.0
    _round_rect(draw, (left, top, right, bottom), 18, CARD, BORDER)
    _text(draw, (left + 26, top + 22), "模型调用占比", 20, 700, TEXT)
    _text(draw, (right - 24, top + 28), "按请求次数", 12, 500, DIM, "ra")

    center_x, center_y, outer, ring = 280.0, 968.0, 112.0, 30.0
    box = (center_x - outer, center_y - outer, center_x + outer, center_y + outer)
    draw.ellipse(
        (_px(box[0]), _px(box[1]), _px(box[2]), _px(box[3])),
        outline=TRACK,
        width=_px(ring),
    )

    ranked = sorted(stats.model_count.items(), key=lambda item: (-item[1], item[0]))
    names = [name for name, _ in ranked[:7]]
    items: list[tuple[str, int, tuple[int, int, int]]] = []
    for name in names:
        items.append((name, stats.model_count[name], model_colors[name]))
    other = stats.total_count - sum(stats.model_count[name] for name in names)
    if other > 0:
        items.append(("其他", other, GRAY))

    if stats.total_count > 0 and items:
        angle = -90.0
        for name, value, color in items:
            sweep = 360.0 * value / stats.total_count
            gap = min(1.8, sweep * 0.10)
            draw.arc(
                (_px(box[0]), _px(box[1]), _px(box[2]), _px(box[3])),
                start=angle + gap,
                end=angle + sweep - gap,
                fill=color,
                width=_px(ring),
            )
            angle += sweep

    _text(draw, (center_x, center_y - 14), _group_int(stats.total_count), 26, 700, TEXT, "mm")
    _text(draw, (center_x, center_y + 20), "次请求", 12, 500, MUTED, "mm")
    _text(
        draw,
        (center_x, 1122),
        f"{len(stats.model_count)} 个模型 · {data.window.days} 天",
        12,
        500,
        DIM,
        "mm",
    )

    legend_left, legend_right = 536.0, RIGHT
    _round_rect(draw, (legend_left, top, legend_right, bottom), 18, CARD, BORDER)
    _text(draw, (legend_left + 26, top + 22), "调用次数明细", 20, 700, TEXT)
    if not items:
        _text(draw, ((legend_left + legend_right) / 2, top + 210), "暂无调用数据", 15, 500, MUTED, "mm")

    _text(draw, (legend_right - 24, top + 68), "占比", 12, 500, DIM, "ra")
    _text(draw, (legend_right - 100, top + 68), "次数", 12, 500, DIM, "ra")

    rows_top = top + 96
    for index, (name, value, color) in enumerate(items[:8]):
        y = rows_top + index * 36
        _round_rect(draw, (legend_left + 24, y + 3, legend_left + 34, y + 13), 3, color)
        _text(
            draw,
            (legend_left + 45, y + 8),
            _fit_text(draw, name, 14, 500, 205),
            14,
            500,
            TEXT,
            "lm",
        )
        _text(draw, (legend_right - 100, y + 8), _group_int(value), 14, 600, MUTED, "rm")
        _text(draw, (legend_right - 24, y + 8), _share(value, stats.total_count), 14, 600, color, "rm")


def _draw_user_ranking(
    draw: ImageDraw.ImageDraw,
    data: DashboardData,
    stats: DashboardStats,
    top_users: int,
) -> None:
    left, top, right, bottom = PAD, 1200.0, RIGHT, 1580.0
    _round_rect(draw, (left, top, right, bottom), 18, CARD, BORDER)
    _text(draw, (left + 26, top + 22), "用户消耗排行", 20, 700, TEXT)
    _text(
        draw,
        (right - 26, top + 28),
        f"近 {data.window.days} 天 · 前 {top_users} 名 · 按额度消耗",
        12,
        500,
        DIM,
        "ra",
    )

    users = stats.users[:top_users]
    if not users:
        hint = "暂无用户消耗数据"
        if not data.ranking_enabled:
            hint = "用户排行已在插件配置中关闭"
        elif data.users_error:
            hint = f"无法读取全站排行：{_fit_text(draw, data.users_error, 14, 500, 700)}"
        _text(draw, ((left + right) / 2, 1400), hint, 14, 500, MUTED, "mm")
        return

    max_quota = max(user.quota for user in users)
    max_quota = max(max_quota, 1)
    bar_left, bar_right = left + 212, left + 780
    for index, user in enumerate(users):
        y = top + 68 + index * 36
        center_y = y + 18
        rank_color = RANK_COLORS[index] if index < len(RANK_COLORS) else (54, 68, 85)
        draw.ellipse(
            (_px(left + 26), _px(center_y - 12), _px(left + 50), _px(center_y + 12)),
            fill=rank_color,
        )
        rank_text = str(index + 1)
        _text(
            draw,
            (left + 38, center_y),
            rank_text,
            12,
            700,
            (17, 22, 30) if index < 3 else TEXT,
            "mm",
        )
        _text(
            draw,
            (left + 62, center_y),
            _fit_text(draw, user.username, 14, 600, 96),
            14,
            600,
            TEXT,
            "lm",
        )
        _text(draw, (left + 164, center_y), f"{_group_int(user.count)} 次", 11, 500, DIM, "lm")
        _round_rect(draw, (bar_left, center_y - 6, bar_right, center_y + 6), 6, TRACK)
        width = (bar_right - bar_left) * user.quota / max_quota
        if width >= 2:
            _round_rect(
                draw,
                (bar_left, center_y - 6, bar_left + width, center_y + 6),
                6,
                RANK_COLORS[index] if index < 3 else ACCENT,
            )
        _text(
            draw,
            (right - 26, center_y),
            _money(user.quota, data.currency),
            14,
            700,
            TEXT,
            "rm",
        )


def _draw_model_ranking(
    draw: ImageDraw.ImageDraw,
    data: DashboardData,
    stats: DashboardStats,
    model_colors: dict[str, tuple[int, int, int]],
    limit: int,
) -> None:
    left, top, right, bottom = PAD, 1200.0, RIGHT, 1580.0
    _round_rect(draw, (left, top, right, bottom), 18, CARD, BORDER)
    _text(draw, (left + 26, top + 22), "模型消耗排行", 20, 700, TEXT)
    _text(
        draw,
        (right - 26, top + 28),
        f"近 {data.window.days} 天 · 前 {limit} 个模型 · 按额度消耗",
        12,
        500,
        DIM,
        "ra",
    )

    ranked = sorted(stats.model_quota.items(), key=lambda item: (-item[1], item[0]))[:limit]
    if not ranked:
        _text(draw, ((left + right) / 2, 1400), "暂无模型消耗数据", 14, 500, MUTED, "mm")
        return

    max_quota = max(quota for _, quota in ranked)
    max_quota = max(max_quota, 1)
    count_x = left + 268
    bar_left, bar_right = left + 340, left + 880
    for index, (name, quota) in enumerate(ranked):
        y = top + 68 + index * 36
        center_y = y + 18
        rank_color = RANK_COLORS[index] if index < len(RANK_COLORS) else (54, 68, 85)
        draw.ellipse(
            (_px(left + 26), _px(center_y - 12), _px(left + 50), _px(center_y + 12)),
            fill=rank_color,
        )
        _text(
            draw,
            (left + 38, center_y),
            str(index + 1),
            12,
            700,
            (17, 22, 30) if index < 3 else TEXT,
            "mm",
        )
        _text(
            draw,
            (left + 62, center_y),
            _fit_text(draw, name, 14, 600, 196),
            14,
            600,
            TEXT,
            "lm",
        )
        count = stats.model_count[name] if name in stats.model_count else 0
        _text(draw, (count_x, center_y), f"{_group_int(count)} 次", 11, 500, DIM, "lm")
        _round_rect(draw, (bar_left, center_y - 6, bar_right, center_y + 6), 6, TRACK)
        width = (bar_right - bar_left) * quota / max_quota
        if width >= 2:
            color = model_colors[name] if name in model_colors else ACCENT
            _round_rect(
                draw,
                (bar_left, center_y - 6, bar_left + width, center_y + 6),
                6,
                color,
            )
        _text(
            draw,
            (right - 26, center_y),
            _money(quota, data.currency),
            14,
            700,
            TEXT,
            "rm",
        )


def _draw_footer(draw: ImageDraw.ImageDraw, data: DashboardData) -> None:
    _text(
        draw,
        (WIDTH / 2, 1600),
        (
            f"NewAPI 数据看板 · 更新于 {data.fetched_at:%m-%d %H:%M:%S} · "
            f"统计范围 {data.window.start:%m-%d %H:%M} ~ {data.window.end:%m-%d %H:%M}"
        ),
        11,
        500,
        DIM,
        "mm",
    )


def build_dashboard_image(
    data: DashboardData,
    top_model_count: int = 6,
    top_user_count: int = 8,
) -> Image.Image:
    stats = build_stats(data)
    ranked = sorted(stats.model_quota.items(), key=lambda item: (-item[1], item[0]))
    top_models = [name for name, _ in ranked[: max(top_model_count, 1)]]

    model_colors: dict[str, tuple[int, int, int]] = {"其他": GRAY}
    for index, (name, _) in enumerate(ranked):
        model_colors[name] = MODEL_COLORS[index % len(MODEL_COLORS)]

    canvas = _background()
    canvas = ImageChops.add(canvas, _glow())
    draw = ImageDraw.Draw(canvas)

    _draw_header(draw, data)
    _draw_stat_cards(draw, data, stats)
    _draw_consumption(canvas, draw, data, stats, top_models, model_colors)
    _draw_donut(draw, data, stats, model_colors)
    if data.scope == "personal":
        _draw_model_ranking(draw, data, stats, model_colors, max(top_user_count, 1))
    else:
        _draw_user_ranking(draw, data, stats, max(top_user_count, 1))
    _draw_footer(draw, data)

    return canvas.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


@to_thread
def _build_image_thread(
    data: DashboardData,
    top_model_count: int,
    top_user_count: int,
) -> Image.Image:
    return build_dashboard_image(data, top_model_count, top_user_count)


async def render_dashboard(
    data: DashboardData,
    top_model_count: int = 6,
    top_user_count: int = 8,
) -> bytes:
    image = await _build_image_thread(data, top_model_count, top_user_count)
    return await convert_img(image)


__all__ = ["build_dashboard_image", "render_dashboard"]
