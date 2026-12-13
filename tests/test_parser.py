import pytest

from app.processors.parser import (LogParseError, extract_info, make_fingerprint, normalize_level,
                                   parse_entry, parse_timestamp)


def test_json_entry_is_normalized():
    n = parse_entry({"time": "2026-12-13T10:00:00Z", "severity": "warn", "app": "Payment Service", "msg": "slow"})
    assert n.level == "WARNING"
    assert n.service == "payment-service"
    assert n.message == "slow"
    assert n.timestamp.year == 2026 and n.timestamp.tzinfo is None


def test_extra_json_fields_are_kept():
    n = parse_entry({"message": "hi", "service": "a", "level": "info", "order_id": 7})
    assert n.fields["order_id"] == 7


@pytest.mark.parametrize("raw,expected", [
    ("fatal", "CRITICAL"), ("ERR", "ERROR"), ("Trace", "DEBUG"), ("notice", "INFO"),
    (40, "ERROR"), ("50", "CRITICAL"), ("warning", "WARNING"),
])
def test_level_normalization(raw, expected):
    assert normalize_level(raw) == expected


@pytest.mark.parametrize("bad", ["loud", "", None, True, 77])
def test_invalid_levels_are_rejected(bad):
    with pytest.raises(LogParseError):
        normalize_level(bad)


def test_plain_text_line_parsing():
    n = parse_entry("2026-12-13 10:15:30,123 ERROR payment-service: Card declined user=42 status 402 in 120ms")
    assert (n.level, n.service) == ("ERROR", "payment-service")
    assert n.fields["http_status"] == 402
    assert n.fields["duration_ms"] == 120.0
    assert n.fields["user"] == "42"


def test_bracketed_text_format():
    n = parse_entry("2026-12-13T10:15:30Z [WARN] api-gateway - Slow upstream from 10.0.0.5")
    assert n.level == "WARNING" and n.service == "api-gateway"
    assert n.fields["ip"] == "10.0.0.5"


def test_unstructured_line_uses_default_service_and_inferred_level():
    n = parse_entry("something failed badly", default_service="legacy-app")
    assert n.service == "legacy-app" and n.level == "ERROR"


def test_json_string_is_parsed_as_json():
    n = parse_entry('{"message": "hello", "service": "x", "level": "debug"}')
    assert n.level == "DEBUG"


@pytest.mark.parametrize("bad", [
    {"service": "a", "level": "info"},                      # no message
    {"message": "   ", "service": "a"},                     # blank message
    {"message": "x", "level": "info"},                      # no service
    {"message": "x", "service": "a", "level": "bogus"},     # bad level
    {"message": "x", "service": "a", "timestamp": "never"}, # bad timestamp
    12345, None, "",
])
def test_invalid_entries_raise(bad):
    with pytest.raises(LogParseError):
        parse_entry(bad)


def test_control_characters_are_stripped():
    n = parse_entry({"message": "hel\x00lo\x07", "service": "a", "level": "info"})
    assert n.message == "hello"


def test_epoch_timestamps():
    assert parse_timestamp(1765620000).year == 2025
    assert parse_timestamp(1765620000000).year == 2025  # milliseconds


def test_fingerprint_ignores_numbers_and_ips():
    a = make_fingerprint("svc", "ERROR", "Timeout after 300ms calling 10.0.0.1 order 123")
    b = make_fingerprint("svc", "ERROR", "Timeout after 999ms calling 10.9.9.9 order 456")
    c = make_fingerprint("svc", "ERROR", "Disk full")
    assert a == b and a != c


def test_extract_info_exception_and_request_id():
    info = extract_info("POST /api/pay failed: ConnectionError request_id=abc-123")
    assert info["exception"] == "ConnectionError"
    assert info["request_id"] == "abc-123"
    assert info["http_method"] == "POST" and info["path"] == "/api/pay"
