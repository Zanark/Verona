import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from verona.maintenance import (
    begin, end, ensure_available, ensure_head_allowed, main, retired_path,
)
from verona.manager import SessionManager


class MaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.environment = patch.dict(os.environ, {"LOCALAPPDATA": self.directory.name})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.owner = "a" * 32

    def test_maintenance_blocks_creation_without_loading_or_spawning(self):
        begin(self.owner)
        with patch("verona.manager.installed_voices") as voices, patch("verona.manager.subprocess.Popen") as spawn:
            with self.assertRaisesRegex(RuntimeError, "operator maintenance"):
                SessionManager().create("Ada", "mark", {})
        voices.assert_not_called()
        spawn.assert_not_called()
        with self.assertRaises(FileExistsError):
            begin("b" * 32)
        with self.assertRaisesRegex(RuntimeError, "another operation"):
            end("b" * 32)
        with self.assertRaises(RuntimeError):
            ensure_available()
        end(self.owner)
        ensure_available()

    def test_removed_name_survives_maintenance_and_blocks_create_and_join(self):
        begin(self.owner)
        with patch("sys.argv", ["maintenance", "retire-head", "--head", "Ada", "--owner", self.owner]):
            main()
        end(self.owner)
        manager = SessionManager()
        with patch("verona.manager.subprocess.Popen") as spawn, patch.object(manager, "inspect") as inspect:
            with self.assertRaisesRegex(RuntimeError, "removed by the operator"):
                manager.create("Ada", "claire", {})
            with self.assertRaisesRegex(RuntimeError, "removed by the operator"):
                manager._bind("c" * 32, "t" * 43, "ada", {})
        spawn.assert_not_called()
        inspect.assert_not_called()
        begin(self.owner)
        with patch("sys.argv", ["maintenance", "restore-head", "--head", "Ada", "--owner", "b" * 32]):
            with self.assertRaisesRegex(RuntimeError, "current maintenance"):
                main()
        self.assertTrue(retired_path("Ada").exists())
        with patch("sys.argv", ["maintenance", "restore-head", "--head", "Ada", "--owner", self.owner]):
            main()
        ensure_head_allowed("Ada")

    def test_automatic_names_skip_removed_heads(self):
        path = retired_path("Babababa")
        path.parent.mkdir(parents=True)
        path.write_text("{}", encoding="utf-8")
        manager = SessionManager()
        with patch.object(manager, "create") as create, patch(
                "verona.head_names.secrets.randbelow", return_value=0):
            name = manager._new_shared_head({})
        self.addCleanup(manager.brokers[name].close)
        self.assertEqual(name, "Babababe")
        self.assertEqual(create.call_args.args[0], name)

    def test_invalid_retirement_name_cannot_escape_private_directory(self):
        with self.assertRaises(ValueError):
            retired_path("..\\Ada")
        self.assertFalse((Path(self.directory.name) / "Ada.json").exists())
