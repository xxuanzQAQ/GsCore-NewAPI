"""NAI 调用统计图：PIL 手绘，粉紫二次元卡片风。"""

import asyncio

from PIL import Image, ImageDraw, ImageFont

from gsuid_core.utils.fonts.fonts import core_font
from gsuid_core.utils.image.convert import convert_img

from .stats import CallStats

SCALE = 2
WIDTH = 1080
PAD = 44
RIGHT = WIDTH - PAD

BG_TOP = (255, 227, 241)
BG_BOTTOM = (223, 222, 255)
CARD = (255, 255, 255)
CARD_SOFT = (255, 250, 253)
TITLE = (93, 64, 132)
TEXT = (82, 72, 100)
MUTED = (154, 141, 172)
PINK = (255, 122, 178)
PURPLE = (165, 133, 250)
BLUE = (122, 176, 255)
ORANGE = (255, 178, 118)
GREEN = (110, 205, 175)
WINDOW_COLORS = [PINK, PURPLE, BLUE, ORANGE]
RANK_COLORS = [(255, 187, 92), (196, 203, 218), (232, 158, 118)]
BAR_START = (255, 160, 205)
BAR_END = (178, 148, 252)

_FONTS: dict[tuple[int, float], ImageFont.FreeTypeFont] = {}


def _px(value: float) -> int:
    return int(round(value * SCALE))


def _font(size: float, weight: float = 600) -> ImageFont.FreeTypeFont:
    key = (_px(size), weight)
    if key not in _FONTS:
        _FONTS[key] = core_font(_px(size), weight)
    return _FONTS[key]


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


def _fit_text(draw: ImageDraw.ImageDraw, content: str, size: float, max_width: float) -> str:
    if _text_width(draw, content, size) <= max_width:
        return content
    available = max_width - _text_width(draw, "…", size)
    low, high = 0, len(content)
    while low < high:
        middle = (low + high + 1) // 2
        if _text_width(draw, content[:middle], size) <= available:
            low = middle
        else:
            high = middle - 1
    return content[:low] + "…"


def _round_rect(
    draw: ImageDraw.ImageDraw,
    box: tuple[float, float, float, float],
    radius: float,
    fill: tuple[int, int, int],
) -> None:
    draw.rounded_rectangle((_px(box[0]), _px(box[1]), _px(box[2]), _px(box[3])), radius=_px(radius), fill=fill)


def _lerp(a: int, b: int, t: float) -> int:
    return int(round(a + (b - a) * t))


