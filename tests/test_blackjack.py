"""Blackjack game logic, real-card vision helpers and UI/accessibility checks."""
import asyncio
import io
import json
import random
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw, ImageFont

from companion import card_vision
from companion.blackjack import (
    CHALLENGE_IDS,
    BlackjackGame,
    card_value,
    hand_value,
    normalize_rank,
)
from companion.commands import parse
from companion.config import Config
from companion.memory import Memory
from companion.server import create_app


def C(rank, suit="S"):
    return {"rank": rank, "suit": suit}


def rig_deck(game: BlackjackGame, player_cards, dealer_cards, extra=None):
    """Make the next draws: player cards, dealer cards, then extras."""
    order = list(player_cards) + list(dealer_cards) + list(extra or [])
    # _draw() pops from the end, so put the draw order reversed.
    game._fresh_deck = lambda: list(reversed(order))


class TestBlackjackRules(unittest.TestCase):
    def test_values_and_ranks(self):
        self.assertEqual(card_value("A"), 11)
        self.assertEqual(card_value("K"), 10)
        self.assertEqual(card_value("7"), 7)
        self.assertEqual(hand_value([C("A"), C("K")])[0], 21)
        self.assertEqual(hand_value([C("A"), C("9"), C("A")])[0], 21)
        self.assertTrue(hand_value([C("A"), C("9"), C("A")])[1])  # soft
        self.assertTrue(hand_value([C("K"), C("Q"), C("5")])[2])  # bust
        self.assertEqual(normalize_rank("as"), "A")
        self.assertEqual(normalize_rank("jack"), "J")
        self.assertEqual(normalize_rank("10"), "10")
        self.assertIsNone(normalize_rank("banana"))

    def test_natural_blackjack_and_stats(self):
        g = BlackjackGame(rng=random.Random(1))
        rig_deck(g, [C("A", "S"), C("K", "H")], [C("9", "D"), C("7", "C")])
        st = g.new_round(lang="es")
        self.assertEqual(st["phase"], "done")
        self.assertEqual(st["result"], "blackjack")
        self.assertFalse(st["dealer_hidden"])
        self.assertEqual(st["chips"], 115)
        self.assertTrue(st["challenges"]["blackjack"])
        self.assertTrue(st["challenges"]["first_hand"])
        self.assertIn("blackjack", g.message.lower())

    def test_hit_bust_and_stand_win(self):
        g = BlackjackGame()
        rig_deck(g, [C("10"), C("6")], [C("9"), C("7")], [C("9")])
        g.new_round(lang="es")
        self.assertEqual(g.phase, "player")
        st = g.hit(lang="es")
        self.assertEqual(st["phase"], "done")
        self.assertEqual(st["result"], "lose")
        self.assertEqual(st["stats"]["losses"], 1)

        g2 = BlackjackGame()
        rig_deck(g2, [C("10"), C("9")], [C("10"), C("7")])
        g2.new_round(lang="es")  # player 19, dealer 17
        st2 = g2.stand(lang="es")
        self.assertEqual(st2["result"], "win")
        self.assertEqual(st2["dealer_total"], 17)
        self.assertEqual(st2["chips"], 110)
        self.assertEqual(st2["stats"]["wins"], 1)

    def test_choose_best_card_safe_and_all_bust(self):
        g = BlackjackGame()
        # player 10+5=15, dealer 10+7=17; choosing 6 makes 21 -> auto stand & win
        rig_deck(g, [C("10"), C("5")], [C("10"), C("7")])
        g.new_round(lang="es")
        st = g.choose_best([C("10"), C("6"), C("2")], lang="es")
        self.assertEqual(st["last_choice"]["chosen"]["rank"], "6")
        self.assertEqual(st["player_total"], 21)
        self.assertEqual(st["result"], "win")
        self.assertTrue(st["challenges"]["smart_choice"])
        self.assertIn("Elijo", g.message)

        g2 = BlackjackGame()
        rig_deck(g2, [C("10"), C("8")], [C("10"), C("7")])
        g2.new_round(lang="es")  # 18: any 5/9 busts
        st2 = g2.choose_best([C("5"), C("9")], lang="es")
        self.assertEqual(len(st2["player"]), 2)  # did not add a busting card
        self.assertTrue(st2["last_choice"]["bust"])
        self.assertEqual(st2["phase"], "player")
        self.assertTrue(st2["challenges"]["smart_choice"])
        self.assertIn("cualquiera te pasa", g2.message)

    def test_real_scanned_cards_round_and_challenges(self):
        g = BlackjackGame()
        rig_deck(g, [], [C("10"), C("7")])
        g.new_round(player_cards=[C("A"), C("9")], lang="es", from_scan=True)
        self.assertEqual(g.phase, "player")
        self.assertEqual(g.player[0]["rank"], "A")
        self.assertEqual(hand_value(g.player)[0], 20)
        st = g.stand(lang="es")
        self.assertEqual(st["result"], "win")
        self.assertTrue(st["challenges"]["real_cards"])
        self.assertTrue(st["challenges"]["first_hand"])

    def test_choose_best_starts_round_if_idle(self):
        g = BlackjackGame()
        rig_deck(g, [C("10"), C("6")], [C("10"), C("7")], [C("5")])
        st = g.choose_best([C("5")], lang="es")
        self.assertEqual(st["last_choice"]["chosen"]["rank"], "5")
        self.assertEqual(st["player_total"], 21)
        self.assertEqual(st["phase"], "done")
        self.assertEqual(st["result"], "win")

    def test_stats_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem = Memory(Path(tmp) / "m.db")
            try:
                g = BlackjackGame()
                g.load_stats({
                    "chips": 140, "wins": 4, "losses": 1, "streak": 2,
                    "challenges": {"first_hand": True, "blackjack": True},
                })
                mem.save_game_state("blackjack", g.to_save())
                loaded = BlackjackGame(stats=mem.get_game_state("blackjack"))
                self.assertEqual(loaded.chips, 140)
                self.assertEqual(int(loaded.stats["wins"]), 4)
                self.assertTrue(loaded.stats["challenges"]["first_hand"])
                self.assertTrue(loaded.stats["challenges"]["blackjack"])
                self.assertFalse(loaded.stats["challenges"]["streak3"])
                mem.clear()
                self.assertEqual(mem.get_game_state("blackjack"), {})
            finally:
                mem.close()


