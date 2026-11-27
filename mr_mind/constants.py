"""Constants, neon color palette, theme tokens, and difficulty presets for Mr. Mind."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


CODE_LENGTH = 4
NUM_COLORS = 10
MAX_TURNS = 10

WINDOW_WIDTH = 1120
WINDOW_HEIGHT = 790
FPS_INTERVAL_MS = 16  # ~60 FPS


class Difficulty(Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"

    @property
    def label(self) -> str:
        return {
            Difficulty.EASY: "Casual",
            Difficulty.MEDIUM: "Tactician",
            Difficulty.HARD: "Mastermind",
        }[self]

    @property
    def subtitle(self) -> str:
        return {
            Difficulty.EASY: "Exploratory AI (~7-9 turns)",
            Difficulty.MEDIUM: "Smart Filtering (~5-7 turns)",
            Difficulty.HARD: "Minimax Solver (~4-6 turns)",
        }[self]


@dataclass(frozen=True)
class PegColor:
    index: int
    name: str
    core: str
    highlight: str
    shadow: str
    glow: str
    key_hint: str
    text_color: str


PEG_COLORS: tuple[PegColor, ...] = (
    PegColor(
        index=0,
        name="Silver",
        core="#E2E8F0",
        highlight="#FFFFFF",
        shadow="#64748B",
        glow="#CBD5E1",
        key_hint="0",
        text_color="#0B0F1A",
    ),
    PegColor(
        index=1,
        name="Red",
        core="#FF3B6B",
        highlight="#FF9EB6",
        shadow="#9E1438",
        glow="#FF3B6B",
        key_hint="1",
        text_color="#FFFFFF",
    ),
    PegColor(
        index=2,
        name="Yellow",
        core="#FFB800",
        highlight="#FFE699",
        shadow="#996300",
        glow="#FFB800",
        key_hint="2",
        text_color="#0B0F1A",
    ),
    PegColor(
        index=3,
        name="Green",
        core="#00E676",
        highlight="#99FFCC",
        shadow="#007A3D",
        glow="#00E676",
        key_hint="3",
        text_color="#0B0F1A",
    ),
    PegColor(
        index=4,
        name="Cyan",
        core="#00D4FF",
        highlight="#A6F0FF",
        shadow="#007399",
        glow="#00D4FF",
        key_hint="4",
        text_color="#0B0F1A",
    ),
    PegColor(
        index=5,
        name="Violet",
        core="#A855F7",
        highlight="#DFC2FF",
        shadow="#5B1B99",
        glow="#A855F7",
        key_hint="5",
        text_color="#FFFFFF",
    ),
    PegColor(
        index=6,
        name="Pink",
        core="#FF4FD8",
        highlight="#FFB3EE",
        shadow="#991A7D",
        glow="#FF4FD8",
        key_hint="6",
        text_color="#FFFFFF",
    ),
    PegColor(
        index=7,
        name="Orange",
        core="#FF6B1A",
        highlight="#FFB380",
        shadow="#993600",
        glow="#FF6B1A",
        key_hint="7",
        text_color="#FFFFFF",
    ),
    PegColor(
        index=8,
        name="Lime",
        core="#A3E635",
        highlight="#D9F99D",
        shadow="#4D7C0F",
        glow="#A3E635",
        key_hint="8",
        text_color="#0B0F1A",
    ),
    PegColor(
        index=9,
        name="Blue",
        core="#3B82F6",
        highlight="#93C5FD",
        shadow="#1D4ED8",
        glow="#3B82F6",
        key_hint="9",
        text_color="#FFFFFF",
    ),
)


# Dark-Neon UI Theme
THEME = {
    "bg_root": "#0B0F1A",
    "bg_header": "#0F1526",
    "bg_card": "#131A2C",
    "bg_card_elevated": "#192238",
    "bg_row_idle": "#161E32",
    "bg_row_active": "#1D2842",
    "bg_slot": "#0D1322",
    "bg_dock": "#111829",
    "border_subtle": "#222E4A",
    "border_card": "#2A3859",
    "border_active": "#00D4FF",
    "border_ai_active": "#A855F7",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent_cyan": "#00D4FF",
    "accent_violet": "#A855F7",
    "accent_green": "#00E676",
    "accent_amber": "#FFB800",
    "accent_red": "#FF3B6B",
    "exact_pin": "#00E676",
    "exact_pin_highlight": "#A8FFD4",
    "misplaced_pin": "#F8FAFC",
    "misplaced_pin_ring": "#94A3B8",
    "empty_pin": "#1E2942",
    "btn_primary_bg": "#00B4D8",
    "btn_primary_hover": "#00D4FF",
    "btn_primary_text": "#07101C",
    "btn_secondary_bg": "#1E2942",
    "btn_secondary_hover": "#2A3959",
    "btn_secondary_text": "#E2E8F0",
    "btn_disabled_bg": "#151D30",
    "btn_disabled_text": "#475569",
}
