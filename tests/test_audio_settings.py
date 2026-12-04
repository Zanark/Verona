import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from verona.audio_settings import read_settings, save_settings, settings_path
from verona.manager import SessionManager


class GlobalAudioTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = patch.dict(os.environ, {"LOCALAPPDATA": directory.name})
        environment.start()
        self.addCleanup(environment.stop)

    def test_manager_only_setting_persists_without_a_head_or_neural_engine(self):
        manager = SessionManager()
        self.assertEqual(manager.command({"action": "global-audio"}),
                         {"audioSettings": {"spotifyDuckingPercent": 10}})
        manager.command({"action": "global-audio", "settings": {"spotifyDuckingPercent": 23}})
        self.assertEqual(SessionManager().command({"action": "global-audio"}),
                         {"audioSettings": {"spotifyDuckingPercent": 23}})
        self.assertEqual(manager.children, {})
        self.assertIsNone(manager.voices)

    def test_invalid_inputs_and_maintenance_do_not_change_saved_policy(self):
        save_settings({"spotifyDuckingPercent": 10})
        manager = SessionManager()
        for value in (True, 1.5, "20", -1, 101, None):
            with self.assertRaises(ValueError):
                manager.command({"action": "global-audio", "settings": {"spotifyDuckingPercent": value}})
        with self.assertRaises(ValueError):
            manager.command({"action": "global-audio", "session": "Arlo"})
        with patch("verona.maintenance.ensure_available", side_effect=RuntimeError("Maintenance")):
            with self.assertRaisesRegex(RuntimeError, "Maintenance"):
                manager.command({"action": "global-audio", "settings": {"spotifyDuckingPercent": 20}})
            self.assertEqual(manager.command({"action": "global-audio"})["audioSettings"]["spotifyDuckingPercent"], 10)
        self.assertEqual(read_settings(), {"spotifyDuckingPercent": 10})

    def test_corrupt_settings_are_retained_not_silently_reset(self):
        save_settings({"spotifyDuckingPercent": 10})
        path = settings_path()
        path.write_text('{"spotifyDuckingPercent": "invalid"}', encoding="utf-8")
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            read_settings()
        self.assertEqual(path.read_bytes(), before)

    def test_bootstrap_fences_browser_mutations_but_accepts_explicit_restore_and_reads(self):
        from verona.maintenance import begin, end
        operation = "a" * 32
        begin(operation)
        try:
            with patch.dict(os.environ, {"VERONA_RECOMMISSION_ID": operation}):
                manager = SessionManager()
                self.assertEqual(manager.command({"action": "global-audio"})["audioSettings"]["spotifyDuckingPercent"], 10)
                self.assertTrue(manager.command({"action": "status", "maintenanceOperation": operation})["ready"])
                request = {"action": "create", "session": "Arlo", "model": "claire", "colors": {}}
                with patch.object(manager, "create", return_value={"state": "starting"}) as create:
                    with self.assertRaisesRegex(RuntimeError, "no new work"):
                        manager.command(request)
                    create.assert_not_called()
                    self.assertEqual(manager.command({**request, "maintenanceOperation": operation})["state"], "starting")
                    create.assert_called_once()
        finally:
            end(operation)
