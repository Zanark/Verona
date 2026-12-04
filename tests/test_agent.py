import http.client
import io
import json
import os
import socket
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from tests.test_local_server import FixtureEngine
from verona.agent import (AgentError, attributed_speech, call, diagnose_manager, main, manager_path,
                          private_descriptor, read_descriptor, recover_manager, session_path)
from verona.agent_host import AgentBridge
from verona.server import LocalServer, State
from verona.speech import Speech, package_pcm


class AgentSpeechAttributionTests(unittest.TestCase):
    def test_explicit_expressions_survive_both_cli_routes(self):
        for command, selector in (("say", "--session"), ("shared-say", "--client")):
            for expression in ("happy", "cheekiness"):
                with (self.subTest(command=command, expression=expression),
                      patch("sys.argv", ["agent", command, selector, "b" * 32,
                                         "--speaker", "Qualification", "--id", "a" * 32,
                                         "--expression", expression, "--intensity", ".4", "--gain", "2"]),
                      patch("sys.stdin", io.TextIOWrapper(io.BytesIO(b"A fixed fixture."), encoding="utf-8")),
                      patch("verona.agent.read_descriptor", return_value={"fixture": True}),
                      patch("verona.agent.shared_client", return_value={"client": "b" * 32}),
                      patch("verona.agent.call", return_value={"state": "completed"}) as request,
                      patch("builtins.print")):
                    main()
                sent = request.call_args.args[1]
                speech = sent["speech"] if command == "shared-say" else sent
                self.assertEqual((speech["expression"], speech["intensity"], speech["gain"]),
                                 (expression, .4, 2))
                self.assertEqual(speech["text"], "From Qualification. A fixed fixture.")

    def test_long_playback_waits_by_default_and_accepts_explicit_large_budgets(self):
        for command, selector in (("say", "--session"), ("shared-say", "--client")):
            for options in ([], ["--timeout", "1200"]):
                playing = {"state": "playing", "version": 1}
                completed = {"state": "completed", "version": 2}
                with (self.subTest(command=command, options=options),
                      patch("sys.argv", ["agent", command, selector, "b" * 32,
                                         "--speaker", "BookMaker", "--id", "a" * 32, *options]),
                      patch("sys.stdin", io.TextIOWrapper(io.BytesIO(b"An update."), encoding="utf-8")),
                      patch("verona.agent.read_descriptor", return_value={"fixture": True}),
                      patch("verona.agent.shared_client", return_value={"client": "b" * 32}),
                      patch("verona.agent.time.monotonic", side_effect=[0, 1000, 1001]),
                      patch("verona.agent.call", side_effect=[
                          playing, {"request": completed} if command == "shared-say" else completed]) as request,
                      patch("builtins.print")):
                    main()
                self.assertEqual([call.args[1]["action"] for call in request.call_args_list],
                                 [command, "shared-status" if command == "shared-say" else "wait"])

    def test_explicit_wait_deadline_still_cancels_only_its_request(self):
        for command, selector in (("say", "--session"), ("shared-say", "--client")):
            with (self.subTest(command=command),
                  patch("sys.argv", ["agent", command, selector, "b" * 32,
                                     "--speaker", "BookMaker", "--id", "a" * 32, "--timeout", "1"]),
                  patch("sys.stdin", io.TextIOWrapper(io.BytesIO(b"An update."), encoding="utf-8")),
                  patch("verona.agent.read_descriptor", return_value={"fixture": True}),
                  patch("verona.agent.shared_client", return_value={"client": "b" * 32}),
                  patch("verona.agent.time.monotonic", side_effect=[0, 2]),
                  patch("verona.agent.call", side_effect=[{"state": "playing", "version": 1},
                                                         {"state": "cancelling"}]) as request,
                  patch("sys.stderr", new_callable=io.StringIO),
                  self.assertRaises(SystemExit)):
                main()
            self.assertEqual(request.call_args.args[1]["action"],
                             "shared-stop" if command == "shared-say" else "cancel")
            self.assertEqual(request.call_args.args[1]["id"], "a" * 32)

    def test_readable_name_is_part_of_the_same_bounded_utterance(self):
        prefix = "From WorkDesk. "
        self.assertEqual(attributed_speech(" WorkDesk ", b"\xef\xbb\xbfThe build is ready.\r\n"),
                         prefix + "The build is ready.")
        self.assertEqual(len(attributed_speech("WorkDesk", b"x" * (280 - len(prefix)))), 280)
        with self.assertRaisesRegex(ValueError, "attribution"):
            attributed_speech("WorkDesk", b"x" * (281 - len(prefix)))
        for raw in (b"", b"\xff", b"x" * 8193):
            with self.subTest(rawLength=len(raw)), self.assertRaises(ValueError):
                attributed_speech("WorkDesk", raw)

    def test_invalid_or_machine_identity_never_becomes_a_spoken_label(self):
        for name in ("", " ", "12345", "a" * 61, "Work\nDesk", "Work\tDesk",
                     "a" * 32, "01234567-89ab-cdef-0123-456789abcdef",
                     "Agent-" + "A" * 32, "Chat 01234567-89AB-CDEF-0123-456789ABCDEF"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "readable"):
                attributed_speech(name, b"An update.")

    def test_both_cli_routes_require_a_label_and_reject_bad_names_before_rpc(self):
        for command, selector in (("say", "--session"), ("shared-say", "--client")):
            for label in ([], ["--speaker", "a" * 32]):
                with (self.subTest(command=command, label=label),
                      patch("sys.argv", ["agent", command, selector, "b" * 32, *label]),
                      patch("sys.stdin", io.TextIOWrapper(io.BytesIO(b"An update."), encoding="utf-8")),
                      patch("verona.agent.read_descriptor") as descriptor,
                      patch("verona.agent.call") as request,
                      patch("sys.stderr", new_callable=io.StringIO),
                      self.assertRaises(SystemExit)):
                    main()
                descriptor.assert_not_called()
                request.assert_not_called()

    def test_dedicated_cli_sends_one_prefixed_request_without_new_protocol_fields(self):
        with (patch("sys.argv", ["agent", "say", "--session", "Arlo", "--speaker", "BookMaker",
                                 "--id", "a" * 32]),
              patch("sys.stdin", io.TextIOWrapper(io.BytesIO(b"The book is ready."), encoding="utf-8")),
              patch("verona.agent.read_descriptor", return_value={"fixture": True}),
              patch("verona.agent.call", return_value={"state": "completed"}) as request,
              patch("builtins.print")):
            main()
        self.assertEqual(request.call_count, 1)
        self.assertEqual(request.call_args.args[1], {
            "action": "say", "id": "a" * 32, "text": "From BookMaker. The book is ready.",
            "voice": None, "expression": "neutral", "intensity": .35, "gain": 4, "mode": "face"})


