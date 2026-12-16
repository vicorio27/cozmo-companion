"""Parser tests: bilingual commands must keep working without a robot."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion.commands import is_camera_request, parse  # noqa: E402


class TestParse(unittest.TestCase):
    def test_forward_with_activation_and_number(self):
        cmd = parse("cozmo avanza 2")
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd.action, "forward")
        self.assertEqual(cmd.number, 2)

    def test_forward_with_word_number(self):
        cmd = parse("avanza dos")
        self.assertEqual((cmd.action, cmd.number), ("forward", 2))

    def test_dance_in_english(self):
        cmd = parse("cozmo, dance")
        self.assertEqual(cmd.action, "dance")

    def test_say_keeps_remainder_verbatim(self):
        cmd = parse("di hola mundo")
        self.assertEqual(cmd.action, "say")
        self.assertEqual(cmd.text, "hola mundo")

    def test_lights_color(self):
        cmd = parse("luces rojas")
        self.assertEqual(cmd.action, "lights")
        self.assertEqual(cmd.color, "red")

    def test_social_beats_plain_look(self):
        # Longest-trigger rule: "mira a la gente" is social, not plain look.
        cmd = parse("mira a la gente")
        self.assertEqual(cmd.action, "social")

    def test_learn_face_captures_name(self):
        cmd = parse("aprende mi cara como Alejo")
        self.assertEqual(cmd.action, "learn_face")
        self.assertEqual(cmd.text, "Alejo")

    def test_plain_chat_is_not_a_command(self):
        self.assertIsNone(parse("cuéntame algo interesante"))
        self.assertIsNone(parse(""))

    def test_mode_switches_parse(self):
        self.assertEqual(parse("modo conversación").action, "mode_conv_free")
        self.assertEqual(parse("modo palabra clave").action, "mode_conv_keyword")
        self.assertEqual(parse("modo mascota").action, "mode_pet_on")
        self.assertEqual(parse("modo búsqueda").action, "mode_google")
        self.assertEqual(parse("search mode").action, "mode_google")
        self.assertEqual(parse("modo juego").action, "mode_game")
        self.assertEqual(parse("wake mode").action, "mode_wake")


class TestCameraIntent(unittest.TestCase):
    def test_explicit_requests_wake_camera(self):
        self.assertTrue(is_camera_request("cozmo, mírame"))
        self.assertTrue(is_camera_request("turn your camera on"))
        cmd = parse("turn your camera on please")
        self.assertEqual(cmd.action, "camera_on")

    def test_random_words_never_wake_camera(self):
        self.assertFalse(is_camera_request("hola amigo"))
        self.assertFalse(is_camera_request("mira a la gente"))
        self.assertIsNone(parse("hola amigo"))


if __name__ == "__main__":
    unittest.main()
