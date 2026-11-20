"""Explicit read-only NI diagnostics; no deployment or target write API."""

from __future__ import annotations

import ctypes
import multiprocessing
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

USB_ADDRESS = "172.22.11.2"
_PRIVATE_NETWORKS = tuple(
    IPv4Network(value) for value in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
_MODEL = re.compile(r"(?:NI[- ]+)?myRIO[- ]*1900", re.IGNORECASE)
# Read-only string IDs and buffer length from the locally installed NI nisyscfg.h.
_PROPERTIES = {"model": 16941078, "firmware": 16941061, "os_name": 16941079, "os_version": 17100800}
_STATES = {
    "invalid_address": "Enter one known private IPv4 address, without a port or subnet.",
    "responded": "NI System Configuration read a myRIO-1900 model name at test time.",
    "unsupported": "NI System Configuration responded with a different model.",
    "unverified_identity": "NI responded without a readable model. Confirm its identity in NI MAX.",
    "disconnected": "No NI target could be reached. Check power, USB or the known address in NI MAX.",
    "timeout": "The NI read timed out. Check the connection and target status in NI MAX.",
    "communication_error": "NI System Configuration could not complete the read. Check NI MAX and the local runtime.",
    "missing_runtime": "A compatible NI System Configuration runtime could not be loaded. Check local NI software.",
    "authentication_required": "The controller denied anonymous diagnostic access. Verify it manually in NI MAX.",
}


@dataclass(frozen=True)
class ProbeResult:
    state: str
    tested_at: str
    address: str = ""
    model: str = ""
    firmware: str = ""
    os_name: str = ""
    os_version: str = ""

    @property
    def message(self) -> str:
        return _STATES[self.state]


@dataclass(frozen=True)
class HostSoftware:
    labview_2019: tuple[int, ...] = ()
    toolkits: tuple[int, ...] = ()
    realtime_2019: bool = False
    target_support: bool = False
    rio_driver: bool = False
    ni_max: bool = False
    system_configuration: bool = False


def validate_address(value: str) -> str:
    try:
        address = IPv4Address(value.strip())
    except ValueError as exc:
        raise ValueError(_STATES["invalid_address"]) from exc
    if not any(address in network for network in _PRIVATE_NETWORKS):
        raise ValueError(_STATES["invalid_address"])
    return str(address)


def _load_ni():
    if sys.platform != "win32":
        raise OSError("Windows NI runtime required")
    return ctypes.WinDLL("nisyscfg.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32


def _status(code: int) -> str:
    # Signed values from the installed NI nisyscfg_errors.h.
    if code in {-2147220559, -2147220460}:
        return "disconnected"
    if code in {-2147220323, -2147220315, -2147220555}:
        return "timeout"
    if code in {-2147220611, -2147220598, -2147220560, -2147220479, -2147220314}:
        return "authentication_required"
    return "communication_error"


def _clean(value: str) -> str:
    return "".join(character for character in value if character.isprintable()).strip()[:160]


def _bind(function, *types):
    function.argtypes = types
    function.restype = ctypes.c_int32
    return function


def read_ni_properties(address: str, library=None) -> tuple[str, dict[str, str]]:
    """Read from one target through the vendor's session and property functions."""
    address = validate_address(address)
    handle = ctypes.c_void_p()
    try:
        dll = _load_ni() if library is None else library
        ptr = ctypes.c_void_p
        initialize = _bind(
            dll.NISysCfgInitializeSession,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
            ptr,
            ctypes.POINTER(ptr),
        )
        get = _bind(dll.NISysCfgGetSystemProperty, ptr, ctypes.c_int, ptr)
        close = _bind(dll.NISysCfgCloseHandle, ptr)
    except (OSError, AttributeError):
        return "missing_runtime", {}
    try:
        code = initialize(
            address.encode("ascii"), None, None, 0, 1, 2500, None, ctypes.byref(handle)
        )
        if code < 0 or not handle.value:
            return _status(code), {}
        values = {}
        for key, property_id in _PROPERTIES.items():
            buffer = ctypes.create_string_buffer(1024)
            code = get(handle, property_id, buffer)
            if code == 0:
                values[key] = _clean(buffer.value.decode("utf-8", errors="replace"))
            elif key == "model":
                return ("ok" if code == -2147220623 else _status(code)), {}
            if key == "model" and not _MODEL.fullmatch(values[key]):
                break
        return "ok", values
    finally:
        if handle.value:
            close(handle)


def _worker(address, output):
    with output:
        try:
            output.send(read_ni_properties(address))
        except Exception:
            output.send(("communication_error", {}))


def bounded_ni_read(address: str) -> tuple[str, dict[str, str]]:
    """Run the native reader in a child process with a hard response deadline."""
    if sys.platform != "win32":
        return "missing_runtime", {}
    context = multiprocessing.get_context("spawn")
    incoming, outgoing = context.Pipe(duplex=False)
    with incoming, outgoing:
        process = context.Process(target=_worker, args=(address, outgoing))
        try:
            process.start()
            outgoing.close()
            try:
                if incoming.poll(9):
                    return incoming.recv()
                return "timeout", {}
            except (EOFError, OSError):
                return "communication_error", {}
            finally:
                process.join(0.25)
                if process.is_alive():
                    process.terminate()
                    process.join()
        finally:
            process.close()


def probe_target(value: str, *, transport=bounded_ni_read) -> ProbeResult:
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        address = validate_address(value)
    except ValueError:
        return ProbeResult("invalid_address", stamp)
    try:
        state, values = transport(address)
    except (OSError, RuntimeError):
        state, values = "communication_error", {}
    if state != "ok":
        return ProbeResult(state if state in _STATES else "communication_error", stamp, address)
    model = _clean(values.get("model", ""))
    state = (
        "responded"
        if _MODEL.fullmatch(model)
        else "unsupported"
        if model
        else "unverified_identity"
    )
    return ProbeResult(
        state,
        stamp,
        address,
        model,
        *(_clean(values.get(key, "")) for key in ("firmware", "os_name", "os_version")),
    )


def usb_candidate() -> bool | None:
    """Check Windows' local NI USBLAN adapter and expected IPv4 subnet."""
    if sys.platform != "win32":
        return None
    powershell = (
        Path(os.environ.get("SystemRoot", r"C:\Windows"))
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    command = """
    $ErrorActionPreference = 'Stop'
    $adapters = Get-NetAdapter | Where-Object {
        $_.Status -eq 'Up' -and $_.InterfaceDescription -match '^National Instruments USBLAN Adapter(?: #\\d+)?$'
    }
    $found = @($adapters | ForEach-Object {
        Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -eq '172.22.11.1' -and $_.PrefixLength -ge 24 -and $_.PrefixLength -le 30 }
    })
    if ($found.Count) { 'yes' } else { 'no' }
    """
    try:
        check = subprocess.run(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command", command],
            capture_output=True,
            timeout=5,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = check.stdout.strip()
    return True if value == "yes" else False if value == "no" else None


def _installed_ni_names():
    import winreg

    names = set()
    for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
        try:
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                0,
                winreg.KEY_READ | view,
            )
        except OSError:
            continue
        with key:
            for index in range(winreg.QueryInfoKey(key)[0]):
                try:
                    with winreg.OpenKey(
                        key, winreg.EnumKey(key, index), 0, winreg.KEY_READ | view
                    ) as item:
                        name, _ = winreg.QueryValueEx(item, "DisplayName")
                        if isinstance(name, str) and name.startswith("NI "):
                            names.add(name)
                except OSError:
                    continue
    return names


def _bitness(binary: Path) -> int | None:
    try:
        with binary.open("rb") as stream:
            header = stream.read(64)
            if len(header) < 64 or header[:2] != b"MZ":
                return None
            stream.seek(int.from_bytes(header[60:64], "little"))
            pe = stream.read(6)
            if pe[:4] == b"PE\0\0":
                return {0x14C: 32, 0x8664: 64}.get(int.from_bytes(pe[4:], "little"))
    except OSError:
        return None
    return None


def inspect_host() -> HostSoftware:
    if sys.platform != "win32":
        return HostSoftware()
    names = _installed_ni_names()
    roots = [
        Path(value) / "National Instruments"
        for key in ("ProgramFiles(x86)", "ProgramFiles")
        if (value := os.environ.get(key))
    ]
    bitness = {bits for root in roots if (bits := _bitness(root / "LabVIEW 2019/LabVIEW.exe"))}
    toolkits = {
        int(match[1])
        for name in names
        if (
            match := re.match(
                r"NI LabVIEW (20\d\d) (?:SP1 )?myRIO Toolkit(?:$| (?:Framework|Shared) Part$)", name
            )
        )
    }
    try:
        runtime = _load_ni()
        runtime_ok = all(
            hasattr(runtime, name)
            for name in (
                "NISysCfgInitializeSession",
                "NISysCfgGetSystemProperty",
                "NISysCfgCloseHandle",
            )
        )
    except OSError:
        runtime_ok = False
    return HostSoftware(
        tuple(sorted(bitness)),
        tuple(sorted(toolkits)),
        any(re.fullmatch(r"NI LabVIEW 2019(?: SP1)? Real-Time Module", name) for name in names),
        "NI myRIO FPGA Target Support for LabVIEW 2019 (32-bit)" in names,
        any(name.startswith(("NI CompactRIO ", "NI-RIO ")) for name in names),
        any((root / "MAX/NIMax.exe").is_file() for root in roots),
        runtime_ok,
    )


def check_compatibility(host: HostSoftware) -> str:
    if (host.labview_2019 and 32 not in host.labview_2019) or (
        host.toolkits and 2019 not in host.toolkits
    ):
        return "incompatible"
    if not host.labview_2019 or not host.toolkits:
        return "not_confirmed"
    return "host_checks_match" if host.realtime_2019 and host.target_support else "incomplete"


def redacted_report(result: ProbeResult | None, host: HostSoftware | None) -> dict:
    return {
        "schema": "robot-assistant/myrio-diagnostic-v1",
        "observed_at_utc": result.tested_at if result else None,
        "connection_test": result.state if result else "not_tested",
        "host_compatibility": check_compatibility(host) if host else "not_checked",
        "labview_2019_bitness": host.labview_2019 if host else (),
        "toolkit_package_years": host.toolkits if host else (),
        "real_time_2019": host.realtime_2019 if host else None,
        "target_support": host.target_support if host else None,
        "rio_driver_observed": host.rio_driver if host else None,
        "ni_max_installed": host.ni_max if host else None,
        "ni_runtime_available": host.system_configuration if host else None,
        "ni_max_target_visibility": "manual_check_required",
    }
