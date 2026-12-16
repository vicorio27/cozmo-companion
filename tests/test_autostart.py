"""Regression checks for the BrainBets-style Windows autostart scripts."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"


class TestAutostartScripts(unittest.TestCase):
    def test_scripts_exist(self):
        for name in (
            "install_autostart.ps1",
            "start_all.ps1",
            "run_service.ps1",
            "stop_all.ps1",
        ):
            path = SCRIPTS / name
            self.assertTrue(path.is_file(), f"missing {name}")
            self.assertGreater(path.stat().st_size, 200)

    def test_task_registration_and_supervisor(self):
        install = (SCRIPTS / "install_autostart.ps1").read_text(encoding="utf-8")
        service = (SCRIPTS / "run_service.ps1").read_text(encoding="utf-8")
        start = (SCRIPTS / "start_all.ps1").read_text(encoding="utf-8")
        stop = (SCRIPTS / "stop_all.ps1").read_text(encoding="utf-8")

        self.assertIn("CozmoCompanion-Startup", install)
        self.assertIn("New-ScheduledTaskTrigger -AtLogOn", install)
        self.assertIn("run_service.ps1", install)
        self.assertIn("Startup", install)  # fallback shortcut
        self.assertIn("run.py", service)
        self.assertIn("--no-browser", service)
        self.assertIn("COZMO_DUAL_LISTEN", service)
        self.assertIn("WaitForExit", service)  # auto-restart loop
        self.assertIn('"app"\\s*:\\s*"cozmo-companion"', start)
        self.assertIn("run_service.ps1", start)
        self.assertIn("8010", start)
        self.assertIn("taskkill.exe", stop)
        self.assertIn("cozmo.stop", stop)


if __name__ == "__main__":
    unittest.main()