class TestCardVision(unittest.TestCase):
    def _cards_jpeg(self):
        img = Image.new("RGB", (640, 480), (35, 80, 50))
        d = ImageDraw.Draw(img)
        try:
            font_big = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 64)
        except Exception:
            font_big = ImageFont.load_default()
        for i, (rank, color) in enumerate((("A", (20, 20, 20)), ("7", (220, 30, 30)), ("10", (220, 30, 30)))):
            x0, y0 = 50 + i * 190, 90
            d.rounded_rectangle((x0, y0, x0 + 160, y0 + 270), radius=14,
                                fill=(245, 245, 240), outline=(20, 20, 20), width=4)
            d.text((x0 + 18, y0 + 12), rank, fill=color, font=font_big)
            d.text((x0 + 52, y0 + 120), rank, fill=color, font=font_big)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=90)
        return buf.getvalue()

    def test_detect_and_read_cards_with_mocked_vision(self):
        jpeg = self._cards_jpeg()
        boxes, img = card_vision.detect_card_boxes(jpeg)
        self.assertGreaterEqual(len(boxes), 3)
        self.assertEqual(img.shape[:2], (480, 640))
        ranks = ["A", "7", "10"]
        with mock.patch.object(card_vision, "read_card_rank_from_crop",
                               side_effect=lambda *a, **k: {"rank": ranks.pop(0), "suit": "S"}):
            res = card_vision.read_cards_from_jpeg(jpeg, model="fake", timeout=1)
        self.assertIsNone(res["error"])
        self.assertEqual([c["rank"] for c in res["cards"][:3]], ["A", "7", "10"])
        self.assertTrue(res["annotated_jpeg"])
        self.assertTrue(res["annotated_jpeg"].startswith(b"\xff\xd8"))

    def test_parse_vision_json(self):
        self.assertEqual(card_vision._parse_card_json('```json\n{"rank":"A","suit":"S"}\n```'),
                         {"rank": "A", "suit": "S"})
        self.assertEqual(card_vision._parse_card_json("I think it is the 10 of hearts"),
                         {"rank": "10", "suit": ""})
        self.assertIsNone(card_vision._parse_card_json("no card"))
        self.assertEqual(
            [c["rank"] for c in card_vision._parse_card_list('[{"rank":"7","suit":"H"},{"rank":"Q","suit":"D"}]')],
            ["7", "Q"],
        )


