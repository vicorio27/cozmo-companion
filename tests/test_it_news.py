"""IT news mode tests: parsing, RSS/Atom parser, ranking/format and server command."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from companion import news as news_mod
from companion.commands import Command, parse
from companion.config import Config
from companion.news import (
    fetch_it_news,
    format_news_briefing,
    parse_feed_xml,
)
from companion.server import create_app


RSS_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Test</title>
<item>
  <title>Nueva IA open source rompe récords - Diario Test</title>
  <link>https://example.com/ia</link>
  <source url="https://diariotest.com">Diario Test</source>
  <pubDate>Wed, 16 Dec 2026 10:00:00 GMT</pubDate>
</item>
<item>
  <title>Fallo crítico en biblioteca de cifrado</title>
  <link>https://example.com/crypto</link>
</item>
</channel></rss>
"""

ATOM_SAMPLE = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Atom Test</title>
  <entry>
    <title>Kernel 7.0 released</title>
    <link rel="alternate" href="https://example.org/kernel"/>
    <updated>2026-12-16T12:00:00Z</updated>
  </entry>
</feed>
"""


class TestNewsCommands(unittest.TestCase):
    def test_it_news_triggers(self):
        for text in (
            "noticias de tecnología",
            "cozmo, léeme las noticias de tecnología",
            "cuéntame las noticias de IT",
            "modo noticias IT",
            "tech news",
            "read me the tech news",
            "latest tech news",
            "what's new in tech",
        ):
            with self.subTest(text=text):
                cmd = parse(text)
                self.assertIsNotNone(cmd)
                self.assertEqual(cmd.action, "it_news")
        # Regular chat must not trigger the news mode.
        self.assertIsNone(parse("cuéntame algo interesante"))
        self.assertIsNone(parse("hola amigo"))


class TestNewsParsing(unittest.TestCase):
    def test_rss_and_atom_parsing(self):
        rss = parse_feed_xml(RSS_SAMPLE, "Feed RSS")
        self.assertEqual(len(rss), 2)
        # Google-News style " - Source" suffix stripped, source kept separately.
        self.assertEqual(rss[0]["title"], "Nueva IA open source rompe récords")
        self.assertEqual(rss[0]["source"], "Diario Test")
        self.assertEqual(rss[0]["link"], "https://example.com/ia")
        self.assertEqual(rss[1]["source"], "Feed RSS")
        atom = parse_feed_xml(ATOM_SAMPLE, "Atom Test")
        self.assertEqual(len(atom), 1)
        self.assertEqual(atom[0]["title"], "Kernel 7.0 released")
        self.assertEqual(atom[0]["link"], "https://example.org/kernel")

    def test_fetch_interleaves_dedupes_and_caches(self):
        news_mod._CACHE.clear()
        feeds = {
            "https://a.test/rss": [
                {"title": "A one", "source": "A", "link": "1"},
                {"title": "Shared story", "source": "A", "link": "2"},
                {"title": "A three", "source": "A", "link": "3"},
            ],
            "https://b.test/rss": [
                {"title": "B one", "source": "B", "link": "4"},
                {"title": "Shared story", "source": "B", "link": "5"},
                {"title": "B three", "source": "B", "link": "6"},
            ],
        }

        def fake_fetch(name, url, timeout):
            return [dict(it) for it in feeds[url]]

        with mock.patch.object(news_mod, "_fetch_one", side_effect=fake_fetch) as m:
            items = fetch_it_news(
                lang="es", feeds_override="A|https://a.test/rss,B|https://b.test/rss",
                count=4, timeout=1,
            )
            self.assertEqual([i["title"] for i in items],
                             ["A one", "B one", "Shared story", "A three"])
            self.assertEqual(m.call_count, 2)
            # Second call within TTL uses the cache (no new fetch).
            again = fetch_it_news(
                lang="es", feeds_override="A|https://a.test/rss,B|https://b.test/rss",
                count=4, timeout=1,
            )
            self.assertEqual([i["title"] for i in again],
                             ["A one", "B one", "Shared story", "A three"])
            self.assertEqual(m.call_count, 2)

    def test_format_briefing(self):
        items = [
            {"title": "Nueva IA", "source": "Xataka", "link": "https://x"},
            {"title": "Kernel 7.0", "source": "", "link": "https://y"},
        ]
        es = format_news_briefing(items, lang="es", acid=False)
        self.assertIn("Nueva IA (Xataka)", es)
        self.assertIn("2. Kernel 7.0.", es)
        self.assertIn("mundo IT", es)
        acid = format_news_briefing(items, lang="es", acid=True)
        self.assertIn("cabrón", acid)
        en = format_news_briefing(items, lang="en", acid=False)
        self.assertIn("IT world", en)
        self.assertIn("Nueva IA (Xataka)", en)


class TestNewsServer(unittest.TestCase):
    def _config(self, tmp: Path) -> Config:
        (tmp / "photos").mkdir(exist_ok=True)
        (tmp / "recordings").mkdir(exist_ok=True)
        config = Config()
        config.photos_dir = tmp / "photos"
        config.recordings_dir = tmp / "recordings"
        config.data_dir = tmp / "data"
        config.vosk_model = None
        config.ollama_url = ""
        config.lang = "es"
        return config

    def test_execute_command_it_news_and_offline_fallback(self):
        sample = [
            {"title": "Noticia importante de IA", "source": "Xataka", "link": "https://x"},
            {"title": "Fallo de seguridad grave", "source": "El País", "link": "https://y"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            hub = create_app(self._config(Path(tmp))).state.hub
            try:
                with mock.patch("companion.server.fetch_it_news", return_value=sample):
                    asyncio.run(hub.execute_command(Command("it_news", raw="noticias it")))
                last = hub.memory.recent(10, kinds=("cozmo",))[-1]
                self.assertIn("Noticia importante de IA", last["text"])
                self.assertIn("Fallo de seguridad grave", last["text"])

                # Typed chat route ("léeme las noticias de tecnología").
                with mock.patch("companion.server.fetch_it_news", return_value=sample) as m:
                    asyncio.run(hub.handle_chat("léeme las noticias de tecnología", speak=False))
                    m.assert_called_once()
                last = hub.memory.recent(10, kinds=("cozmo",))[-1]
                self.assertIn("Noticia importante de IA", last["text"])

                # Offline / all feeds fail -> friendly acid fallback.
                with mock.patch("companion.server.fetch_it_news", return_value=[]):
                    asyncio.run(hub.execute_command(Command("it_news", raw="tech news")))
                last = hub.memory.recent(10, kinds=("cozmo",))[-1]
                self.assertIn("No tengo internet", last["text"])
            finally:
                hub._close_memories()
                hub.pet.stop()
                hub.robot.shutdown()


if __name__ == "__main__":
    unittest.main()
