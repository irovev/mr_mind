"""Custom dark-neon vector primitives for Tkinter Canvas."""

from __future__ import annotations

from dataclasses import dataclass
import math
import tkinter as tk
from typing import Callable

from mr_mind.constants import PegColor, THEME
from mr_mind.ui.animations import blend_hex, ease_out_back


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    fill: str,
    outline: str = "",
    width: float = 1.0,
) -> int:
    """Draw a smooth rounded rectangle on a Tkinter Canvas."""
    r = min(radius, (x2 - x1) / 2.0, (y2 - y1) / 2.0)
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(
        points,
        smooth=True,
        splinesteps=16,
        fill=fill,
        outline=outline,
        width=width,
    )


def draw_glowing_peg(
    canvas: tk.Canvas,
    cx: float,
    cy: float,
    radius: float,
    color: PegColor,
    bg_hex: str,
    scale: float = 1.0,
    glow: float = 1.0,
    dimmed: bool = False,
    ring_highlight: bool = False,
    show_digit: bool = True,
) -> None:
    """Render a neon peg with multi-layered radial glow, specular highlight, and digit."""
    r = max(1.5, radius * scale)
    font_sz = max(8, int(r * 0.85))
    if dimmed:
        fill = blend_hex(color.core, bg_hex, 0.28)
        outline = blend_hex(color.shadow, bg_hex, 0.45)
        canvas.create_oval(
            cx - r, cy - r, cx + r, cy + r,
            fill=fill, outline=outline, width=1.2,
        )
        if show_digit and r >= 8:
            canvas.create_text(
                cx,
                cy + 0.5,
                text=color.key_hint,
                fill=blend_hex(THEME["text_muted"], bg_hex, 0.65),
                font=("Segoe UI", font_sz, "bold"),
            )
        return

    # Concentric radial halo rings
    if glow > 0.05:
        for mult, alpha in ((1.58, 0.11), (1.34, 0.22), (1.15, 0.38)):
            hr = r * mult
            canvas.create_oval(
                cx - hr, cy - hr, cx + hr, cy + hr,
                fill=blend_hex(color.glow, bg_hex, alpha * glow),
                outline="",
            )

    # Outer rim shadow
    rim_r = r + 1.0
    canvas.create_oval(
        cx - rim_r, cy - rim_r, cx + rim_r, cy + rim_r,
        fill=color.shadow,
        outline="",
    )

    # Main vibrant core
    canvas.create_oval(
        cx - r, cy - r, cx + r, cy + r,
        fill=color.core,
        outline="",
    )

    # Subtle top-left gloss highlight (kept small so the centered digit stays crisp)
    spec_r = r * 0.24
    spec_x = cx - r * 0.40
    spec_y = cy - r * 0.40
    canvas.create_oval(
        spec_x - spec_r,
        spec_y - spec_r * 0.72,
        spec_x + spec_r,
        spec_y + spec_r * 0.72,
        fill=color.highlight,
        outline="",
    )

    if show_digit and r >= 8:
        canvas.create_text(
            cx,
            cy + 0.5,
            text=color.key_hint,
            fill=color.text_color,
            font=("Segoe UI", font_sz, "bold"),
        )

    if ring_highlight:
        rr = r + 4.0
        canvas.create_oval(
            cx - rr, cy - rr, cx + rr, cy + rr,
            fill="",
            outline=THEME["text_primary"],
            width=1.8,
        )


def draw_empty_slot(
    canvas: tk.Canvas,
    cx: float,
    cy: float,
    radius: float,
    bg_hex: str,
    active: bool = False,
    pulse: float = 0.0,
    accent: str = THEME["accent_cyan"],
) -> None:
    """Render a recessed dark peg socket with optional pulsing neon ring."""
    if active:
        glow_r = radius + 4.5 + 2.0 * pulse
        canvas.create_oval(
            cx - glow_r, cy - glow_r, cx + glow_r, cy + glow_r,
            fill=blend_hex(accent, bg_hex, 0.16 + 0.18 * pulse),
            outline="",
        )

    outline_color = (
        blend_hex(accent, THEME["border_subtle"], 0.45 + 0.55 * pulse)
        if active
        else THEME["border_subtle"]
    )
    canvas.create_oval(
        cx - radius, cy - radius, cx + radius, cy + radius,
        fill=THEME["bg_slot"],
        outline=outline_color,
        width=2.0 if active else 1.2,
    )

    # Subtle inner dimple dot
    dot_r = max(2.0, radius * 0.18)
    canvas.create_oval(
        cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r,
        fill=blend_hex(accent if active else THEME["border_card"], THEME["bg_slot"], 0.45),
        outline="",
    )


