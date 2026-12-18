"""Twin World / God Mode sandbox: full isolation, playable preview, apply to Cozmo."""
import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("COZMO_SIM_AUDIO", "0")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from companion import user_profile as up  # noqa: E402
from companion.config import Config  # noqa: E402
from companion.house import House  # noqa: E402
from companion.server import create_app  # noqa: E402
from companion.settings import load_settings  # noqa: E402
from companion.soul import load_soul  # noqa: E402


def make_config(root: Path, sim: bool = True) -> Config:
    (root / "photos").mkdir(parents=True, exist_ok=True)
    (root / "recordings").mkdir(parents=True, exist_ok=True)
    cfg = Config()
    cfg.host = "127.0.0.1"
    cfg.port = 0
    cfg.language = cfg.lang = "es"
    cfg.photos_dir = root / "photos"
    cfg.recordings_dir = root / "recordings"
    cfg.data_dir = root / "data"
    cfg.vosk_model = None
    cfg.ollama_url = "http://127.0.0.1:9"
    cfg.sim_mode = sim
    return cfg


class TestSandboxWorld(unittest.TestCase):
    def test_force_build_next_builds_following_personality_order(self):
        order = up.INTEREST_ORDERS["gaming"]
        h = House(None, order=order)
        r1 = h.force_build_next("God mode")
        self.assertEqual(r1["built"]["id"], "door")
        r2 = h.force_build_next("God mode")
        self.assertEqual(r2["built"]["id"], "cubes")
        self.assertEqual(h.built_ids(), ["door", "cubes"])
        self.assertEqual(h.state["progress"], 0)
        self.assertEqual(h.state["level"], 2)
        self.assertEqual(h.public("es")["next"]["id"], "teen")
        full = House({"built": list(up.CANONICAL_ORDER)})
        r = full.force_build_next()
        self.assertTrue(r.get("complete"))
        self.assertIsNone(r["built"])

    def test_god_mode_plays_in_isolated_world_and_discard_erases_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root, sim=True))
            hub = app.state.hub
            try:
                # Outside a twin session God Mode refuses to touch canonical data.
                asyncio.run(hub._handle_sandbox_action({"cmd": "god_house"}))
                self.assertEqual(hub.house.state["level"], 0)
                self.assertFalse((root / "data" / "user_personality.json").exists())
                self.assertFalse((root / "data" / "twin_soul.json").exists())

                self.assertTrue(hub._begin_twin_session())
                base = hub.status()["sandbox"]
                self.assertTrue(base["active"])
                self.assertFalse(base["changed"])
                self.assertEqual(base["changes"], {})

                hub._update_settings({"user_personality": {
                    "style": "sarcastic", "interest": "gaming", "banter": "banter",
                    "quiz_done": True,
                }})
                asyncio.run(hub._handle_sandbox_action({"cmd": "god_house"}))
                self.assertEqual(hub.house.built_ids(), ["door"])
                self.assertEqual(hub.soul.state["xp"], 12)
                asyncio.run(hub._handle_sandbox_action({"cmd": "god_soul"}))
                self.assertEqual(hub.soul.state["xp"], 32)
                self.assertEqual(hub.soul.stage_id(), "sassy")
                self.assertEqual(hub.house.public("es")["tier"], "sassy")
                sb = hub.status()["sandbox"]
                self.assertTrue(sb["changed"])
                self.assertEqual(sb["changes"].get("house_level"), 1)
                self.assertGreaterEqual(sb["changes"].get("soul_xp", 0), 32)
                self.assertTrue(sb["changes"].get("profile"))
                # Canonical world is untouched while playing.
                self.assertFalse(up.has_info(up.load_profile(root / "data")))
                self.assertEqual(load_soul(root / "data")["xp"], 0)
                self.assertIsNone(load_settings(root / "data").get("house"))
                # Sandbox copies exist in data/twin/.
                self.assertTrue((root / "data" / "twin" / up.PROFILE_FILENAME).exists())
                self.assertTrue((root / "data" / "twin" / "twin_soul.json").exists())

                # Discard restores canonical profile/soul/house/tier.
                self.assertTrue(hub._discard_twin_session_sync())
                self.assertEqual(hub.house.state["level"], 0)
                self.assertFalse(up.has_info(hub.user_profile))
                self.assertEqual(hub.soul.state["xp"], 0)
                self.assertEqual(hub.house.public("es")["tier"], "rookie")
                self.assertFalse((root / "data" / "twin" / up.PROFILE_FILENAME).exists())
                self.assertFalse((root / "data" / "twin" / "twin_soul.json").exists())
                self.assertFalse(hub.status()["sandbox"]["active"])
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

    def test_accept_commits_whole_world_and_hardware_inherits_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = create_app(make_config(root, sim=True))
            hub = app.state.hub
            try:
                self.assertTrue(hub._begin_twin_session())
                hub._update_settings({"user_personality": {
                    "style": "sarcastic", "interest": "gaming", "banter": "banter",
                    "quiz_done": True,
                }})
                asyncio.run(hub._handle_sandbox_action({"cmd": "god_house"}))
                asyncio.run(hub._handle_sandbox_action({"cmd": "god_house"}))
                self.assertEqual(hub.house.built_ids(), ["door", "cubes"])
                hub.memory.add("user", "sandbox memory", lang="es")
                hub._save_settings(house=hub.house.to_dict())
                self.assertFalse((root / "data" / "user_personality.json").exists())
                self.assertFalse((root / "data" / "twin_soul.json").exists())
                self.assertNotIn("sandbox memory", str(load_settings(root / "data")))

                self.assertTrue(asyncio.run(hub._accept_twin_session()))
                self.assertTrue((root / "data" / "user_personality.json").exists())
                self.assertEqual(up.load_profile(root / "data")["interest"], "gaming")
                saved_soul = load_soul(root / "data")
                self.assertEqual(saved_soul["acquired"], ["door", "cubes"])
                self.assertTrue(saved_soul["pending_hardware"])
                self.assertEqual(load_settings(root / "data")["house"]["level"], 2)
                msgs = hub.memory.recent(10, kinds=("user",))
                self.assertTrue(any("sandbox memory" in m["text"] for m in msgs))
                self.assertFalse((root / "data" / "twin" / up.PROFILE_FILENAME).exists())
                self.assertFalse((root / "data" / "twin" / "twin_soul.json").exists())
                self.assertTrue(hub.status()["sandbox"]["accepted"])
                self.assertFalse(hub.status()["sandbox"]["active"])
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()

            # Physical Cozmo boots from canonical data: same world + announcement.
            app2 = create_app(make_config(root, sim=False))
            hub2 = app2.state.hub
            try:
                self.assertEqual(hub2.house.public("es")["level"], 2)
                self.assertEqual(hub2.house.built_ids(), ["door", "cubes"])
                self.assertEqual(hub2.house.public("es")["order"][:3], ["door", "cubes", "teen"])
                self.assertEqual(hub2.user_profile["interest"], "gaming")
                self.assertEqual(hub2.soul.stage_id(), "sassy")
                sent = []

                async def fake_bcast(msg):
                    sent.append(msg)

                orig = hub2.broadcast
                hub2.broadcast = fake_bcast
                try:
                    self.assertTrue(asyncio.run(hub2._sync_twin_soul_hardware()))
                finally:
                    hub2.broadcast = orig
                line = [m["text"] for m in sent if m.get("type") == "chat"][-1]
                self.assertIn("Power Cubes", line)
                self.assertIn("videojuegos", line.lower())
                self.assertIn("2/8", line)
            finally:
                hub2._close_memories()
                hub2.pet.stop()
                hub2.robot.shutdown()

    def test_sandbox_ui_exposes_god_mode_card(self):
        from fastapi.testclient import TestClient

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app(make_config(Path(tmp), sim=True))
            hub = app.state.hub
            try:
                client = TestClient(app)
                html = client.get("/").text
                for needle in (
                    'id="card-sandbox"', 'id="btn-sandbox-accept"', 'id="btn-sandbox-discard"',
                    'id="btn-sandbox-god-house"', 'id="btn-sandbox-god-soul"',
                    'id="btn-sandbox-quiz"', 'id="btn-sandbox-new"', 'id="btn-sandbox-hardware"',
                ):
                    self.assertIn(needle, html)
                js = client.get("/static/app.js").text
                for needle in (
                    "renderSandbox", "initSandbox", "Mundo Twin", "sandbox_god_house",
                    "sandbox_god_soul", 'action: "sandbox"', 'action: "twin_session"',
                    "twin-sandbox", "sandbox_summary",
                ):
                    self.assertIn(needle, js)
                css = client.get("/static/style.css").text
                self.assertIn(".sandbox-card", css)
                self.assertIn("body.twin-sandbox", css)

                # Compact workspace: 3 accessible tabs (Cozmo, Jugar, Casa), a
                # folded "Recuerdos" details in Casa and settings hidden behind
                # a header gear dialog, so the SPA stays uncluttered.
                self.assertIn('id="workspace-tabs"', html)
                self.assertIn('role="tablist"', html)
                self.assertEqual(html.count('role="tab"'), 3)
                self.assertEqual(html.count('role="tabpanel"'), 3)
                for tab in ("cozmo", "jugar", "casa"):
                    self.assertIn(f'id="tab-{tab}"', html)
                    self.assertIn(f'id="panel-{tab}"', html)
                for old in ('id="tab-memoria"', 'id="tab-ajustes"',
                            'id="panel-memoria"', 'id="panel-ajustes"'):
                    self.assertNotIn(old, html)
                self.assertIn('data-i18n="tab_house">Casa</span>', html)
                self.assertIn('aria-controls="panel-casa"', html)
                # Each card lives in its logical workspace panel or dialog.
                panels = {}
                for tab in ("cozmo", "jugar", "casa"):
                    start = html.index(f'id="panel-{tab}"')
                    end = html.find('class="tab-panel"', start)
                    if end == -1:
                        end = html.find("</main>", start)
                    panels[tab] = html[start:end]
                self.assertIn('id="card-chat"', panels["cozmo"])
                self.assertIn('id="card-friendship"', panels["cozmo"])
                self.assertIn('id="card-movement"', panels["jugar"])
                self.assertIn('class="card camera-card"', panels["jugar"])
                self.assertIn('id="card-sandbox"', panels["casa"])
                self.assertIn('id="card-house"', panels["casa"])
                self.assertIn('id="twin-quickbar"', html)
                # Memories are folded inside Casa as a native <details>.
                start_mem = panels["casa"].index('id="card-memories"')
                self.assertIn('<details class="card memories-card" id="card-memories">', panels["casa"])
                self.assertIn('<summary class="memories-summary">', panels["casa"])
                self.assertIn('<div class="memory-grid" id="memory-grid">', panels["casa"])
                memories = panels["casa"][start_mem:]
                self.assertIn('id="card-pet-activity"', memories)
                self.assertIn('id="card-rag-memory"', memories)
                self.assertIn('class="card photo-card"', memories)
                self.assertIn('class="card diary-card"', memories)
                # Settings + Log live in a modal dialog after </main>.
                self.assertNotIn('id="card-adv-settings"', panels["casa"])
                after_main = html.split("</main>", 1)[1]
                settings_start = after_main.index('id="settings-overlay"')
                settings_end = after_main.index('class="wizard-overlay"')
                settings_modal = after_main[settings_start:settings_end]
                self.assertIn('role="dialog" aria-modal="true" aria-labelledby="settings-title"', settings_modal)
                self.assertIn('id="card-adv-settings"', settings_modal)
                self.assertIn('class="card log-card"', settings_modal)
                self.assertIn('id="btn-settings-close"', settings_modal)
                # Header carries the gear + single ? help toggle; modes fold away.
                self.assertIn('id="btn-settings"', html)
                self.assertIn('id="btn-help-mode"', html)
                self.assertIn('id="modes-compact"', html)
                for needle in ("WORKSPACE_TABS", "const WORKSPACE_TABS = [\"cozmo\", \"jugar\", \"casa\"]",
                               "activateWorkspaceTab", "initTabs", "ArrowRight", "ArrowLeft",
                               "role=tab", "cozmo_workspace_tab", "hashchange", "window.activateTab",
                               "wzTourSavedTab", "wzTourDetails", 'closest(".tab-panel")',
                               "legacyWorkspacePanel", "openMemories", "openSettings",
                               "settings-open", "helpModeOn", "applyHelpMode",
                               "twin_quick_status", "btn-twin-quick-accept",
                               "btn-twin-quick-discard", "btn-twin-quick-casa"):
                    self.assertIn(needle, js)
                self.assertNotIn("workspaceAutoSwitchedTwin", js)
                self.assertIn(".tabbar", css)
                self.assertIn(".tab-panel[hidden]", css)
                self.assertIn("grid-template-columns: repeat(3, minmax(0, 1fr))", css)
                self.assertIn(".memories-card", css)
                self.assertIn(".settings-overlay", css)
                self.assertIn(".modes-compact", css)
                self.assertIn(".twin-quickbar", css)
                self.assertIn("body.simple-mode .dev-link", css)
                # Accessibility audit walks all 3 tabs, memories, settings and help.
                audit_py = (Path(__file__).resolve().parents[1] / "tools" / "a11y_audit.py").read_text(encoding="utf-8")
                self.assertIn('for tab in ("cozmo", "jugar", "casa")', audit_py)
                self.assertIn("card-memories", audit_py)
                self.assertIn("btn-settings", audit_py)
                self.assertIn("btn-help-mode", audit_py)
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
