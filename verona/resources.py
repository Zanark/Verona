"""Read-only Windows process telemetry; no command lines or disk history."""

import ctypes
from ctypes import wintypes as w
import os
import threading
import time
from collections import deque


class ProcessEntry(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
                ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD),
                ("name", w.WCHAR * 260)]


class Memory(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("faults", w.DWORD)] + [
        (name, ctypes.c_size_t) for name in (
            "peak", "resident", "peakPaged", "paged", "peakNonPaged", "nonPaged",
            "pagefile", "peakPagefile", "private")]


class IO(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "readOperations", "writeOperations", "otherOperations",
        "readBytes", "writeBytes", "otherBytes")]


def kernel():
    if os.name != "nt":
        raise RuntimeError("Resource telemetry requires Windows; usage is unavailable.")
    api = ctypes.WinDLL("kernel32", use_last_error=True)
    api.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    api.OpenProcess.restype = w.HANDLE
    api.CloseHandle.argtypes = [w.HANDLE]
    api.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    api.CreateToolhelp32Snapshot.restype = w.HANDLE
    api.Process32FirstW.argtypes = api.Process32NextW.argtypes = [
        w.HANDLE, ctypes.POINTER(ProcessEntry)]
    api.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
    api.GetProcessIoCounters.argtypes = [w.HANDLE, ctypes.POINTER(IO)]
    api.GetProcessHandleCount.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    return api


def times(api, handle):
    values = [w.FILETIME() for _ in range(4)]
    if not api.GetProcessTimes(handle, *(ctypes.byref(value) for value in values)):
        raise ctypes.WinError(ctypes.get_last_error())
    return [value.dwLowDateTime + (value.dwHighDateTime << 32) for value in values]


def process_identity(pid):
    api = kernel()
    handle = api.OpenProcess(0x1000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return {"pid": pid, "created": times(api, handle)[0]}
    finally:
        api.CloseHandle(handle)


def process_table():
    api = kernel()
    handle = api.CreateToolhelp32Snapshot(2, 0)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    result = {}
    try:
        entry = ProcessEntry()
        entry.size = ctypes.sizeof(entry)
        success = api.Process32FirstW(handle, ctypes.byref(entry))
        while success:
            result[entry.pid] = {"parent": entry.parent, "name": entry.name,
                                 "threads": entry.threads}
            if len(result) > 65536:
                raise RuntimeError("Process inventory exceeds the telemetry bound.")
            success = api.Process32NextW(handle, ctypes.byref(entry))
        if ctypes.get_last_error() != 18:
            raise ctypes.WinError(ctypes.get_last_error())
        return result
    finally:
        api.CloseHandle(handle)


def process_counters(pid):
    api = kernel()
    handle = api.OpenProcess(0x410, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        clock = times(api, handle)
        memory, io, handles = Memory(), IO(), w.DWORD()
        memory.size = ctypes.sizeof(memory)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.POINTER(Memory), w.DWORD]
        if not (psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.size)
                and api.GetProcessIoCounters(handle, ctypes.byref(io))
                and api.GetProcessHandleCount(handle, ctypes.byref(handles))):
            raise ctypes.WinError(ctypes.get_last_error())
        return {"pid": pid, "created": clock[0], "cpuSeconds": sum(clock[2:]) / 10_000_000,
                "privateBytes": memory.private, "workingSetBytes": memory.resident,
                "peakWorkingSetBytes": memory.peak, "handles": handles.value,
                "readBytes": io.readBytes, "writeBytes": io.writeBytes,
                "uptimeSeconds": max(0, time.time() - (clock[0] / 10_000_000 - 11644473600))}
    finally:
        api.CloseHandle(handle)


