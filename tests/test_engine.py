"""Unit tests for the Mr. Mind game engine and fair-rebuttal duel state machine."""

from __future__ import annotations

import random
import unittest

from mr_mind.engine import (
    DuelGame,
    DuelResult,
    Feedback,
    evaluate_guess,
    generate_secret,
    is_valid_code,
)


class TestEvaluateGuess(unittest.TestCase):
    def test_all_exact(self) -> None:
        self.assertEqual(evaluate_guess((0, 1, 2, 3), (0, 1, 2, 3)), Feedback(4, 0))

    def test_all_misplaced(self) -> None:
        self.assertEqual(evaluate_guess((0, 1, 2, 3), (3, 2, 1, 0)), Feedback(0, 4))

    def test_no_matches(self) -> None:
        self.assertEqual(evaluate_guess((0, 0, 1, 1), (2, 3, 4, 5)), Feedback(0, 0))

    def test_duplicates_not_double_counted(self) -> None:
        # Secret has one '0', guess has four '0's -> 1 exact, 0 misplaced
        self.assertEqual(evaluate_guess((0, 1, 2, 3), (0, 0, 0, 0)), Feedback(1, 0))
        # Secret has two '0's, guess has three '0's (one exact, two others) -> 1 exact, 1 misplaced
        self.assertEqual(evaluate_guess((0, 0, 1, 2), (0, 3, 0, 0)), Feedback(1, 1))
        # Mixed duplicates
        self.assertEqual(evaluate_guess((1, 1, 2, 2), (2, 1, 1, 2)), Feedback(2, 2))

    def test_mismatched_lengths_raises(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_guess((0, 1, 2), (0, 1, 2, 3))


class TestValidationAndGeneration(unittest.TestCase):
    def test_is_valid_code(self) -> None:
        self.assertTrue(is_valid_code((0, 0, 1, 9), allow_duplicates=True))
        self.assertFalse(is_valid_code((0, 0, 1, 9), allow_duplicates=False))
        self.assertTrue(is_valid_code((0, 1, 8, 9), allow_duplicates=False))
        self.assertFalse(is_valid_code((0, 1, 2, 10), allow_duplicates=True))
        self.assertFalse(is_valid_code((0, 1, 2), allow_duplicates=True))

    def test_generate_secret_respects_rules(self) -> None:
        rng = random.Random(42)
        for _ in range(30):
            unique = generate_secret(allow_duplicates=False, rng=rng)
            self.assertEqual(len(set(unique)), 4)
            dup_ok = generate_secret(allow_duplicates=True, rng=rng)
            self.assertTrue(is_valid_code(dup_ok, allow_duplicates=True))


class TestDuelGame(unittest.TestCase):
    def test_player_wins_after_ai_rebuttal_miss(self) -> None:
        game = DuelGame(player_secret=(0, 1, 2, 3), ai_secret=(5, 4, 3, 2))
        p_rec = game.submit_player_guess((5, 4, 3, 2))
        self.assertEqual(p_rec.feedback, Feedback(4, 0))
        # Fair rebuttal: game stays in progress until AI takes its round-1 turn
        self.assertFalse(game.is_over)
        self.assertTrue(game.awaiting_ai_turn)

        game.submit_ai_guess((0, 0, 0, 0))
        self.assertTrue(game.is_over)
        self.assertEqual(game.result, DuelResult.PLAYER_WIN)

    def test_simultaneous_solve_is_draw(self) -> None:
        game = DuelGame(player_secret=(0, 1, 2, 3), ai_secret=(5, 4, 3, 2))
        game.submit_player_guess((5, 4, 3, 2))
        game.submit_ai_guess((0, 1, 2, 3))
        self.assertEqual(game.result, DuelResult.DRAW)

    def test_ai_wins_when_player_misses(self) -> None:
        game = DuelGame(player_secret=(0, 1, 2, 3), ai_secret=(5, 4, 3, 2))
        game.submit_player_guess((0, 0, 0, 0))
        game.submit_ai_guess((0, 1, 2, 3))
        self.assertEqual(game.result, DuelResult.AI_WIN)

    def test_max_turns_draw(self) -> None:
        game = DuelGame(player_secret=(0, 1, 2, 3), ai_secret=(5, 4, 3, 2), max_turns=2)
        game.submit_player_guess((0, 0, 0, 0))
        game.submit_ai_guess((5, 5, 5, 5))
        self.assertEqual(game.result, DuelResult.IN_PROGRESS)
        game.submit_player_guess((1, 1, 1, 1))
        game.submit_ai_guess((4, 4, 4, 4))
        self.assertEqual(game.result, DuelResult.DRAW)

    def test_turn_order_enforced(self) -> None:
        game = DuelGame(player_secret=(0, 1, 2, 3), ai_secret=(5, 4, 3, 2))
        with self.assertRaises(RuntimeError):
            game.submit_ai_guess((0, 1, 2, 3))
        game.submit_player_guess((0, 0, 0, 0))
        with self.assertRaises(RuntimeError):
            game.submit_player_guess((1, 1, 1, 1))


if __name__ == "__main__":
    unittest.main()
