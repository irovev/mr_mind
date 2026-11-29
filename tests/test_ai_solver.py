"""Unit tests for the Mr. Mind AI solver across all difficulty levels."""

from __future__ import annotations

import random
import unittest

from mr_mind.ai_solver import AISolver
from mr_mind.constants import Difficulty
from mr_mind.engine import Code, evaluate_guess


class TestAISolver(unittest.TestCase):
    def _solve_secret(
        self,
        secret: Code,
        difficulty: Difficulty,
        allow_duplicates: bool = True,
        seed: int = 123,
    ) -> int:
        solver = AISolver(
            difficulty=difficulty,
            allow_duplicates=allow_duplicates,
            rng=random.Random(seed),
        )
        for turn in range(1, 13):
            guess = solver.choose_next_guess()
            fb = evaluate_guess(secret, guess)
            solver.record_feedback(guess, fb)
            # True secret must never be eliminated from consistent candidates
            self.assertIn(secret, solver.possible_codes)
            if fb.is_solved():
                return turn
        self.fail(f"Solver ({difficulty}) failed to crack {secret} within 12 turns.")

    def test_hard_minimax_cracks_ten_color_codes_within_ten_turns(self) -> None:
        test_secrets: list[Code] = [
            (0, 0, 0, 0),
            (9, 9, 9, 9),
            (9, 8, 7, 6),
            (3, 7, 5, 9),
            (2, 8, 2, 8),
            (1, 4, 6, 0),
        ]
        for secret in test_secrets:
            turns = self._solve_secret(secret, Difficulty.HARD, allow_duplicates=True)
            self.assertLessEqual(
                turns, 8, f"Hard minimax took {turns} turns on {secret} (expected <= 8)."
            )

    def test_hard_minimax_no_duplicates(self) -> None:
        for secret in ((9, 8, 7, 6), (2, 0, 9, 1), (4, 7, 3, 0)):
            turns = self._solve_secret(secret, Difficulty.HARD, allow_duplicates=False)
            self.assertLessEqual(turns, 8)

    def test_hard_opening_guess_is_varied_and_valid(self) -> None:
        unique_openings = {
            AISolver(
                difficulty=Difficulty.HARD,
                allow_duplicates=False,
                rng=random.Random(seed),
            ).choose_next_guess()
            for seed in range(20)
        }
        self.assertGreater(len(unique_openings), 1)
        for guess in unique_openings:
            self.assertEqual(len(set(guess)), len(guess))

        dup_openings = {
            AISolver(
                difficulty=Difficulty.HARD,
                allow_duplicates=True,
                rng=random.Random(seed),
            ).choose_next_guess()
            for seed in range(20)
        }
        self.assertGreater(len(dup_openings), 1)
        for guess in dup_openings:
            self.assertEqual(len(set(guess)), 2)

    def test_medium_and_easy_solvers_succeed(self) -> None:
        for diff in (Difficulty.MEDIUM, Difficulty.EASY):
            turns = self._solve_secret((4, 2, 9, 2), diff, allow_duplicates=True, seed=7)
            self.assertLessEqual(turns, 10)
            turns_unique = self._solve_secret((9, 2, 0, 7), diff, allow_duplicates=False, seed=9)
            self.assertLessEqual(turns_unique, 10)


if __name__ == "__main__":
    unittest.main()
