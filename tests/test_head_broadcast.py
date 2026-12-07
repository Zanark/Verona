import os
import errno
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

from verona.agent import AgentError, manager_path, private_descriptor, session_path
from verona.head_events import (HeadEvents, acknowledge, client_path, consume, feed,
                                read, signed, verified, watch, write)
from verona.maintenance import maintenance_path
from verona.manager import SessionManager
from verona.recommission import checkpoint, operation_path, prepare, validate_bootstrap


class BroadcastTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        environment = patch.dict(os.environ, {"LOCALAPPDATA": temporary.name})
        environment.start()
        self.addCleanup(environment.stop)
        self.identity = {"client": "a" * 32, "clientToken": "b" * 43}
        self.manager = {"version": 1, "pid": 456, "port": 12345,
                        "instance": "c" * 32, "token": "d" * 43}
        self.head = {"version": 1, "pid": 123, "port": 12346,
                     "token": "e" * 43, "instance": "f" * 32}
        private_descriptor(manager_path(), self.manager)
        private_descriptor(session_path("Arlo"), self.head)
        self.events = HeadEvents(self.manager)
        self.events.attach(self.identity, "Arlo", {"colors": {"mesh": "#123456"}})
        self.registration = verified(read(client_path(self.identity["client"], "subscription.json")),
                                     self.manager["token"])

    def event(self, kind="recommissioned", **extra):
        event = {"eventId": "2" * 32, "operation": "3" * 32,
                 "session": "Arlo", "kind": kind, "memberships": [self.registration["membership"]],
                 "managerBefore": self.manager["instance"], "managerAfter": self.manager["instance"],
                 "headBefore": self.head["instance"], "headAfter": self.head["instance"],
                 "created": time.time(), **extra}
        return {"previous": signed(event, self.manager["token"]), "current": signed(event, self.manager["token"])}

    def test_join_automatically_enrolls_all_32_members_and_one_event_broadcasts_to_all(self):
        manager = SessionManager()
        manager.events = self.events
        ready = {"ready": True, "sharing": False, "voiceOwnership": 1}
        with patch.object(manager, "inspect", return_value=ready), patch.object(
                manager, "_head_call", return_value={"state": "shared"}):
            for index in range(32):
                result = manager.join(f"{index:032x}", f"{index:043d}", {}, "Arlo")
                self.assertTrue(result["lifecycle"]["subscribed"])
            with self.assertRaises(BlockingIOError):
                manager.join("f" * 32, "f" * 43, {}, "Arlo")
        # This setup's independently enrolled fixture client is not a broker member.
        client_path(self.identity["client"], "subscription.json").unlink()
        self.assertEqual(self.events.publish("Arlo", self.head["instance"], "recommissioned",
                                              "1" * 32, after=self.head["instance"]), 32)
        history = feed("Arlo")["events"]
        self.assertEqual(len(history), 1)
        event_id = history[0]["current"]["value"]["eventId"]
        self.assertEqual(len(history[0]["current"]["value"]["memberships"]), 32)
        self.assertEqual({r["pending"] for r in self.events.records("Arlo")}, {event_id})

    def test_successful_refresh_delivery_is_read_only_not_client_recovery_or_speech(self):
        self.events.publish("Arlo", self.head["instance"], "recommissioned", "1" * 32,
                            after=self.head["instance"])
        with patch("verona.head_events.call") as dispatch:
            result = consume(self.manager, self.identity, self.registration, feed("Arlo")["events"][-1])
            dispatch.assert_not_called()
        self.assertTrue(result["summaryRequired"])
        self.assertFalse(result["membershipRecoveredByVerona"])
        with patch("verona.head_events.call", return_value={"acknowledged": True}):
            self.assertEqual(acknowledge(self.identity, result["eventId"])["state"], "acknowledged")
        self.events.acknowledge(self.identity["client"], result["eventId"])
        self.assertIsNone(self.events.records("Arlo")[0]["pending"])

    def test_server_restores_membership_and_profile_before_one_broadcast(self):
        new = {**self.manager, "instance": "4" * 32, "token": "5" * 43}
        head = {**self.head, "instance": "6" * 32}
        write(manager_path(), new)
        write(session_path("Arlo"), head)
        events = HeadEvents(new)
        events.attach(self.identity, "Arlo", self.registration["profile"], saved=self.registration)
        events.prepare_event("Arlo", self.head["instance"], "recommissioned", "7" * 32,
                             previous=self.manager, after=head["instance"])()
        with patch("verona.head_events.call") as dispatch:
            result = consume(self.manager, self.identity, self.registration, feed("Arlo")["events"][-1])
            dispatch.assert_not_called()
        self.assertTrue(result["membershipRecoveredByVerona"])
        self.assertEqual(events.records("Arlo")[0]["profile"], self.registration["profile"])
        self.assertEqual(events.records("Arlo")[0]["membership"], self.registration["membership"])

    def test_terminal_failure_stale_wrong_owner_and_forgery_cannot_rejoin(self):
        with patch("verona.head_events.call") as dispatch:
            for kind in ("closed", "left", "refresh-failed"):
                self.assertFalse(consume(self.manager, self.identity, self.registration,
                                         self.event(kind))["summaryRequired"])
            self.assertIsNone(consume(self.manager, self.identity, self.registration,
                                      self.event(memberships=[])))
            with self.assertRaisesRegex(RuntimeError, "stale"):
                consume(self.manager, self.identity, self.registration, self.event(created=time.time() - 601))
            forged = self.event()
            forged["current"]["value"]["kind"] = "closed"
            with self.assertRaises(ValueError):
                consume(self.manager, self.identity, self.registration, forged)
            dispatch.assert_not_called()

    def test_leave_targets_only_its_member_and_profile_updates_are_signed(self):
        other = {"client": "b" * 32, "clientToken": "c" * 43}
        self.events.attach(other, "Arlo", {})
        self.events.profile(self.identity["client"], {"settings": {"hair": True}}, 3)
        self.assertEqual(self.events.publish("Arlo", self.head["instance"], "left", "7" * 32,
                                             client=self.identity["client"]), 1)
        self.assertFalse(client_path(self.identity["client"], "subscription.json").exists())
        self.assertIsNone(self.events.records("Arlo")[0]["pending"])
        self.assertEqual(len(feed("Arlo")["events"]), 1)

    def test_bootstrap_restores_32_members_without_any_host_listener(self):
        members = []
        for index in range(32):
            identity = {"client": f"{index:032x}", "clientToken": f"{index:043d}"}
            self.events.attach(identity, "Arlo", {"colors": {"mesh": "#123456"}}, version=3)
            members.append(verified(read(client_path(identity["client"], "subscription.json")),
                                    self.manager["token"]))
        manager = SessionManager()
        manager.events = HeadEvents({**self.manager, "instance": "7" * 32, "token": "8" * 43})
        operation = "9" * 32
        maintenance_path().write_text('{"owner":"' + operation + '"}')
        ready = {"ready": True, "sharing": False, "voiceOwnership": 1, "controls": []}
        with patch.dict(os.environ, {"VERONA_RECOMMISSION_ID": operation}), patch.object(
                manager, "inspect", return_value=ready), patch.object(
                    manager, "_head_call", return_value={"state": "shared"}):
            with self.assertRaisesRegex(RuntimeError, "restoring"):
                manager.command({"action": "restore-membership", "session": "Arlo", "member": members[0]})
            for member in members:
                self.assertTrue(manager.command({"action": "restore-membership", "session": "Arlo",
                    "member": member, "maintenanceOperation": operation})["restored"])
                restored = manager.brokers["Arlo"].profile(member["client"], member["clientToken"])
                self.assertEqual(restored["profile"], member["profile"])
                self.assertEqual(restored["profileVersion"], 3)
        records = manager.events.records("Arlo")
        self.assertEqual(len(records), 32)
        self.assertEqual({r["membership"] for r in records}, {r["membership"] for r in members})

    @unittest.skipUnless(os.name == "nt", "Windows native event integration")
    def test_waiter_is_only_a_transport_one_read_only_request_no_explicit_subscribe(self):
        def dispatch(_descriptor, payload):
            self.assertEqual(payload["action"], "shared-status")
            thread = threading.Thread(target=lambda: (
                time.sleep(.1), self.events.publish("Arlo", self.head["instance"], "closed", "8" * 32)))
            thread.start()
            self.addCleanup(thread.join, 2)
            return {"session": "Arlo", "lifecycle": {"subscribed": True}}
        with patch("verona.head_events.call", side_effect=dispatch) as request:
            result = watch(self.manager, self.identity, 5)
        self.assertEqual(result["kind"], "closed")
        self.assertEqual(request.call_count, 1)

    def test_transport_timeout_does_not_unsubscribe_a_joined_member(self):
        changes = Mock()
        changes.wait.return_value = False
        with patch("verona.head_events.DirectoryChanges", return_value=changes), patch(
                "verona.head_events.call", return_value={"session": "Arlo", "lifecycle": {"subscribed": True}}):
            self.assertEqual(watch(self.manager, self.identity, 1)["kind"], "subscription-expired")
        self.assertEqual(len(self.events.records("Arlo")), 1)

    @unittest.skipUnless(os.name == "nt", "Windows sharing semantics")
    def test_transient_metadata_sharing_denial_retries_reads_not_head_mutations(self):
        path = client_path(self.identity["client"], "subscription.json")
        error = PermissionError(errno.EACCES, "Synthetic Windows sharing conflict without winerror.")
        original_open, attempts = Path.open, 0
        def sometimes_denied(target, *args, **kwargs):
            nonlocal attempts
            attempts += 1
            if attempts <= 2:
                raise error
            return original_open(target, *args, **kwargs)
        with patch.object(Path, "open", sometimes_denied), patch("verona.head_events.call") as dispatch:
            self.assertEqual(read(path)["value"]["client"], self.identity["client"])
            dispatch.assert_not_called()
        self.assertEqual(attempts, 3)

    def test_prepare_freezes_before_inventory_and_uncertain_owner_cannot_bootstrap(self):
        def inventory():
            self.assertTrue(maintenance_path().exists())
            return [{"session": "Arlo", "owned": True, "ready": True, "state": "failed",
                     "sharing": {"active": False, "queued": 0, "clients": 1},
                     "appearance": {"colors": {}}, "voice": "Kokoro Heart", "controls": []}]
        identifier = "6" * 32
        prepare(self.manager, inventory, identifier)
        self.assertEqual(len(checkpoint(identifier)["heads"][0]["members"]), 1)
        with self.assertRaisesRegex(RuntimeError, "already exists"):
            prepare(self.manager, inventory, identifier)
        value = checkpoint(identifier)
        value["state"] = "starting"
        write(operation_path(identifier), value)
        with patch("verona.recommission.descriptor_process_state", return_value="unknown"):
            with self.assertRaisesRegex(RuntimeError, "exit/removal"):
                validate_bootstrap(identifier)

    def test_busy_or_unowned_prepare_releases_only_its_latch(self):
        with self.assertRaisesRegex(RuntimeError, "owned, idle"):
            prepare(self.manager, lambda: [{"owned": False}], "6" * 32)
        self.assertFalse(maintenance_path().exists())

    def test_prepare_excludes_only_reverified_exited_external_and_retains_its_descriptor(self):
        before = session_path("Arlo").read_bytes()
        identifier = "6" * 32
        external = {"session": "Arlo", "owned": False, "exited": True}
        with patch("verona.recommission.call", side_effect=AgentError("connection-refused", "Unavailable.")), patch(
                "verona.recommission.descriptor_process_state", return_value="exited"):
            result = prepare(self.manager, lambda: [external], identifier)
        self.assertEqual(result["heads"], [])
        self.assertEqual(result["excludedExitedExternal"], ["Arlo"])
        self.assertEqual(session_path("Arlo").read_bytes(), before)
        value = checkpoint(identifier)
        self.assertEqual(value["excludedExitedExternal"][0]["descriptor"], self.head)
        value["state"] = "starting"
        write(operation_path(identifier), value)
        manager_path().unlink()
        with patch("verona.recommission.descriptor_process_state", return_value="exited"):
            validate_bootstrap(identifier)
            write(session_path("Arlo"), {**self.head, "instance": "1" * 32})
            with self.assertRaisesRegex(RuntimeError, "external head changed"):
                validate_bootstrap(identifier)

    def test_external_response_unknown_owner_and_post_request_failure_block_exclusion(self):
        external = {"session": "Arlo", "owned": False, "exited": True}
        cases = [(None, "exited"), ("connection-refused", "unknown"),
                 ("response-timeout", "exited")]
        for index, (code, owner) in enumerate(cases):
            with self.subTest(code=code, owner=owner), patch(
                    "verona.recommission.call",
                    side_effect=AgentError(code, "Unavailable.") if code else None,
                    return_value={"ready": True}), patch(
                    "verona.recommission.descriptor_process_state", return_value=owner):
                with self.assertRaisesRegex(RuntimeError, "External head"):
                    prepare(self.manager, lambda: [external], f"{index + 6:032x}")
                self.assertFalse(maintenance_path().exists())

    def test_external_changed_descriptor_blocks_exclusion_before_checkpoint(self):
        external = {"session": "Arlo", "owned": False, "exited": True}
        with patch("verona.recommission.call", side_effect=AgentError("connection-refused", "Unavailable.")), patch(
                "verona.recommission.descriptor_process_state", return_value="exited"), patch(
                "verona.recommission.read_descriptor", side_effect=[self.head, {**self.head, "pid": 999}]):
            with self.assertRaisesRegex(RuntimeError, "identity is unconfirmed"):
                prepare(self.manager, lambda: [external], "6" * 32)
        self.assertFalse(operation_path("6" * 32).exists())
        self.assertFalse(maintenance_path().exists())
