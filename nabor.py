#!/usr/bin/env python3
"""Набор — типографский конструктор.

Текст + слово настроения + seed → контактный лист постеров.
Один seed — один постер с жёсткими ограничениями: 2 семейства шрифтов,
4 цвета, 1–2 приёма, простая сетка. Никакого редактора и сети.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

VERSION = "0.5.0"
DEFAULT_TEXT = "Память — это не архив,\\nа умение возвращаться"
DEFAULT_MOOD = "тихий"
TILE_SIZE = (420, 560)
RATIOS: dict[str, tuple[int, int]] = {
    "3:4": (420, 560),
    "4:5": (440, 550),
    "1:1": (480, 480),
    "2:3": (400, 600),
    "9:16": (360, 640),
}

# Системные шрифты (доступны всем пользователям, поддерживают кириллицу).
FONT_SERIF_DISPLAY_BLACK = "/usr/share/fonts/noto/NotoSerifDisplay-Black.ttf"
FONT_SERIF_DISPLAY_BOLD = "/usr/share/fonts/noto/NotoSerifDisplay-Bold.ttf"
FONT_SERIF_DISPLAY_MEDIUM = "/usr/share/fonts/noto/NotoSerifDisplay-Medium.ttf"
FONT_SERIF_DISPLAY_REGULAR = "/usr/share/fonts/noto/NotoSerifDisplay-Regular.ttf"
FONT_SERIF_DISPLAY_LIGHT = "/usr/share/fonts/noto/NotoSerifDisplay-Light.ttf"
FONT_SERIF_DISPLAY_THIN = "/usr/share/fonts/noto/NotoSerifDisplay-Thin.ttf"
FONT_SERIF_BOLD = "/usr/share/fonts/noto/NotoSerif-Bold.ttf"
FONT_SERIF_REGULAR = "/usr/share/fonts/noto/NotoSerif-Regular.ttf"
FONT_SANS_REGULAR = "/usr/share/fonts/liberation/LiberationSans-Regular.ttf"
FONT_SANS_BOLD = "/usr/share/fonts/liberation/LiberationSans-Bold.ttf"
FONT_MONO_REGULAR = "/usr/share/fonts/TTF/DejaVuSansMono.ttf"
FONT_MONO_BOLD = "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf"

FONT_NAMES = {
    FONT_SERIF_DISPLAY_BLACK: "Noto Serif Display Black",
    FONT_SERIF_DISPLAY_BOLD: "Noto Serif Display Bold",
    FONT_SERIF_DISPLAY_MEDIUM: "Noto Serif Display Medium",
    FONT_SERIF_DISPLAY_REGULAR: "Noto Serif Display Regular",
    FONT_SERIF_DISPLAY_LIGHT: "Noto Serif Display Light",
    FONT_SERIF_DISPLAY_THIN: "Noto Serif Display Thin",
    FONT_SERIF_BOLD: "Noto Serif Bold",
    FONT_SERIF_REGULAR: "Noto Serif Regular",
    FONT_SANS_REGULAR: "Liberation Sans Regular",
    FONT_SANS_BOLD: "Liberation Sans Bold",
    FONT_MONO_REGULAR: "DejaVu Sans Mono Regular",
    FONT_MONO_BOLD: "DejaVu Sans Mono Bold",
}

TRICK_LABELS = {
    "thin_rule": "тонкая линия",
    "thick_bar": "широкая плашка",
    "frame": "рамка",
    "offset_block": "смещённый прямоугольник",
    "circle_accent": "круг-акцент",
    "underline": "подчёркивание",
    "vertical_label": "вертикальная подпись",
    "dots": "точки",
}

# Настроение — это слово, которое раскладывается в правила.
# Палитра: фон, основной цвет текста, акцент, приглушённый.
MOODS: dict[str, dict] = {
    "тихий": {
        "summary": "светлый фон, мягкий контраст, много воздуха",
        "palettes": [
            ("#F4EFE6", "#1F2926", "#6B8F84", "#7E8F87"),
            ("#EEF1EC", "#1E2B2A", "#B08D57", "#7F918B"),
            ("#F6F2EA", "#24303A", "#8A7FA6", "#8C9299"),
        ],
        "display": [FONT_SERIF_DISPLAY_REGULAR, FONT_SERIF_DISPLAY_MEDIUM],
        "text": [FONT_SANS_REGULAR],
        "tricks": ["thin_rule", "frame", "underline", "dots", "circle_accent"],
        "aligns": ["left", "center"],
        "anchors": ["middle", "lower"],
        "scales": [0.86, 0.94, 1.0],
        "uppercase": False,
    },
    "громкий": {
        "summary": "высокий контраст, крупный шрифт, смелые пятна",
        "palettes": [
            ("#F5F1E8", "#111111", "#D7263D", "#5B5B5B"),
            ("#141414", "#F7F3EA", "#F2B134", "#8F8A80"),
            ("#EFE9DC", "#161616", "#1F5FBF", "#626262"),
        ],
        "display": [FONT_SERIF_DISPLAY_BLACK, FONT_SERIF_DISPLAY_BOLD],
        "text": [FONT_SANS_BOLD],
        "tricks": [
            "thick_bar",
            "offset_block",
            "underline",
            "circle_accent",
            "frame",
        ],
        "aligns": ["left"],
        "anchors": ["top", "middle"],
        "scales": [0.94, 1.02, 1.1],
        "uppercase": True,
    },
    "тёплый": {
        "summary": "кремовый, терракота и охра, мягкие круги",
        "palettes": [
            ("#F7EADB", "#3A2418", "#C65D3B", "#8E6F5A"),
            ("#F3E3CE", "#2E2018", "#B7791F", "#8A7463"),
            ("#FBF3E4", "#3D2B20", "#A44A3F", "#917E6B"),
        ],
        "display": [FONT_SERIF_BOLD, FONT_SERIF_REGULAR],
        "text": [FONT_SANS_REGULAR],
        "tricks": [
            "circle_accent",
            "underline",
            "dots",
            "thin_rule",
            "offset_block",
        ],
        "aligns": ["left", "center"],
        "anchors": ["middle", "lower"],
        "scales": [0.88, 0.96, 1.02],
        "uppercase": False,
    },
    "строгий": {
        "summary": "сетка, прямые линии, один акцент",
        "palettes": [
            ("#F2F0EB", "#151515", "#1D4E89", "#6A6A6A"),
            ("#FAFAF7", "#101010", "#B23A2B", "#707070"),
            ("#E9E7E1", "#181818", "#2F6B4F", "#66625C"),
        ],
        "display": [FONT_SERIF_DISPLAY_BOLD, FONT_SERIF_DISPLAY_REGULAR],
        "text": [FONT_MONO_REGULAR],
        "tricks": ["thin_rule", "frame", "thick_bar", "underline"],
        "aligns": ["left"],
        "anchors": ["top", "middle"],
        "scales": [0.9, 0.98, 1.04],
        "uppercase": False,
    },
    "ночной": {
        "summary": "тёмная синева, светлая нить, золотой акцент",
        "palettes": [
            ("#0E1A2B", "#F0E6D2", "#D6A84B", "#8B9BB0"),
            ("#12141C", "#F2EEE4", "#E0B25A", "#8E8EA0"),
            ("#102026", "#EDE7D8", "#C98A5B", "#87999D"),
        ],
        "display": [FONT_SERIF_DISPLAY_REGULAR, FONT_SERIF_DISPLAY_MEDIUM],
        "text": [FONT_SANS_REGULAR],
        "tricks": [
            "circle_accent",
            "thin_rule",
            "dots",
            "vertical_label",
            "underline",
        ],
        "aligns": ["center", "left"],
        "anchors": ["middle", "lower"],
        "scales": [0.88, 0.96, 1.02],
        "uppercase": False,
    },
    "тихая тревога": {
        "summary": "холодная бумага, тонкий штрих, беспокойный ржавый акцент",
        "palettes": [
            ("#E8E6E1", "#1B222A", "#B5533C", "#7D858C"),
            ("#DCE0E2", "#151B22", "#8C3B32", "#7B858D"),
            ("#EDE9E0", "#20262E", "#5B6C8F", "#8A8F92"),
        ],
        "display": [FONT_SERIF_DISPLAY_LIGHT, FONT_SERIF_DISPLAY_THIN],
        "text": [FONT_SANS_REGULAR],
        "tricks": [
            "thin_rule",
            "vertical_label",
            "frame",
            "circle_accent",
            "underline",
        ],
        "aligns": ["left", "center"],
        "anchors": ["lower", "middle"],
        "scales": [0.82, 0.9, 0.98],
        "uppercase": False,
    },
    "торжественная простота": {
        "summary": "слоновая кость, глубокий антиквенный шрифт, золотая линия",
        "palettes": [
            ("#F6F1E7", "#2B211A", "#B08A45", "#8C7B6A"),
            ("#F1EBDD", "#1F1B18", "#A67C3D", "#867E70"),
            ("#FAF6EE", "#2E2420", "#7C6A4A", "#948A79"),
        ],
        "display": [FONT_SERIF_DISPLAY_REGULAR, FONT_SERIF_DISPLAY_MEDIUM],
        "text": [FONT_SANS_REGULAR],
        "tricks": [
            "thin_rule",
            "underline",
            "frame",
            "circle_accent",
            "vertical_label",
        ],
        "aligns": ["center"],
        "anchors": ["middle"],
        "scales": [0.9, 0.98, 1.06],
        "uppercase": False,
    },
    "неуютная симметрия": {
        "summary": "холодный серо-зелёный, строгий центр, одна чужая нота",
        "palettes": [
            ("#E6E8E3", "#1C2320", "#4B7F78", "#7F8883"),
            ("#DEE2DD", "#141917", "#9A5B3F", "#77827C"),
            ("#F0F0EA", "#1B1E1C", "#3E6B8A", "#7D827E"),
        ],
        "display": [FONT_SERIF_DISPLAY_BOLD, FONT_SERIF_DISPLAY_BLACK],
        "text": [FONT_MONO_REGULAR],
        "tricks": [
            "frame",
            "dots",
            "thick_bar",
            "thin_rule",
            "circle_accent",
        ],
        "aligns": ["center"],
        "anchors": ["middle", "top"],
        "scales": [0.88, 0.96, 1.02],
        "uppercase": False,
    },
    "радостный беспорядок": {
        "summary": "солнечный фон, громкие цвета, много движения и пятен",
        "palettes": [
            ("#FFF4D6", "#1D1A2F", "#FF5A5F", "#6B6380"),
            ("#FFF2E0", "#232019", "#2E86AB", "#8D7B68"),
            ("#F7F0FF", "#221833", "#F2A900", "#7D6B91"),
        ],
        "display": [FONT_SERIF_DISPLAY_BLACK, FONT_SERIF_BOLD],
        "text": [FONT_SANS_BOLD],
        "tricks": [
            "offset_block",
            "circle_accent",
            "dots",
            "thick_bar",
            "underline",
        ],
        "aligns": ["left", "center"],
        "anchors": ["top", "middle", "lower"],
        "scales": [0.9, 1.0, 1.1],
        "uppercase": False,
    },
}


def list_moods() -> list[str]:
    return list(MOODS.keys())


def _is_hex_color(value: object) -> bool:
    if not isinstance(value, str) or len(value) != 7 or not value.startswith("#"):
        return False
    try:
        int(value[1:], 16)
    except ValueError:
        return False
    return True


def validate_moods(raw: object) -> dict[str, dict]:
    """Проверить пользовательские настроения из JSON и вернуть нормализованные правила."""
    if not isinstance(raw, dict):
        raise ValueError("файл настроений должен быть JSON-объектом {имя: правила}")
    result: dict[str, dict] = {}
    required = (
        "summary",
        "palettes",
        "display",
        "text",
        "tricks",
        "aligns",
        "anchors",
        "scales",
    )
    for raw_name, rules in raw.items():
        name = str(raw_name).strip()
        if not name:
            raise ValueError("пустое имя настроения")
        if not isinstance(rules, dict):
            raise ValueError(f"настроение «{name}»: ожидается объект правил")
        for key in required:
            if key not in rules:
                raise ValueError(f"настроение «{name}»: нет поля «{key}»")

        summary = rules["summary"]
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError(f"настроение «{name}»: summary должно быть строкой")
        palettes_raw = rules["palettes"]
        if not isinstance(palettes_raw, list) or not palettes_raw:
            raise ValueError(f"настроение «{name}»: palettes должен быть непустым списком")
        palettes = []
        for palette in palettes_raw:
            if (
                not isinstance(palette, (list, tuple))
                or len(palette) != 4
                or not all(_is_hex_color(c) for c in palette)
            ):
                raise ValueError(
                    f"настроение «{name}»: палитра должна состоять из 4 цветов #RRGGBB"
                )
            palettes.append(tuple(palette))

        fonts: dict[str, list[str]] = {}
        for field in ("display", "text"):
            values = rules[field]
            if not isinstance(values, list) or not values:
                raise ValueError(
                    f"настроение «{name}»: {field} должен быть непустым списком шрифтов"
                )
            checked = []
            for font in values:
                if not isinstance(font, str) or not Path(font).is_file():
                    raise ValueError(
                        f"настроение «{name}»: шрифт не найден: {font!r}"
                    )
                checked.append(font)
            fonts[field] = checked

        tricks = rules["tricks"]
        if (
            not isinstance(tricks, list)
            or not tricks
            or not all(isinstance(t, str) and t in TRICK_LABELS for t in tricks)
        ):
            raise ValueError(
                f"настроение «{name}»: tricks должны быть непустым списком из "
                f"{', '.join(TRICK_LABELS)}"
            )
        aligns = rules["aligns"]
        if (
            not isinstance(aligns, list)
            or not aligns
            or not all(a in ("left", "center", "right") for a in aligns)
        ):
            raise ValueError(
                f"настроение «{name}»: aligns — список из left/center/right"
            )
        anchors = rules["anchors"]
        if (
            not isinstance(anchors, list)
            or not anchors
            or not all(a in ("top", "middle", "lower") for a in anchors)
        ):
            raise ValueError(
                f"настроение «{name}»: anchors — список из top/middle/lower"
            )
        scales = rules["scales"]
        if (
            not isinstance(scales, list)
            or not scales
            or not all(isinstance(s, (int, float)) and s > 0 for s in scales)
        ):
            raise ValueError(
                f"настроение «{name}»: scales — непустой список положительных чисел"
            )

        result[name] = {
            "summary": summary.strip(),
            "palettes": palettes,
            "display": fonts["display"],
            "text": fonts["text"],
            "tricks": list(tricks),
            "aligns": list(aligns),
            "anchors": list(anchors),
            "scales": [float(s) for s in scales],
            "uppercase": bool(rules.get("uppercase", False)),
        }
    return result


def load_moods_file(path: Path) -> dict[str, dict]:
    """Прочитать пользовательские настроения из JSON-файла."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as err:
        raise ValueError(f"не удалось прочитать файл настроений {path}: {err}") from err
    except json.JSONDecodeError as err:
        raise ValueError(f"не удалось разобрать JSON настроений: {err}") from err
    return validate_moods(raw)