def _gradient(width: int, height: int, top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(1, height - 1)
        color = (_lerp(top[0], bottom[0], t), _lerp(top[1], bottom[1], t), _lerp(top[2], bottom[2], t))
        draw.line([(0, y), (width, y)], fill=color)
    return img


def _draw_star(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill: tuple[int, int, int]) -> None:
    # 四角星：两个交叉的菱形，二次元点缀用
    draw.polygon(
        [
            (_px(cx), _px(cy - r)),
            (_px(cx + r * 0.28), _px(cy - r * 0.28)),
            (_px(cx + r), _px(cy)),
            (_px(cx + r * 0.28), _px(cy + r * 0.28)),
            (_px(cx), _px(cy + r)),
            (_px(cx - r * 0.28), _px(cy + r * 0.28)),
            (_px(cx - r), _px(cy)),
            (_px(cx - r * 0.28), _px(cy - r * 0.28)),
        ],
        fill=fill,
    )


def _build(stats: CallStats, rank_limit: int) -> Image.Image:
    users = stats.users[:rank_limit]
    rank_rows = max(1, len(users))
    rank_h = 96 + rank_rows * 78
    height = 320 + 2 * 168 + rank_h + 110
    img = _gradient(_px(WIDTH), _px(height), BG_TOP, BG_BOTTOM)
    draw = ImageDraw.Draw(img)

    # 背景星星点缀
    for cx, cy, r, color in [
        (70, 90, 22, (255, 255, 255)),
        (WIDTH - 90, 70, 26, (255, 255, 255)),
        (WIDTH - 150, 170, 14, (255, 214, 235)),
        (120, 200, 12, (255, 255, 255)),
        (WIDTH - 60, 300, 12, (255, 255, 255)),
        (60, 330, 10, (255, 214, 235)),
    ]:
        _draw_star(draw, cx, cy, r, color)

    # 标题区
    _text(draw, (PAD, 78), "♡ NAI 调用统计", 46, 700, TITLE)
    model_w = _text_width(draw, stats.model, 24) + 44
    _round_rect(draw, (PAD, 130, PAD + model_w, 130 + 52), 26, CARD)
    _text(draw, (PAD + 22, 156), stats.model, 24, 600, PURPLE, anchor="lm")
    _text(draw, (RIGHT, 96), f"{stats.generated_at:%m-%d %H:%M}", 26, 500, MUTED, anchor="ra")

    # 四窗口卡片 2x2
    grid_top = 220
    card_w = (WIDTH - PAD * 2 - 28) / 2
    card_h = 148
    for index, window in enumerate(stats.windows):
        col = index % 2
        row = index // 2
        x = PAD + col * (card_w + 28)
        y = grid_top + row * (card_h + 20)
        _round_rect(draw, (x, y, x + card_w, y + card_h), 26, CARD)
        color = WINDOW_COLORS[index % len(WINDOW_COLORS)]
        draw.ellipse((_px(x + 26), _px(y + 30), _px(x + 44), _px(y + 48)), fill=color)
        _text(draw, (x + 58, y + 40), window.label, 26, 600, MUTED, anchor="lm")
        _text(draw, (x + 26, y + 108), f"{window.count:,}", 52, 700, color, anchor="lm")
        _text(draw, (x + card_w - 26, y + 112), "次", 26, 600, MUTED, anchor="rm")

    # 排行卡片
    rank_top = grid_top + 2 * (card_h + 20) + 16
    _round_rect(draw, (PAD, rank_top, RIGHT, rank_top + rank_h), 30, CARD_SOFT)
    _text(draw, (PAD + 30, rank_top + 46), f"✦ 近 {stats.rank_days} 天调用排行", 30, 700, TITLE)
    _text(draw, (RIGHT - 30, rank_top + 48), f"共 {len(stats.users)} 人", 24, 500, MUTED, anchor="ra")

    max_count = max((user.count for user in users), default=0)
    for index, user in enumerate(users, 1):
        y = rank_top + 96 + (index - 1) * 78
        badge_color = RANK_COLORS[index - 1] if index <= 3 else PURPLE
        draw.ellipse((_px(PAD + 30), _px(y), _px(PAD + 30 + 46), _px(y + 46)), fill=badge_color)
        _text(draw, (PAD + 53, y + 24), str(index), 24, 700, (255, 255, 255), anchor="mm")
        name = _fit_text(draw, user.username or f"用户 {user.user_id}", 28, 330)
        _text(draw, (PAD + 96, y + 24), name, 28, 600, TEXT, anchor="lm")
        count_text = f"{user.count:,} 次"
        _text(draw, (RIGHT - 30, y + 24), count_text, 28, 700, PINK, anchor="rm")

        bar_x = PAD + 96
        bar_y = y + 50
        bar_w = RIGHT - 30 - bar_x
        _round_rect(draw, (bar_x, bar_y, bar_x + bar_w, bar_y + 12), 6, (244, 236, 248))
        ratio = user.count / max_count if max_count > 0 else 0
        fill_w = max(12, bar_w * ratio)
        bar = _gradient(_px(int(fill_w)), _px(12), BAR_START, BAR_END)
        mask = Image.new("L", bar.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, bar.size[0], bar.size[1]), radius=_px(6), fill=255)
        img.paste(bar, (_px(bar_x), _px(bar_y)), mask)
        draw = ImageDraw.Draw(img)

    if not stats.users:
        _text(draw, (PAD + 30, rank_top + 130), "这段时间还没有调用记录 ♪", 28, 500, MUTED)

    # 页脚
    _text(draw, (WIDTH / 2, height - 52), "数据来自本机 NewAPI · 仅统计成功调用", 22, 500, MUTED, anchor="mm")
    return img


async def render_stats_image(stats: CallStats, rank_limit: int) -> bytes:
    img = await asyncio.to_thread(_build, stats, rank_limit)
    return await convert_img(img)


__all__ = ["render_stats_image"]
