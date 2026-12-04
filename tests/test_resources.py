import base64
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from tests.test_local_server import FixtureEngine
from verona.agent_host import AgentBridge
from verona.manager import SessionManager
from verona.resources import ResourceSampler
from verona.server import State


class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.table = {1: {"name": "manager.exe", "parent": 0, "threads": 2},
                      2: {"name": "head.exe", "parent": 1, "threads": 3},
                      3: {"name": "electron.exe", "parent": 2, "threads": 4},
                      4: {"name": "unrelated.exe", "parent": 0, "threads": 5}}
        self.roots = {"manager": {"pid": 1, "created": 10},
                      "head:Manager": {"pid": 2, "created": 20}}
        self.now, self.cpu, self.created = 100, 1, {}
        self.sampler = ResourceSampler()
        self.patches = [
            patch("verona.resources.process_table", side_effect=lambda: dict(self.table)),
            patch("verona.resources.process_counters", side_effect=self.counter),
            patch("verona.resources.time.monotonic", side_effect=lambda: self.now),
            patch("verona.resources.os.cpu_count", return_value=4)]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def counter(self, pid):
        return {"pid": pid, "created": self.created.get(pid, pid * 10),
                "cpuSeconds": self.cpu, "privateBytes": pid * 100, "workingSetBytes": pid * 200,
                "peakWorkingSetBytes": pid * 300, "handles": pid,
                "readBytes": self.cpu * 1000, "writeBytes": self.cpu * 100, "uptimeSeconds": 20}

    def test_machine_cpu_warmup_tree_dedup_and_manager_name_are_distinct(self):
        first = self.sampler.sample(self.roots)
        self.assertIsNone(first["overall"]["cpuPercent"])
        self.assertEqual(first["overall"]["processCount"], 3)
        self.assertEqual(first["heads"][0]["name"], "Manager")
        self.assertEqual(first["heads"][0]["workingSetBytes"], 1000)
        self.assertEqual(first["manager"]["workingSetBytes"], 200)
        self.now, self.cpu = 102, 3
        second = self.sampler.sample(self.roots)
        self.assertEqual(second["overall"]["cpuPercent"], 75)
        self.assertEqual(second["heads"][0]["cpuPercent"], 50)
        self.assertEqual(second["overall"]["readBytesPerSecond"], 3000)
        self.assertEqual({row["pid"] for row in second["overall"]["processes"]}, {1, 2, 3})

    def test_cache_history_bound_and_departed_process_pruning(self):
        first = self.sampler.sample(self.roots)
        self.now += 1
        self.assertIs(self.sampler.sample(self.roots), first)
        for _ in range(65):
            self.now += 2
            self.cpu += 1
            result = self.sampler.sample(self.roots)
        self.assertEqual(len(result["overall"]["history"]), 60)
        del self.roots["head:Manager"]
        del self.table[2], self.table[3]
        self.now += 2
        self.sampler.sample(self.roots)
        self.assertEqual(set(self.sampler.previous), {(1, 10)})
        self.assertNotIn("head:Manager", self.sampler.history)

    def test_failed_or_reused_root_is_partial_not_zero_and_children_are_not_adopted(self):
        self.created[2] = 900
        result = self.sampler.sample(self.roots, [("Unknown", "Legacy owner cannot be verified.")])
        self.assertTrue(result["overall"]["partial"])
        self.assertEqual(result["overall"]["processCount"], 1)
        self.assertIsNone(result["heads"][0]["privateBytes"])
        self.assertTrue(result["heads"][0]["partial"])
        self.assertIn("Legacy", " ".join(result["overall"]["errors"]))
        self.assertNotIn(3, {row["pid"] for row in result["overall"]["processes"]})

    def test_replacement_resets_head_history_and_pid_cpu_baseline(self):
        self.sampler.sample(self.roots)
        self.now += 2
        self.created[2], self.created[3] = 200, 300
        self.roots["head:Manager"]["created"] = 200
        result = self.sampler.sample(self.roots)
        self.assertIsNone(result["heads"][0]["cpuPercent"])
        self.assertEqual(len(result["heads"][0]["history"]), 1)

    def test_unreadable_process_and_snapshot_failure_are_explicit(self):
        original = self.counter
        with patch("verona.resources.process_counters",
                   side_effect=lambda pid: (_ for _ in ()).throw(OSError("Denied")) if pid == 3 else original(pid)):
            result = self.sampler.sample(self.roots)
        self.assertTrue(result["overall"]["partial"])
        self.assertIn("Denied", result["heads"][0]["errors"][0])
        self.now += 2
        with patch("verona.resources.process_table", side_effect=OSError("Inventory failed")):
            with self.assertRaisesRegex(OSError, "Inventory failed"):
                self.sampler.sample(self.roots)

    def test_support_root_does_not_claim_unrelated_siblings(self):
        self.roots["support"] = {"pid": 4, "created": 40, "selfOnly": True}
        self.table[5] = {"name": "other.exe", "parent": 4, "threads": 1}
        result = self.sampler.sample(self.roots)
        self.assertEqual(result["manager"]["processCount"], 2)
        self.assertNotIn(5, {row["pid"] for row in result["overall"]["processes"]})
        self.assertEqual(len(result["heads"]), 1)

    def test_manager_includes_unverifiable_head_error_and_strict_actions(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            path = Path(directory) / "Verona" / "agent"
            path.mkdir(parents=True)
            (path / "Legacy.json").write_text("{}", encoding="utf-8")
            manager = SessionManager()
            with patch("verona.resources.process_identity", return_value={"pid": 1, "created": 10}):
                result = manager.command({"action": "performance"})
            self.assertTrue(result["overall"]["partial"])
            self.assertEqual(result["heads"][0]["name"], "Legacy")
            for value in ({"action": "performance", "extra": True},
                          {"action": "performance-preview"}, {"action": "performance-preview", "session": None}):
                with self.assertRaises(ValueError):
                    manager.command(value)

    def test_preview_correlates_without_touching_active_speech_and_rejects_bad_image(self):
        with tempfile.TemporaryDirectory() as directory:
            bridge = AgentBridge(State(FixtureEngine(), []), Path(directory) / "head.json", Mock(), shared_key="x")
            bridge.ready = True
            bridge.job = {"state": "playing", "id": "a" * 32}
            bridge._send = lambda command: bridge.event({
                "event": "preview", "id": command["id"],
                "image": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8sample\xff\xd9").decode()})
            result = bridge.command({"action": "preview"})
            self.assertTrue(result["image"].startswith("data:image/jpeg"))
            self.assertEqual(bridge.job["state"], "playing")
            bridge.event({"event": "preview", "id": "obsolete", "image": "invalid"})
            self.assertIsNone(bridge.fault)
            bridge._send = lambda command: bridge.event({"event": "preview", "id": command["id"], "image": "bad"})
            with self.assertRaisesRegex(RuntimeError, "invalid"):
                bridge.command({"action": "preview"})
            self.assertIsNone(bridge.preview_request)
            self.assertEqual(bridge.job["state"], "playing")
            self.assertIsNone(bridge.fault)

    def test_preview_cache_is_instance_scoped_and_changed_owner_is_discarded(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            root = Path(directory) / "Verona" / "agent"
            root.mkdir(parents=True)
            (root / "Head.json").write_text("{}", encoding="utf-8")
            descriptor = {"instance": "a" * 32}
            manager = SessionManager()
            manager._head_call = Mock(return_value={"image": "fixture", "capturedAt": 1})
            with patch("verona.manager.read_descriptor", side_effect=lambda _: dict(descriptor)):
                first = manager.performance_preview("Head")
                self.assertIs(manager.performance_preview("Head"), first)
                self.assertEqual(manager._head_call.call_count, 1)
                descriptor["instance"] = "b" * 32
                manager.performance_preview("Head")
                self.assertEqual(manager._head_call.call_count, 2)
            manager.previews.clear()
            with patch("verona.manager.read_descriptor", side_effect=[
                    {"instance": "b" * 32}, {"instance": "c" * 32}]):
                with self.assertRaisesRegex(RuntimeError, "changed"):
                    manager.performance_preview("Head")
            self.assertEqual(manager.previews, {})

    def test_missing_support_keeps_head_measurements_but_marks_manager_and_overall_partial(self):
        result = self.sampler.sample(self.roots, support_errors=["Coordinator exited."])
        self.assertTrue(result["overall"]["partial"])
        self.assertTrue(result["manager"]["partial"])
        self.assertFalse(result["heads"][0]["partial"])
        self.assertGreater(result["heads"][0]["privateBytes"], 0)

    def test_pid_created_after_inventory_started_cannot_inherit_a_stale_parent_link(self):
        self.created[3] = 116444736010000001
        with patch("verona.resources.time.time_ns", return_value=1000000000):
            result = self.sampler.sample(self.roots)
        self.assertTrue(result["heads"][0]["partial"])
        self.assertNotIn(3, {row["pid"] for row in result["overall"]["processes"]})

    def test_registered_coordinator_accepts_only_the_verified_venv_launcher_link(self):
        identities = {1: {"pid": 1, "created": 30}, 2: {"pid": 2, "created": 20},
                      3: {"pid": 3, "created": 10}}
        table = {1: {"parent": 2}, 2: {"parent": 3, "name": "python.exe"}}
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
                "LOCALAPPDATA": directory, "VERONA_COORDINATOR_IDENTITY": json.dumps(identities[3])}), patch(
                "verona.manager.os.getpid", return_value=1), patch(
                "verona.resources.process_identity", side_effect=lambda pid: identities[pid]), patch(
                "verona.resources.process_table", return_value=table):
            manager = SessionManager()
            manager.resource_sampler = Mock()
            manager.performance()
            roots, errors, support = manager.resource_sampler.sample.call_args.args
            self.assertEqual({value["pid"] for value in roots.values()}, {1, 2, 3})
            self.assertEqual((errors, support), ([], []))
            table[2]["name"] = "unrelated.exe"
            manager.performance_result = None
            manager.performance()
            roots, errors, support = manager.resource_sampler.sample.call_args.args
            self.assertEqual(set(roots), {"manager"})
            self.assertIn("ancestry", support[0])
