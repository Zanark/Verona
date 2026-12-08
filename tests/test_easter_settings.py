import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from verona import easter_settings as settings
from verona.manager import SessionManager
from verona.server import State


class EasterSettingsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, {"LOCALAPPDATA": directory.name})
        environment.start()
        self.addCleanup(environment.stop)

    def test_manager_saves_shared_policy_without_a_head(self):
        manager = SessionManager()
        self.assertEqual(manager.command({"action": "easter-eggs"}),
                         {"easterEggSettings": settings.DEFAULTS})
        value = {**settings.DEFAULTS, "headpat": False, "enabled": False}
        self.assertEqual(manager.command({"action": "easter-eggs", "settings": value}),
                         {"easterEggSettings": value})
        self.assertEqual(SessionManager().command({"action": "easter-eggs"})["easterEggSettings"], value)
        self.assertEqual(manager.children, {})
        self.assertIsNone(manager.voices)

    def test_startup_snapshot_requires_a_head_restart_to_enable(self):
        state = State(None, [])
        self.assertFalse(state.easter_egg_settings["enabled"])
        settings.save_settings({**settings.DEFAULTS, "enabled": True})
        self.assertFalse(state.easter_egg_settings["enabled"])
        self.assertTrue(State(None, []).easter_egg_settings["enabled"])
        settings.settings_path().write_text("broken", encoding="utf-8")
        failed = State(None, [])
        self.assertIsNone(failed.easter_egg_settings)
        self.assertIn("Interaction settings unavailable", failed.easter_egg_settings_error)

    def test_exact_boolean_fields_and_maintenance_guard(self):
        for value in (None, {}, {**settings.DEFAULTS, "extra": True},
                      {**settings.DEFAULTS, "sneeze": 1}, {**settings.DEFAULTS, "rainbow": "true"}):
            with self.assertRaises(ValueError):
                settings.save_settings(value)
        manager = SessionManager()
        with self.assertRaises(ValueError):
            manager.command({"action": "easter-eggs", "session": "Fixture"})
        with patch("verona.maintenance.ensure_available", side_effect=RuntimeError("Maintenance")):
            with self.assertRaisesRegex(RuntimeError, "Maintenance"):
                manager.command({"action": "easter-eggs", "settings": settings.DEFAULTS})
            self.assertEqual(manager.command({"action": "easter-eggs"})["easterEggSettings"], settings.DEFAULTS)
        self.assertFalse(settings.settings_path().exists())

    def test_corruption_oversize_and_read_failure_are_not_defaults(self):
        settings.save_settings(settings.DEFAULTS)
        path = settings.settings_path()
        for data in (b'{"enabled":true}', b"not-json", b" " * 4097):
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                settings.read_settings()
            self.assertEqual(path.read_bytes(), data)
        with patch.object(Path, "open", side_effect=PermissionError("fixture")):
            with self.assertRaises(PermissionError):
                settings.read_settings()

    def test_failed_atomic_replace_preserves_previous_policy_and_cleans_own_temp(self):
        settings.save_settings(settings.DEFAULTS)
        with patch.object(settings.os, "replace", side_effect=PermissionError("fixture")):
            with self.assertRaises(PermissionError):
                settings.save_settings({**settings.DEFAULTS, "enabled": False})
        self.assertEqual(settings.read_settings(), settings.DEFAULTS)
        self.assertEqual([p.name for p in settings.settings_path().parent.iterdir()], ["settings.json"])
