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
                          session_path, shared_client)
from verona.agent_host import AgentBridge
from verona.manager import ManagerHandler, SessionManager
from verona.server import LocalServer, State
from verona.shared import SharedHead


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

    def __call__(self, request):
        action = request["action"]
        with self.lock:
            if action == "status":
                return {"ready": True, "state": "idle"}
            if action == "say":
                if self.current and self.current["state"] not in ("completed", "cancelled"):
                    raise AssertionError("Two fixture speeches overlapped.")
                self.started.append(request["id"])
                self.spoken.append(request["text"])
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
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(lambda i: manager.join(f"{i:032x}", self.ta, {},
                                                              name=first["session"]), range(16)))
            spawn.assert_called_once()
            self.assertTrue(all(result["session"] == "Ada" for result in results))
            self.assertEqual(manager.brokers["Ada"].summary()["clients"], 16)
            with self.assertRaisesRegex(ValueError, "without creation overrides"):
                manager.join(self.b, self.tb, {"model": "mark"}, name="Ada")
        manager.brokers["Ada"].close()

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
                manager, "list", return_value=[]) as inventory:
            first = manager.join(self.a, self.ta, {})
            self.assertEqual(first["session"], "Ada")
            inventory.return_value = [{"session": "Ada", "ready": True}]
            choice = manager.join(self.b, self.tb, {})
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
            second = manager.join(self.b, self.tb, {})
            self.assertEqual(second["session"], "Arlo")
            third_client = "c" * 32
            choice = manager.join(third_client, self.ta, {})
            manager.choose(choice["choice"], "Ada")
            self.assertEqual(manager.join(third_client, self.ta, {})["session"], "Ada")
            with self.assertRaises(ValueError):
                manager.choose(choice["choice"], "Ada")
            self.assertEqual(spawn.call_count, 2)
            self.assertTrue(all(name.isalpha() for name in manager.brokers))
            fourth = "d" * 32
            manager.join(fourth, self.ta, {})
            manager.command({"action": "leave", "client": fourth, "clientToken": self.ta})
            self.assertNotIn(fourth, manager.choices)
            fifth = "e" * 32
            pending = manager.join(fifth, self.ta, {})
            manager.join(fifth, self.ta, {}, name="Ada")
            self.assertNotIn(fifth, manager.choices)
            with self.assertRaises(ValueError):
                manager.choose(pending["choice"], "Arlo")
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
                        manager, "inspect", return_value={"ready": True}), patch.object(
                        manager, "_head_call", side_effect=lambda name, request: head(request)):
                    def cli(client, action, choose=False):
                        args = [sys.executable, "-m", "verona.agent", action, "--client", client]
                        if action == "join":
                            args += ["--no-open"] if choose else ["--head", "Ada"]
                        if action == "shared-say":
                            args += ["--id", "1" * 32, "--timeout", "8",
                                     "--speaker", "WorkDesk" if client == self.a else "BookMaker"]
                        result = subprocess.run(args, input="Fixture speech.", capture_output=True,
                                                text=True, timeout=12)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertNotIn("clientToken", result.stdout)
                        return json.loads(result.stdout)
                    manager.join("0" * 32, self.ta, {}, new=True)
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        joined = list(pool.map(lambda c: cli(c, "join"), (self.a, self.b)))
                        self.assertEqual(len(creations), 1)
                        spoken = list(pool.map(lambda c: cli(c, "shared-say"), (self.a, self.b)))
                    self.assertTrue(all(result["state"] == "completed" for result in spoken))
                    self.assertEqual(len(head.started), 2)
                    self.assertNotEqual(*head.started)
                    self.assertCountEqual(head.spoken, [
                        "From WorkDesk. Fixture speech.", "From BookMaker. Fixture speech."])
                    self.assertEqual(joined[1]["session"], "Ada")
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
                    self.assertEqual(timed["session"], "Arlo")
                    self.assertEqual(creations, ["Ada", "Arlo"])
            finally:
                for broker in manager.brokers.values():
                    broker.close()
                server.shutdown()
                thread.join(timeout=5)
                server.server_close()


if __name__ == "__main__":
    unittest.main()
