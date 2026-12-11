"""Emotion state + profanity-tier detector tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.emotions import EmotionState, profanity_severity  # noqa: E402


class TestProfanityTiers(unittest.TestCase):
    def test_clean_text_is_zero(self):
        self.assertEqual(profanity_severity(""), 0)
        self.assertEqual(profanity_severity("hola amigo, qué tal"), 0)

    def test_mild_insult_is_one(self):
        self.assertEqual(profanity_severity("eres un tonto"), 1)
        self.assertEqual(profanity_severity("idiotas"), 1)

    def test_strong_swear_is_two(self):
        self.assertEqual(profanity_severity("carajo"), 2)
        self.assertEqual(profanity_severity("vaya mierda"), 2)

    def test_severe_is_three(self):
        self.assertEqual(profanity_severity("hijo de puta"), 3)
        self.assertEqual(profanity_severity("motherfucker"), 3)
        self.assertEqual(profanity_severity("son of a bitch"), 3)

    def test_no_false_positive_on_near_words(self):
        # Fuzzy layer is deliberately conservative: pasta != basta, etc.
        self.assertEqual(profanity_severity("pasta y perro"), 0)


class TestEmotionState(unittest.TestCase):
    def test_change_fires_callback_once(self):
        events = []
        state = EmotionState(
            initial="curious", on_change=lambda new, old: events.append((new, old))
        )
        self.assertTrue(state.set("happy", reason="test"))
        self.assertEqual(state.get(), "happy")
        self.assertEqual(events, [("happy", "curious")])
        # Setting the same emotion again does not re-fire without force.
        state.set("happy", reason="again")
        self.assertEqual(len(events), 1)

    def test_unknown_emotion_rejected_and_bad_initial_falls_back(self):
        state = EmotionState(initial="nope")
        self.assertEqual(state.get(), "curious")
        self.assertFalse(state.set("nope"))
        self.assertEqual(state.get(), "curious")


if __name__ == "__main__":
    unittest.main()
