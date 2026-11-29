"""Configurable AI Code-Breaker for Mr. Mind (Easy, Medium, Hard/Knuth Minimax)."""

from __future__ import annotations

import itertools
import random

from mr_mind.constants import CODE_LENGTH, Difficulty, NUM_COLORS
from mr_mind.engine import Code, Feedback


def _fast_score_int(secret: Code, guess: Code, num_colors: int = NUM_COLORS) -> int:
    """Compute Mastermind feedback packed into a single int: exact * 10 + misplaced.

    Optimized for tight minimax loops in pure Python.
    """
    n = len(secret)
    exact = 0
    s_counts = [0] * num_colors
    g_counts = [0] * num_colors
    for i in range(n):
        s = secret[i]
        g = guess[i]
        if s == g:
            exact += 1
        else:
            s_counts[s] += 1
            g_counts[g] += 1

    misplaced = 0
    for c in range(num_colors):
        sc = s_counts[c]
        gc = g_counts[c]
        if sc and gc:
            misplaced += sc if sc < gc else gc

    return exact * 10 + misplaced


class AISolver:
    """AI Mastermind solver supporting three distinct difficulty levels."""

    def __init__(
        self,
        difficulty: Difficulty = Difficulty.MEDIUM,
        code_length: int = CODE_LENGTH,
        num_colors: int = NUM_COLORS,
        allow_duplicates: bool = True,
        rng: random.Random | None = None,
    ) -> None:
        self.difficulty = difficulty
        self.code_length = code_length
        self.num_colors = num_colors
        self.allow_duplicates = allow_duplicates
        self._rng = rng or random.Random()

        if allow_duplicates:
            self.all_codes: list[Code] = list(
                itertools.product(range(num_colors), repeat=code_length)
            )
        else:
            self.all_codes = list(
                itertools.permutations(range(num_colors), code_length)
            )

        self.possible_codes: list[Code] = list(self.all_codes)
        self.past_guesses: set[Code] = set()
        self.turns_taken: int = 0

    @property
    def remaining_count(self) -> int:
        return len(self.possible_codes)

    def choose_next_guess(self) -> Code:
        """Choose the AI's next guess based on its configured difficulty."""
        if not self.possible_codes:
            raise RuntimeError("No consistent candidate codes remain.")

        if len(self.possible_codes) == 1:
            return self.possible_codes[0]

        if self.difficulty == Difficulty.HARD:
            return self._choose_knuth_minimax()
        if self.difficulty == Difficulty.MEDIUM:
            return self._rng.choice(self.possible_codes)
        return self._choose_easy()

    def record_feedback(self, guess: Code, feedback: Feedback) -> int:
        """Filter the remaining candidate set using the received feedback."""
        self.past_guesses.add(guess)
        self.turns_taken += 1
        target_score = feedback.exact * 10 + feedback.misplaced
        nc = self.num_colors
        self.possible_codes = [
            code
            for code in self.possible_codes
            if _fast_score_int(code, guess, nc) == target_score
        ]
        return len(self.possible_codes)

    def _choose_easy(self) -> Code:
        """Casual AI: mostly picks valid candidates, with early exploratory detours."""
        if self.turns_taken == 0:
            return self._rng.choice(self.possible_codes)

        # On early turns, occasionally make a playful exploratory guess so casual
        # players have a fair, enjoyable race against the AI.
        if (
            self.turns_taken < 4
            and len(self.possible_codes) > 3
            and self._rng.random() < 0.42
        ):
            for _ in range(16):
                candidate = self._rng.choice(self.all_codes)
                if candidate not in self.past_guesses:
                    return candidate

        return self._rng.choice(self.possible_codes)

    def _choose_knuth_minimax(self) -> Code:
        """Minimax strategy tuned to stay fast across 6-color and 10-color spaces."""
        if self.turns_taken == 0:
            if self.allow_duplicates and self.code_length == 4 and self.num_colors >= 2:
                # Any two-pair (AABB) pattern has the same minimax score as (0, 0, 1, 1)
                # by color and position symmetry, without being predictable.
                c1, c2 = self._rng.sample(range(self.num_colors), 2)
                opening = [c1, c1, c2, c2]
                self._rng.shuffle(opening)
                return tuple(opening)
            if self.num_colors >= self.code_length:
                # Any all-distinct guess is symmetric to (0, 1, 2, 3) on turn 0.
                return tuple(self._rng.sample(range(self.num_colors), self.code_length))
            return self._rng.choice(self.possible_codes)

        if len(self.possible_codes) <= 2:
            return self._rng.choice(self.possible_codes)

        possible = self.possible_codes
        possible_set = set(possible)
        nc = self.num_colors

        # Keep evaluation responsive (< ~100ms) even for 10,000-code search spaces:
        # - For small spaces (like 6-color Mastermind <= 1,296 codes), run full exact Knuth minimax.
        # - For large spaces (10-color Mastermind), evaluate against a bounded candidate & target pool.
        if len(self.all_codes) <= 1500:
            candidate_pool = self.all_codes
            eval_secrets = possible
        else:
            eval_secrets = (
                possible
                if len(possible) <= 260
                else self._rng.sample(possible, 260)
            )
            if len(possible) <= 140:
                extra = self._rng.sample(self.all_codes, min(180, len(self.all_codes)))
                candidate_pool = list(possible) + extra
            else:
                candidate_pool = self._rng.sample(possible, min(140, len(possible)))
                candidate_pool.extend(
                    self._rng.sample(self.all_codes, min(80, len(self.all_codes)))
                )

        best_guess: Code = possible[0]
        best_worst_case = len(eval_secrets) + 1
        best_is_possible = False

        for candidate in candidate_pool:
            if candidate in self.past_guesses:
                continue

            buckets: dict[int, int] = {}
            worst_case = 0
            pruned = False

            for secret in eval_secrets:
                score = _fast_score_int(secret, candidate, nc)
                count = buckets.get(score, 0) + 1
                buckets[score] = count
                if count > worst_case:
                    worst_case = count
                    if worst_case > best_worst_case:
                        pruned = True
                        break

            if pruned:
                continue

            is_possible = candidate in possible_set
            if worst_case < best_worst_case or (
                worst_case == best_worst_case and is_possible and not best_is_possible
            ):
                best_worst_case = worst_case
                best_guess = candidate
                best_is_possible = is_possible

        return best_guess