def ensure_fonts(moods: dict[str, dict] | None = None) -> None:
    """Понятная ошибка до рендера, если какого-то шрифта нет в системе."""
    table = MOODS if moods is None else moods
    for name, rules in table.items():
        for field in ("display", "text"):
            for font in rules[field]:
                if not Path(font).is_file():
                    raise ValueError(
                        f"настроение «{name}»: шрифт не найден: {font} "
                        f"(проверьте системные шрифты Noto Serif Display / Noto Serif / "
                        f"Liberation Sans / DejaVu Sans Mono)"
                    )


def split_text(text: str) -> tuple[str, str]:
    """Первая строка — заголовок, остальные — подзаголовок."""
    text = text.replace("\\n", "\n").strip()
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("пустой текст")
    return lines[0], "\n".join(lines[1:])


def build_spec(
    text: str, mood: str, seed: int, moods: dict[str, dict] | None = None
) -> dict:
    """Детерминированные правила постера для (текст, настроение, seed)."""
    table = MOODS if moods is None else moods
    if mood not in table:
        raise ValueError(
            f"неизвестное настроение «{mood}» (доступно: {', '.join(table)})"
        )
    rules = table[mood]
    rng = random.Random(f"nabor|{mood}|{seed}")
    palette = rules["palettes"][rng.randrange(len(rules["palettes"]))]
    display = rules["display"][rng.randrange(len(rules["display"]))]
    text_font = rules["text"][rng.randrange(len(rules["text"]))]
    align = rules["aligns"][rng.randrange(len(rules["aligns"]))]
    anchor = rules["anchors"][rng.randrange(len(rules["anchors"]))]
    scale = rules["scales"][rng.randrange(len(rules["scales"]))]
    trick_count = 2 if rng.random() < 0.65 else 1
    tricks = rng.sample(rules["tricks"], trick_count)
    # Две близкие линии под заголовком визуально сливаются — не ставим их вместе.
    if set(tricks) == {"thin_rule", "underline"}:
        candidates = [name for name in rules["tricks"] if name not in tricks]
        if candidates:
            tricks[tricks.index("thin_rule")] = candidates[rng.randrange(len(candidates))]
    tricks.sort(key=lambda name: list(TRICK_LABELS).index(name))

    return {
        "mood": mood,
        "seed": seed,
        "text": text.replace("\\n", "\n").strip(),
        "display_font": display,
        "text_font": text_font,
        "fonts": [FONT_NAMES[display], FONT_NAMES[text_font]],
        "colors": {
            "bg": palette[0],
            "fg": palette[1],
            "accent": palette[2],
            "muted": palette[3],
        },
        "tricks": tricks,
        "grid": {"align": align, "anchor": anchor, "scale": scale},
        "uppercase": bool(rules["uppercase"]),
    }


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_w: float) -> list[str]:
    """Перенести текст по словам; слишком длинные слова режем по символам."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        words = paragraph.split()
        if not words:
            continue
        current = ""
        for word in words:
            while len(word) > 1 and draw.textlength(word, font=font) > max_w:
                lo, hi = 1, len(word)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if draw.textlength(word[:mid], font=font) <= max_w:
                        lo = mid
                    else:
                        hi = mid - 1
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:lo])
                word = word[lo:]
            if not word:
                continue
            if not current:
                current = word
            elif draw.textlength(f"{current} {word}", font=font) <= max_w:
                current = f"{current} {word}"
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def _fit(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: str,
    max_w: float,
    max_h: float,
    start_size: int,
    min_size: int,
    line_factor: float,
) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    size = start_size
    while True:
        font = ImageFont.truetype(font_path, size)
        lines = _wrap(draw, text, font, max_w)
        line_h = int(round(size * line_factor))
        if lines and len(lines) * line_h <= max_h:
            return font, lines, line_h
        if size <= min_size:
            return font, lines, line_h
        size = max(min_size, size - max(2, size // 14))


def _text_width(draw: ImageDraw.ImageDraw, lines: list[str], font: ImageFont.FreeTypeFont) -> float:
    return max((draw.textlength(line, font=font) for line in lines), default=0.0)


def render_poster(spec: dict, size: tuple[int, int] = TILE_SIZE) -> Image.Image:
    """Нарисовать один постер по спецификации (с 2× суперсэмплингом)."""
    ss = 2
    final_w, final_h = size
    W, H = final_w * ss, final_h * ss
    c = {key: _hex_to_rgb(val) for key, val in spec["colors"].items()}
    bg, fg, accent, muted = c["bg"], c["fg"], c["accent"], c["muted"]

    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    margin = int(W * 0.10)
    content_w = W - 2 * margin
    title_text, subtitle_text = split_text(spec["text"])
    if spec["uppercase"]:
        title_text = title_text.upper()
        subtitle_text = subtitle_text.upper()

    scale = spec["grid"]["scale"]
    start_size = int(H * 0.16 * scale)
    title_font, title_lines, title_line_h = _fit(
        draw,
        title_text,
        spec["display_font"],
        content_w,
        H * 0.50,
        start_size=start_size,
        min_size=int(H * 0.045),
        line_factor=0.98,
    )

    subtitle_font = None
    subtitle_lines: list[str] = []
    subtitle_line_h = 0
    if subtitle_text:
        subtitle_size = int(H * 0.042 * min(scale, 1.05))
        subtitle_font = ImageFont.truetype(spec["text_font"], subtitle_size)
        subtitle_lines = _wrap(draw, subtitle_text, subtitle_font, content_w)
        subtitle_line_h = int(round(subtitle_size * 1.3))

    title_w = _text_width(draw, title_lines, title_font)
    title_h = len(title_lines) * title_line_h
    gap = int(H * 0.045)
    subtitle_h = (
        len(subtitle_lines) * subtitle_line_h if subtitle_lines else 0
    )
    total_h = title_h + (gap + subtitle_h if subtitle_lines else 0)

    anchor_factor = {"top": 0.14, "middle": 0.47, "lower": 0.70}[spec["grid"]["anchor"]]
    y = int((H - total_h - margin) * anchor_factor) + margin
    y = max(margin, min(y, H - margin - total_h))

    align = spec["grid"]["align"]

    def x_for(width: float) -> float:
        if align == "center":
            return margin + (content_w - width) / 2
        if align == "right":
            return margin + content_w - width
        return float(margin)

    tricks = set(spec["tricks"])
    rng = random.Random(f"nabor|{spec['mood']}|{spec['seed']}|layout")

    # Фоновые приёмы (не перекрывают смысл, если рисуются до текста).
    if "offset_block" in tricks:
        block_w = int(content_w * rng.uniform(0.30, 0.42))
        block_h = int(H * rng.uniform(0.09, 0.14))
        corner = rng.choice(["top-right", "bottom-right", "top-left", "bottom-left"])
        bx = margin + (content_w - block_w if "right" in corner else 0)
        by = margin * 0.45 if "top" in corner else H - margin * 0.45 - block_h
        draw.rectangle([bx, by, bx + block_w, by + block_h], fill=accent)
        # Тонкая тень-смещение приглушённым цветом.
        off = int(4 * ss)
        draw.rectangle(
            [bx + off, by + off, bx + block_w + off, by + block_h + off],
            outline=muted,
            width=max(1, ss),
        )

    if "circle_accent" in tricks:
        radius = int(W * rng.uniform(0.10, 0.17))
        # Внизу слева стоит метка «№ seed · mood» — туда круг не ставим.
        # Вертикальная подпись живёт у правого края — тогда круг слева.
        corners = (
            ["top-left"]
            if "vertical_label" in tricks
            else ["top-right", "bottom-right", "top-left"]
        )
        corner = rng.choice(corners)
        cx = margin * 0.55 if "left" in corner else W - margin * 0.55
        cy = margin * 0.55 if "top" in corner else H - margin * 0.55
        draw.ellipse(
            [cx - radius, cy - radius, cx + radius, cy + radius],
            fill=accent,
        )

    if "frame" in tricks:
        inset = int(margin * 0.42)
        draw.rectangle(
            [inset, inset, W - inset, H - inset],
            outline=accent,
            width=max(2, int(2.2 * ss)),
        )

    if "thick_bar" in tricks:
        bar_w = int(content_w * rng.uniform(0.42, 0.58))
        bar_h = max(int(5 * ss), int(H * 0.018))
        bx = margin if align != "right" else margin + content_w - bar_w
        by = margin * 0.55 if spec["grid"]["anchor"] != "top" else H - margin * 0.75
        draw.rectangle([bx, by, bx + bar_w, by + bar_h], fill=accent)

    if "dots" in tricks:
        dot_r = max(int(2 * ss), int(W * 0.007))
        cols, rows_n = (3, 3) if rng.random() < 0.5 else (5, 2)
        step = dot_r * 4
        corners = (
            ["top-left"]
            if "vertical_label" in tricks
            else ["top-right", "bottom-right", "top-left"]
        )
        corner = rng.choice(corners)
        ox = (
            margin * 0.55
            if "left" in corner
            else W - margin * 0.55 - (cols - 1) * step
        )
        oy = (
            margin * 0.55
            if "top" in corner
            else H - margin * 0.55 - (rows_n - 1) * step
        )
        for row in range(rows_n):
            for col in range(cols):
                dx = ox + col * step
                dy = oy + row * step
                draw.ellipse([dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r], fill=accent)

    if "thin_rule" in tricks:
        rule_y = min(H - margin * 0.6, y + title_h + gap * 0.45)
        draw.rectangle(
            [margin, rule_y, margin + content_w, rule_y + max(2, int(1.5 * ss))],
            fill=accent,
        )

    # Заголовок.
    ty = y
    for line in title_lines:
        lx = x_for(draw.textlength(line, font=title_font))
        draw.text((lx, ty), line, font=title_font, fill=fg)
        ty += title_line_h

    if "underline" in tricks:
        under_y = y + title_h + int(3 * ss)
        uw = max(title_w, content_w * 0.28)
        ux = x_for(uw)
        draw.rectangle(
            [ux, under_y, ux + uw, under_y + max(3, int(3 * ss))],
            fill=accent,
        )

    # Подзаголовок.
    if subtitle_font is not None and subtitle_lines:
        sy = y + title_h + gap
        for line in subtitle_lines:
            lx = x_for(draw.textlength(line, font=subtitle_font))
            draw.text((lx, sy), line, font=subtitle_font, fill=muted)
            sy += subtitle_line_h

    # Маленькая подпись всегда есть и добавляет приглушённый цвет.
    label_font = ImageFont.truetype(FONT_SANS_REGULAR, max(10, int(H * 0.027)))
    label = f"№ {spec['seed']:02d} · {spec['mood']}"
    draw.text((margin, H - margin * 0.72), label, font=label_font, fill=muted)

    if "vertical_label" in tricks:
        vtext = f"НАБОР · {spec['mood'].upper()} · {spec['seed']:02d}"
        vfont = ImageFont.truetype(FONT_MONO_REGULAR, max(10, int(H * 0.025)))
        bbox = draw.textbbox((0, 0), vtext, font=vfont)
        tw, th = bbox[2] - bbox[0] + 8, bbox[3] - bbox[1] + 8
        layer = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
        ldraw = ImageDraw.Draw(layer)
        ldraw.text((4, 4 - bbox[1]), vtext, font=vfont, fill=accent + (255,))
        rot = layer.rotate(90, expand=True)
        img.paste(rot, (W - margin // 2, margin), rot)

    return img.resize((final_w, final_h), Image.Resampling.LANCZOS)


def render_contact_sheet(
    specs: list[dict],
    posters: list[Image.Image],
    mood: str,
    text: str,
    columns: int = 4,
) -> Image.Image:
    if not posters:
        raise ValueError("нет постеров")
    tile_w, tile_h = posters[0].size
    n = len(posters)
    columns = max(1, min(columns, n))
    rows = math.ceil(n / columns)
    pad, gap, caption_h, header_h = 24, 16, 28, 82
    sheet_w = pad * 2 + columns * tile_w + (columns - 1) * gap
    sheet_h = (
        header_h
        + rows * (tile_h + caption_h)
        + (rows - 1) * gap
        + pad
    )
    sheet = Image.new("RGB", (sheet_w, sheet_h), "#17181A")
    draw = ImageDraw.Draw(sheet)

    title_font = ImageFont.truetype(FONT_SANS_BOLD, max(16, tile_w // 20))
    sub_font = ImageFont.truetype(FONT_SANS_REGULAR, max(11, tile_w // 34))
    cap_font = ImageFont.truetype(FONT_SANS_REGULAR, max(10, tile_w // 40))
    cap_bold = ImageFont.truetype(FONT_SANS_BOLD, max(10, tile_w // 40))

    draw.text(
        (pad, 16),
        f"НАБОР · {mood} · {n} {seeds_word(n)}",
        font=title_font,
        fill="#F2EFE6",
    )
    excerpt = text.replace("\\n", " ").replace("\n", " ").strip()
    if len(excerpt) > 64:
        excerpt = excerpt[:63].rstrip() + "…"
    draw.text((pad, 18 + title_font.size + 4), f"«{excerpt}»", font=sub_font, fill="#9B9C9F")

    for index, (spec, poster) in enumerate(zip(specs, posters)):
        row, col = divmod(index, columns)
        x = pad + col * (tile_w + gap)
        y = header_h + row * (tile_h + caption_h + gap)
        sheet.paste(poster, (x, y))
        accent = spec["colors"]["accent"]
        seed_text = f"#{spec['seed']:02d}"
        draw.text((x, y + tile_h + 6), seed_text, font=cap_bold, fill=accent)
        seed_w = draw.textlength(seed_text, font=cap_bold)
        tricks_text = " + ".join(TRICK_LABELS[t] for t in spec["tricks"])
        draw.text(
            (x + seed_w + 8, y + tile_h + 6),
            f"{spec['grid']['align']}/{spec['grid']['anchor']} · {tricks_text}",
            font=cap_font,
            fill="#B9BABD",
        )

    return sheet


def spec_to_jsonable(spec: dict) -> dict:
    """Сериализуемое представление полной спецификации постера."""
    return {
        "text": spec["text"],
        "mood": spec["mood"],
        "seed": spec["seed"],
        "display_font": spec["display_font"],
        "text_font": spec["text_font"],
        "colors": spec["colors"],
        "tricks": spec["tricks"],
        "grid": spec["grid"],
        "uppercase": bool(spec.get("uppercase", False)),
    }


def validate_spec(raw: object) -> dict:
    """Проверить JSON-спецификацию одного постера и вернуть полный spec."""
    if not isinstance(raw, dict):
        raise ValueError("спецификация должна быть JSON-объектом")
    for key in ("text", "colors", "display_font", "text_font", "tricks", "grid"):
        if key not in raw:
            raise ValueError(f"в спецификации нет поля «{key}»")
    text = raw["text"]
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text в спецификации должно быть непустой строкой")
    seed = raw.get("seed", 0)
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0:
        raise ValueError("seed в спецификации — целое неотрицательное число")
    mood = str(raw.get("mood", "custom")).strip() or "custom"

    fonts: dict[str, str] = {}
    for field in ("display_font", "text_font"):
        font = raw[field]
        if not isinstance(font, str) or not Path(font).is_file():
            raise ValueError(f"шрифт не найден ({field}): {font!r}")
        fonts[field] = font

    colors = raw["colors"]
    if not isinstance(colors, dict):
        raise ValueError("colors в спецификации должно быть объектом")
    normalized_colors = {}
    for role in ("bg", "fg", "accent", "muted"):
        value = colors.get(role)
        if not _is_hex_color(value):
            raise ValueError(f"цвет {role} должен быть #RRGGBB")
        normalized_colors[role] = value

    tricks = raw["tricks"]
    if (
        not isinstance(tricks, list)
        or not (1 <= len(tricks) <= 2)
        or not all(isinstance(t, str) and t in TRICK_LABELS for t in tricks)
    ):
        raise ValueError(
            f"tricks — список из 1–2 приёмов: {', '.join(TRICK_LABELS)}"
        )
    if len(set(tricks)) != len(tricks):
        raise ValueError("tricks не должны повторяться")
    if set(tricks) == {"thin_rule", "underline"}:
        raise ValueError("тонкая линия и подчёркивание не ставятся вместе")

    grid = raw["grid"]
    if not isinstance(grid, dict):
        raise ValueError("grid в спецификации должно быть объектом")
    align = grid.get("align", "left")
    anchor = grid.get("anchor", "middle")
    scale = grid.get("scale", 0.95)
    if align not in ("left", "center", "right"):
        raise ValueError("grid.align — left, center или right")
    if anchor not in ("top", "middle", "lower"):
        raise ValueError("grid.anchor — top, middle или lower")
    if not isinstance(scale, (int, float)) or isinstance(scale, bool) or scale <= 0:
        raise ValueError("grid.scale — положительное число")

    return {
        "mood": mood,
        "seed": seed,
        "text": text.replace("\\n", "\n").strip(),
        "display_font": fonts["display_font"],
        "text_font": fonts["text_font"],
        "fonts": [
            FONT_NAMES.get(fonts["display_font"], fonts["display_font"]),
            FONT_NAMES.get(fonts["text_font"], fonts["text_font"]),
        ],
        "colors": normalized_colors,
        "tricks": list(tricks),
        "grid": {"align": align, "anchor": anchor, "scale": float(scale)},
        "uppercase": bool(raw.get("uppercase", False)),
    }


def load_spec(path: Path) -> dict:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as err:
        raise ValueError(f"не удалось прочитать спецификацию {path}: {err}") from err
    except json.JSONDecodeError as err:
        raise ValueError(f"не удалось разобрать JSON спецификации: {err}") from err
    return validate_spec(raw)


def render_spec(
    spec: dict,
    out_dir: Path,
    ratio: str = "3:4",
    tile_size: tuple[int, int] | None = None,
) -> dict:
    if ratio not in RATIOS:
        raise ValueError(
            f"неизвестный формат «{ratio}» (доступно: {', '.join(RATIOS)})"
        )
    if tile_size is None:
        tile_size = RATIOS[ratio]
    poster = render_poster(spec, size=tile_size)
    out_dir.mkdir(parents=True, exist_ok=True)
    poster.save(out_dir / "poster.png", format="PNG", optimize=True)
    manifest = {
        "project": "Набор",
        "version": VERSION,
        "text": spec["text"],
        "mood": spec["mood"],
        "mood_summary": "своя спецификация",
        "seeds": 1,
        "only_seed": spec["seed"],
        "columns": 1,
        "ratio": ratio,
        "tile_size": list(tile_size),
        "contact_sheet": None,
        "poster": "poster.png",
        "spec": True,
        "posters": [
            {
                "seed": spec["seed"],
                "fonts": spec["fonts"],
                "font_families": 2,
                "colors": spec["colors"],
                "tricks": spec["tricks"],
                "tricks_ru": [TRICK_LABELS[t] for t in spec["tricks"]],
                "grid": spec["grid"],
                "file": "poster.png",
            }
        ],
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def seeds_word(n: int) -> str:
    """Русская форма слова «зерно» для числа n."""
    n = abs(n) % 100
    if 11 <= n <= 14:
        return "зёрен"
    n %= 10
    if n == 1:
        return "зерно"
    if 2 <= n <= 4:
        return "зерна"
    return "зёрен"


def render_all(
    text: str,
    mood: str,
    seeds: int,
    out_dir: Path,
    columns: int = 4,
    tile_size: tuple[int, int] | None = None,
    save_posters: bool = True,
    only: int | None = None,
    ratio: str = "3:4",
    moods: dict[str, dict] | None = None,
) -> dict:
    table = MOODS if moods is None else moods
    if only is not None and only < 0:
        raise ValueError("seed не может быть отрицательным")
    if only is None and seeds < 1:
        raise ValueError("нужно хотя бы одно зерно (--seeds ≥ 1)")
    ensure_fonts(table)
    if mood not in table:
        raise ValueError(
            f"неизвестное настроение «{mood}» (доступно: {', '.join(table)})"
        )
    if ratio not in RATIOS:
        raise ValueError(
            f"неизвестный формат «{ratio}» (доступно: {', '.join(RATIOS)})"
        )
    if tile_size is None:
        tile_size = RATIOS[ratio]
    seed_list = [only] if only is not None else list(range(seeds))
    out_dir.mkdir(parents=True, exist_ok=True)
    posters_dir = out_dir / "posters"
    if save_posters:
        posters_dir.mkdir(parents=True, exist_ok=True)

    specs: list[dict] = []
    posters: list[Image.Image] = []
    manifest_posters: list[dict] = []
    for seed in seed_list:
        spec = build_spec(text, mood, seed, moods=table)
        poster = render_poster(spec, size=tile_size)
        specs.append(spec)
        posters.append(poster)
        file_rel = None
        if save_posters:
            file_rel = f"posters/seed-{seed:02d}.png"
            poster.save(out_dir / file_rel, format="PNG", optimize=True)
        manifest_posters.append(
            {
                "seed": seed,
                "fonts": spec["fonts"],
                "font_families": 2,
                "colors": spec["colors"],
                "tricks": spec["tricks"],
                "tricks_ru": [TRICK_LABELS[t] for t in spec["tricks"]],
                "grid": spec["grid"],
                "file": file_rel,
            }
        )

    sheet = render_contact_sheet(specs, posters, mood, text, columns=columns)
    sheet_path = out_dir / "contact-sheet.png"
    sheet.save(sheet_path, format="PNG", optimize=True)

    poster_file = None
    spec_file = None
    if only is not None:
        poster_file = "poster.png"
        posters[0].save(out_dir / poster_file, format="PNG", optimize=True)
        spec_file = "spec.json"
        (out_dir / spec_file).write_text(
            json.dumps(spec_to_jsonable(specs[0]), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    manifest = {
        "project": "Набор",
        "version": VERSION,
        "text": text.replace("\\n", "\n").strip(),
        "mood": mood,
        "mood_summary": table[mood]["summary"],
        "seeds": len(seed_list),
        "columns": min(columns, len(seed_list)),
        "ratio": ratio,
        "tile_size": list(tile_size),
        "contact_sheet": "contact-sheet.png",
        "poster": poster_file,
        "spec": spec_file,
        "posters": manifest_posters,
    }
    if only is not None:
        manifest["only_seed"] = only
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def cmd_print_moods(moods: dict[str, dict] | None = None) -> None:
    table = MOODS if moods is None else moods
    print("Настроения (слово → правила):")
    for name, rules in table.items():
        print(f"  {name:<10} {rules['summary']}")
        print(f"             приёмы: {', '.join(TRICK_LABELS[t] for t in rules['tricks'])}")
        print(
            f"             шрифты: {', '.join(FONT_NAMES[f] for f in rules['display'] + rules['text'])}"
        )


def cmd_print_summary(manifest: dict) -> None:
    print(
        f"Набор {manifest['version']} · настроение «{manifest['mood']}» · "
        f"формат {manifest['ratio']} · "
        f"{manifest['seeds']} {seeds_word(manifest['seeds'])}"
    )
    if manifest.get("poster"):
        print(f"Выбранный постер: seed {manifest['only_seed']:02d} → {manifest['poster']}")
    print(f"Правила настроения: {manifest['mood_summary']}")
    for item in manifest["posters"]:
        colors = ", ".join(item["colors"].values())
        print(
            f"  #{item['seed']:02d}  шрифты: {' + '.join(item['fonts'])} · "
            f"цвета: {colors} · "
            f"сетка: {item['grid']['align']}/{item['grid']['anchor']} × {item['grid']['scale']} · "
            f"приёмы: {' + '.join(item['tricks_ru'])}"
        )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="nabor",
        description="Набор — типографский конструктор: текст + настроение + seed → контактный лист.",
    )
    parser.add_argument(
        "text",
        nargs="*",
        help=f"текст постера (по умолчанию: {DEFAULT_TEXT!r}); первая строка — заголовок",
    )
    parser.add_argument(
        "-m",
        "--mood",
        default=DEFAULT_MOOD,
        help=f"слово настроения (по умолчанию: {DEFAULT_MOOD}); список — --list-moods",
    )
    parser.add_argument(
        "--moods-file",
        type=Path,
        metavar="FILE",
        help="JSON-файл с пользовательскими настроениями (добавляет или заменяет по имени)",
    )
    parser.add_argument(
        "--spec",
        type=Path,
        metavar="FILE",
        help="JSON-спецификация одного постера (например, spec.json из --only) → poster.png",
    )
    seed_group = parser.add_mutually_exclusive_group()
    seed_group.add_argument(
        "-n",
        "--seeds",
        type=int,
        default=16,
        help="число зёрен/постеров (по умолчанию: 16)",
    )
    seed_group.add_argument(
        "--only",
        type=int,
        metavar="SEED",
        help="собрать только один постер с этим seed (poster.png + манифест)",
    )
    parser.add_argument(
        "--columns",
        type=int,
        default=4,
        help="колонок в контактном листе (по умолчанию: 4)",
    )
    parser.add_argument(
        "--ratio",
        choices=list(RATIOS),
        default="3:4",
        help="формат постера: 3:4 (по умолчанию), 4:5, 1:1, 2:3, 9:16",
    )
    parser.add_argument(
        "-o",
        "--out",
        type=Path,
        default=Path("nabor-out"),
        help="каталог результата (по умолчанию: nabor-out)",
    )
    parser.add_argument(
        "--no-posters",
        action="store_true",
        help="не сохранять отдельные постеры, только контактный лист и манифест",
    )
    parser.add_argument(
        "--list-moods",
        action="store_true",
        help="показать настроения и их правила и выйти",
    )
    parser.add_argument("--version", action="version", version=f"nabor {VERSION}")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    moods: dict[str, dict] = dict(MOODS)
    if args.moods_file is not None:
        try:
            moods.update(load_moods_file(args.moods_file))
        except ValueError as err:
            print(f"ошибка: {err}", file=sys.stderr)
            return 1
    if args.list_moods:
        cmd_print_moods(moods)
        return 0
    if args.spec is not None:
        try:
            spec = load_spec(args.spec)
            manifest = render_spec(spec, args.out, ratio=args.ratio)
        except ValueError as err:
            print(f"ошибка: {err}", file=sys.stderr)
            return 1
        cmd_print_summary(manifest)
        print()
        print(f"Постер:  {args.out / 'poster.png'}")
        print(f"Манифест: {args.out / 'manifest.json'}")
        return 0
    text = " ".join(args.text) if args.text else DEFAULT_TEXT
    try:
        manifest = render_all(
            text=text,
            mood=args.mood,
            seeds=args.seeds,
            out_dir=args.out,
            columns=args.columns,
            save_posters=not args.no_posters,
            only=args.only,
            ratio=args.ratio,
            moods=moods,
        )
    except ValueError as err:
        print(f"ошибка: {err}", file=sys.stderr)
        return 1
    if args.moods_file is not None:
        manifest["moods_file"] = str(args.moods_file)
        (args.out / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    cmd_print_summary(manifest)
    print()
    print(f"Контактный лист: {args.out / 'contact-sheet.png'}")
    print(f"Манифест:        {args.out / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
