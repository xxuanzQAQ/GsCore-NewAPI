"""模型列表图片渲染：完整列出令牌可用模型，按每页数量分页。"""

from __future__ import annotations

from PIL import Image, ImageDraw
from PIL.ImageFont import FreeTypeFont

from gsuid_core.utils.fonts.fonts import core_font
from gsuid_core.utils.image.convert import convert_img

CARD_WIDTH = 760
PADDING = 32
HEADER_HEIGHT = 128
FOOTER_HEIGHT = 48
LINE_HEIGHT = 27
ROW_GAP = 14
MAX_NAME_WIDTH = CARD_WIDTH - PADDING * 2 - 74

BG = (18, 24, 38)
CARD = (28, 36, 54)
WHITE = (235, 240, 250)
GRAY = (150, 162, 186)
ACCENT = (250, 205, 96)
LINE = (52, 64, 90)


def paginate(models: list[str], per_page: int) -> list[list[str]]:
    size = max(int(per_page), 1)
    pages = [models[start : start + size] for start in range(0, len(models), size)]
    return pages or [[]]


def _split_name(name: str, font: FreeTypeFont, max_width: int) -> list[str]:
    if not name:
        return [""]
    lines: list[str] = []
    current = ""
    for char in name:
        candidate = current + char
        if current and font.getlength(candidate) > max_width:
            lines.append(current)
            current = char
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _row_height(line_count: int) -> int:
    return line_count * LINE_HEIGHT + ROW_GAP


async def _render_page(
    page_models: list[str],
    *,
    start_index: int,
    total: int,
    current: str,
    hint: str,
    page_no: int,
    page_count: int,
) -> bytes:
    font_name = core_font(22)
    font_index = core_font(20)
    font_small = core_font(18)

    row_lines: list[list[str]] = [_split_name(model, font_name, MAX_NAME_WIDTH) for model in page_models]
    height = HEADER_HEIGHT + sum(_row_height(len(lines)) for lines in row_lines) + FOOTER_HEIGHT
    img = Image.new("RGB", (CARD_WIDTH, height), BG)
    draw = ImageDraw.Draw(img)

    draw.rectangle((0, 0, CARD_WIDTH, HEADER_HEIGHT), fill=CARD)
    draw.text((PADDING, 24), "可用模型", font=core_font(36), fill=WHITE)
    draw.text(
        (PADDING, 84),
        f"共 {total} 个 · 尾号 {hint} · 第 {page_no}/{page_count} 页",
        font=font_small,
        fill=GRAY,
    )
    draw.line([(PADDING, 118), (CARD_WIDTH - PADDING, 118)], fill=LINE, width=1)

    y = HEADER_HEIGHT + 14
    for offset, lines in enumerate(row_lines):
        number = start_index + offset
        model = page_models[offset]
        is_current = bool(current) and model == current
        color = ACCENT if is_current else WHITE
        draw.text((PADDING, y + 4), f"{number}", font=font_index, fill=ACCENT if is_current else GRAY)
        if is_current:
            draw.text((PADDING + 42, y + 4), "●", font=font_index, fill=ACCENT)
        for line in lines:
            draw.text((PADDING + 70, y), line, font=font_name, fill=color)
            y += LINE_HEIGHT
        y += ROW_GAP

    footer_y = height - FOOTER_HEIGHT + 14
    draw.text((PADDING, footer_y), "core切换模型 <序号|模型名> 切换 · 默认 恢复", font=font_small, fill=GRAY)
    draw.text(
        (CARD_WIDTH - PADDING, footer_y),
        f"{page_no}/{page_count}",
        font=font_small,
        fill=GRAY,
        anchor="ra",
    )
    return await convert_img(img)


async def render_model_pages(
    models: list[str],
    *,
    current: str,
    hint: str,
    per_page: int,
) -> list[bytes]:
    pages = paginate(models, per_page)
    total = len(models)
    result: list[bytes] = []
    start_index = 1
    for page_no, page_models in enumerate(pages, start=1):
        result.append(
            await _render_page(
                page_models,
                start_index=start_index,
                total=total,
                current=current,
                hint=hint,
                page_no=page_no,
                page_count=len(pages),
            )
        )
        start_index += len(page_models)
    return result


__all__ = ["paginate", "render_model_pages"]
