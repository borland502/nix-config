"""The optional browser discovery path should never attach to a personal session."""

import asyncio
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "ai-tools/skills/web-playwright-cli/scripts/discover.py"
)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location("discover", SCRIPT)
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)

    def test_declines_credentials_and_non_web_urls(self):
        for value in (
            "file:///tmp/index",
            "https://user:pw@example.org/",
            "https://example.org/?private=1",
            "https://example.org/#fragment",
            "https:///missing",
            "data:text/html,Hello",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.module.validate_url(value)

    def test_uses_fresh_browser_and_stops_on_probe_failure(self):
        browser = AsyncMock()
        browser.start.return_value = {"BU_NAME": "fixture", "BH_OWNER": "test"}
        factory = Mock(return_value=browser)
        with (
            patch.object(
                self.module, "inspect_page", side_effect=RuntimeError("probe failed")
            ),
            self.assertRaisesRegex(RuntimeError, "probe failed"),
        ):
            asyncio.run(self.module.discover("https://example.org/", factory))
        factory.assert_called_once_with("chromium", headless=True)
        browser.stop.assert_awaited_once()

    def test_missing_session_does_not_fall_back_to_default(self):
        browser = AsyncMock()
        browser.start.return_value = {}
        with (
            patch.object(self.module, "inspect_page") as probe,
            self.assertRaises(RuntimeError),
        ):
            asyncio.run(
                self.module.discover(
                    "http://localhost:8000/", Mock(return_value=browser)
                )
            )
        probe.assert_not_called()
        browser.stop.assert_awaited_once()
