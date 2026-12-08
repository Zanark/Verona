import json
import http.client
import os
import signal
import subprocess
import sys
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from verona.agent import AgentError, private_descriptor
from verona.agent_host import AgentBridge
from verona.manager import ManagerHandler, SessionManager, existing_manager
from verona.server import LocalServer, State
from verona.session_config import MODELS, appearance, colors_patch


class SessionTests(unittest.TestCase):
    def test_random_creation_resolves_once_and_forwards_the_confirmed_model(self):
        for model in MODELS:
            for selection in ({}, {"model": "random"}):
                with (self.subTest(model=model, selection=selection),
                      tempfile.TemporaryDirectory() as directory,
                      patch.dict(os.environ, {"LOCALAPPDATA": directory}),
                      patch("verona.session_config.secrets.choice", return_value=model) as choose,
                      patch("verona.manager.subprocess.Popen") as spawn):
                    spawn.return_value.poll.return_value = None
                    manager = SessionManager()
                    manager.voices = [{"name": "Kokoro Heart", "culture": "en-US"}]
                    result = manager.command({"action": "create", "session": "Fixture", "colors": {}, **selection})
                    command = spawn.call_args.args[0]
                    self.assertEqual(result["appearance"]["model"], model)
                    self.assertEqual(command[command.index("--model") + 1], model)
                    choose.assert_called_once_with(tuple(MODELS))

    def test_explicit_and_invalid_creation_models_never_draw_randomly(self):
        with (tempfile.TemporaryDirectory() as directory,
              patch.dict(os.environ, {"LOCALAPPDATA": directory}),
              patch("verona.session_config.secrets.choice") as choose,
              patch("verona.manager.subprocess.Popen") as spawn):
            spawn.return_value.poll.return_value = None
            for model in ("claire", "akari", None, "missing", []):
                manager = SessionManager()
                manager.voices = [{"name": "Kokoro Heart", "culture": "en-US"}]
                request = {"action": "create", "session": "Fixture", "model": model, "colors": {}}
                if isinstance(model, str) and model in MODELS:
                    self.assertEqual(manager.command(request)["appearance"]["model"], model)
                else:
                    with self.assertRaises(ValueError):
                        manager.command(request)
            self.assertEqual(spawn.call_count, 2)
            choose.assert_not_called()

    def test_cli_new_head_defaults_to_random_but_preserves_explicit_choices(self):
        from verona.agent import main
        for model in (None, "random", "claire", "akari"):
            flags = [] if model is None else ["--model", model]
            with (self.subTest(model=model),
                  patch.object(sys, "argv", ["agent", "create", "--session", "Fixture", *flags]),
                  patch("verona.agent.read_descriptor", return_value={}),
                  patch("verona.agent.call", return_value={}) as send, patch("builtins.print")):
                main()
                self.assertEqual(send.call_args.args[1]["model"], model or "random")
            with (patch.object(sys, "argv", ["agent", "host", "--session", "Fixture", *flags]),
                  patch("verona.agent_host.host") as host):
                main()
                self.assertEqual(host.call_args.kwargs["model"], model or "random")

    def test_direct_host_uses_one_random_model_for_engine_adapter_and_appearance(self):
        from verona.agent_host import host
        for model in ("mark", "akari"):
            with (self.subTest(model=model), tempfile.TemporaryDirectory() as directory,
                  patch("verona.maintenance.ensure_available"),
                  patch("verona.maintenance.ensure_head_allowed"),
                  patch("verona.voice_ownership.ensure_compatible_heads"),
                  patch("verona.session_config.secrets.choice", return_value=model) as choose,
                  patch("verona.lifecycle.parent_lifetime") as lifetime,
                  patch("verona.agent_host.SpeechWorker") as worker,
                  patch("verona.voice_ownership.VoiceOwner"),
                  patch("verona.agent_host.FaceEngine") as engine,
                  patch("verona.variants.prepare_variant") as variant,
                  patch("verona.desktop.run_desktop") as desktop):
                lifetime.return_value.__enter__.return_value = threading.Event()
                worker.return_value.voices = [{"name": "Kokoro Heart"}]
                host(Path(directory) / "Fixture.json")
                choose.assert_called_once_with(tuple(MODELS))
                engine.assert_called_once_with("mark" if model == "mark" else "claire")
                self.assertEqual(variant.call_args.args[1], model)
                self.assertEqual(desktop.call_args.args[0].appearance["model"], model)

    def test_akari_creation_forwards_the_catalog_choice_to_the_native_host(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}), patch(
                "verona.manager.subprocess.Popen") as spawn:
            spawn.return_value.poll.return_value = None
            manager = SessionManager()
            manager.voices = [{"name": "Kokoro Heart", "culture": "en-US"}]
            result = manager.command({"action": "create", "session": "Fixture", "model": "akari", "colors": {}})
            self.assertEqual(result["appearance"]["model"], "akari")
            command = spawn.call_args.args[0]
            self.assertEqual(command[command.index("--model") + 1], "akari")

    def test_dead_external_head_cannot_block_new_voice_but_unknown_owner_still_does(self):
        from verona.agent import session_path
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            stale = session_path("old-external")
            private_descriptor(stale, {"version": 1, "port": 12345, "token": "a" * 43,
                                      "pid": 42, "instance": "f" * 32})
            for process in ("running-or-reused", "unknown", "exited"):
                with patch("verona.manager.descriptor_process_state", return_value=process), patch(
                        "verona.manager.call", side_effect=AgentError("connect-timeout", "safe")), patch(
                        "verona.manager.subprocess.Popen") as spawn, patch("builtins.print"):
                    spawn.return_value.poll.return_value = None
                    manager = SessionManager()
                    manager.voices = [{"name": "Kokoro Heart", "culture": "en-US"}]
                    if process == "exited":
                        result = manager.create("new-head", "claire", {})
                        self.assertEqual(result["exitedSessions"], ["old-external"])
                        self.assertEqual(result["voice"], "Kokoro Heart")
                        spawn.assert_called_once()
                    else:
                        with self.assertRaises(AgentError):
                            manager.create("new-head", "claire", {})
                        spawn.assert_not_called()
                    self.assertTrue(stale.exists())

    def test_isolated_manager_hard_exit_recovers_on_next_explicit_launch(self):
        from verona.agent import call, manager_path, read_descriptor
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            children, descriptors = [], []
            with (Path(directory) / "manager-test.log").open("w+b") as output:
                def start(previous=None):
                    child = subprocess.Popen(
                        [sys.executable, "-m", "verona.manager", "--no-open"],
                        stdin=subprocess.DEVNULL, stdout=output, stderr=output)
                    children.append(child)
                    deadline = time.monotonic() + 15
                    while time.monotonic() < deadline:
                        if child.poll() is not None:
                            self.fail(f"Isolated manager exited early: {child.returncode}")
                        if manager_path().exists():
                            descriptor = read_descriptor(manager_path())
                            if descriptor["instance"] != previous:
                                descriptors.append(descriptor)
                                try:
                                    status = call(descriptor, {"action": "status"}, timeout=.2)
                                except AgentError:
                                    pass
                                else:
                                    if status.get("ready") and status.get("manager"):
                                        return child, descriptor
                        time.sleep(.05)
                    self.fail("Isolated manager did not become ready in 15 seconds.")
                try:
                    first, old = start()
                    os.kill(old["pid"], signal.SIGTERM)
                    first.wait(timeout=5)
                    self.assertTrue(manager_path().exists())
                    second, current = start(old["instance"])
                    self.assertNotEqual(current["instance"], old["instance"])
                    self.assertEqual(call(current, {"action": "list"})["sessions"], [])
                    reuse = subprocess.run(
                        [sys.executable, "-m", "verona.manager", "--no-open"],
                        capture_output=True, timeout=5)
                    self.assertEqual(reuse.returncode, 0)
                    self.assertEqual(read_descriptor(manager_path()), current)
                    self.assertIsNone(second.poll())
                    call(current, {"action": "shutdown"})
                    second.wait(timeout=5)
                    self.assertFalse(manager_path().exists())
                finally:
                    from verona.agent import descriptor_process_state
                    for descriptor in {d["pid"]: d for d in descriptors}.values():
                        if descriptor_process_state(descriptor["pid"]) == "running-or-reused":
                            os.kill(descriptor["pid"], signal.SIGTERM)
                    for child in children:
                        if child.poll() is None:
                            child.terminate()
                        child.wait(timeout=5)

    def test_explicit_startup_reuses_ready_manager_and_recovers_only_transport_failure(self):
        from verona.agent import manager_path
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            descriptor = {"version": 1, "port": 12345, "token": "a" * 43,
                          "pid": 42, "instance": "f" * 32}
            self.assertIsNone(existing_manager())
            private_descriptor(manager_path(), descriptor)
            with patch("verona.manager.call", return_value={"ready": True, "manager": True}), patch(
                    "verona.manager.recover_manager") as recover:
                self.assertEqual(existing_manager(), descriptor)
                recover.assert_not_called()
            for result in ({"ready": False, "manager": True}, {"ready": True}, {}):
                with patch("verona.manager.call", return_value=result), patch(
                        "verona.manager.recover_manager") as recover:
                    with self.assertRaises(RuntimeError):
                        existing_manager()
                    recover.assert_not_called()
            for code in ("connection-refused", "connect-timeout", "connect-failed",
                         "response-timeout", "authentication-rejected", "response-invalid"):
                with self.subTest(code=code):
                    with patch("verona.manager.call", side_effect=AgentError(code, "safe")), patch(
                            "verona.manager.recover_manager",
                            return_value={"message": "fixture recovery"}) as recover, patch("builtins.print"):
                        if code.startswith("connect"):
                            self.assertIsNone(existing_manager())
                            recover.assert_called_once()
                        else:
                            with self.assertRaises(AgentError):
                                existing_manager()
                            recover.assert_not_called()
            self.assertEqual(json.loads(manager_path().read_text()), descriptor)

    def test_manager_import_does_not_load_numerical_models_or_adapters(self):
        result = subprocess.run([sys.executable, "-c", """
import sys
from verona.manager import SessionManager
assert not SessionManager().children
assert not any(name in sys.modules for name in (
    'numpy', 'onnxruntime', 'verona.engine',
    'scripts.mpfb_motion_transfer', 'scripts.claire_reference_study',
    'verona.anime', 'scripts.anime_claire'))
"""], capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_partial_colors_are_validated_without_mutation_and_default_is_explicit(self):
        source = {"hair": " #f0c ", "lips": None}
        self.assertEqual(colors_patch(source), {"hair": "#FF00CC", "lips": None})
        self.assertEqual(source, {"hair": " #f0c ", "lips": None})
        for value in ({"hair": True}, {"other": "#FFF"}, {"hair": "#12345"}, []):
            with self.assertRaises(ValueError):
                colors_patch(value)
        with self.assertRaises(ValueError):
            appearance("missing")
        with self.assertRaises(ValueError):
            appearance("robot")

    def test_creation_policy_is_strict_default_off_and_forwarded_to_host(self):
        self.assertFalse(appearance()["performanceMode"])
        self.assertTrue(appearance(performance_mode=True)["performanceMode"])
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}), patch(
                "verona.manager.subprocess.Popen") as spawn:
            spawn.return_value.poll.return_value = None
            manager = SessionManager()
            manager.voices = [{"name": "Kokoro Heart", "culture": "en-US"}]
            for value in ("true", 1, None):
                with self.assertRaises(ValueError):
                    manager.command({"action": "create", "session": "bad", "model": "claire",
                                     "colors": {}, "performanceMode": value})
            spawn.assert_not_called()
            for index, value in enumerate((None, False, True)):
                manager.children.clear()
                request = {"action": "create", "session": f"case{index}", "model": "claire", "colors": {}}
                if value is not None:
                    request["performanceMode"] = value
                result = manager.command(request)
                self.assertEqual(result["appearance"]["performanceMode"], value is True)
                self.assertEqual("--performance-mode" in spawn.call_args.args[0], value is True)

    def test_live_performance_policy_change_is_rejected_even_with_stale_control_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            bridge = AgentBridge(State(Mock(), []), Path(directory) / "head.json", Mock())
            bridge.ready = True
            bridge.controls = [{"id": "performance-mode"}]
            bridge._send = Mock()
            with self.assertRaisesRegex(ValueError, "fixed at creation"):
                bridge.command({"action": "configure", "settings": {"performance-mode": True}})
            bridge._send.assert_not_called()
            bridge.close()

    def test_cli_creation_policy_requires_explicit_flag(self):
        from verona.agent import main
        for enabled in (False, True):
            args = ["agent", "create", "--session", "cli-choice"]
            if enabled:
                args.append("--performance-mode")
            with patch.object(sys, "argv", args), patch("verona.agent.read_descriptor", return_value={}), patch(
                    "verona.agent.call", return_value={}) as send, patch("builtins.print"):
                main()
            self.assertEqual(send.call_args.args[1].get("performanceMode", False), enabled)
            args[1] = "host"
            with patch.object(sys, "argv", args), patch("verona.agent_host.host") as host:
                main()
            self.assertEqual(host.call_args.kwargs["performance_mode"], enabled)

    def test_mouth_transparency_is_strict_default_off_and_creation_only(self):
        self.assertFalse(appearance()["mouthTransparency"])
        self.assertTrue(appearance(mouth_transparency=True)["mouthTransparency"])
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}), patch(
                "verona.manager.subprocess.Popen") as spawn:
            spawn.return_value.poll.return_value = None
            manager = SessionManager()
            manager.voices = [{"name": "Kokoro Heart", "culture": "en-US"}]
            for value in ("true", 1, None):
                with self.assertRaises(ValueError):
                    manager.command({"action": "create", "session": "bad", "model": "claire",
                                     "colors": {}, "mouthTransparency": value})
            spawn.assert_not_called()
            for index, value in enumerate((None, False, True)):
                manager.children.clear()
                request = {"action": "create", "session": f"mouth{index}", "model": "claire", "colors": {}}
                if value is not None:
                    request["mouthTransparency"] = value
                result = manager.command(request)
                self.assertEqual(result["appearance"]["mouthTransparency"], value is True)
                self.assertEqual("--mouth-transparency" in spawn.call_args.args[0], value is True)
            bridge = AgentBridge(State(Mock(), []), Path(directory)/"bridge.json", Mock())
            bridge.ready = True
            bridge.controls = [{"id": "mouth-transparency"}]
            bridge._send = Mock()
            with self.assertRaisesRegex(ValueError, "fixed at creation"):
                bridge.command({"action": "configure", "settings": {"mouth-transparency": True}})
            bridge._send.assert_not_called()
            bridge.close()

    def test_cli_mouth_transparency_requires_explicit_creation_flag(self):
        from verona.agent import main
        for enabled in (False, True):
            args = ["agent", "create", "--session", "cli-mouth"]
            if enabled:
                args.append("--mouth-transparency")
            with patch.object(sys, "argv", args), patch("verona.agent.read_descriptor", return_value={}), patch(
                    "verona.agent.call", return_value={}) as send, patch("builtins.print"):
                main()
            self.assertEqual(send.call_args.args[1].get("mouthTransparency", False), enabled)
            args[1] = "host"
            with patch.object(sys, "argv", args), patch("verona.agent_host.host") as host:
                main()
            self.assertEqual(host.call_args.kwargs["mouth_transparency"], enabled)

    def test_named_heads_and_confirmed_live_colors_do_not_cross_or_regenerate(self):
        with tempfile.TemporaryDirectory() as directory:
            states = [State(Mock(), []) for _ in range(2)]
            bridges = [AgentBridge(state, Path(directory) / f"{index}.json", Mock())
                       for index, state in enumerate(states)]
            first, second = bridges
            first.ready = second.ready = True
            sent = threading.Event()
            commands = []
            first._send = lambda command: (commands.append(command), sent.set())
            results = []
            worker = threading.Thread(target=lambda: results.append(first.command(
                {"action": "configure", "colors": {"hair": "#abc", "lips": "#F00"}})))
            worker.start()
            self.assertTrue(sent.wait(2))
            self.assertTrue(first.snapshot()["appearancePending"])
            first.event({"event": "appearance", "colors": commands[0]["colors"],
                         "revision": commands[0]["revision"]})
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(results[0]["appearance"]["colors"]["hair"], "#AABBCC")
            self.assertIsNone(second.appearance["colors"]["hair"])
            self.assertIsNone(first.job)
            states[0].engine.generate.assert_not_called()
            first.close()
            second.close()

    def test_native_control_failure_is_reported_without_poisoning_speech_host(self):
        with tempfile.TemporaryDirectory() as directory:
            bridge = AgentBridge(State(Mock(), []), Path(directory) / "head.json", Mock())
            bridge.ready = True
            bridge.controls = [{"id": "yaw"}]

            def acknowledge(message):
                bridge.event({"event": "controls", "controls": bridge.controls,
                              "revision": message["revision"], "error": "Unsupported angle."})
                bridge.event({"event": "controls", "controls": bridge.controls, "revision": None})
            bridge._send = acknowledge
            with self.assertRaisesRegex(RuntimeError, "Unsupported angle"):
                bridge.command({"action": "configure", "settings": {"yaw": "invalid"}})
            self.assertTrue(bridge.ready)
            self.assertIsNone(bridge.fault)
            self.assertIsNone(bridge.pending_appearance)
            with self.assertRaises(ValueError):
                bridge.command({"action": "configure", "settings": None})
            bridge.close()

    def test_manager_api_keeps_capability_and_origin_boundaries(self):
        state = State(None, [])
        server = LocalServer(0, state)
        server.RequestHandlerClass = ManagerHandler
        server.manager = SessionManager()
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
        thread.start()
        origin = f"http://127.0.0.1:{server.server_port}"
        try:
            for token, site, payload, expected in (
                ("", origin, {"action":"status"}, 403),
                ("", origin, {"action":"performance"}, 403),
                (state.token, "http://outside.invalid", {"action":"status"}, 403),
                (state.token, "http://outside.invalid", {"action":"performance-preview","session":"Arlo"}, 403),
                (state.token, origin, {"action":"status","extra":True}, 400),
                (state.token, origin, {"action":"status"}, 200),
            ):
                connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                connection.request("POST", "/api/agent", body=json.dumps(payload),
                    headers={"Origin":site,"X-Verona-Token":token,"Content-Type":"application/json"})
                response = connection.getresponse()
                self.assertEqual(response.status, expected)
                self.assertIn("img-src 'self' data:;", response.getheader("Content-Security-Policy"))
                self.assertIn("script-src 'self';", response.getheader("Content-Security-Policy"))
                response.read()
                connection.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(3)

    def test_manager_lists_external_sessions_without_exposing_capabilities(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}):
            from verona.agent import session_path
            data = {"version":1,"port":12345,"token":"a"*43,"pid":42,"instance":"b"*32}
            private_descriptor(session_path("external"), data)
            manager = SessionManager()
            with patch("verona.manager.call", return_value={"ready":True,"state":"idle",
                       "appearance":appearance("claire", {"eyes":"#00f"}, "external")}):
                sessions = manager.list()
                self.assertEqual(sessions[0]["appearance"]["model"], "claire")
                self.assertFalse(sessions[0]["owned"])
                self.assertNotIn(data["token"], json.dumps(sessions))
            with patch("verona.manager.call", side_effect=RuntimeError("stale")):
                self.assertEqual(manager.list()[0]["state"], "unavailable")
            manager.close()
            self.assertTrue(session_path("external").exists())

    def test_manager_rejects_unknown_fields_and_invalid_names_before_spawning(self):
        manager = SessionManager()
        with patch("verona.manager.subprocess.Popen") as spawn:
            for value in (
                {"action":"create","session":"../other","model":"claire","colors":{}},
                {"action":"create","session":"test","model":"unknown","colors":{}},
                {"action":"create","session":"test","model":"robot","colors":{}},
                {"action":"create","session":"test","model":"claire","colors":{"hair":"bad!"}},
                {"action":"shutdown","other":True},
            ):
                with self.assertRaises(ValueError):
                    manager.command(value)
            spawn.assert_not_called()
            manager.close()
            with self.assertRaisesRegex(RuntimeError, "closing"):
                manager.create("late", "claire", {})
            spawn.assert_not_called()

    def test_manager_reserves_unused_voices_while_heads_are_still_starting(self):
        from verona.agent import session_path
        from verona.local_voices import voice_metadata
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}), patch(
                "verona.manager.subprocess.Popen") as spawn:
            spawn.return_value.poll.return_value = None
            manager = SessionManager()
            manager.voices = voice_metadata()
            first = manager.create("one", "claire", {})
            self.assertEqual(manager.inspect("one")["voice"], first["voice"])
            private_descriptor(session_path("one"), {
                "version": 1, "port": 12345, "token": "a" * 43, "pid": 42, "instance": "b" * 32})
            with patch("verona.manager.call", return_value={"ready": False, "voice": ""}):
                second = manager.create("two", "mark", {})
            self.assertNotEqual(first["voice"], second["voice"])
            with patch("verona.manager.call", return_value={"ready": False, "voice": ""}):
                with self.assertRaisesRegex(ValueError, "already used"):
                    manager.create("three", "claire", {}, first["voice"])
            self.assertEqual(spawn.call_count, 2)
            with patch("verona.manager.call", return_value={"ready": True, "voice": "Kokoro Emma"}):
                third = manager.create("three", "claire", {})
            self.assertEqual(third["voice"], first["voice"])

    def test_unknown_existing_voice_occupancy_blocks_new_allocation(self):
        from verona.agent import session_path
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"LOCALAPPDATA": directory}), patch(
                "verona.manager.subprocess.Popen") as spawn:
            private_descriptor(session_path("external"), {
                "version": 1, "port": 12345, "token": "a" * 43, "pid": 42, "instance": "b" * 32})
            manager = SessionManager()
            manager.voices = [{"name": "Kokoro Heart", "culture": "en-US"}]
            with patch("verona.manager.call", return_value={"ready": True}):
                with self.assertRaisesRegex(RuntimeError, "omitted its voice"):
                    manager.create("new", "claire", {})
            spawn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
