"""Default an owned Windows window to per-view virtual-desktop pinning."""

import argparse
import ctypes
from ctypes import wintypes
import json
import os
import sys
import threading
import uuid


def window_owner(hwnd):
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowThreadProcessId.restype = wintypes.DWORD
    pid = wintypes.DWORD()
    if not user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)):
        raise RuntimeError("The owned window no longer exists.")
    return pid.value


def check(hr):
    if hr & 0x80000000:
        raise RuntimeError(f"Windows virtual-desktop shell failed (0x{hr & 0xffffffff:08X}).")


class DesktopShell:
    # Private Explorer interfaces: fail explicitly if Windows changes this ABI.
    # Declaration reference: Ciantic/VirtualDesktopAccessor, src/interfaces.rs.
    def __init__(self):
        if sys.platform != "win32":
            raise RuntimeError("Per-window all-desktops pinning requires Windows.")
        self.ole = ctypes.OleDLL("ole32")
        self.ole.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
        self.ole.CoInitializeEx.restype = ctypes.c_long
        self.ole.CoCreateInstance.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p)]
        self.ole.CoCreateInstance.restype = ctypes.c_long
        self.ole.CoUninitialize.argtypes = []
        self.pointers = []
        self.initialized = False

    @staticmethod
    def guid(value):
        return ctypes.create_string_buffer(uuid.UUID(value).bytes_le, 16)

    @staticmethod
    def method(pointer, slot, *arguments):
        table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *arguments)(table[slot])

    def __enter__(self):
        try:
            check(self.ole.CoInitializeEx(None, 2))
            self.initialized = True
            service = ctypes.c_void_p()
            check(self.ole.CoCreateInstance(
                self.guid("C2F03A33-21F5-47FA-B4BB-156362A2F239"), None, 4,
                self.guid("6D5140C1-7436-11CE-8034-00AA006009FA"), ctypes.byref(service)))
            self.pointers.append(service)
            self.views = self.service(service, "1841C6D7-4F9D-42C0-AF41-8747538F10E5",
                                      "1841C6D7-4F9D-42C0-AF41-8747538F10E5")
            self.pins = self.service(service, "B5A399E7-1C87-46B8-88E9-FC5747B171BD",
                                     "4CE81583-1E4C-4632-A621-07A53543148F")
            return self
        except Exception:
            self.__exit__(None, None, None)
            raise

    def service(self, provider, sid, iid):
        result = ctypes.c_void_p()
        check(self.method(provider, 3, ctypes.c_void_p, ctypes.c_void_p,
                          ctypes.POINTER(ctypes.c_void_p))(
            provider, self.guid(sid), self.guid(iid), ctypes.byref(result)))
        if not result.value:
            raise RuntimeError("Windows returned an unavailable virtual-desktop interface.")
        self.pointers.append(result)
        return result

    def view(self, hwnd):
        result = ctypes.c_void_p()
        check(self.method(self.views, 6, wintypes.HWND, ctypes.POINTER(ctypes.c_void_p))(
            self.views, hwnd, ctypes.byref(result)))
        if not result.value:
            raise RuntimeError("Windows has not registered this owned application view.")
        self.pointers.append(result)
        return result

    def pinned(self, view):
        result = wintypes.BOOL()
        check(self.method(self.pins, 6, ctypes.c_void_p, ctypes.POINTER(wintypes.BOOL))(
            self.pins, view, ctypes.byref(result)))
        return bool(result.value)

    def pin(self, view):
        check(self.method(self.pins, 7, ctypes.c_void_p)(self.pins, view))

    def __exit__(self, *_args):
        for pointer in reversed(self.pointers):
            self.method(pointer, 2)(pointer)
        self.pointers.clear()
        if self.initialized:
            self.ole.CoUninitialize()
            self.initialized = False


def pin_window(hwnd, pid, *, inspect_only=False, parent=None,
               connect=DesktopShell, owner=window_owner):
    if any(type(value) is not int or value <= 0 for value in (hwnd, pid)):
        raise ValueError("A positive owned HWND and PID are required.")
    if parent is not None and (type(parent) is not int or parent <= 0):
        raise ValueError("Invalid owned parent HWND.")

    def verify():
        if any(owner(handle) != pid for handle in (hwnd, parent) if handle is not None):
            raise RuntimeError("Window ownership changed; no pin request is permitted.")

    verify()
    with connect() as shell:
        view = shell.view(hwnd)
        before = shell.pinned(view)
        requested = shell.pinned(shell.view(parent)) if parent else True
        verify()
        changed = not inspect_only and requested and not before
        if changed:
            shell.pin(view)
        verify()
        after = shell.pinned(view)
        if not inspect_only and requested and not after:
            raise RuntimeError("All-desktops pinning was not confirmed; inspect before retrying.")
        return {"hwnd": str(hwnd), "pid": pid, "pinned": after, "changed": changed,
                "inherited": parent is not None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hwnd", type=int, required=True)
    parser.add_argument("--pid", type=int, required=True)
    parser.add_argument("--parent", type=int)
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()

    def expired():
        print("All-desktops shell operation exceeded eight seconds; outcome is unconfirmed. "
              "Inspect the window; do not replay automatically.", file=sys.stderr, flush=True)
        os._exit(1)

    timer = threading.Timer(8, expired)
    timer.daemon = True
    timer.start()
    try:
        result = pin_window(args.hwnd, args.pid, inspect_only=args.inspect, parent=args.parent)
        print(json.dumps(result), flush=True)
    finally:
        timer.cancel()


if __name__ == "__main__":
    main()
