"""Main Tkinter Canvas application for Mr. Mind — Head-to-Head Code-Breaking Duel."""

from __future__ import annotations

import math
import threading
import time
import tkinter as tk

from mr_mind.ai_solver import AISolver
from mr_mind.constants import (
    CODE_LENGTH,
    Difficulty,
    FPS_INTERVAL_MS,
    MAX_TURNS,
    NUM_COLORS,
    PEG_COLORS,
    THEME,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from mr_mind.engine import Code, DuelGame, DuelResult, generate_secret
from mr_mind.ui.animations import ParticleSystem, blend_hex, ease_out_back, ease_out_cubic, pulse_sine
from mr_mind.ui.canvas_widgets import (
    HitRegion,
    draw_button,
    draw_empty_slot,
    draw_feedback_cluster,
    draw_glowing_peg,
    draw_mystery_peg,
    draw_rounded_rect,
)


class MrMindApp:
    """Sleek dark-neon Tkinter desktop app for Player vs. AI Mastermind duels."""

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Mr. Mind — Code-Breaking Duel")
        self.root.configure(bg=THEME["bg_root"])
        self.root.resizable(False, False)

        # Center window on screen
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        pos_x = max(0, (screen_w - WINDOW_WIDTH) // 2)
        pos_y = max(0, (screen_h - WINDOW_HEIGHT) // 2 - 20)
        self.root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}+{pos_x}+{pos_y}")

        self.canvas = tk.Canvas(
            self.root,
            width=WINDOW_WIDTH,
            height=WINDOW_HEIGHT,
            bg=THEME["bg_root"],
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # App state
        self.scene: str = "setup"  # "setup" | "duel"
        self.allow_duplicates: bool = True
        self.difficulty: Difficulty = Difficulty.MEDIUM
        self.setup_secret: list[int | None] = [None] * CODE_LENGTH
        self.setup_active_slot: int = 0

        # Duel state
        self.game: DuelGame | None = None
        self.ai_solver: AISolver | None = None
        self.draft_guess: list[int | None] = [None] * CODE_LENGTH
        self.draft_active_slot: int = 0
        self.hide_player_secret: bool = False
        self.show_end_modal: bool = False
        self.end_modal_scheduled: bool = False

        # AI thinking async state
        self.ai_thinking: bool = False
        self.ai_think_start: float = 0.0
        self.ai_pending_guess: Code | None = None
        self.ai_min_think_s: float = 0.65

        # Animation state
        self.start_time: float = time.perf_counter()
        self.last_frame_time: float = self.start_time
        self.peg_anim_starts: dict[tuple[str, int, int], float] = {}
        self.feedback_anim_starts: dict[tuple[str, int], float] = {}
        self.reveal_anim_start: float | None = None
        self.particles = ParticleSystem()

        # Pointer & hit testing
        self.mouse_x: float = -1.0
        self.mouse_y: float = -1.0
        self.hit_regions: list[HitRegion] = []
        self._running: bool = True

        self._bind_events()

    def _bind_events(self) -> None:
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Button-1>", self._on_mouse_click)
        self.canvas.bind("<Leave>", self._on_mouse_leave)
        self.root.bind("<Key>", self._on_key_press)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self) -> None:
        self._running = False
        self.root.destroy()

    def run(self) -> None:
        self._tick()
        self.root.mainloop()

    # ------------------------------------------------------------------
    # Input Handlers
    # ------------------------------------------------------------------
    def _on_mouse_move(self, event: tk.Event) -> None:
        self.mouse_x = float(event.x)
        self.mouse_y = float(event.y)

    def _on_mouse_leave(self, _event: tk.Event) -> None:
        self.mouse_x = -1.0
        self.mouse_y = -1.0

    def _on_mouse_click(self, event: tk.Event) -> None:
        x, y = float(event.x), float(event.y)
        # Iterate in reverse so top-most elements (like modals) take priority
        for region in reversed(self.hit_regions):
            if region.contains(x, y):
                region.on_click()
                return

    def _on_key_press(self, event: tk.Event) -> None:
        key = event.keysym
        char = event.char

        if self.scene == "setup":
            if len(char) == 1 and char in "0123456789":
                self._place_setup_color(int(char))
            elif key == "BackSpace":
                self._undo_setup_color()
            elif key == "Escape":
                self._clear_setup_secret()
            elif key in ("Return", "KP_Enter"):
                if all(c is not None for c in self.setup_secret):
                    self._start_duel()
            return

        # Duel scene keyboard shortcuts
        if self.show_end_modal:
            if key in ("Return", "KP_Enter"):
                self._go_to_setup(keep_settings=True)
            elif key == "Escape":
                self.show_end_modal = False
            return

        if self.game is None or self.game.is_over or self.ai_thinking:
            return

        if len(char) == 1 and char in "0123456789":
            self._place_draft_color(int(char))
        elif key == "BackSpace":
            self._undo_draft_color()
        elif key == "Escape":
            self._clear_draft_guess()
        elif key in ("Return", "KP_Enter"):
            if all(c is not None for c in self.draft_guess):
                self._submit_player_guess()

    # ------------------------------------------------------------------
    # Setup Actions
    # ------------------------------------------------------------------
    def _place_setup_color(self, color_idx: int) -> None:
        if not self.allow_duplicates and color_idx in self.setup_secret:
            return
        slot = self.setup_active_slot
        self.setup_secret[slot] = color_idx
        self.peg_anim_starts[("setup", 0, slot)] = time.perf_counter()
        self._advance_setup_slot()

    def _advance_setup_slot(self) -> None:
        for i in range(CODE_LENGTH):
            idx = (self.setup_active_slot + 1 + i) % CODE_LENGTH
            if self.setup_secret[idx] is None:
                self.setup_active_slot = idx
                return
        self.setup_active_slot = min(CODE_LENGTH - 1, self.setup_active_slot + 1)

    def _click_setup_slot(self, slot: int) -> None:
        if self.setup_secret[slot] is not None:
            self.setup_secret[slot] = None
        self.setup_active_slot = slot

    def _undo_setup_color(self) -> None:
        for idx in range(CODE_LENGTH - 1, -1, -1):
            if self.setup_secret[idx] is not None:
                self.setup_secret[idx] = None
                self.setup_active_slot = idx
                return

    def _clear_setup_secret(self) -> None:
        self.setup_secret = [None] * CODE_LENGTH
        self.setup_active_slot = 0

    def _randomize_setup_secret(self) -> None:
        code = generate_secret(CODE_LENGTH, NUM_COLORS, self.allow_duplicates)
        now = time.perf_counter()
        for i, c in enumerate(code):
            self.setup_secret[i] = c
            self.peg_anim_starts[("setup", 0, i)] = now + i * 0.04
        self.setup_active_slot = CODE_LENGTH - 1

    def _toggle_duplicates(self) -> None:
        self.allow_duplicates = not self.allow_duplicates
        if not self.allow_duplicates:
            seen: set[int] = set()
            for i, c in enumerate(self.setup_secret):
                if c is not None:
                    if c in seen:
                        self.setup_secret[i] = None
                    else:
                        seen.add(c)
            for i in range(CODE_LENGTH):
                if self.setup_secret[i] is None:
                    self.setup_active_slot = i
                    break

    def _set_difficulty(self, diff: Difficulty) -> None:
        self.difficulty = diff

    def _go_to_setup(self, keep_settings: bool = True) -> None:
        self.scene = "setup"
        self.show_end_modal = False
        self.end_modal_scheduled = False
        self.ai_thinking = False
        self.ai_pending_guess = None
        self.particles.clear()
        self.setup_secret = [None] * CODE_LENGTH
        self.setup_active_slot = 0
        if not keep_settings:
            self.allow_duplicates = True
            self.difficulty = Difficulty.MEDIUM

    def _start_duel(self) -> None:
        if any(c is None for c in self.setup_secret):
            return
        player_secret = tuple(int(c) for c in self.setup_secret if c is not None)
        self.game = DuelGame(
            player_secret=player_secret,
            allow_duplicates=self.allow_duplicates,
            max_turns=MAX_TURNS,
            code_length=CODE_LENGTH,
            num_colors=NUM_COLORS,
        )
        self.ai_solver = AISolver(
            difficulty=self.difficulty,
            code_length=CODE_LENGTH,
            num_colors=NUM_COLORS,
            allow_duplicates=self.allow_duplicates,
        )
        self.draft_guess = [None] * CODE_LENGTH
        self.draft_active_slot = 0
        self.hide_player_secret = False
        self.show_end_modal = False
        self.end_modal_scheduled = False
        self.ai_thinking = False
        self.ai_pending_guess = None
        self.peg_anim_starts.clear()
        self.feedback_anim_starts.clear()
        self.reveal_anim_start = None
        self.particles.clear()
        self.scene = "duel"

    # ------------------------------------------------------------------
    # Duel Actions
    # ------------------------------------------------------------------
    def _place_draft_color(self, color_idx: int) -> None:
        if self.game is None or self.game.is_over or self.ai_thinking:
            return
        if not self.allow_duplicates and color_idx in self.draft_guess:
            return
        slot = self.draft_active_slot
        row = len(self.game.player_history)
        self.draft_guess[slot] = color_idx
        self.peg_anim_starts[("player", row, slot)] = time.perf_counter()
        self._advance_draft_slot()

    def _advance_draft_slot(self) -> None:
        for i in range(CODE_LENGTH):
            idx = (self.draft_active_slot + 1 + i) % CODE_LENGTH
            if self.draft_guess[idx] is None:
                self.draft_active_slot = idx
                return
        self.draft_active_slot = min(CODE_LENGTH - 1, self.draft_active_slot + 1)

    def _click_draft_slot(self, slot: int) -> None:
        if self.game is None or self.game.is_over or self.ai_thinking:
            return
        if self.draft_guess[slot] is not None:
            self.draft_guess[slot] = None
        self.draft_active_slot = slot

    def _undo_draft_color(self) -> None:
        if self.game is None or self.game.is_over or self.ai_thinking:
            return
        for idx in range(CODE_LENGTH - 1, -1, -1):
            if self.draft_guess[idx] is not None:
                self.draft_guess[idx] = None
                self.draft_active_slot = idx
                return

    def _clear_draft_guess(self) -> None:
        if self.game is None or self.game.is_over or self.ai_thinking:
            return
        self.draft_guess = [None] * CODE_LENGTH
        self.draft_active_slot = 0

    def _toggle_hide_secret(self) -> None:
        self.hide_player_secret = not self.hide_player_secret

    def _submit_player_guess(self) -> None:
        if self.game is None or self.game.is_over or self.ai_thinking:
            return
        if any(c is None for c in self.draft_guess):
            return

        guess = tuple(int(c) for c in self.draft_guess if c is not None)
        row_idx = len(self.game.player_history)
        self.game.submit_player_guess(guess)
        self.feedback_anim_starts[("player", row_idx)] = time.perf_counter()

        # Reset draft for next round
        self.draft_guess = [None] * CODE_LENGTH
        self.draft_active_slot = 0

        # Launch AI turn on a background thread so animations stay at 60 FPS
        self.ai_thinking = True
        self.ai_think_start = time.perf_counter()
        self.ai_pending_guess = None
        solver = self.ai_solver
        assert solver is not None

        def _compute_ai() -> None:
            chosen = solver.choose_next_guess()
            self.ai_pending_guess = chosen

        threading.Thread(target=_compute_ai, daemon=True).start()

    def _finalize_ai_turn(self) -> None:
        if self.game is None or self.ai_solver is None or self.ai_pending_guess is None:
            return

        guess = self.ai_pending_guess
        self.ai_pending_guess = None
        self.ai_thinking = False

        row_idx = len(self.game.ai_history)
        record = self.game.submit_ai_guess(guess)
        remaining = self.ai_solver.record_feedback(guess, record.feedback)
        # Update record with post-feedback remaining count for display
        self.game.ai_history[-1] = type(record)(
            guess=record.guess,
            feedback=record.feedback,
            remaining_candidates=remaining,
        )

        now = time.perf_counter()
        for slot in range(CODE_LENGTH):
            self.peg_anim_starts[("ai", row_idx, slot)] = now + slot * 0.045
        self.feedback_anim_starts[("ai", row_idx)] = now + 0.14

        if self.game.is_over:
            self.reveal_anim_start = now + 0.25
            if self.game.result == DuelResult.PLAYER_WIN:
                neon_hexes = [p.core for p in PEG_COLORS]
                self.particles.emit_burst(WINDOW_WIDTH * 0.30, WINDOW_HEIGHT * 0.38, neon_hexes, count=48)
                self.particles.emit_burst(WINDOW_WIDTH * 0.70, WINDOW_HEIGHT * 0.38, neon_hexes, count=48)
            elif self.game.result == DuelResult.DRAW:
                self.particles.emit_burst(
                    WINDOW_WIDTH * 0.50,
                    WINDOW_HEIGHT * 0.35,
                    [THEME["accent_cyan"], THEME["accent_violet"], THEME["accent_amber"]],
                    count=42,
                )
            if not self.end_modal_scheduled:
                self.end_modal_scheduled = True
                self.root.after(850, self._open_end_modal)

    def _open_end_modal(self) -> None:
        if self.scene == "duel" and self.game is not None and self.game.is_over:
            self.show_end_modal = True

    # ------------------------------------------------------------------
    # Main Render Loop (60 FPS)
    # ------------------------------------------------------------------
    def _tick(self) -> None:
        if not self._running:
            return

        now = time.perf_counter()
        dt = min(0.05, now - self.last_frame_time)
        self.last_frame_time = now

        # Check if background AI finished and minimum thinking animation elapsed
        if (
            self.ai_thinking
            and self.ai_pending_guess is not None
            and (now - self.ai_think_start) >= self.ai_min_think_s
        ):
            self._finalize_ai_turn()

        self.particles.update(dt)
        self._render(now)
        self.root.after(FPS_INTERVAL_MS, self._tick)

    def _register_hit(self, region: HitRegion) -> bool:
        self.hit_regions.append(region)
        return region.contains(self.mouse_x, self.mouse_y)

    def _render(self, now: float) -> None:
        self.canvas.delete("all")
        self.hit_regions.clear()

        elapsed = now - self.start_time
        pulse = pulse_sine(elapsed, speed=3.4)

        if self.scene == "setup":
            self._render_setup(now, pulse)
        else:
            self._render_duel(now, pulse)

        # Render celebration particles on top
        self.particles.draw(self.canvas, THEME["bg_root"])

        # Update cursor to hand when hovering an active interactive element
        hovering = any(r.contains(self.mouse_x, self.mouse_y) for r in self.hit_regions)
        self.canvas.configure(cursor="hand2" if hovering else "")

    # ------------------------------------------------------------------
    # Setup Scene
    # ------------------------------------------------------------------
    def _render_setup(self, now: float, pulse: float) -> None:
        c = self.canvas
        cx = WINDOW_WIDTH * 0.5

        # Subtle background ambient glow circles
        c.create_oval(
            cx - 460, -180, cx + 80, 320,
            fill=blend_hex(THEME["accent_cyan"], THEME["bg_root"], 0.05),
            outline="",
        )
        c.create_oval(
            cx - 60, 420, cx + 520, 920,
            fill=blend_hex(THEME["accent_violet"], THEME["bg_root"], 0.06),
            outline="",
        )

        # Main centered setup card
        card_w, card_h = 780, 670
        x1 = cx - card_w * 0.5
        y1 = (WINDOW_HEIGHT - card_h) * 0.5
        x2 = x1 + card_w
        y2 = y1 + card_h
        draw_rounded_rect(
            c, x1, y1, x2, y2, radius=20,
            fill=THEME["bg_card"],
            outline=THEME["border_card"],
            width=1.5,
        )

        # Header
        c.create_text(
            cx, y1 + 48,
            text="MR. MIND",
            fill=THEME["text_primary"],
            font=("Segoe UI", 30, "bold"),
        )
        c.create_text(
            cx, y1 + 82,
            text="HEAD-TO-HEAD CODE-BREAKING DUEL  •  YOU vs. AI",
            fill=THEME["accent_cyan"],
            font=("Segoe UI", 10, "bold"),
        )

        # Section 1: Secret Code Picker
        sec1_y = y1 + 126
        c.create_text(
            x1 + 48, sec1_y,
            text="1. SET YOUR SECRET CODE",
            anchor="w",
            fill=THEME["text_secondary"],
            font=("Segoe UI", 10, "bold"),
        )
        c.create_text(
            x2 - 48, sec1_y,
            text="Click colors or press keys 0–9",
            anchor="e",
            fill=THEME["text_muted"],
            font=("Segoe UI", 9),
        )

        # Secret slot tray
        tray_y1 = sec1_y + 18
        tray_y2 = tray_y1 + 92
        draw_rounded_rect(
            c, x1 + 44, tray_y1, x2 - 44, tray_y2, radius=14,
            fill=THEME["bg_row_idle"],
            outline=THEME["border_subtle"],
            width=1.2,
        )

        slot_start_x = cx - 180
        slot_step = 82
        slot_cy = (tray_y1 + tray_y2) * 0.5
        for i in range(CODE_LENGTH):
            sx = slot_start_x + i * slot_step
            r = 24
            hovered = self._register_hit(
                HitRegion(
                    f"setup_slot_{i}",
                    sx - r - 6, slot_cy - r - 6, sx + r + 6, slot_cy + r + 6,
                    on_click=lambda idx=i: self._click_setup_slot(idx),
                    is_circle=True,
                )
            )
            val = self.setup_secret[i]
            if val is None:
                draw_empty_slot(
                    c, sx, slot_cy, r, THEME["bg_row_idle"],
                    active=(i == self.setup_active_slot or hovered),
                    pulse=pulse,
                    accent=THEME["accent_cyan"],
                )
            else:
                anim_start = self.peg_anim_starts.get(("setup", 0, i))
                scale = 1.0
                if anim_start is not None:
                    t = (now - anim_start) / 0.24
                    if t < 1.0:
                        scale = ease_out_back(max(0.0, t))
                draw_glowing_peg(
                    c, sx, slot_cy, r, PEG_COLORS[val], THEME["bg_row_idle"],
                    scale=scale * (1.06 if hovered else 1.0),
                    glow=1.15 if hovered else 0.95,
                )

        # Randomize & Clear buttons inside tray (right side)
        rand_x1, rand_y1, rand_x2, rand_y2 = x2 - 224, tray_y1 + 14, x2 - 64, tray_y1 + 46
        rand_hover = self._register_hit(
            HitRegion("setup_rand", rand_x1, rand_y1, rand_x2, rand_y2, self._randomize_setup_secret)
        )
        draw_button(c, rand_x1, rand_y1, rand_x2, rand_y2, "Randomize", rand_hover, font_size=9, radius=8)

        clr_x1, clr_y1, clr_x2, clr_y2 = x2 - 224, tray_y1 + 52, x2 - 64, tray_y1 + 80
        clr_hover = self._register_hit(
            HitRegion("setup_clear", clr_x1, clr_y1, clr_x2, clr_y2, self._clear_setup_secret)
        )
        draw_button(c, clr_x1, clr_y1, clr_x2, clr_y2, "Clear", clr_hover, font_size=9, radius=8)

        # Palette row (10 colors: 0..9)
        pal_cy = tray_y2 + 48
        pal_step = 68
        pal_start_x = cx - pal_step * ((NUM_COLORS - 1) * 0.5)
        for idx, peg in enumerate(PEG_COLORS):
            px = pal_start_x + idx * pal_step
            r = 20
            used_disallowed = (not self.allow_duplicates) and (idx in self.setup_secret)
            hovered = self._register_hit(
                HitRegion(
                    f"setup_pal_{idx}",
                    px - r - 6, pal_cy - r - 6, px + r + 6, pal_cy + r + 6,
                    on_click=lambda color_i=idx: self._place_setup_color(color_i),
                    enabled=not used_disallowed,
                    is_circle=True,
                )
            )
            draw_glowing_peg(
                c, px, pal_cy, r, peg, THEME["bg_card"],
                scale=1.12 if hovered else 1.0,
                glow=1.3 if hovered else 0.9,
                dimmed=used_disallowed,
            )
            c.create_text(
                px, pal_cy + 34,
                text=peg.name,
                fill=THEME["text_muted"] if used_disallowed else THEME["text_secondary"],
                font=("Segoe UI", 8, "bold"),
            )

        # Section 2: Duplicate Colors Rule Toggle
        sec2_y = pal_cy + 74
        c.create_text(
            x1 + 48, sec2_y,
            text="2. DUPLICATE COLORS",
            anchor="w",
            fill=THEME["text_secondary"],
            font=("Segoe UI", 10, "bold"),
        )
        tog_x1, tog_y1, tog_x2, tog_y2 = x2 - 275, sec2_y - 17, x2 - 48, sec2_y + 17
        tog_hover = self._register_hit(
            HitRegion("toggle_dups", tog_x1, tog_y1, tog_x2, tog_y2, self._toggle_duplicates)
        )
        dup_total = NUM_COLORS ** CODE_LENGTH
        uniq_total = math.perm(NUM_COLORS, CODE_LENGTH)
        tog_label = (
            f"ALLOWED  ({dup_total:,} codes)"
            if self.allow_duplicates
            else f"NO DUPLICATES  ({uniq_total:,} codes)"
        )
        tog_accent = THEME["accent_cyan"] if self.allow_duplicates else THEME["accent_amber"]
        draw_button(
            c, tog_x1, tog_y1, tog_x2, tog_y2,
            tog_label, tog_hover, primary=False, accent=tog_accent, font_size=9, radius=9,
        )

        # Section 3: AI Difficulty Selector
        sec3_y = sec2_y + 46
        c.create_text(
            x1 + 48, sec3_y,
            text="3. AI OPPONENT DIFFICULTY",
            anchor="w",
            fill=THEME["text_secondary"],
            font=("Segoe UI", 10, "bold"),
        )

        diff_y1 = sec3_y + 18
        diff_y2 = diff_y1 + 78
        card_gap = 16
        d_w = (card_w - 96 - card_gap * 2) / 3.0
        diff_accents = {
            Difficulty.EASY: THEME["accent_green"],
            Difficulty.MEDIUM: THEME["accent_cyan"],
            Difficulty.HARD: THEME["accent_violet"],
        }
        for i, diff in enumerate((Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD)):
            dx1 = x1 + 48 + i * (d_w + card_gap)
            dx2 = dx1 + d_w
            selected = self.difficulty == diff
            accent = diff_accents[diff]
            hovered = self._register_hit(
                HitRegion(
                    f"diff_{diff.value}",
                    dx1, diff_y1, dx2, diff_y2,
                    on_click=lambda d=diff: self._set_difficulty(d),
                )
            )
            fill = (
                blend_hex(accent, THEME["bg_card_elevated"], 0.16)
                if selected
                else (THEME["bg_card_elevated"] if hovered else THEME["bg_row_idle"])
            )
            outline = accent if (selected or hovered) else THEME["border_subtle"]
            draw_rounded_rect(
                c, dx1, diff_y1, dx2, diff_y2, radius=12,
                fill=fill, outline=outline, width=2.0 if selected else 1.2,
            )
            c.create_text(
                (dx1 + dx2) * 0.5, diff_y1 + 28,
                text=diff.label.upper(),
                fill=accent if selected else THEME["text_primary"],
                font=("Segoe UI", 11, "bold"),
            )
            c.create_text(
                (dx1 + dx2) * 0.5, diff_y1 + 54,
                text=diff.subtitle,
                fill=THEME["text_secondary"],
                font=("Segoe UI", 8),
            )

        # Start Duel CTA
        ready = all(val is not None for val in self.setup_secret)
        btn_w, btn_h = 280, 48
        bx1 = cx - btn_w * 0.5
        by1 = y2 - 74
        bx2 = cx + btn_w * 0.5
        by2 = by1 + btn_h
        start_hover = self._register_hit(
            HitRegion("start_duel", bx1, by1, bx2, by2, self._start_duel, enabled=ready)
        )
        draw_button(
            c, bx1, by1, bx2, by2,
            "START DUEL  ↵" if ready else "PICK 4 PEGS TO START",
            hovered=start_hover,
            enabled=ready,
            primary=True,
            font_size=12,
            radius=12,
        )

    # ------------------------------------------------------------------
    # Duel Scene
    # ------------------------------------------------------------------
    def _render_duel(self, now: float, pulse: float) -> None:
        assert self.game is not None
        assert self.ai_solver is not None
        c = self.canvas

        # Top Header Bar
        c.create_rectangle(0, 0, WINDOW_WIDTH, 66, fill=THEME["bg_header"], outline="")
        c.create_line(0, 66, WINDOW_WIDTH, 66, fill=THEME["border_subtle"], width=1)

        c.create_text(
            28, 25,
            text="MR. MIND",
            anchor="w",
            fill=THEME["text_primary"],
            font=("Segoe UI", 16, "bold"),
        )
        dup_txt = "Duplicates ON" if self.game.allow_duplicates else "Unique Only"
        c.create_text(
            28, 48,
            text=f"{self.difficulty.label} AI  •  {dup_txt}",
            anchor="w",
            fill=THEME["text_muted"],
            font=("Segoe UI", 8, "bold"),
        )

        # Center Round & Turn Status Pill
        mid_x = WINDOW_WIDTH * 0.5
        if self.game.is_over:
            status_map = {
                DuelResult.PLAYER_WIN: ("VICTORY — YOU WON!", THEME["accent_green"]),
                DuelResult.AI_WIN: ("DEFEAT — AI WON", THEME["accent_red"]),
                DuelResult.DRAW: ("MATCH DRAW", THEME["accent_amber"]),
            }
            status_text, status_color = status_map[self.game.result]
        elif self.ai_thinking:
            rebuttal = self.game.player_history[-1].feedback.is_solved(CODE_LENGTH)
            status_text = "AI FINAL REBUTTAL..." if rebuttal else "AI ANALYZING..."
            status_color = THEME["accent_amber"] if rebuttal else THEME["accent_violet"]
        else:
            status_text = f"ROUND {self.game.current_round} / {MAX_TURNS}  •  YOUR TURN"
            status_color = THEME["accent_cyan"]

        draw_rounded_rect(
            c, mid_x - 165, 14, mid_x + 165, 52, radius=14,
            fill=blend_hex(status_color, THEME["bg_header"], 0.14),
            outline=blend_hex(status_color, THEME["border_card"], 0.65),
            width=1.4,
        )
        c.create_text(
            mid_x, 33,
            text=status_text,
            fill=status_color,
            font=("Segoe UI", 10, "bold"),
        )

        # Feedback Legend (top right)
        leg_x = WINDOW_WIDTH - 340
        c.create_oval(leg_x - 5, 28, leg_x + 5, 38, fill=THEME["exact_pin"], outline="")
        c.create_text(leg_x + 12, 33, text="Exact", anchor="w", fill=THEME["text_secondary"], font=("Segoe UI", 9, "bold"))

        leg_x2 = WINDOW_WIDTH - 268
        c.create_oval(leg_x2 - 5, 28, leg_x2 + 5, 38, fill=THEME["bg_slot"], outline=THEME["misplaced_pin"], width=2)
        c.create_text(leg_x2 + 12, 33, text="Wrong Spot", anchor="w", fill=THEME["text_secondary"], font=("Segoe UI", 9, "bold"))

        # New Duel button
        nd_x1, nd_y1, nd_x2, nd_y2 = WINDOW_WIDTH - 128, 16, WINDOW_WIDTH - 24, 50
        nd_hover = self._register_hit(
            HitRegion("new_duel", nd_x1, nd_y1, nd_x2, nd_y2, lambda: self._go_to_setup(True))
        )
        draw_button(c, nd_x1, nd_y1, nd_x2, nd_y2, "New Duel", nd_hover, font_size=9, radius=9)

        # Dual Boards
        board_y1 = 82
        board_y2 = 666
        board_w = 516
        left_x1 = 30
        right_x1 = WINDOW_WIDTH - 30 - board_w

        self._render_player_board(left_x1, board_y1, left_x1 + board_w, board_y2, now, pulse)
        self._render_ai_board(right_x1, board_y1, right_x1 + board_w, board_y2, now, pulse)

        # Bottom Control Dock
        self._render_control_dock(now)

        # End-Game Modal Overlay
        if self.show_end_modal:
            self._render_end_modal(now)

    def _render_player_board(
        self, x1: float, y1: float, x2: float, y2: float, now: float, pulse: float
    ) -> None:
        assert self.game is not None
        c = self.canvas
        draw_rounded_rect(
            c, x1, y1, x2, y2, radius=16,
            fill=THEME["bg_card"],
            outline=THEME["border_card"],
            width=1.4,
        )

        # Board Title & AI Secret Code Header
        c.create_text(
            x1 + 22, y1 + 24,
            text="YOUR ATTACK",
            anchor="w",
            fill=THEME["accent_cyan"],
            font=("Segoe UI", 11, "bold"),
        )
        c.create_text(
            x1 + 22, y1 + 42,
            text="Crack the AI's hidden code",
            anchor="w",
            fill=THEME["text_muted"],
            font=("Segoe UI", 8),
        )

        # AI Secret Code Strip (top right of left board)
        sec_box_x1 = x2 - 224
        sec_box_y1 = y1 + 12
        sec_box_x2 = x2 - 18
        sec_box_y2 = y1 + 58
        draw_rounded_rect(
            c, sec_box_x1, sec_box_y1, sec_box_x2, sec_box_y2, radius=10,
            fill=THEME["bg_row_idle"],
            outline=THEME["accent_cyan"] if self.game.is_over else THEME["border_subtle"],
            width=1.3,
        )
        peg_cy = (sec_box_y1 + sec_box_y2) * 0.5
        for i in range(CODE_LENGTH):
            px = sec_box_x1 + 31 + i * 48
            if self.game.is_over:
                scale = 1.0
                if self.reveal_anim_start is not None:
                    t = (now - (self.reveal_anim_start + i * 0.08)) / 0.28
                    scale = ease_out_back(max(0.05, min(1.0, t))) if t > 0 else 0.05
                draw_glowing_peg(
                    c, px, peg_cy, 15, PEG_COLORS[self.game.ai_secret[i]],
                    THEME["bg_row_idle"], scale=scale, glow=1.1,
                )
            else:
                draw_mystery_peg(c, px, peg_cy, 15, THEME["bg_row_idle"], pulse=pulse, accent=THEME["accent_cyan"])

        # 10 Guess Rows
        rows_top = y1 + 72
        row_h = 46
        row_gap = 4.5
        active_row = len(self.game.player_history)

        for row in range(MAX_TURNS):
            ry1 = rows_top + row * (row_h + row_gap)
            ry2 = ry1 + row_h
            rcy = (ry1 + ry2) * 0.5
            is_active = (row == active_row) and (not self.game.is_over) and (not self.ai_thinking)
            is_past = row < len(self.game.player_history)

            row_bg = THEME["bg_row_active"] if is_active else THEME["bg_row_idle"]
            row_outline = (
                blend_hex(THEME["accent_cyan"], THEME["border_card"], 0.45 + 0.55 * pulse)
                if is_active
                else THEME["border_subtle"]
            )
            draw_rounded_rect(
                c, x1 + 16, ry1, x2 - 16, ry2, radius=10,
                fill=row_bg, outline=row_outline, width=1.6 if is_active else 1.0,
            )

            # Row number
            c.create_text(
                x1 + 38, rcy,
                text=f"{row + 1:02d}",
                fill=THEME["accent_cyan"] if is_active else THEME["text_muted"],
                font=("Segoe UI", 9, "bold"),
            )

            # 4 Peg Slots
            slot_x0 = x1 + 98
            slot_step = 76
            for slot in range(CODE_LENGTH):
                sx = slot_x0 + slot * slot_step
                r = 15.5
                if is_past:
                    color_idx = self.game.player_history[row].guess[slot]
                    draw_glowing_peg(c, sx, rcy, r, PEG_COLORS[color_idx], row_bg, glow=0.82)
                elif is_active:
                    hovered = self._register_hit(
                        HitRegion(
                            f"draft_slot_{slot}",
                            sx - r - 6, rcy - r - 6, sx + r + 6, rcy + r + 6,
                            on_click=lambda s=slot: self._click_draft_slot(s),
                            is_circle=True,
                        )
                    )
                    val = self.draft_guess[slot]
                    if val is None:
                        draw_empty_slot(
                            c, sx, rcy, r, row_bg,
                            active=(slot == self.draft_active_slot or hovered),
                            pulse=pulse,
                            accent=THEME["accent_cyan"],
                        )
                    else:
                        anim_start = self.peg_anim_starts.get(("player", row, slot))
                        scale = 1.0
                        if anim_start is not None:
                            t = (now - anim_start) / 0.22
                            if t < 1.0:
                                scale = ease_out_back(max(0.0, t))
                        draw_glowing_peg(
                            c, sx, rcy, r, PEG_COLORS[val], row_bg,
                            scale=scale * (1.07 if hovered else 1.0),
                            glow=1.1 if hovered else 0.95,
                        )
                else:
                    draw_empty_slot(c, sx, rcy, r, row_bg, active=False)

            # Feedback 2x2 cluster
            fb_cx = x2 - 58
            if is_past:
                fb = self.game.player_history[row].feedback
                fb_start = self.feedback_anim_starts.get(("player", row))
                fb_elapsed = (now - fb_start) if fb_start is not None else None
                draw_feedback_cluster(c, fb_cx, rcy, fb.exact, fb.misplaced, row_bg, reveal_elapsed=fb_elapsed)
            else:
                draw_feedback_cluster(c, fb_cx, rcy, 0, 0, row_bg)

    def _render_ai_board(
        self, x1: float, y1: float, x2: float, y2: float, now: float, pulse: float
    ) -> None:
        assert self.game is not None
        assert self.ai_solver is not None
        c = self.canvas
        draw_rounded_rect(
            c, x1, y1, x2, y2, radius=16,
            fill=THEME["bg_card"],
            outline=THEME["border_card"],
            width=1.4,
        )

        # Board Title + Live AI Candidate Space Counter
        c.create_text(
            x1 + 22, y1 + 24,
            text="AI's ATTACK",
            anchor="w",
            fill=THEME["accent_violet"],
            font=("Segoe UI", 11, "bold"),
        )
        c.create_text(
            x1 + 22, y1 + 42,
            text=f"Possible codes left: {self.ai_solver.remaining_count:,}",
            anchor="w",
            fill=THEME["text_muted"],
            font=("Segoe UI", 8, "bold"),
        )

        # Player Secret Code Strip + Hide/Show toggle
        eye_x1, eye_y1, eye_x2, eye_y2 = x2 - 282, y1 + 20, x2 - 230, y1 + 50
        eye_hover = self._register_hit(
            HitRegion("toggle_hide_secret", eye_x1, eye_y1, eye_x2, eye_y2, self._toggle_hide_secret)
        )
        draw_button(
            c, eye_x1, eye_y1, eye_x2, eye_y2,
            "Show" if self.hide_player_secret else "Hide",
            eye_hover, font_size=8, radius=7,
        )

        sec_box_x1 = x2 - 224
        sec_box_y1 = y1 + 12
        sec_box_x2 = x2 - 18
        sec_box_y2 = y1 + 58
        draw_rounded_rect(
            c, sec_box_x1, sec_box_y1, sec_box_x2, sec_box_y2, radius=10,
            fill=THEME["bg_row_idle"],
            outline=THEME["border_subtle"],
            width=1.2,
        )
        peg_cy = (sec_box_y1 + sec_box_y2) * 0.5
        for i in range(CODE_LENGTH):
            px = sec_box_x1 + 31 + i * 48
            if self.hide_player_secret and not self.game.is_over:
                draw_mystery_peg(c, px, peg_cy, 15, THEME["bg_row_idle"], pulse=pulse * 0.5, accent=THEME["accent_violet"])
            else:
                draw_glowing_peg(c, px, peg_cy, 15, PEG_COLORS[self.game.player_secret[i]], THEME["bg_row_idle"], glow=0.85)

        # 10 AI Guess Rows
        rows_top = y1 + 72
        row_h = 46
        row_gap = 4.5
        ai_active_row = len(self.game.ai_history)

        for row in range(MAX_TURNS):
            ry1 = rows_top + row * (row_h + row_gap)
            ry2 = ry1 + row_h
            rcy = (ry1 + ry2) * 0.5
            is_thinking_row = self.ai_thinking and (row == ai_active_row)
            is_past = row < len(self.game.ai_history)

            row_bg = THEME["bg_row_active"] if is_thinking_row else THEME["bg_row_idle"]
            row_outline = (
                blend_hex(THEME["accent_violet"], THEME["border_card"], 0.45 + 0.55 * pulse)
                if is_thinking_row
                else THEME["border_subtle"]
            )
            draw_rounded_rect(
                c, x1 + 16, ry1, x2 - 16, ry2, radius=10,
                fill=row_bg, outline=row_outline, width=1.6 if is_thinking_row else 1.0,
            )

            c.create_text(
                x1 + 38, rcy,
                text=f"{row + 1:02d}",
                fill=THEME["accent_violet"] if is_thinking_row else THEME["text_muted"],
                font=("Segoe UI", 9, "bold"),
            )

            slot_x0 = x1 + 94
            slot_step = 72
            for slot in range(CODE_LENGTH):
                sx = slot_x0 + slot * slot_step
                r = 15.5
                if is_past:
                    color_idx = self.game.ai_history[row].guess[slot]
                    anim_start = self.peg_anim_starts.get(("ai", row, slot))
                    scale = 1.0
                    if anim_start is not None:
                        t = (now - anim_start) / 0.24
                        if t < 1.0:
                            scale = ease_out_back(max(0.0, t))
                    draw_glowing_peg(c, sx, rcy, r, PEG_COLORS[color_idx], row_bg, scale=scale, glow=0.85)
                elif is_thinking_row:
                    # Sleek animated scanning pegs while AI thinks
                    cycle_idx = int((now - self.ai_think_start) * 10 + slot * 2) % NUM_COLORS
                    draw_glowing_peg(
                        c, sx, rcy, r * 0.85, PEG_COLORS[cycle_idx], row_bg,
                        scale=0.85 + 0.12 * pulse, glow=0.65,
                    )
                else:
                    draw_empty_slot(c, sx, rcy, r, row_bg, active=False)

            # Feedback 2x2 cluster + remaining count pill
            fb_cx = x2 - 96
            if is_past:
                rec = self.game.ai_history[row]
                fb_start = self.feedback_anim_starts.get(("ai", row))
                fb_elapsed = (now - fb_start) if fb_start is not None else None
                draw_feedback_cluster(
                    c, fb_cx, rcy, rec.feedback.exact, rec.feedback.misplaced,
                    row_bg, reveal_elapsed=fb_elapsed,
                )
                if rec.remaining_candidates is not None:
                    c.create_text(
                        x2 - 44, rcy,
                        text=f"→ {rec.remaining_candidates}",
                        fill=THEME["text_muted"],
                        font=("Segoe UI", 8, "bold"),
                    )
            else:
                draw_feedback_cluster(c, fb_cx, rcy, 0, 0, row_bg)

    def _render_control_dock(self, _now: float) -> None:
        assert self.game is not None
        c = self.canvas
        dock_y1 = 682
        dock_y2 = WINDOW_HEIGHT - 16
        draw_rounded_rect(
            c, 30, dock_y1, WINDOW_WIDTH - 30, dock_y2, radius=16,
            fill=THEME["bg_dock"],
            outline=THEME["border_card"],
            width=1.3,
        )

        cy = (dock_y1 + dock_y2) * 0.5
        can_input = (not self.game.is_over) and (not self.ai_thinking) and (not self.show_end_modal)

        # 10 Color Selector Pegs (0..9)
        pal_x0 = 72
        pal_step = 60
        for idx, peg in enumerate(PEG_COLORS):
            px = pal_x0 + idx * pal_step
            r = 18
            used_disallowed = (not self.allow_duplicates) and (idx in self.draft_guess)
            enabled = can_input and (not used_disallowed)
            hovered = self._register_hit(
                HitRegion(
                    f"dock_pal_{idx}",
                    px - r - 6, cy - r - 12, px + r + 6, cy + r + 8,
                    on_click=lambda color_i=idx: self._place_draft_color(color_i),
                    enabled=enabled,
                    is_circle=True,
                )
            )
            draw_glowing_peg(
                c, px, cy - 6, r, peg, THEME["bg_dock"],
                scale=1.14 if hovered else 1.0,
                glow=1.35 if hovered else 0.9,
                dimmed=not enabled,
            )
            c.create_text(
                px, cy + 25,
                text=peg.name,
                fill=THEME["text_muted"] if not enabled else THEME["text_secondary"],
                font=("Segoe UI", 8, "bold"),
            )

        # Undo, Clear, Submit buttons
        undo_x1, undo_y1, undo_x2, undo_y2 = 668, cy - 22, 750, cy + 22
        undo_enabled = can_input and any(v is not None for v in self.draft_guess)
        undo_hover = self._register_hit(
            HitRegion("btn_undo", undo_x1, undo_y1, undo_x2, undo_y2, self._undo_draft_color, enabled=undo_enabled)
        )
        draw_button(c, undo_x1, undo_y1, undo_x2, undo_y2, "Undo ⌫", undo_hover, enabled=undo_enabled, font_size=10)

        clr_x1, clr_y1, clr_x2, clr_y2 = 760, cy - 22, 834, cy + 22
        clr_hover = self._register_hit(
            HitRegion("btn_clear", clr_x1, clr_y1, clr_x2, clr_y2, self._clear_draft_guess, enabled=undo_enabled)
        )
        draw_button(c, clr_x1, clr_y1, clr_x2, clr_y2, "Clear", clr_hover, enabled=undo_enabled, font_size=10)

        if self.game.is_over:
            # Show Summary / Play Again button in dock when modal is dismissed
            sub_x1, sub_y1, sub_x2, sub_y2 = 846, cy - 24, WINDOW_WIDTH - 48, cy + 24
            sub_hover = self._register_hit(
                HitRegion("btn_play_again_dock", sub_x1, sub_y1, sub_x2, sub_y2, lambda: self._go_to_setup(True))
            )
            draw_button(
                c, sub_x1, sub_y1, sub_x2, sub_y2,
                "PLAY AGAIN", sub_hover, enabled=True, primary=True, font_size=11,
            )
        else:
            ready = can_input and all(v is not None for v in self.draft_guess)
            sub_x1, sub_y1, sub_x2, sub_y2 = 846, cy - 24, WINDOW_WIDTH - 48, cy + 24
            sub_hover = self._register_hit(
                HitRegion("btn_submit", sub_x1, sub_y1, sub_x2, sub_y2, self._submit_player_guess, enabled=ready)
            )
            label = "AI THINKING..." if self.ai_thinking else "SUBMIT GUESS  ↵"
            draw_button(
                c, sub_x1, sub_y1, sub_x2, sub_y2,
                label, sub_hover, enabled=ready, primary=True, font_size=11,
            )

    def _render_end_modal(self, _now: float) -> None:
        assert self.game is not None
        c = self.canvas

        # Dim backdrop using stipple overlay
        c.create_rectangle(
            0, 0, WINDOW_WIDTH, WINDOW_HEIGHT,
            fill="#050811",
            stipple="gray50",
            outline="",
        )

        # Modal card
        mw, mh = 540, 390
        mx1 = (WINDOW_WIDTH - mw) * 0.5
        my1 = (WINDOW_HEIGHT - mh) * 0.5 - 10
        mx2 = mx1 + mw
        my2 = my1 + mh
        cx = WINDOW_WIDTH * 0.5

        if self.game.result == DuelResult.PLAYER_WIN:
            title = "VICTORY!"
            subtitle = f"You cracked the AI's code in {len(self.game.player_history)} rounds!"
            accent = THEME["accent_green"]
        elif self.game.result == DuelResult.AI_WIN:
            title = "AI WINS!"
            subtitle = f"The AI cracked your code in {len(self.game.ai_history)} rounds."
            accent = THEME["accent_red"]
        else:
            both_solved = (
                self.game.player_history[-1].feedback.is_solved(CODE_LENGTH)
                and self.game.ai_history[-1].feedback.is_solved(CODE_LENGTH)
            )
            title = "IT'S A DRAW!"
            subtitle = (
                f"Both cracked the code on Round {len(self.game.ai_history)}!"
                if both_solved
                else f"Both codes survived all {MAX_TURNS} rounds!"
            )
            accent = THEME["accent_amber"]

        draw_rounded_rect(
            c, mx1 - 6, my1 - 6, mx2 + 6, my2 + 6, radius=24,
            fill=blend_hex(accent, THEME["bg_root"], 0.16),
        )
        draw_rounded_rect(
            c, mx1, my1, mx2, my2, radius=20,
            fill=THEME["bg_card_elevated"],
            outline=accent,
            width=2.0,
        )

        c.create_text(cx, my1 + 54, text=title, fill=accent, font=("Segoe UI", 26, "bold"))
        c.create_text(cx, my1 + 92, text=subtitle, fill=THEME["text_primary"], font=("Segoe UI", 11))

        # Reveal both secret codes side by side
        box_y1 = my1 + 128
        box_y2 = my1 + 256
        draw_rounded_rect(
            c, mx1 + 32, box_y1, mx2 - 32, box_y2, radius=14,
            fill=THEME["bg_card"], outline=THEME["border_subtle"], width=1.2,
        )

        # AI Secret row
        c.create_text(
            mx1 + 56, box_y1 + 36,
            text="AI SECRET",
            anchor="w",
            fill=THEME["accent_cyan"],
            font=("Segoe UI", 9, "bold"),
        )
        for i, col_idx in enumerate(self.game.ai_secret):
            draw_glowing_peg(
                c, mx1 + 206 + i * 62, box_y1 + 36, 16, PEG_COLORS[col_idx], THEME["bg_card"], glow=0.95
            )

        # Divider
        c.create_line(mx1 + 52, box_y1 + 66, mx2 - 52, box_y1 + 66, fill=THEME["border_subtle"])

        # Player Secret row
        c.create_text(
            mx1 + 56, box_y1 + 96,
            text="YOUR SECRET",
            anchor="w",
            fill=THEME["accent_violet"],
            font=("Segoe UI", 9, "bold"),
        )
        for i, col_idx in enumerate(self.game.player_secret):
            draw_glowing_peg(
                c, mx1 + 206 + i * 62, box_y1 + 96, 16, PEG_COLORS[col_idx], THEME["bg_card"], glow=0.95
            )

        # Action Buttons
        btn_y1 = my2 - 74
        btn_y2 = my2 - 28

        insp_x1, insp_x2 = mx1 + 44, cx - 12
        insp_hover = self._register_hit(
            HitRegion("modal_inspect", insp_x1, btn_y1, insp_x2, btn_y2, self._dismiss_modal)
        )
        draw_button(c, insp_x1, btn_y1, insp_x2, btn_y2, "Inspect Board", insp_hover, font_size=10)

        again_x1, again_x2 = cx + 12, mx2 - 44
        again_hover = self._register_hit(
            HitRegion("modal_again", again_x1, btn_y1, again_x2, btn_y2, lambda: self._go_to_setup(True))
        )
        draw_button(
            c, again_x1, btn_y1, again_x2, btn_y2,
            "PLAY AGAIN  ↵", again_hover, primary=True, accent=accent, font_size=11,
        )

    def _dismiss_modal(self) -> None:
        self.show_end_modal = False
