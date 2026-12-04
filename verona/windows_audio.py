"""Windows render-session volume access; never the endpoint/master volume."""

import ctypes
from ctypes import wintypes
from contextlib import ExitStack, contextmanager
from pathlib import PureWindowsPath
import sys
import uuid


def guid(text):
    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


ENUMERATOR_CLASS = guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
ENUMERATOR = guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
SESSION_MANAGER = guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
SESSION_CONTROL = guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D")
SESSION_VOLUME = guid("87CE5498-68D6-44E5-9215-6DA47EF883D8")
EVENT_CONTEXT = guid("5B720D17-D270-47B7-9634-6B794C2C6321")
POINTER = ctypes.c_void_p


class ComObject:
    def __init__(self, value):
        self.value = value

    def method(self, index, result, *arguments):
        table = ctypes.cast(self.value, ctypes.POINTER(ctypes.POINTER(POINTER))).contents
        return ctypes.WINFUNCTYPE(result, POINTER, *arguments)(table[index])

    def call(self, index, arguments, *values):
        result = self.method(index, ctypes.c_long, *arguments)(self.value, *values)
        if result < 0:
            raise OSError(f"Windows Core Audio method {index} failed (0x{result & 0xffffffff:08x}).")
        return result

    def pointer(self, index, arguments=(), values=()):
        value = POINTER()
        self.call(index, (*arguments, ctypes.POINTER(POINTER)), *values, ctypes.byref(value))
        if not value:
            raise OSError("Windows Core Audio returned an empty interface.")
        return ComObject(value)

    def query(self, interface):
        return self.pointer(0, (POINTER,), (ctypes.byref(interface),))

    def integer(self, index, kind=ctypes.c_int):
        value = kind()
        self.call(index, (ctypes.POINTER(kind),), ctypes.byref(value))
        return value.value

    def text(self, index, allocator):
        value = POINTER()
        self.call(index, (ctypes.POINTER(POINTER),), ctypes.byref(value))
        if not value:
            raise OSError("Windows Core Audio returned an empty identifier.")
        try:
            return ctypes.wstring_at(value)
        finally:
            allocator.CoTaskMemFree(value)

    def close(self):
        if self.value:
            self.method(2, wintypes.ULONG)(self.value)
            self.value = None


class AudioSession:
    def __init__(self, key, active, volume):
        self.key, self.active, self.control = key, active, volume

    def get_volume(self):
        value = ctypes.c_float()
        self.control.call(4, (ctypes.POINTER(ctypes.c_float),), ctypes.byref(value))
        return value.value

    def set_volume(self, value):
        self.control.call(3, (ctypes.c_float, POINTER), value, ctypes.byref(EVENT_CONTEXT))


class SpotifyAudio:
    def __init__(self):
        if sys.platform != "win32":
            raise OSError("Spotify volume ducking requires Windows Core Audio.")
        self.ole = ctypes.WinDLL("ole32")
        self.ole.CoInitializeEx.argtypes = [POINTER, wintypes.DWORD]
        self.ole.CoInitializeEx.restype = ctypes.c_long
        self.ole.CoCreateInstance.argtypes = [POINTER, POINTER, wintypes.DWORD, POINTER,
                                             ctypes.POINTER(POINTER)]
        self.ole.CoCreateInstance.restype = ctypes.c_long
        self.ole.CoTaskMemFree.argtypes = [POINTER]
        self.ole.CoUninitialize.argtypes = []
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        self.kernel.QueryFullProcessImageNameW.restype = wintypes.BOOL
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.warned = set()
        result = self.ole.CoInitializeEx(None, 0)
        if result < 0:
            raise OSError(f"Windows audio COM initialization failed (0x{result & 0xffffffff:08x}).")
        self.initialized = True

    def is_spotify(self, pid):
        if not pid:
            return False
        process = self.kernel.OpenProcess(0x1000, False, pid)
        if not process:
            error = ctypes.get_last_error()
            if pid not in self.warned:
                self.warned.add(pid)
                print(f"Spotify ducking: cannot identify audio PID {pid} (Windows error {error}); "
                      "that session was not changed.", file=sys.stderr, flush=True)
            return False
        try:
            length = wintypes.DWORD(32768)
            image = ctypes.create_unicode_buffer(length.value)
            if not self.kernel.QueryFullProcessImageNameW(process, 0, image, ctypes.byref(length)):
                raise ctypes.WinError(ctypes.get_last_error())
            return PureWindowsPath(image.value).name.casefold() == "spotify.exe"
        finally:
            self.kernel.CloseHandle(process)

    @contextmanager
    def sessions(self):
        with ExitStack() as cleanup:
            def own(value):
                cleanup.callback(value.close)
                return value

            pointer = POINTER()
            result = self.ole.CoCreateInstance(ctypes.byref(ENUMERATOR_CLASS), None, 1,
                                              ctypes.byref(ENUMERATOR), ctypes.byref(pointer))
            if result < 0:
                raise OSError(f"Windows audio devices unavailable (0x{result & 0xffffffff:08x}).")
            enumerator = own(ComObject(pointer))
            devices = own(enumerator.pointer(3, (ctypes.c_int, wintypes.DWORD), (0, 1)))
            count = devices.integer(3, wintypes.UINT)
            if count > 64:
                raise OSError("Too many active Windows render endpoints to inspect safely.")
            rows = []
            for index in range(count):
                device = own(devices.pointer(4, (wintypes.UINT,), (index,)))
                endpoint = device.text(5, self.ole)
                manager = own(device.pointer(3, (POINTER, wintypes.DWORD, POINTER),
                                             (ctypes.byref(SESSION_MANAGER), 23, None)))
                sessions = own(manager.pointer(5))
                total = sessions.integer(3)
                if total > 256:
                    raise OSError("Too many Windows audio sessions to inspect safely.")
                for position in range(total):
                    control = own(sessions.pointer(4, (ctypes.c_int,), (position,)))
                    details = own(control.query(SESSION_CONTROL))
                    pid = details.integer(14, wintypes.DWORD)
                    if not self.is_spotify(pid):
                        continue
                    identity = details.text(12, self.ole)
                    volume = own(details.query(SESSION_VOLUME))
                    rows.append(AudioSession(endpoint + "\n" + identity,
                                             details.integer(3) == 1, volume))
            yield rows

    def close(self):
        if self.initialized:
            self.ole.CoUninitialize()
            self.initialized = False
