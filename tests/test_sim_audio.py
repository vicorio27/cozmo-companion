"""Animation sound effects for the twin: Wwise bank resolution + WEM decoding."""
import random
import tempfile
import unittest
import wave
from pathlib import Path

from companion import sim_audio
from companion import sim_animations as sa
from companion.sim_robot import SimRobot


class TestSimAudio(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        sim_audio.set_cache_dir(Path(self._tmp.name))

    def tearDown(self):
        sim_audio.set_cache_dir(None)
        self._tmp.cleanup()

    def test_vgmstream_binary_and_events_resolve(self):
        if not sim_audio.available():
            self.skipTest("pycozmo sound assets or vgmstream are not installed")
        ev = sim_audio.resolve_event(302804072)
        self.assertIsNotNone(ev)
        self.assertEqual(ev["name"], "Play__Robot_Sfx__Scrn_Happy")
        self.assertFalse(ev["stop"])
        self.assertGreaterEqual(len(ev["sfx"]), 2)
        bank = sim_audio._load_bank()
        self.assertIsNotNone(bank)
        files = {bank["sfx"][sid]["file_id"] for sid in ev["sfx"]}
        self.assertTrue(any(
            sim_audio._external_wem(bank, fid) is not None or fid in bank["embedded"]
            for fid in files
        ))
        stop = sim_audio.resolve_event(1804693497)
        self.assertIsNotNone(stop)
        self.assertTrue(stop["stop"])

    def test_wem_to_wav_and_enrich_clip(self):
        if not sim_audio.available():
            self.skipTest("pycozmo sound assets or vgmstream are not installed")
        # MS ADPCM SFX + Wwise Vorbis voice + embedded SFX
        for fid in (75505944, 557491, 593499256):
            path = sim_audio.get_wav_path(fid)
            self.assertIsNotNone(path, f"no WAV for file id {fid}")
            self.assertTrue(path.is_file())
            with wave.open(str(path)) as w:
                self.assertEqual(w.getnchannels(), 1)
                self.assertEqual(w.getsampwidth(), 2)
                self.assertGreater(w.getnframes(), 1000)
        clip = {
            "name": "anim_test_audio",
            "duration_ms": 1200,
            "audio_events": [
                {"t": 100, "ids": [302804072], "volume": 0.8},
                {"t": 200, "ids": [943980464], "volume": 1.0},
                {"t": 600, "ids": [1804693497], "volume": 1.0},
            ],
        }
        enriched = sim_audio.enrich_clip(clip, rng=random.Random(7))
        evs = enriched["audio_events"]
        self.assertTrue(evs)
        starts = [e for e in evs if not e.get("stop")]
        stops = [e for e in evs if e.get("stop")]
        self.assertGreaterEqual(len(starts), 2)
        self.assertTrue(stops)
        for e in starts:
            self.assertTrue(e["url"].startswith("/api/sim/audio/"))
            self.assertTrue(e["url"].endswith(".wav"))
            self.assertIn("loop", e)
            self.assertGreaterEqual(e["volume"], 0.0)
        # Loop_Play events are flagged for the web player.
        loop_clip = {
            "name": "anim_loop_test",
            "duration_ms": 1000,
            "audio_events": [{"t": 0, "ids": [2180021393], "volume": 1.0}],
        }
        looped = sim_audio.enrich_clip(loop_clip, rng=random.Random(1))
        self.assertTrue(looped["audio_events"])
        self.assertTrue(looped["audio_events"][0]["loop"])

    def test_real_clip_contains_audio_events_for_sim_robot(self):
        if not sa.has_animations() or not sim_audio.available():
            self.skipTest("pycozmo assets are not installed")
        events = []
        robot = SimRobot()
        robot.on_event = lambda name, value: events.append((name, value))
        try:
            clip = sa.get_clip("anim_reacttoblock_frustrated_01")
            self.assertTrue(clip["audio_events"])
            # Patch the clip duration to a short synthetic test clip with audio.
            short = {
                "name": "anim_audio_test",
                "duration_ms": 160,
                "source": "test",
                "head": [{"t": 0, "d": 80, "v": 20.0}],
                "lift": [],
                "body": [],
                "lights": [],
                "face_tracks": [],
                "face_frames": [],
                "audio_events": [{"t": 0, "ids": [302804072], "volume": 1.0}],
            }
            from unittest import mock

            with mock.patch("companion.sim_animations.get_clip", return_value=short):
                self.assertTrue(robot.play_anim("anim_audio_test"))
            payload = next(v for n, v in events if n == "sim_anim")
            audio_events = payload["clip"].get("audio_events") or []
            self.assertTrue(audio_events)
            self.assertTrue(any(e.get("url", "").startswith("/api/sim/audio/") for e in audio_events))
        finally:
            robot.shutdown()


if __name__ == "__main__":
    unittest.main()
