from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from verona.agent import (AgentError, attributed_speech, manager_path, private_descriptor,
                          read_descriptor, session_path, shared_client)
from verona.agent_host import AgentBridge
from verona.manager import ManagerHandler, SessionManager
from verona.server import LocalServer, State
from verona.shared import SharedHead, apply_profile


SPEECH = {"text": "A fixture sentence.", "voice": None, "expression": "neutral",
          "intensity": .35, "gain": 4, "mode": "face"}


def until(predicate):
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.005)
    raise AssertionError("Shared fixture did not reach the expected state.")


class FixtureHead:
    def __init__(self, *, automatic=False):
        self.lock = threading.Lock()
        self.started = []
        self.spoken = []
        self.finished = set()
        self.current = None
        self.cancelled = []
        self.automatic = automatic
        self.settings = {"presentation": "claire", "hair": False, "hairstyle": "claire",
                         "zoom": "1"}
        self.colors = {"mesh": None, "eyes": None, "hair": None, "lips": None, "eyebrows": None}
        self.applied = []
        self.speaking_profiles = []

    def snapshot(self):
        return {"ready": True, "state": "idle", "appearance": {"colors": dict(self.colors)},
                "controls": [{"id": key, "value": value,
                              "type": "checkbox" if isinstance(value, bool) else
                              "range" if key == "zoom" else "select-one",
                              "min": ".35", "max": "2.3", "step": ".05",
                              "options": [{"value": option} for option in
                                          (["claire", "facemesh"] if key == "presentation" else ["claire", "curly-fade"])]}
                             for key, value in self.settings.items()]}

    def __call__(self, request):
        action = request["action"]
        with self.lock:
            if action == "status":
                return self.snapshot()
            if action == "configure":
                self.applied.append(request)
                self.settings.update(request.get("settings", {}))
                self.colors.update(request.get("colors", {}))
                return self.snapshot()
            if action == "say":
                if self.current and self.current["state"] not in ("completed", "cancelled"):
                    raise AssertionError("Two fixture speeches overlapped.")
                self.started.append(request["id"])
                self.spoken.append(request["text"])
                self.speaking_profiles.append((dict(self.settings), dict(self.colors)))
                self.current = {"id": request["id"], "state": "playing", "version": 1}
            elif action == "cancel":
                if request["id"] != self.current["id"]:
                    raise AssertionError("Wrong native job was cancelled.")
                self.cancelled.append(request["id"])
                self.current["state"] = "cancelled"
            elif action == "wait":
                if self.automatic or self.current["id"] in self.finished:
                    self.current["state"] = "completed"
            result = dict(self.current)
        if action == "wait":
            time.sleep(.005)
        return result


class SharedTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        environment = patch.dict(os.environ, {"LOCALAPPDATA": temporary.name})
        environment.start()
        self.addCleanup(environment.stop)
        self.head = FixtureHead()
        self.shared = SharedHead(self.head)
        self.addCleanup(self.shared.close)
        self.a, self.b = "a" * 32, "b" * 32
        self.ta, self.tb = "a" * 43, "b" * 43
        self.shared.join(self.a, self.ta)
        self.shared.join(self.b, self.tb)

    def submit(self, client, token, identifier):
        return self.shared.submit(client, token, identifier, SPEECH)

    def test_fifo_current_id_deduplication_and_distinct_native_ids(self):
        identifier = "1" * 32
        first = {**SPEECH, "text": attributed_speech("WorkDesk", SPEECH["text"].encode())}
        second = {**SPEECH, "text": attributed_speech("BookMaker", SPEECH["text"].encode())}
        self.shared.submit(self.a, self.ta, identifier, first)
        until(lambda: len(self.head.started) == 1)
        self.shared.submit(self.b, self.tb, identifier, second)
        self.assertEqual(self.shared.submit(self.a, self.ta, identifier, first)["state"], "playing")
        with self.assertRaises(ValueError):
            self.shared.submit(self.a, self.ta, identifier, second)
        self.assertEqual(len(self.head.started), 1)
        self.head.finished.add(self.head.started[0])
        until(lambda: len(self.head.started) == 2)
        self.assertNotEqual(*self.head.started)
        self.head.finished.add(self.head.started[1])
        until(lambda: self.shared.status(self.b, self.tb)["request"]["state"] == "completed")
        self.assertEqual(self.shared.submit(self.a, self.ta, identifier, first)["state"], "completed")
        self.assertEqual(len(self.head.started), 2)
        self.assertEqual(self.head.spoken, [first["text"], second["text"]])

    def test_active_speech_has_no_fixed_elapsed_time_cutoff(self):
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: self.shared.status(self.a, self.ta)["request"]["state"] == "playing")
        clock = time.monotonic
        with patch("verona.shared.time.monotonic", side_effect=lambda:
                   clock() + (1000 if threading.current_thread() is self.shared.worker else 0)):
            time.sleep(.08)
            self.assertFalse(self.head.cancelled)
            self.assertEqual(self.shared.status(self.a, self.ta)["request"]["state"], "playing")
        self.head.finished.add(self.head.started[0])
        until(lambda: self.shared.status(self.a, self.ta)["request"]["state"] == "completed")

    def test_expression_is_snapshotted_per_fifo_utterance_and_forwarded_unchanged(self):
        requests = []
        original = self.shared.dispatch

        def dispatch(request):
            if request["action"] == "say":
                requests.append(dict(request))
            return original(request)

        self.shared.dispatch = dispatch
        first = {**SPEECH, "expression": "happy", "intensity": .4, "gain": 2}
        second = {**SPEECH, "expression": "cheekiness", "intensity": .25}
        self.shared.submit(self.a, self.ta, "1" * 32, first)
        until(lambda: len(self.head.started) == 1)
        self.shared.submit(self.b, self.tb, "2" * 32, second)
        second["expression"] = "neutral"
        self.head.finished.add(self.head.started[0])
        until(lambda: len(self.head.started) == 2)
        self.head.finished.add(self.head.started[1])
        until(lambda: self.shared.status(self.b, self.tb)["request"]["state"] == "completed")
        self.assertEqual([(r["expression"], r["intensity"], r["gain"]) for r in requests],
                         [("happy", .4, 2), ("cheekiness", .25, 4)])

    def test_profile_snapshot_fifo_stickiness_dedup_and_scoped_cancel(self):
        self.shared.profile(self.a, self.ta, {"settings": {"presentation": "facemesh"},
                                             "colors": {"mesh": "#123"}})
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        self.shared.profile(self.b, self.tb, {"settings": {"presentation": "claire"}})
        self.submit(self.b, self.tb, "2" * 32)
        self.shared.profile(self.b, self.tb, {"settings": {"presentation": "facemesh"}})
        self.assertEqual(self.submit(self.b, self.tb, "2" * 32)["profileVersion"], 1)
        with self.assertRaises(BlockingIOError):
            self.shared.edit(lambda: self.fail("An operator mutation raced speech."))
        self.head.finished.add(self.head.started[0])
        until(lambda: len(self.head.started) == 2)
        self.assertEqual(self.head.speaking_profiles[0][0]["presentation"], "facemesh")
        self.assertEqual(self.head.speaking_profiles[1][0]["presentation"], "claire")
        self.assertEqual(self.head.speaking_profiles[1][1]["mesh"], "#112233")
        self.head.finished.add(self.head.started[1])
        until(lambda: not self.shared.summary()["active"])
        self.assertEqual(self.head.settings["presentation"], "claire")
        self.shared.profile(self.a, self.ta, {"settings": {"zoom": ".8"}})
        self.submit(self.a, self.ta, "3" * 32)
        until(lambda: len(self.head.started) == 3)
        self.submit(self.b, self.tb, "4" * 32)
        self.shared.cancel(self.b, self.tb, "4" * 32)
        self.head.finished.add(self.head.started[2])
        until(lambda: not self.shared.summary()["active"])
        self.assertEqual(self.head.settings["presentation"], "claire")
        self.assertEqual(len(self.head.started), 3)

    def test_idle_edit_holds_new_jobs_and_profiles_exclude_voice_and_creation_settings(self):
        entered, release = threading.Event(), threading.Event()
        def editing():
            return self.shared.edit(lambda: (entered.set(), release.wait(4)))
        with ThreadPoolExecutor(max_workers=1) as pool:
            result = pool.submit(editing)
            self.assertTrue(entered.wait(4))
            self.submit(self.a, self.ta, "1" * 32)
            self.assertFalse(self.head.started)
            release.set()
            result.result(4)
        until(lambda: len(self.head.started) == 1)
        for value in ({"settings": {"voice": "Kokoro Heart"}},
                      {"settings": {"performance-mode": True}},
                      {"settings": {"pin-overlay": True}}, {"model": "mark"}):
            with self.assertRaises(ValueError):
                self.shared.profile(self.a, self.ta, value)
        self.assertEqual(self.shared.profile(self.a, self.ta)["profileVersion"], 0)

    def test_profile_confirmation_loss_halts_without_speaking_or_replaying(self):
        original = self.head
        def dispatch(request):
            if request["action"] == "configure":
                original(request)
                raise AgentError("response-timeout", "Applied but reply lost.")
            return original(request)
        self.shared.dispatch = dispatch
        self.shared.profile(self.a, self.ta, {"settings": {"zoom": "0.8"}})
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: bool(self.shared.summary()["error"]))
        self.assertEqual(self.submit(self.a, self.ta, "1" * 32)["state"], "uncertain")
        self.assertEqual(len(self.head.applied), 1)
        self.assertFalse(self.head.started)

    def test_replacement_waits_for_active_preserves_clients_queue_and_operation_identity(self):
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        self.shared.profile(self.b, self.tb, {"settings": {"zoom": ".8"}})
        self.submit(self.b, self.tb, "2" * 32)
        entered, release = threading.Event(), threading.Event()
        def replace():
            entered.set()
            if not release.wait(4):
                raise RuntimeError("Fixture replacement timed out.")
        operation = "f" * 32
        self.shared.replace(self.a, self.ta, operation, {"model": "mark"}, replace)
        self.assertFalse(entered.is_set())
        self.head.finished.add(self.head.started[0])
        self.assertTrue(entered.wait(4))
        try:
            self.assertEqual(self.shared.summary()["queued"], 1)
            self.assertEqual(self.shared.summary()["clients"], 2)
            with self.assertRaises(BlockingIOError):
                self.shared.close()
            with self.assertRaises(ValueError):
                self.shared.replace(self.a, self.ta, operation, {}, replace)
            current = self.shared.replace(self.b, self.tb, operation, {"model": "mark"}, replace)
            self.assertEqual(current["state"], "replacing")
            with self.shared.condition:
                self.shared.queue[0]["accepted"] -= 200
            # Only actual replacement time is forgiven, not already-expired waiting time.
        finally:
            release.set()
        until(lambda: self.shared.summary()["replacement"]["state"] == "completed")
        until(lambda: self.shared.status(self.b, self.tb)["request"]["state"] == "failed")
        self.assertEqual(len(self.head.started), 1)
        self.submit(self.b, self.tb, "3" * 32)
        until(lambda: len(self.head.started) == 2)
        self.assertEqual(self.head.speaking_profiles[-1][0]["zoom"], ".8")

    def test_failed_replacement_is_inspectable_and_never_automatically_restarted(self):
        def fail():
            raise AgentError("response-timeout", "Close response lost.")
        self.shared.replace(self.a, self.ta, "f" * 32, {"model": "mark"}, fail)
        until(lambda: bool(self.shared.summary()["error"]))
        result = self.shared.replace(self.a, self.ta, "f" * 32, {"model": "mark"},
                                     lambda: self.fail("Replacement was replayed."))
        self.assertEqual(result["state"], "uncertain")
        self.assertEqual(self.shared.status(self.b, self.tb)["clients"], 2)
        self.assertFalse(self.head.started)

    def test_manager_replacement_proves_exit_then_restores_selection_voice_and_controls(self):
        manager = SessionManager()
        name = "Arlo"
        manager.brokers[name] = self.shared
        manager.shared_keys[name] = self.ta
        manager.memberships[self.a] = name
        path = session_path(name)
        descriptor = {"version": 1, "port": 12345, "token": self.ta,
                      "pid": os.getpid(), "instance": "f" * 32}
        private_descriptor(path, descriptor)
        process = Mock(poll=Mock(return_value=None))
        manager.children[name] = {"process": process}
        config = {"model": "claire", "performanceMode": False, "mouthTransparency": False,
                  "colors": dict(self.head.colors)}
        status = {**self.head.snapshot(), "appearance": config, "voice": "Kokoro Heart",
                  "voiceOwnership": 1, "sharing": True}
        calls = []
        def native(target, request, **kwargs):
            self.assertEqual(target, descriptor)
            calls.append(request["action"])
            if request["action"] == "status":
                return status
            self.assertEqual(request["sharedKey"], self.ta)
            process.poll.return_value = 0
            return {"state": "closing"}
        reads = []
        def descriptor_read(target):
            reads.append(target)
            if len(reads) == 3:
                path.unlink()
            return read_descriptor(target)
        def create(*args, **kwargs):
            self.assertFalse(path.exists())
            self.assertEqual(process.poll(), 0)
            self.assertEqual(args[:2], (name, "mark"))
            self.assertEqual(args[3], "Kokoro Heart")
            self.assertEqual(kwargs["_shared_key"], self.ta)
        with patch("verona.manager.read_descriptor", side_effect=descriptor_read), patch(
                "verona.manager.call", side_effect=native), patch(
                "verona.manager.descriptor_process_state", return_value="exited"), patch.object(
                manager, "create", side_effect=create) as spawned, patch.object(
                manager, "inspect", return_value=self.head.snapshot()), patch.object(
                manager, "_head_call", side_effect=lambda name, request, **kwargs: self.head(request)):
            manager._replace_head(name, {"model": "mark"})
        spawned.assert_called_once()
        self.assertEqual(len(reads), 3)
        self.assertEqual(calls, ["status", "close"])
        self.assertIs(manager.brokers[name], self.shared)
        self.assertEqual(manager.memberships[self.a], name)
        self.assertEqual(self.head.settings["presentation"], "claire")
        self.assertFalse(self.head.settings["hair"])

    def test_replacement_does_not_remove_or_restart_unknown_external_owner(self):
        manager = SessionManager()
        name = "Arlo"
        manager.shared_keys[name] = self.ta
        path = session_path(name)
        descriptor = {"version": 1, "port": 12345, "token": self.ta,
                      "pid": os.getpid(), "instance": "f" * 32}
        private_descriptor(path, descriptor)
        status = {"ready": True, "state": "idle", "sharing": True, "voiceOwnership": 1,
                  "voice": "Kokoro Heart", "controls": [],
                  "appearance": {"model": "claire", "colors": dict(self.head.colors),
                                 "performanceMode": False, "mouthTransparency": False}}
        with patch("verona.manager.call", side_effect=[status, {"state": "closing"}]), patch(
                "verona.manager.descriptor_process_state", return_value="unknown"), patch(
                "verona.manager.time.monotonic", side_effect=[0, 31]), patch.object(
                manager, "create") as create:
            with self.assertRaisesRegex(RuntimeError, "exit/removal is not confirmed"):
                manager._replace_head(name, {"model": "mark"})
        self.assertEqual(json.loads(path.read_text()), descriptor)
        create.assert_not_called()

    def test_replacement_pause_is_reported_and_does_not_expire_waiting_speech(self):
        entered, release = threading.Event(), threading.Event()
        def replace():
            entered.set()
            if not release.wait(4):
                raise RuntimeError("Fixture replacement timed out.")
        self.shared.replace(self.a, self.ta, "f" * 32, {"model": "mark"}, replace)
        self.assertTrue(entered.wait(4))
        try:
            self.shared.QUEUE_SECONDS = .03
            self.submit(self.b, self.tb, "1" * 32)
            time.sleep(.06)
            self.assertGreater(self.shared.status(self.b, self.tb)["request"]["replacementPauseSeconds"], .03)
        finally:
            release.set()
        until(lambda: len(self.head.started) == 1)
        result = self.shared.status(self.b, self.tb)["request"]
        self.assertEqual(result["state"], "playing")
        self.assertGreater(result["replacementPauseSeconds"], .03)

    def test_performance_replacement_retains_profile_but_reports_physical_opacity_policy(self):
        original = self.head
        def dispatch(request):
            result = original(request)
            if request["action"] == "status":
                result["appearance"]["performanceMode"] = True
            return result
        self.shared.dispatch = dispatch
        self.shared.profile(self.a, self.ta, {"settings": {"head-opacity": "60"}})
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        self.assertFalse(self.head.applied)
        self.assertIn("performance policy", self.shared.status(self.a, self.ta)["request"]["profileWarnings"][0])
        self.assertEqual(self.shared.profile(self.a, self.ta)["profile"]["settings"]["head-opacity"], "60")

    def test_brow_preset_precedes_custom_fields_and_glow_profiles_snapshot_before_speech(self):
        self.shared.profile(self.a, self.ta, {"settings": {
            "brow-thickness": ".16", "eye-glow-opacity": "ignore",
            "brow-preset": "bold", "eye-glow-strength": "150"}})
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        self.shared.profile(self.a, self.ta, {"settings": {"brow-preset": "natural"}})
        controls = [next(iter(row["settings"])) for row in self.head.applied]
        self.assertEqual(controls[0], "brow-preset")
        settings = self.head.speaking_profiles[0][0]
        self.assertEqual(settings["brow-preset"], "bold")
        self.assertEqual(settings["brow-thickness"], ".16")
        self.assertEqual(settings["eye-glow-opacity"], "ignore")
        self.assertEqual(settings["eye-glow-strength"], "150")
        self.assertEqual(self.shared.status(self.a, self.ta)["request"]["profileVersion"], 1)

    def test_independent_eye_profile_warns_when_performance_policy_wins(self):
        original = self.head
        def dispatch(request):
            result = original(request)
            if request["action"] == "status":
                result["appearance"]["performanceMode"] = True
            return result
        self.shared.dispatch = dispatch
        self.shared.profile(self.a, self.ta, {"settings": {"eye-glow-opacity": "ignore"}})
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        self.assertIn("performance policy", self.shared.status(self.a, self.ta)["request"]["profileWarnings"][0])
        self.assertEqual(self.shared.profile(self.a, self.ta)["profile"]["settings"]["eye-glow-opacity"], "ignore")

    def test_control_snapshot_restores_brow_identity_after_numeric_inputs(self):
        for preset in ("original", "bold", "custom"):
            with self.subTest(preset=preset):
                settings = {}
                def dispatch(request):
                    patch = request["settings"]
                    settings.update(patch)
                    if "brow-thickness" in patch:
                        settings["brow-preset"] = "custom"
                    if patch.get("brow-preset") in ("original", "bold"):
                        settings["brow-thickness"] = ".34" if patch["brow-preset"] == "original" else ".88"
                    return {"controls": [{"id": key, "value": value} for key, value in settings.items()]}
                apply_profile(dispatch, {"settings": {"brow-preset": preset, "brow-thickness": ".16"},
                                         "colors": {}}, restore=True)
                self.assertEqual(settings["brow-preset"], preset)
                self.assertEqual(settings["brow-thickness"],
                                 {"original": ".34", "bold": ".88", "custom": ".16"}[preset])

    def test_manager_profile_schema_validation_and_explicit_replacement_permission(self):
        manager = SessionManager()
        manager.brokers["Arlo"] = self.shared
        manager.memberships[self.a] = "Arlo"
        identity = {"client": self.a, "clientToken": self.ta}
        with patch.object(manager, "inspect", side_effect=lambda name: self.head.snapshot()):
            result = manager.command({"action": "shared-profile", **identity,
                                      "profile": {"settings": {"zoom": ".8", "hair": True}}})
            self.assertEqual(result["profileVersion"], 1)
            for value in ("nan", "4", ".81", True):
                with self.assertRaises(ValueError):
                    manager.command({"action": "shared-profile", **identity,
                                     "profile": {"settings": {"zoom": value}}})
            self.assertEqual(manager.command({"action": "shared-profile", **identity})["profileVersion"], 1)
        with patch.object(manager, "_replace_head") as replacement:
            with self.assertRaises(ValueError):
                manager.command({"action": "shared-recreate", **identity, "id": "e" * 32,
                                 "options": {"model": "random"}, "confirmed": True})
            for confirmed in (False, "yes", 1):
                with self.assertRaises(ValueError):
                    manager.command({"action": "shared-recreate", **identity, "id": "f" * 32,
                                     "options": {"model": "mark"}, "confirmed": confirmed})
            replacement.assert_not_called()
            manager.command({"action": "shared-recreate", **identity, "id": "f" * 32,
                             "options": {"model": "mark"}, "confirmed": True})
            until(lambda: self.shared.summary()["replacement"]["state"] == "completed")
            replacement.assert_called_once_with("Arlo", {"model": "mark"})

    def test_scoped_credentials_cancel_and_leave_never_close_the_head(self):
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        self.submit(self.b, self.tb, "2" * 32)
        with self.assertRaises(ValueError):
            self.shared.cancel(self.a, self.tb, "1" * 32)
        with self.assertRaises(ValueError):
            self.shared.cancel(self.b, self.tb, "1" * 32)
        self.assertEqual(self.shared.cancel(self.b, self.tb, "2" * 32)["state"], "cancelled")
        self.assertFalse(self.head.cancelled)
        self.assertFalse(self.shared.leave(self.a, self.ta)["headClosed"])
        until(lambda: bool(self.head.cancelled))
        until(lambda: self.shared.summary()["clients"] == 1)
        self.assertFalse(self.shared.summary()["closed"])
        self.submit(self.b, self.tb, "3" * 32)
        until(lambda: len(self.head.started) == 2)

    def test_backpressure_and_one_outstanding_request_per_client(self):
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        with self.assertRaises(BlockingIOError):
            self.submit(self.a, self.ta, "2" * 32)
        for index in range(8):
            client = f"{index:032x}"
            self.shared.join(client, self.tb)
            self.submit(client, self.tb, "2" * 32)
        with self.assertRaises(BlockingIOError):
            self.submit(self.b, self.tb, "3" * 32)
        self.assertIsNone(self.shared.status(self.b, self.tb)["request"])
        self.assertEqual(self.shared.summary()["queued"], 8)

    def test_native_response_loss_halts_queue_without_replay(self):
        original = self.head
        entered, release = threading.Event(), threading.Event()
        def dispatch(request):
            if request["action"] == "say":
                entered.set()
                if not release.wait(4):
                    raise AssertionError("Fixture gate timed out.")
                raise AgentError("response-timeout", "Fixture response lost.")
            return original(request)
        self.shared.dispatch = dispatch
        self.submit(self.a, self.ta, "1" * 32)
        self.assertTrue(entered.wait(4))
        self.submit(self.b, self.tb, "2" * 32)
        release.set()
        until(lambda: bool(self.shared.summary()["error"]))
        self.assertEqual(self.shared.status(self.a, self.ta)["request"]["state"], "uncertain")
        self.assertEqual(self.shared.status(self.b, self.tb)["request"]["state"], "failed")
        self.assertEqual(self.submit(self.a, self.ta, "1" * 32)["state"], "uncertain")
        self.assertFalse(self.head.started)
        with self.assertRaises(RuntimeError):
            self.submit(self.b, self.tb, "3" * 32)

    def test_expired_queue_item_never_reaches_native_say(self):
        self.submit(self.a, self.ta, "1" * 32)
        until(lambda: len(self.head.started) == 1)
        self.shared.QUEUE_SECONDS = .01
        self.submit(self.b, self.tb, "2" * 32)
        time.sleep(.025)
        self.head.finished.add(self.head.started[0])
        until(lambda: self.shared.status(self.b, self.tb)["request"]["state"] == "failed")
        self.assertEqual(len(self.head.started), 1)

    def test_validation_capacity_and_shutdown_are_explicit(self):
        for speech in ({**SPEECH, "text": "x" * 281}, {**SPEECH, "intensity": float("nan")},
                       {**SPEECH, "text": "\x00"}, {**SPEECH, "expression": "invented"},
                       {**SPEECH, "mode": "voice", "expression": "happy"}):
            with self.assertRaises(ValueError):
                self.shared.submit(self.a, self.ta, "1" * 32, speech)
        for index in range(30):
            self.shared.join(f"{index:032x}", self.ta)
        with self.assertRaises(BlockingIOError):
            self.shared.join("f" * 32, self.ta)
        self.shared.close()
        with self.assertRaises(RuntimeError):
            self.submit(self.a, self.ta, "1" * 32)

    def test_explicit_choice_can_share_an_idle_personal_head_without_recreation(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            descriptor = {"version": 1, "port": 12345, "token": self.ta,
                          "pid": os.getpid(), "instance": "f" * 32}
            path = session_path("shared")
            private_descriptor(path, descriptor)
            manager = SessionManager()
            with patch("verona.manager.subprocess.Popen") as spawn, patch.object(
                    manager, "inspect", return_value={"ready": True, "sharing": False, "voiceOwnership": 1}), patch.object(
                    manager, "_head_call", return_value={"state": "shared"}) as claim:
                result = manager.join(self.a, self.ta, {}, name="shared")
                self.assertEqual(result["session"], "shared")
                self.assertEqual(claim.call_args.args[1]["action"], "share")
                spawn.assert_not_called()
            manager.brokers["shared"].close()
            self.assertEqual(json.loads(path.read_text()), descriptor)

    def test_manager_restart_does_not_replay_or_silently_join(self):
        manager = SessionManager()
        with self.assertRaisesRegex(RuntimeError, "explicitly join"):
            manager.command({"action": "shared-say", "client": self.a, "clientToken": self.ta,
                             "id": "1" * 32, "speech": SPEECH})
        with self.assertRaises(ValueError):
            self.shared.join(self.a, self.tb)
        self.assertEqual(self.shared.summary()["clients"], 2)

    def test_operator_close_resets_broker_only_after_confirmed_native_close(self):
        manager = SessionManager()
        manager.brokers["Ada"] = self.shared
        manager.shared_keys["Ada"] = self.ta
        with patch.object(manager, "_head_call", return_value={"state": "closing"}) as close:
            self.assertEqual(manager.command({"action": "close", "session": "Ada"}),
                             {"state": "closing"})
            close.assert_called_once_with("Ada", {"action": "close"})
        self.assertFalse(manager.brokers)
        self.assertFalse(manager.shared_keys)
        self.assertTrue(self.shared.closed)

    def test_native_shared_guard_rejects_legacy_mutations(self):
        bridge = AgentBridge(State(Mock(), []), Path("unused.json"), Mock(), shared_key=self.ta)
        bridge.ready = True
        bridge._send = Mock()
        for action in ({"action": "close"}, {"action": "configure", "colors": {}},
                       {"action": "say", "id": "1" * 32, **SPEECH},
                       {"action": "cancel", "id": "1" * 32}):
            with self.assertRaisesRegex(ValueError, "shared head"):
                bridge.command(action)
        bridge._send.assert_not_called()
        self.assertTrue(bridge.command({"action": "status"})["ready"])
        self.assertEqual(bridge.command({"action": "close", "sharedKey": self.ta})["state"], "closing")

    def test_concurrent_manager_joins_create_one_head_and_preserve_first_options(self):
        manager = SessionManager()
        def create(name, model, colors, voice, **policies):
            manager.children[name] = {"voice": "Fixture", "process": Mock(poll=Mock(return_value=None))}
        with patch.object(manager, "create", side_effect=create) as spawn, patch.object(
                manager, "inspect", return_value={"ready": True}):
            first = manager.join("0" * 32, self.ta, {}, new=True)
            name = first["session"]
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda i: manager.join(f"{i:032x}", self.ta, {},
                                                              name=first["session"]), range(16)))
            spawn.assert_called_once()
            self.assertTrue(all(result["session"] == name for result in results))
            self.assertEqual(manager.brokers[name].summary()["clients"], 16)
            with self.assertRaisesRegex(ValueError, "without creation overrides"):
                manager.join(self.b, self.tb, {"model": "mark"}, name=name)
        manager.brokers[name].close()

    def test_generated_names_exclude_descriptors_live_children_and_retired_names(self):
        manager = SessionManager()
        descriptor = session_path("BABABABE")
        descriptor.parent.mkdir(parents=True, exist_ok=True)
        descriptor.write_text("{}", encoding="utf-8")
        manager.children["BABABABA"] = {"process": Mock(poll=Mock(return_value=None))}
        manager.children["Babababo"] = {"process": Mock(poll=Mock(return_value=0))}
        with patch("verona.maintenance.retired_names", return_value={"BABABABI"}), patch(
                "verona.head_names.secrets.randbelow", return_value=0), patch.object(
                manager, "create") as spawn:
            name = manager._new_shared_head({})
        self.addCleanup(manager.brokers[name].close)
        self.assertEqual(name, "Babababo")
        self.assertEqual(spawn.call_args.args[0], name)

    def test_legacy_head_without_exclusive_voices_is_not_adopted_or_restarted(self):
        manager = SessionManager()
        with patch.object(manager, "inspect", return_value={"ready": True, "sharing": False}), patch.object(
                manager, "_head_call") as dispatch:
            with self.assertRaisesRegex(RuntimeError, "predates exclusive Kokoro"):
                manager.join(self.a, self.ta, {}, name="Arlo")
        dispatch.assert_not_called()
        self.assertEqual(manager.memberships, {})

    def test_choice_timeout_empty_inventory_names_and_explicit_reuse(self):
        manager = SessionManager()
        def create(name, *args, **kwargs):
            manager.children[name] = {"voice": "Fixture", "process": Mock(poll=Mock(return_value=None))}
        with patch.object(manager, "create", side_effect=create) as spawn, patch.object(
                manager, "inspect", return_value={"ready": True, "sharing": False, "voiceOwnership": 1}), patch.object(
                manager, "list", return_value=[]) as inventory, patch(
                "verona.session_config.secrets.choice", side_effect=["mark", "akari"]) as select_model:
            first = manager.join(self.a, self.ta, {})
            first_name = first["session"]
            self.assertRegex(first_name, r"^[A-Z][a-z]{7}$")
            inventory.return_value = [{"session": first_name, "ready": True}]
            choice = manager.join(self.b, self.tb, {"model": "random"})
            self.assertEqual(choice["state"], "choosing")
            self.assertGreaterEqual(choice["secondsRemaining"], 119)
            with self.assertRaises(ValueError):
                manager.choose(choice["choice"], 123)
            with self.assertRaises(ValueError):
                manager.join(self.b, self.tb, {}, new=True)
            with self.assertRaisesRegex(ValueError, "credential"):
                manager.join(self.b, self.ta, {})
            self.assertEqual(spawn.call_count, 1)
            manager.choices[self.b]["deadline"] = time.monotonic() - .01
            second = manager.join(self.b, self.tb, {"model": "random"})
            self.assertNotEqual(second["session"], first_name)
            third_client = "c" * 32
            choice = manager.join(third_client, self.ta, {})
            manager.choose(choice["choice"], first_name)
            self.assertEqual(manager.join(third_client, self.ta, {})["session"], first_name)
            with self.assertRaises(ValueError):
                manager.choose(choice["choice"], first_name)
            self.assertEqual(spawn.call_count, 2)
            self.assertEqual([call.args[1] for call in spawn.call_args_list], ["mark", "akari"])
            self.assertEqual(select_model.call_count, 2)
            self.assertTrue(all(name.isalpha() for name in manager.brokers))
            fourth = "d" * 32
            manager.join(fourth, self.ta, {})
            manager.command({"action": "leave", "client": fourth, "clientToken": self.ta})
            self.assertNotIn(fourth, manager.choices)
            fifth = "e" * 32
            pending = manager.join(fifth, self.ta, {})
            manager.join(fifth, self.ta, {}, name=first_name)
            self.assertNotIn(fifth, manager.choices)
            with self.assertRaises(ValueError):
                manager.choose(pending["choice"], second["session"])
            self.assertEqual(select_model.call_count, 2)
        for broker in manager.brokers.values():
            broker.close()

    def test_claim_requires_idle_and_serializes_legacy_speech(self):
        bridge = AgentBridge(State(Mock(), []), Path("unused.json"), Mock())
        bridge.ready = True
        bridge.job = {"state": "playing"}
        with self.assertRaises(BlockingIOError):
            bridge.command({"action": "share", "brokerKey": self.ta})
        bridge.job = None
        self.assertEqual(bridge.command({"action": "share", "brokerKey": self.ta})["state"], "shared")
        with self.assertRaisesRegex(ValueError, "shared head"):
            bridge.command({"action": "close"})
        self.assertEqual(bridge.command({"action": "unshare", "sharedKey": self.ta})["state"], "independent")

    def test_two_real_cli_processes_join_and_speak_through_one_fixture_head(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            manager = SessionManager()
            head = FixtureHead(automatic=True)
            creations = []
            def create(name, model, colors, voice, **policies):
                creations.append(name)
                manager.children[name] = {"voice": "Fixture", "process": Mock(poll=Mock(return_value=None))}
            server = LocalServer(0, State(None, []))
            server.RequestHandlerClass = ManagerHandler
            server.manager = manager
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            descriptor = {"version": 1, "port": server.server_port, "token": server.state.token,
                          "pid": os.getpid(), "instance": "f" * 32}
            private_descriptor(manager_path(), descriptor)
            try:
                with patch.object(manager, "create", side_effect=create), patch.object(
                        manager, "inspect", side_effect=lambda name: head.snapshot()), patch.object(
                        manager, "_head_call", side_effect=lambda name, request, **kwargs: head(request)):
                    def cli(client, action, choose=False):
                        args = [sys.executable, "-m", "verona.agent", action, "--client", client]
                        if action == "join":
                            args += ["--no-open"] if choose else ["--head", created_name]
                        if action == "shared-say":
                            args += ["--id", "1" * 32, "--timeout", "8",
                                     "--speaker", "WorkDesk" if client == self.a else "BookMaker"]
                        if action == "shared-profile":
                            args += ["--set"]
                        data = '{"settings":{"zoom":"0.8"}}' if action == "shared-profile" else "Fixture speech."
                        result = subprocess.run(args, input=data, capture_output=True,
                                                text=True, timeout=12)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertNotIn("clientToken", result.stdout)
                        return json.loads(result.stdout)
                    created_name = manager.join("0" * 32, self.ta, {}, new=True)["session"]
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        joined = list(pool.map(lambda c: cli(c, "join"), (self.a, self.b)))
                        self.assertEqual(len(creations), 1)
                        for client in (self.a, self.b):
                            self.assertEqual(cli(client, "shared-profile")["profileVersion"], 1)
                        spoken = list(pool.map(lambda c: cli(c, "shared-say"), (self.a, self.b)))
                    self.assertTrue(all(result["state"] == "completed" for result in spoken))
                    self.assertEqual(len(head.started), 2)
                    self.assertNotEqual(*head.started)
                    self.assertTrue(all(profile[0]["zoom"] == "0.8" for profile in head.speaking_profiles))
                    self.assertCountEqual(head.spoken, [
                        "From WorkDesk. Fixture speech.", "From BookMaker. Fixture speech."])
                    self.assertEqual(joined[1]["session"], created_name)
                    token = shared_client(self.a)["clientToken"]
                    self.assertNotIn(token, json.dumps(spoken + joined))
                    self.assertFalse(cli(self.a, "leave")["headClosed"])
                    original_join = manager.join
                    def expire_choice(*args, **kwargs):
                        result = original_join(*args, **kwargs)
                        if result.get("state") == "choosing":
                            manager.choices[args[0]]["deadline"] = time.monotonic() - .01
                            result["secondsRemaining"] = 0
                        return result
                    with patch.object(manager, "join", side_effect=expire_choice):
                        timed = cli("c" * 32, "join", choose=True)
                    self.assertNotEqual(timed["session"], created_name)
                    self.assertEqual(creations, [created_name, timed["session"]])
            finally:
                for broker in manager.brokers.values():
                    broker.close()
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()


if __name__ == "__main__":
    unittest.main()
