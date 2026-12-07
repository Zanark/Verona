import unittest
from unittest.mock import Mock

from verona.all_desktops import pin_window


class AllDesktopsTests(unittest.TestCase):
    def shell(self, pinned=False):
        shell = Mock()
        shell.__enter__ = Mock(return_value=shell)
        shell.__exit__ = Mock(return_value=False)
        shell.view.side_effect = lambda value: value
        shell.pinned.side_effect = [pinned, True]
        return shell

    def test_pins_owned_view_and_confirms_actual_state(self):
        shell = self.shell()
        result = pin_window(123, 42, connect=lambda: shell, owner=lambda _: 42)
        shell.pin.assert_called_once_with(123)
        self.assertTrue(result["pinned"] and result["changed"])

    def test_inspection_and_already_pinned_do_not_mutate(self):
        for inspect in (False, True):
            shell = self.shell(True)
            result = pin_window(123, 42, inspect_only=inspect, connect=lambda: shell, owner=lambda _: 42)
            shell.pin.assert_not_called()
            self.assertFalse(result["changed"])

    def test_unknown_owner_is_rejected_before_shell_access(self):
        connect = Mock()
        with self.assertRaisesRegex(RuntimeError, "ownership"):
            pin_window(123, 42, connect=connect, owner=lambda _: 99)
        connect.assert_not_called()

    def test_ownership_change_during_lookup_blocks_pin(self):
        shell = self.shell()
        owner = Mock(side_effect=[42, 99])
        with self.assertRaisesRegex(RuntimeError, "ownership"):
            pin_window(123, 42, connect=lambda: shell, owner=owner)
        shell.pin.assert_not_called()

    def test_popup_respects_manually_unpinned_parent(self):
        shell = self.shell()
        shell.pinned.side_effect = [False, False, False]
        result = pin_window(123, 42, parent=456, connect=lambda: shell, owner=lambda _: 42)
        self.assertFalse(result["pinned"])
        shell.pin.assert_not_called()

    def test_failed_confirmation_is_not_replayed(self):
        shell = self.shell()
        shell.pinned.side_effect = [False, False]
        with self.assertRaisesRegex(RuntimeError, "not confirmed"):
            pin_window(123, 42, connect=lambda: shell, owner=lambda _: 42)
        shell.pin.assert_called_once()
