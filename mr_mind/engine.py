"""Pure game engine for Mr. Mind Head-to-Head Code-Breaking Duel."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import random
from typing import Sequence

from mr_mind.constants import CODE_LENGTH, MAX_TURNS, NUM_COLORS


Code = tuple[int, ...]


@dataclass(frozen=True)
class Feedback:
    """Result of comparing a guess against a secret code."""

    exact: int
    misplaced: int

    def is_solved(self, code_length: int = CODE_LENGTH) -> bool:
        return self.exact == code_length


class DuelResult(Enum):
    IN_PROGRESS = "in_progress"
    PLAYER_WIN = "player_win"
    AI_WIN = "ai_win"
    DRAW = "draw"


@dataclass(frozen=True)
class TurnRecord:
    """A single submitted guess and its scored feedback."""

    guess: Code
    feedback: Feedback
    remaining_candidates: int | None = None


def evaluate_guess(secret: Sequence[int], guess: Sequence[int]) -> Feedback:
    """Score a Mastermind guess against a secret code.

    Exact matches (same color and position) are counted first.
    Misplaced matches (same color, different position) are counted from the
    remaining unmatched positions without double-counting duplicates.
    """
    if len(secret) != len(guess):
        raise ValueError(
            f"Secret length ({len(secret)}) and guess length ({len(guess)}) must match."
        )

    exact = 0
    secret_unmatched: dict[int, int] = {}
    guess_unmatched: dict[int, int] = {}

    for s_peg, g_peg in zip(secret, guess):
        if s_peg == g_peg:
            exact += 1
        else:
            secret_unmatched[s_peg] = secret_unmatched.get(s_peg, 0) + 1
            guess_unmatched[g_peg] = guess_unmatched.get(g_peg, 0) + 1

    misplaced = 0
    for color, count in guess_unmatched.items():
        if color in secret_unmatched:
            misplaced += min(count, secret_unmatched[color])

    return Feedback(exact=exact, misplaced=misplaced)


def is_valid_code(
    code: Sequence[int],
    code_length: int = CODE_LENGTH,
    num_colors: int = NUM_COLORS,
    allow_duplicates: bool = True,
) -> bool:
    """Return True if `code` adheres to length, color range, and duplicate rules."""
    if len(code) != code_length:
        return False
    if any(not isinstance(c, int) or c < 0 or c >= num_colors for c in code):
        return False
    if not allow_duplicates and len(set(code)) != code_length:
        return False
    return True


def generate_secret(
    code_length: int = CODE_LENGTH,
    num_colors: int = NUM_COLORS,
    allow_duplicates: bool = True,
    rng: random.Random | None = None,
) -> Code:
    """Generate a random secret code respecting duplicate rules."""
    rand = rng or random
    if allow_duplicates:
        return tuple(rand.randrange(num_colors) for _ in range(code_length))
    if code_length > num_colors:
        raise ValueError("Cannot generate unique code longer than number of colors.")
    return tuple(rand.sample(range(num_colors), code_length))


class DuelGame:
    """State machine for a head-to-head Player vs. AI Mastermind duel.

    Fair-rebuttal rule:
    - Each round consists of a Player guess followed by an AI guess.
    - Even if the Player cracks the AI's code on round N, the AI still gets
      its matching round N turn. If both crack the opponent's code on round N,
      the match ends in a DRAW.
    """

    def __init__(
        self,
        player_secret: Sequence[int],
        ai_secret: Sequence[int] | None = None,
        allow_duplicates: bool = True,
        max_turns: int = MAX_TURNS,
        code_length: int = CODE_LENGTH,
        num_colors: int = NUM_COLORS,
        rng: random.Random | None = None,
    ) -> None:
        self.code_length = code_length
        self.num_colors = num_colors
        self.allow_duplicates = allow_duplicates
        self.max_turns = max_turns

        player_tuple = tuple(player_secret)
        if not is_valid_code(player_tuple, code_length, num_colors, allow_duplicates):
            raise ValueError("Invalid player secret code for the current game rules.")

        if ai_secret is None:
            ai_tuple = generate_secret(code_length, num_colors, allow_duplicates, rng=rng)
        else:
            ai_tuple = tuple(ai_secret)
            if not is_valid_code(ai_tuple, code_length, num_colors, allow_duplicates):
                raise ValueError("Invalid AI secret code for the current game rules.")

        self.player_secret: Code = player_tuple
        self.ai_secret: Code = ai_tuple
        self.player_history: list[TurnRecord] = []
        self.ai_history: list[TurnRecord] = []
        self.result: DuelResult = DuelResult.IN_PROGRESS

    @property
    def is_over(self) -> bool:
        return self.result != DuelResult.IN_PROGRESS

    @property
    def awaiting_ai_turn(self) -> bool:
        return not self.is_over and len(self.player_history) > len(self.ai_history)

    @property
    def current_round(self) -> int:
        """1-indexed round number currently being played (clamped to max_turns)."""
        if self.is_over:
            return len(self.ai_history)
        return min(len(self.ai_history) + 1, self.max_turns)

    def submit_player_guess(self, guess: Sequence[int]) -> TurnRecord:
        """Submit the player's guess against the AI's secret code."""
        if self.is_over:
            raise RuntimeError("Cannot submit a guess after the duel has ended.")
        if self.awaiting_ai_turn:
            raise RuntimeError("Waiting for AI to complete its turn in the current round.")

        guess_tuple = tuple(guess)
        if not is_valid_code(
            guess_tuple, self.code_length, self.num_colors, self.allow_duplicates
        ):
            raise ValueError("Invalid player guess for the current game rules.")

        feedback = evaluate_guess(self.ai_secret, guess_tuple)
        record = TurnRecord(guess=guess_tuple, feedback=feedback)
        self.player_history.append(record)
        return record

    def submit_ai_guess(
        self,
        guess: Sequence[int],
        remaining_candidates: int | None = None,
    ) -> TurnRecord:
        """Submit the AI's guess against the player's secret code and resolve the round."""
        if self.is_over:
            raise RuntimeError("Cannot submit an AI guess after the duel has ended.")
        if not self.awaiting_ai_turn:
            raise RuntimeError("Player must submit their guess before the AI's turn.")

        guess_tuple = tuple(guess)
        if not is_valid_code(
            guess_tuple, self.code_length, self.num_colors, self.allow_duplicates
        ):
            raise ValueError("Invalid AI guess for the current game rules.")

        feedback = evaluate_guess(self.player_secret, guess_tuple)
        record = TurnRecord(
            guess=guess_tuple,
            feedback=feedback,
            remaining_candidates=remaining_candidates,
        )
        self.ai_history.append(record)
        self._resolve_round()
        return record

    def _resolve_round(self) -> None:
        player_solved = self.player_history[-1].feedback.is_solved(self.code_length)
        ai_solved = self.ai_history[-1].feedback.is_solved(self.code_length)

        if player_solved and ai_solved:
            self.result = DuelResult.DRAW
        elif player_solved:
            self.result = DuelResult.PLAYER_WIN
        elif ai_solved:
            self.result = DuelResult.AI_WIN
        elif len(self.ai_history) >= self.max_turns:
            self.result = DuelResult.DRAW
