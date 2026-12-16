"""Launcher tests: defaults, CLI parsing and occupied-port fallback.

Regression context: Docker/WSL on the dev machine listens on IPv6 ::1:8000,
so the default port is effectively busy for `localhost` users even though
an IPv4 bind to 127.0.0.1 would succeed. find_free_port must look at both.
"""
import os
import socket
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import run  # noqa: E402
from companion.config import Config  # noqa: E402


class TestConfigDefaults(unittest.TestCase):
    def test_defaults_without_env(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            cfg = Config()
        self.assertEqual(cfg.personality, "unleashed")
        self.assertEqual(cfg.port, 8000)
        self.assertEqual(cfg.host, "127.0.0.1")


class TestParseArgs(unittest.TestCase):
    def test_explicit_port_and_flags(self):
        args = run.parse_args(["--port", "8765", "--no-browser", "--lang", "en"])
        self.assertEqual(args.port, 8765)
        self.assertTrue(args.no_browser)
        self.assertEqual(args.lang, "en")

    def test_defaults_are_none_so_env_wins(self):
        args = run.parse_args([])
        self.assertIsNone(args.port)
        self.assertIsNone(args.host)
        self.assertFalse(args.sim)

    def test_sim_flag(self):
        args = run.parse_args(["--sim", "--no-browser"])
        self.assertTrue(args.sim)
        self.assertTrue(args.no_browser)


class TestFindFreePort(unittest.TestCase):
    def test_occupied_port_is_skipped(self):
        blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        blocker.bind(("127.0.0.1", 0))
        blocker.listen(1)
        port = blocker.getsockname()[1]
        try:
            self.assertFalse(run._port_free("127.0.0.1", port))
            chosen = run.find_free_port("127.0.0.1", port)
            self.assertIsNotNone(chosen)
            self.assertNotEqual(chosen, port)
            self.assertGreater(chosen, port)
        finally:
            blocker.close()

    def test_free_port_is_used_as_is(self):
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()
        self.assertTrue(run._port_free("127.0.0.1", port))
        self.assertEqual(run.find_free_port("127.0.0.1", port), port)


if __name__ == "__main__":
    unittest.main()