class TestBlackjackCommandsAndUI(unittest.TestCase):
    def test_commands_parse(self):
        self.assertEqual(parse("jugar al blackjack").action, "blackjack_new")
        self.assertEqual(parse("cozmo, pido carta").action, "blackjack_hit")
        self.assertEqual(parse("me planto").action, "blackjack_stand")
        self.assertEqual(parse("escanea las cartas").action, "blackjack_scan")

    def test_accessibility_and_blackjack_ui_markup(self):
        from fastapi.testclient import TestClient
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photos").mkdir()
            (root / "recordings").mkdir()
            cfg = Config()
            cfg.photos_dir, cfg.recordings_dir, cfg.data_dir = root / "photos", root / "recordings", root / "data"
            cfg.vosk_model = None
            cfg.ollama_url = ""
            app = create_app(cfg)
            hub = app.state.hub
            try:
                client = TestClient(app)
                html = client.get("/").text
                self.assertIn('class="skip-link"', html)
                self.assertIn('id="main-content"', html)
                self.assertIn('id="blackjack-overlay"', html)
                self.assertIn('id="bj-scan"', html)
                self.assertIn('id="friend-challenges"', html)
                self.assertIn('aria-modal="true"', html)
                js = client.get("/static/app.js").text
                self.assertIn("function openBlackjack", js)
                self.assertIn('set("friend-challenges"', js)
                self.assertIn("function trapModalFocus", js)
                self.assertIn("prefers-reduced-motion", js)
                self.assertIn("action: \"blackjack\"", js)
                css = client.get("/static/style.css").text
                self.assertIn(".skip-link", css)
                self.assertIn(":focus-visible", css)
                self.assertIn("prefers-reduced-motion", css)
                self.assertIn(".bj-overlay", css)
                # Status exposes the blackjack table state.
                self.assertIn("blackjack", hub.status())
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_server_blackjack_actions_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "photos").mkdir()
            (root / "recordings").mkdir()
            cfg = Config()
            cfg.photos_dir, cfg.recordings_dir, cfg.data_dir = root / "photos", root / "recordings", root / "data"
            cfg.vosk_model = None
            cfg.ollama_url = "http://127.0.0.1:9"
            hub = create_app(cfg).state.hub
            try:
                # Force a deterministic hand: player 20, dealer 17.
                hub.blackjack._fresh_deck = lambda: list(reversed([
                    C("A"), C("9"), C("10"), C("7"),
                ]))
                asyncio.run(hub._handle_blackjack({"cmd": "new"}))
                st = hub.status()["blackjack"]
                self.assertEqual(st["phase"], "player")
                self.assertEqual(st["player_total"], 20)
                asyncio.run(hub._handle_blackjack({"cmd": "stand"}))
                st = hub.status()["blackjack"]
                self.assertEqual(st["result"], "win")
                self.assertEqual(st["chips"], 110)
                self.assertEqual(st["stats"]["wins"], 1)
                # Persisted in memory game_stats for future sessions.
                saved = hub.memory.get_game_state("blackjack")
                self.assertEqual(saved.get("wins"), 1)
                self.assertEqual(saved.get("chips"), 110)
                # Choose best with scanned-like cards.
                hub.blackjack._fresh_deck = lambda: list(reversed([
                    C("10"), C("5"), C("10"), C("7"),
                ]))
                asyncio.run(hub._handle_blackjack({"cmd": "new"}))
                asyncio.run(hub._handle_blackjack({
                    "cmd": "choose_best",
                    "cards": [{"rank": "6", "suit": "H"}, {"rank": "2", "suit": "S"}],
                }))
                st = hub.status()["blackjack"]
                self.assertEqual(st["last_choice"]["chosen"]["rank"], "6")
                self.assertTrue(st["challenges"]["smart_choice"])
                # Reset records.
                asyncio.run(hub._handle_blackjack({"cmd": "reset"}))
                st = hub.status()["blackjack"]
                self.assertEqual(st["chips"], 100)
                self.assertEqual(st["stats"]["wins"], 0)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
