import ctypes

import pytest

from labview_ai.robot.myrio import (
    HostSoftware,
    ProbeResult,
    check_compatibility,
    probe_target,
    read_ni_properties,
    redacted_report,
)


@pytest.mark.parametrize(
    "address", ["", "10.1.2.0/24", "127.0.0.1", "example.org", "8.8.8.8", "10.0.0.1:22"]
)
def test_invalid_address_never_calls_transport(address):
    def unexpected(_):
        pytest.fail("invalid input reached transport")

    assert probe_target(address, transport=unexpected).state == "invalid_address"


@pytest.mark.parametrize(
    ("state", "properties", "expected"),
    [
        ("ok", {"model": "NI myRIO-1900"}, "responded"),
        ("ok", {"model": "NI cRIO-9040"}, "unsupported"),
        ("ok", {}, "unverified_identity"),
        ("disconnected", {"model": "NI myRIO-1900"}, "disconnected"),
        ("timeout", {}, "timeout"),
        ("communication_error", {}, "communication_error"),
        ("authentication_required", {}, "authentication_required"),
        ("missing_runtime", {}, "missing_runtime"),
    ],
)
def test_only_live_matching_model_is_reported_as_responding(state, properties, expected):
    result = probe_target("172.22.11.2", transport=lambda _: (state, properties))
    assert result.state == expected
    assert result.model == properties.get("model", "") if state == "ok" else not result.model
    assert result.tested_at.endswith("+00:00")


def test_ni_ffi_uses_only_credential_free_reads_and_closes_session():
    calls = []

    def initialize(target, username, password, locale, refresh, timeout, experts, handle):
        assert target == b"172.22.11.2" and username is None and password is None
        assert refresh == 1 and timeout == 2500 and experts is None
        ctypes.cast(handle, ctypes.POINTER(ctypes.c_void_p))[0] = 33
        calls.append("open")
        return 0

    def get_property(handle, prop, buffer):
        assert handle.value == 33
        calls.append(prop)
        buffer.value = b"NI myRIO-1900" if prop == 16941078 else b"1.0"
        return 0

    def close(handle):
        assert handle.value == 33
        calls.append("close")
        return 0

    class FakeNI:
        NISysCfgInitializeSession = staticmethod(initialize)
        NISysCfgGetSystemProperty = staticmethod(get_property)
        NISysCfgCloseHandle = staticmethod(close)

    state, properties = read_ni_properties("172.22.11.2", FakeNI())
    assert state == "ok" and properties["model"] == "NI myRIO-1900"
    assert calls == ["open", 16941078, 16941061, 16941079, 17100800, "close"]


def test_software_requires_32_bit_2019_and_matching_toolkit():
    assert check_compatibility(HostSoftware()) == "not_confirmed"
    assert check_compatibility(HostSoftware(labview_2019=(64,), toolkits=(2019,))) == "incompatible"
    assert check_compatibility(HostSoftware(labview_2019=(32,), toolkits=(2021,))) == "incompatible"
    assert check_compatibility(HostSoftware(labview_2019=(32,), toolkits=(2019,))) == "incomplete"
    assert (
        check_compatibility(
            HostSoftware(
                labview_2019=(32,), toolkits=(2019,), realtime_2019=True, target_support=True
            )
        )
        == "host_checks_match"
    )


def test_report_does_not_copy_device_strings_or_addresses():
    result = ProbeResult(
        "responded",
        "2026-11-20T08:00:00+00:00",
        "172.22.11.2",
        "secret serial",
        "C:/Users/private",
        "secret hostname",
        "1.2.3",
    )
    report = str(redacted_report(result, HostSoftware()))
    for sensitive in (
        result.address,
        result.model,
        result.firmware,
        result.os_name,
        result.os_version,
    ):
        assert sensitive not in report
    assert "responded" in report and "2026-11-20" in report