def draw_mystery_peg(
    canvas: tk.Canvas,
    cx: float,
    cy: float,
    radius: float,
    bg_hex: str,
    pulse: float = 0.0,
    accent: str = THEME["accent_violet"],
) -> None:
    """Render a hidden secret peg shield with glowing '?' glyph."""
    hr = radius * 1.28
    canvas.create_oval(
        cx - hr, cy - hr, cx + hr, cy + hr,
        fill=blend_hex(accent, bg_hex, 0.12 + 0.12 * pulse),
        outline="",
    )
    canvas.create_oval(
        cx - radius, cy - radius, cx + radius, cy + radius,
        fill=THEME["bg_slot"],
        outline=blend_hex(accent, THEME["border_card"], 0.55 + 0.35 * pulse),
        width=1.8,
    )
    canvas.create_text(
        cx,
        cy + 0.5,
        text="?",
        fill=blend_hex(THEME["text_primary"], accent, 0.72),
        font=("Segoe UI", max(10, int(radius * 0.85)), "bold"),
    )


def draw_feedback_cluster(
    canvas: tk.Canvas,
    cx: float,
    cy: float,
    exact: int,
    misplaced: int,
    bg_hex: str,
    reveal_elapsed: float | None = None,
) -> None:
    """Render a 2x2 Mastermind feedback pin cluster with optional stagger pop-in."""
    offsets = ((-8, -8), (8, -8), (-8, 8), (8, 8))
    pin_types = (["exact"] * exact) + (["misplaced"] * misplaced)
    while len(pin_types) < 4:
        pin_types.append("empty")

    for idx, ((ox, oy), kind) in enumerate(zip(offsets, pin_types)):
        px = cx + ox
        py = cy + oy
        r = 5.0

        # Empty socket underneath
        canvas.create_oval(
            px - r, py - r, px + r, py + r,
            fill=THEME["empty_pin"],
            outline=THEME["border_subtle"],
            width=1.0,
        )

        if kind == "empty":
            continue

        scale = 1.0
        if reveal_elapsed is not None:
            pin_t = (reveal_elapsed - idx * 0.075) / 0.22
            if pin_t <= 0.0:
                continue
            scale = ease_out_back(min(1.0, pin_t))

        sr = max(1.0, r * scale)
        if kind == "exact":
            # Solid glowing emerald pin
            hr = sr * 1.75
            canvas.create_oval(
                px - hr, py - hr, px + hr, py + hr,
                fill=blend_hex(THEME["exact_pin"], bg_hex, 0.28),
                outline="",
            )
            canvas.create_oval(
                px - sr, py - sr, px + sr, py + sr,
                fill=THEME["exact_pin"],
                outline="",
            )
            canvas.create_oval(
                px - sr * 0.45, py - sr * 0.45,
                px + sr * 0.05, py + sr * 0.05,
                fill=THEME["exact_pin_highlight"],
                outline="",
            )
        else:
            # Crisp glowing white ring pin (color right, wrong spot)
            hr = sr * 1.55
            canvas.create_oval(
                px - hr, py - hr, px + hr, py + hr,
                fill=blend_hex(THEME["misplaced_pin"], bg_hex, 0.18),
                outline="",
            )
            canvas.create_oval(
                px - sr, py - sr, px + sr, py + sr,
                fill=THEME["bg_slot"],
                outline=THEME["misplaced_pin"],
                width=2.1,
            )


@dataclass
class HitRegion:
    """Clickable rectangular or circular hit region registered each frame."""

    tag: str
    x1: float
    y1: float
    x2: float
    y2: float
    on_click: Callable[[], None]
    enabled: bool = True
    is_circle: bool = False

    def contains(self, x: float, y: float) -> bool:
        if not self.enabled:
            return False
        if self.is_circle:
            cx = (self.x1 + self.x2) * 0.5
            cy = (self.y1 + self.y2) * 0.5
            r = (self.x2 - self.x1) * 0.5
            return math.hypot(x - cx, y - cy) <= r
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2


def draw_button(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    label: str,
    hovered: bool,
    enabled: bool = True,
    primary: bool = False,
    accent: str | None = None,
    font_size: int = 11,
    radius: float = 10.0,
) -> None:
    """Render a sleek custom button with hover neon glow."""
    if not enabled:
        bg = THEME["btn_disabled_bg"]
        fg = THEME["btn_disabled_text"]
        outline = THEME["border_subtle"]
    elif primary:
        base = accent or THEME["btn_primary_bg"]
        hover_col = THEME["btn_primary_hover"] if accent is None else accent
        bg = hover_col if hovered else base
        fg = THEME["btn_primary_text"]
        outline = THEME["text_primary"] if hovered else bg
        if hovered:
            draw_rounded_rect(
                canvas,
                x1 - 3, y1 - 3, x2 + 3, y2 + 3,
                radius=radius + 3,
                fill=blend_hex(hover_col, THEME["bg_root"], 0.25),
            )
    else:
        bg = THEME["btn_secondary_hover"] if hovered else THEME["btn_secondary_bg"]
        fg = THEME["text_primary"] if hovered else THEME["btn_secondary_text"]
        outline = (
            (accent or THEME["accent_cyan"]) if hovered else THEME["border_card"]
        )

    draw_rounded_rect(canvas, x1, y1, x2, y2, radius=radius, fill=bg, outline=outline, width=1.4)
    canvas.create_text(
        (x1 + x2) * 0.5,
        (y1 + y2) * 0.5,
        text=label,
        fill=fg,
        font=("Segoe UI", font_size, "bold"),
    )