class AgentTests(unittest.TestCase):
    def test_shared_live_mutations_use_manager_key_lane_without_native_replay(self):
        for command, options, stdin, payload in (
                ("configure", ["--mesh-color", "#123"], b"",
                 {"action": "configure", "colors": {"mesh": "#112233"}}),
                ("settings", ["--set"], b'{"zoom":"0.8"}',
                 {"action": "settings", "settings": {"zoom": "0.8"}}),
                ("close", [], b"", {"action": "close"})):
            with (self.subTest(command=command),
                  patch("sys.argv", ["agent", command, "--session", "Arlo", *options]),
                  patch("sys.stdin", io.TextIOWrapper(io.BytesIO(stdin), encoding="utf-8")),
                  patch("verona.agent.read_descriptor", side_effect=[{"native": True}, {"manager": True}]),
                  patch("verona.agent.call", side_effect=[{"sharing": True}, {"state": "idle"}]) as request,
                  patch("builtins.print")):
                main()
            self.assertEqual(request.call_args_list[0].args, ({"native": True}, {"action": "status"}))
            self.assertEqual(request.call_args_list[1].args,
                             ({"manager": True}, {**payload, "session": "Arlo"}))

    def test_open_manager_only_opens_a_verified_existing_endpoint(self):
        descriptor = {"port": 12345, "token": "private-fixture"}
        with (patch("sys.argv", ["agent", "open-manager"]),
              patch("verona.agent.read_descriptor", return_value=descriptor),
              patch("verona.agent.call", return_value={"manager": True, "ready": True}) as request,
              patch("webbrowser.open", return_value=True) as browser,
              patch("builtins.print")):
            main()
            request.assert_called_once_with(descriptor, {"action": "status"}, timeout=2)
            browser.assert_called_once_with("http://127.0.0.1:12345/#private-fixture")
        for result in ({"manager": False, "ready": True}, {"manager": True, "ready": False}):
            with (patch("sys.argv", ["agent", "open-manager"]),
                  patch("verona.agent.read_descriptor", return_value=descriptor),
                  patch("verona.agent.call", return_value=result),
                  patch("webbrowser.open") as browser,
                  patch("verona.agent.recover_manager") as recover,
                  patch("builtins.print"), self.assertRaises(SystemExit)):
                main()
            browser.assert_not_called()
            recover.assert_not_called()
        with (patch("sys.argv", ["agent", "open-manager"]),
              patch("verona.agent.read_descriptor", return_value=descriptor),
              patch("verona.agent.call", return_value={"manager": True, "ready": True}),
              patch("webbrowser.open", return_value=False) as browser,
              patch("verona.agent.recover_manager") as recover,
              patch("builtins.print"), self.assertRaises(SystemExit)):
            main()
        browser.assert_called_once()
        recover.assert_not_called()

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.state = State(FixtureEngine(), [{"name": "Kokoro Heart", "culture": "en-US"}])
        self.bridge = AgentBridge(self.state, Path(self.directory.name) / "session.json", Mock())
        self.state.agent = self.bridge
        self.sent = []
        self.bridge._send = self.sent.append
        self.server = LocalServer(0, self.state)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": .01})
        self.thread.start()
        self.identifier = "a" * 32

    def tearDown(self):
        self.bridge.close()
        self.state.stop.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.assertFalse(self.thread.is_alive())
        self.directory.cleanup()

    def request(self, data, path="/api/agent", **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request("POST", path, json.dumps(data), {
                "Origin": self.server.origin, "X-Verona-Token": self.state.token,
                "Content-Type": "application/json", **headers,
            })
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def say(self, **changes):
        self.bridge.ready = True
        payload = {"action": "say", "id": self.identifier, "text": "hello", "voice": None,
                   "expression": "neutral", "intensity": .35, "gain": 4, "mode": "face"}
        payload.update(changes)
        return payload

    def event(self, state, **values):
        self.bridge.event({"event": "job", "id": self.identifier, "state": state, **values})

    def test_explicit_host_auth_and_status_do_not_take_the_generation_lock(self):
        self.state.agent = None
        self.assertEqual(self.request({"action": "status"})[0], 404)
        self.state.agent = self.bridge
        self.assertEqual(self.request({"action": "status"},
                                      **{"X-Verona-Token": "wrong"})[0], 403)
        self.assertEqual(self.request({"action": "status"},
                                      **{"Origin": "https://other.example"})[0], 403)
        self.state.busy.acquire()
        try:
            status, body = self.request({"action": "status"})
            self.assertEqual(status, 200)
            self.assertFalse(body["ready"])
        finally:
            self.state.busy.release()
        self.assertFalse(self.sent)

    def test_idempotent_request_no_queue_no_early_completion_and_versioned_wait(self):
        payload = self.say()
        self.assertEqual(self.request(payload)[1]["state"], "generating")
        self.assertEqual(self.request(payload)[1]["state"], "generating")
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.request(self.say(id="b" * 32))[0], 409)
        self.assertEqual(self.request(self.say(text="different"))[0], 400)
        self.event("playing")
        snapshot = self.bridge.command({"action": "status"})
        self.assertEqual(snapshot["state"], "playing")
        result = []
        waiter = threading.Thread(target=lambda: result.append(self.bridge.command({
            "action": "wait", "id": self.identifier, "version": snapshot["version"], "seconds": 1})))
        waiter.start()
        self.event("completed", cacheHit=False)
        waiter.join(timeout=2)
        self.assertFalse(waiter.is_alive())
        self.assertEqual(result[0]["state"], "completed")
        self.assertEqual(self.request(payload)[1]["state"], "completed")
        self.assertEqual(len(self.sent), 1)
        self.assertNotIn("text", json.dumps(result))

    def test_cancel_is_owned_stays_busy_until_ack_and_old_ids_do_not_replay(self):
        self.request(self.say())
        self.assertEqual(self.request({"action": "cancel", "id": "b" * 32})[0], 400)
        _, body = self.request({"action": "cancel", "id": self.identifier})
        self.assertEqual(body["state"], "cancelling")
        self.assertTrue(self.bridge.generation_stop(self.identifier).is_set())
        self.assertEqual(self.request(self.say(id="b" * 32))[0], 409)
        self.event("failed", error="cancelled during generation")
        self.assertEqual(self.request({"action": "status"})[1]["state"], "cancelled")
        self.assertEqual(self.request(self.say(id="b" * 32))[0], 200)
        self.assertEqual(self.request({"action": "wait", "id": self.identifier,
                                      "version": 0, "seconds": 1})[0], 400)

    def test_invalid_inputs_are_not_accepted_as_defaults_or_queued(self):
        for changes in ({"voice": False}, {"voice": ""}, {"intensity": float("nan")},
                        {"gain": True}, {"mode": "other"}, {"expression": "happy+sad"},
                        {"mode": "voice", "expression": "happy"}, {"id": "../other"}):
            self.assertEqual(self.request(self.say(**changes))[0], 400, changes)
        self.assertFalse(self.sent)
        self.assertIsNone(self.state.speech)

    def test_omitted_cli_voice_uses_current_head_selection_not_global_hazel(self):
        self.state.voices.append({"name": "second", "culture": "en-GB"})
        self.bridge.controls = [{"id": "voice", "value": "second"}]
        self.assertEqual(self.request(self.say())[0], 200)
        self.assertEqual(self.sent[-1]["voice"], "second")
        self.assertEqual(self.bridge.snapshot()["voice"], "second")

    def test_cancelled_synthesis_does_not_replace_the_previous_ram_sample(self):
        self.request(self.say())
        old_pcm = bytes(1600)
        old = Speech(package_pcm(old_pcm), old_pcm, "fixture")
        self.state.speech = old
        def synthesize(*args):
            self.bridge.job["cancel"].set()
            return Speech(package_pcm(bytes(3200)), bytes(3200), "fixture")
        self.state.synthesizer = synthesize
        with patch.object(self.state.engine, "generate") as generate:
            status, _ = self.request({
                "text": "new", "voice": "Kokoro Heart", "expression": "neutral",
                "intensity": .35, "agentRequestId": self.identifier}, path="/api/generate")
        self.assertEqual(status, 503)
        self.assertIs(self.state.speech, old)
        generate.assert_not_called()
        self.assertFalse(self.state.busy.locked())

    def test_voice_selection_cannot_interrupt_another_active_native_request(self):
        self.state.voices.append({"name": "Kokoro Bella", "culture": "en-US"})
        self.assertEqual(self.request(self.say())[0], 200)
        status, _ = self.request({"voice": "Kokoro Bella"}, path="/api/voice")
        self.assertEqual(status, 409)
        self.assertEqual(self.state.default_voice, "Kokoro Heart")
        status, _ = self.request({"voice": "Kokoro Bella", "agentRequestId": self.identifier},
                                 path="/api/voice")
        self.assertEqual(status, 200)
        self.assertEqual(self.state.default_voice, "Kokoro Bella")

    def test_private_descriptor_is_exclusive_bounded_and_never_accepts_arbitrary_urls(self):
        path = Path(self.directory.name) / "test.json"
        data = {"version": 1, "port": 12345, "token": "a" * 43, "pid": 42, "instance": "f" * 32}
        private_descriptor(path, data)
        self.assertEqual(read_descriptor(path), data)
        with self.assertRaises(OSError):
            private_descriptor(path, dict(data, token="b" * 43))
        self.assertEqual(read_descriptor(path), data)
        for value in (dict(data, port=True), dict(data, url="https://other.example"),
                      dict(data, token="bad"), dict(data, port=0)):
            path.write_text(json.dumps(value))
            with self.assertRaises(AgentError):
                read_descriptor(path)
        path.write_text("x" * 2049)
        with self.assertRaises(AgentError):
            read_descriptor(path)
        with patch.dict(os.environ, {"LOCALAPPDATA": self.directory.name}):
            for name in ("../escape", "", "space name"):
                with self.assertRaises(ValueError):
                    session_path(name)

    def test_client_does_not_import_neural_or_speech_dependencies(self):
        subprocess.run([sys.executable, "-c",
                        "import sys, verona.agent; "
                        "assert not {'numpy','onnxruntime','verona.speech','verona.engine'} & sys.modules.keys()"],
                       check=True, timeout=10)

    def test_native_socket_auth_push_and_disconnect_are_explicit(self):
        port = self.bridge.listen()
        self.bridge.attach(Mock(), self.server)
        with socket.create_connection(("127.0.0.1", port), timeout=3) as native:
            native.sendall((json.dumps({"token": self.state.token}) + "\n"
                            + json.dumps({"event": "ready"}) + "\n").encode())
            with self.bridge.condition:
                self.assertTrue(self.bridge.condition.wait_for(lambda: self.bridge.ready, timeout=2))
            del self.bridge._send
            result = self.bridge.command(self.say())
            self.assertEqual(result["state"], "generating")
            self.assertEqual(json.loads(native.recv(8192))["text"], "hello")
        with self.bridge.condition:
            self.assertTrue(self.bridge.condition.wait_for(lambda: bool(self.bridge.fault), timeout=2))
        snapshot = self.bridge.command({"action": "status"})
        self.assertFalse(snapshot["ready"])
        self.assertEqual(snapshot["state"], "failed")
        self.assertIn("exited", snapshot["error"])
        self.assertTrue(self.bridge.job["cancel"].is_set())

    def test_rejected_native_auth_is_not_left_silently_starting(self):
        port = self.bridge.listen()
        self.bridge.attach(Mock(), self.server)
        with socket.create_connection(("127.0.0.1", port), timeout=3) as native:
            native.sendall(json.dumps({"token": "wrong"}).encode() + b"\n")
            with self.bridge.condition:
                self.assertTrue(self.bridge.condition.wait_for(lambda: bool(self.bridge.fault), timeout=2))
        self.assertIn("authentication", self.bridge.snapshot()["error"])
        self.assertFalse(self.sent)

    def test_descriptor_cleanup_survives_worker_cleanup_failure(self):
        self.bridge.descriptor = {
            "version": 1, "port": 12345, "token": "a" * 43, "pid": 42, "instance": "f" * 32}
        private_descriptor(self.bridge.path, self.bridge.descriptor)
        self.bridge.speech.close.side_effect = RuntimeError("fixture worker cleanup failure")
        try:
            with self.assertRaisesRegex(RuntimeError, "fixture worker"):
                self.bridge.close()
            self.assertFalse(self.bridge.path.exists())
        finally:
            self.bridge.speech.close.side_effect = None


class AgentClientDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.environment = patch.dict(os.environ, {"LOCALAPPDATA": self.directory.name})
        self.environment.start()
        self.descriptor = {"version": 1, "port": 12345, "token": "a" * 43,
                           "pid": 42, "instance": "f" * 32}

    def tearDown(self):
        self.environment.stop()
        self.directory.cleanup()

    def test_transport_diagnostics_distinguish_connect_and_post_connect_failures(self):
        for stage, error, expected in (
                ("connect", ConnectionRefusedError(), "connection-refused"),
                ("connect", TimeoutError(), "connect-timeout"),
                ("connect", OSError(), "connect-failed"),
                ("request", TimeoutError(), "response-timeout"),
                ("request", ConnectionRefusedError(), "connection-lost"),
                ("getresponse", ConnectionResetError(), "connection-lost"),
                ("getresponse", http.client.BadStatusLine("private capability"), "response-invalid")):
            with self.subTest(stage=stage, code=expected):
                with patch("verona.agent.http.client.HTTPConnection") as factory:
                    connection = factory.return_value
                    getattr(connection, stage).side_effect = error
                    with self.assertRaises(AgentError) as caught:
                        call(self.descriptor, {"action": "say", "text": "private text"})
                    self.assertEqual(caught.exception.code, expected)
                    self.assertNotIn("private", str(caught.exception))
                    connection.close.assert_called_once()
                    if stage == "connect":
                        connection.request.assert_not_called()
                    else:
                        connection.request.assert_called_once()
                    factory.assert_called_once()

    def test_authentication_and_malformed_responses_never_expose_response_body(self):
        for status, raw, expected in (
                (403, b'{"error":"private capability"}', "authentication-rejected"),
                (200, b'private text', "response-invalid"),
                (200, b'[]', "response-invalid"),
                (200, b'\xff', "response-invalid")):
            with self.subTest(status=status, raw=raw):
                with patch("verona.agent.http.client.HTTPConnection") as factory:
                    response = factory.return_value.getresponse.return_value
                    response.status = status
                    response.read.return_value = raw
                    with self.assertRaises(AgentError) as caught:
                        call(self.descriptor, {"action": "status"})
                    self.assertEqual(caught.exception.code, expected)
                    self.assertNotIn("private", str(caught.exception))

    def test_doctor_absent_invalid_and_unreadable_descriptors_are_explicit(self):
        self.assertEqual(diagnose_manager()["code"], "descriptor-absent")
        path = manager_path()
        path.parent.mkdir(parents=True)
        for raw in (b'{private', b'\xff', b'x' * 2049,
                    json.dumps(dict(self.descriptor, pid=2**32)).encode()):
            path.write_bytes(raw)
            before = path.read_bytes()
            diagnosis = diagnose_manager()
            self.assertEqual(diagnosis["code"], "descriptor-invalid")
            self.assertFalse(diagnosis["recoverable"])
            self.assertEqual(path.read_bytes(), before)
            self.assertNotIn("private", json.dumps(diagnosis))
        with patch.object(Path, "open", side_effect=PermissionError()):
            self.assertEqual(diagnose_manager()["code"], "descriptor-unreadable")

    def test_doctor_dead_owner_vs_live_unknown_and_responsive_endpoints(self):
        private_descriptor(manager_path(), self.descriptor)
        for process in ("exited", "running-or-reused", "unknown"):
            for code in ("connection-refused", "connect-timeout", "connect-failed",
                         "response-timeout", "connection-lost", "authentication-rejected",
                         "response-invalid"):
                with self.subTest(process=process, code=code):
                    with patch("verona.agent.descriptor_process_state", return_value=process), \
                            patch("verona.agent.call", side_effect=AgentError(code, "safe error")) as probe:
                        diagnosis = diagnose_manager()
                        self.assertEqual(diagnosis["recoverable"],
                                         process == "exited" and code.startswith(("connect-", "connection-refused")))
                        probe.assert_called_once_with(self.descriptor, {"action": "status"}, timeout=2)
                        self.assertTrue(manager_path().exists())
                        self.assertNotIn(self.descriptor["token"], json.dumps(diagnosis))
        with patch("verona.agent.descriptor_process_state", return_value="exited"), \
                patch("verona.agent.call", return_value={"manager": True, "ready": True}):
            self.assertTrue(diagnose_manager()["ready"])
            self.assertFalse(diagnose_manager()["recoverable"])
        with patch("verona.agent.descriptor_process_state", return_value="exited"), \
                patch("verona.agent.call", return_value={"ready": True}):
            self.assertEqual(diagnose_manager()["code"], "manager-unverified")

    def test_explicit_recovery_removes_only_dead_owner_manager_and_never_starts_anything(self):
        private_descriptor(manager_path(), self.descriptor)
        head = session_path("other-owner")
        private_descriptor(head, self.descriptor)
        with patch("verona.agent.descriptor_process_state", return_value="exited"), \
                patch("verona.agent.call", side_effect=AgentError("connect-timeout", "safe")):
            result = recover_manager()
        self.assertEqual(result["state"], "recovered")
        self.assertFalse(result["managerStarted"])
        self.assertFalse(manager_path().exists())
        self.assertEqual(read_descriptor(head), self.descriptor)

    def test_recovery_refuses_live_unknown_responding_or_changed_owner(self):
        path = manager_path()
        private_descriptor(path, self.descriptor)
        for process in ("running-or-reused", "unknown"):
            with patch("verona.agent.descriptor_process_state", return_value=process), \
                    patch("verona.agent.call", side_effect=AgentError("connection-refused", "safe")):
                with self.assertRaisesRegex(AgentError, "recovery refused"):
                    recover_manager()
                self.assertEqual(read_descriptor(path), self.descriptor)
        with patch("verona.agent.descriptor_process_state", return_value="exited"), \
                patch("verona.agent.call", return_value={"manager": True, "ready": True}):
            with self.assertRaisesRegex(AgentError, "recovery refused"):
                recover_manager()
        def replace(*args, **kwargs):
            path.write_text(json.dumps(dict(self.descriptor, instance="b" * 32)))
            raise AgentError("connection-refused", "safe")
        with patch("verona.agent.descriptor_process_state", return_value="exited"), \
                patch("verona.agent.call", side_effect=replace):
            with self.assertRaisesRegex(AgentError, "ownership changed"):
                recover_manager()
        self.assertEqual(read_descriptor(path)["instance"], "b" * 32)

    def test_cli_errors_have_stable_code_and_nonzero_status_without_traceback(self):
        for command in ("list", "doctor"):
            result = subprocess.run([sys.executable, "-m", "verona.agent", command],
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            diagnostic = json.loads(result.stdout if command == "doctor" else result.stderr)
            self.assertEqual(diagnostic["code"], "descriptor-absent")
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