class ResourceSampler:
    def __init__(self):
        self.lock = threading.Lock()
        self.previous = {}
        self.history = {}
        self.cached = None
        self.last = float("-inf")
        self.roots = {}

    def sample(self, roots, errors=(), support_errors=()):
        with self.lock:
            now = time.monotonic()
            signature = (tuple(sorted((name, value["pid"], value["created"])
                                      for name, value in roots.items())), tuple(errors), tuple(support_errors))
            if self.cached and now - self.last < 2 and signature == self.signature:
                return self.cached
            inventory_started = time.time_ns() // 100 + 116444736000000000
            table = process_table()
            children = {}
            for pid, row in table.items():
                children.setdefault(row["parent"], []).append(pid)
            measured, failures = {}, {}
            root_identities = {root["pid"]: root["created"] for root in roots.values()}

            def visit(pid, expected=None, parent_created=None, self_only=False):
                if pid in measured or pid in failures:
                    return
                if len(measured) + len(failures) >= 1024:
                    raise RuntimeError("Verona exceeds the 1024-process telemetry bound.")
                try:
                    row = process_counters(pid)
                    expected = root_identities.get(pid) if expected is None else expected
                    if ((expected is not None and row["created"] != expected)
                            or (parent_created is not None and row["created"] < parent_created)
                            or row["created"] > inventory_started):
                        raise RuntimeError("Process identity changed; reused PID excluded.")
                    if pid not in table:
                        raise RuntimeError("Process left the inventory; sample unavailable.")
                    measured[pid] = {**row, **table[pid]}
                except (OSError, RuntimeError) as error:
                    failures[pid] = str(error)
                    return
                if not self_only:
                    for child in children.get(pid, []):
                        visit(child, parent_created=row["created"])

            for root in roots.values():
                visit(root["pid"], expected=root["created"], self_only=root.get("selfOnly", False))
            for root in roots.values():
                row = measured.get(root["pid"])
                if row and row["created"] != root["created"]:
                    raise RuntimeError("A root process changed identity during collection.")
            for pid, row in measured.items():
                previous = self.previous.get((pid, row["created"]))
                elapsed = now - previous["at"] if previous else 0
                row["cpuPercent"] = (max(0, row["cpuSeconds"] - previous["cpuSeconds"])
                                     * 100 / elapsed / (os.cpu_count() or 1)) if elapsed > 0 else None
                for key in ("readBytes", "writeBytes"):
                    row[key + "PerSecond"] = (
                        max(0, row[key] - previous[key]) / elapsed) if elapsed > 0 else None
            next_history = {}

            def group(key, pids, issues=()):
                rows = [measured[pid] for pid in sorted(pids) if pid in measured]
                issues = list(issues) + [f"PID {pid}: {failures[pid]}"
                                         for pid in sorted(pids) if pid in failures]
                fields = ("privateBytes", "workingSetBytes", "handles", "threads", "cpuPercent",
                          "readBytesPerSecond", "writeBytesPerSecond")
                totals = {field: (sum(row[field] for row in rows)
                                  if rows and all(row.get(field) is not None for row in rows) else None)
                          for field in fields}
                history = (self.history.get(key, deque(maxlen=60)) if self.roots.get(key) == roots.get(key)
                           else deque(maxlen=60))
                history.append({"at": round(time.time() * 1000), "cpuPercent": totals["cpuPercent"],
                                "privateBytes": totals["privateBytes"]})
                next_history[key] = history
                return {"key": key, "name": key[5:] if key.startswith("head:") else key.title(),
                        **totals, "processCount": len(rows), "errors": issues, "partial": bool(issues),
                        "processes": rows, "history": list(history)}

            def descendants(root):
                result, pending = set(), [root]
                other_roots = {value["pid"] for key, value in roots.items()
                               if key.startswith("head:") and value["pid"] != root}
                while pending:
                    pid = pending.pop()
                    if pid in other_roots or pid in result or (pid not in measured and pid not in failures):
                        continue
                    result.add(pid)
                    if pid in measured:
                        pending.extend(children.get(pid, []))
                return result

            heads, assigned = [], set()
            for key, root in roots.items():
                if not key.startswith("head:"):
                    continue
                pids = descendants(root["pid"])
                head = group(key, pids)
                head["identity"] = root
                heads.append(head)
                assigned.update(pids)
            for name, error in errors:
                heads.append(group("head:" + name, set(), [error]))
            all_pids = measured.keys() | failures.keys()
            result = {"sampledAt": round(time.time() * 1000), "logicalProcessors": os.cpu_count(),
                      "overall": group("overall", all_pids, [f"{n}: {e}" for n, e in errors] + list(support_errors)),
                      "manager": group("manager", all_pids - assigned, support_errors),
                      "heads": heads, "intervalSeconds": 2,
                      "limits": "Includes Manager/backend, its registered refresh coordinator when "
                                "present, and verified head descendants including Electron and speech "
                                "workers. Normal browser tabs, other CLI/maintenance launchers and "
                                "driver GPU/VRAM usage are not attributable. "
                                "Working sets can count shared pages more than once. I/O includes "
                                "file/device/pipe traffic, not disk throughput alone."}
            self.previous = {(pid, row["created"]): {**row, "at": now} for pid, row in measured.items()}
            self.history, self.cached, self.last, self.signature = next_history, result, now, signature
            self.roots = {key: dict(value) for key, value in roots.items()}
            return result
