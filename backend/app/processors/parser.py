"""Log processing engine: parse -> validate -> normalize -> extract -> fingerprint.

Why regular expressions + plain Python? Logs come in many shapes. Regex is fast,
needs no extra library, and is easy to explain and extend.
"""
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from dateutil import parser as dateparser

LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LEVEL_RANK = {lvl: i for i, lvl in enumerate(LEVELS)}

# Every spelling we accept -> the 5 standard levels.
LEVEL_ALIASES = {
    "DEBUG": "DEBUG", "TRACE": "DEBUG", "VERBOSE": "DEBUG", "DBG": "DEBUG",
    "INFO": "INFO", "INFORMATION": "INFO", "NOTICE": "INFO", "LOG": "INFO",
    "WARNING": "WARNING", "WARN": "WARNING",
    "ERROR": "ERROR", "ERR": "ERROR", "SEVERE": "ERROR",
    "CRITICAL": "CRITICAL", "CRIT": "CRITICAL", "FATAL": "CRITICAL",
    "EMERG": "CRITICAL", "EMERGENCY": "CRITICAL", "ALERT": "CRITICAL", "PANIC": "CRITICAL",
}
# Python logging numeric levels (10, 20, ...).
NUMERIC_LEVELS = {10: "DEBUG", 20: "INFO", 30: "WARNING", 40: "ERROR", 50: "CRITICAL"}

TS_KEYS = ("timestamp", "time", "ts", "@timestamp", "datetime", "date", "asctime")
LEVEL_KEYS = ("level", "severity", "loglevel", "log_level", "levelname", "lvl")
SERVICE_KEYS = ("service", "service_name", "app", "application", "app_name", "logger", "component")
MESSAGE_KEYS = ("message", "msg", "text", "log", "event", "description")
SOURCE_KEYS = ("source", "host", "hostname", "ip", "instance")

MAX_SERVICE_LEN = 100
MAX_FIELDS = 50


class LogParseError(ValueError):
    """Raised when an entry cannot be turned into a valid log."""


@dataclass
class NormalizedLog:
    timestamp: datetime            # naive UTC
    level: str
    service: str
    message: str
    source: Optional[str] = None
    fingerprint: str = ""
    fields: Dict[str, Any] = field(default_factory=dict)
    raw: Optional[str] = None


# ---------------------------------------------------------------- helpers
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SERVICE_OK = re.compile(r"[^A-Za-z0-9_.\-]+")


def _clean_text(value: str) -> str:
    return _CONTROL.sub("", value).strip()


def normalize_level(value: Any) -> str:
    if isinstance(value, bool):
        raise LogParseError("invalid level")
    if isinstance(value, (int, float)):
        lvl = NUMERIC_LEVELS.get(int(value))
        if lvl:
            return lvl
        raise LogParseError(f"unknown numeric level: {value}")
    if isinstance(value, str):
        key = value.strip().upper()
        if key in LEVEL_ALIASES:
            return LEVEL_ALIASES[key]
        if key.isdigit() and int(key) in NUMERIC_LEVELS:
            return NUMERIC_LEVELS[int(key)]
    raise LogParseError(f"unknown log level: {value!r}")


def normalize_service(value: Any) -> str:
    if value is None or not isinstance(value, (str, int)):
        raise LogParseError("missing service name")
    name = _SERVICE_OK.sub("-", str(value).strip().lower()).strip("-")
    if not name:
        raise LogParseError("empty service name")
    return name[:MAX_SERVICE_LEN]


def parse_timestamp(value: Any) -> datetime:
    """Return naive UTC datetime. Accepts ISO strings, common formats and epoch seconds/ms."""
    if value is None or value == "":
        return datetime.utcnow()
    try:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            seconds = value / 1000.0 if value > 1e11 else float(value)
            return datetime.fromtimestamp(seconds, tz=timezone.utc).replace(tzinfo=None)
        text = str(value).strip().replace(",", ".")
        if re.fullmatch(r"\d{9,13}(\.\d+)?", text):
            return parse_timestamp(float(text))
        dt = dateparser.parse(text)
    except (ValueError, OverflowError, OSError, TypeError) as exc:
        raise LogParseError(f"invalid timestamp: {value!r}") from exc
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


_ERR_HINT = re.compile(r"\b(exception|traceback|failed|failure|error|refused|timeout|timed out|denied)\b", re.I)
_CRIT_HINT = re.compile(r"\b(fatal|panic|critical|out of memory|oom|corrupt)\b", re.I)
_WARN_HINT = re.compile(r"\b(warn|warning|retry|retrying|slow|deprecated)\b", re.I)


def infer_level(message: str) -> str:
    """Used only when an entry has no level at all."""
    if _CRIT_HINT.search(message):
        return "CRITICAL"
    if _ERR_HINT.search(message):
        return "ERROR"
    if _WARN_HINT.search(message):
        return "WARNING"
    return "INFO"


# ---------------------------------------------------------------- extraction
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_HTTP = re.compile(r"\b(?:status(?:[_ ]code)?[=: ]+)?([1-5]\d{2})\b(?=.*\b(?:HTTP|status|GET|POST|PUT|DELETE|PATCH)\b|\s*$)", re.I)
_STATUS = re.compile(r"\bstatus(?:[_ ]code)?[=: ]+([1-5]\d{2})\b", re.I)
_DURATION = re.compile(r"\b(\d+(?:\.\d+)?)\s?ms\b", re.I)
_REQ_ID = re.compile(r"\b(?:request[_-]?id|req[_-]?id|trace[_-]?id)[=: ]+([\w\-]{4,64})", re.I)
_USER = re.compile(r"\buser(?:[_ ]?id)?[=: ]+([\w.\-@]{1,64})", re.I)
_EXC = re.compile(r"\b([A-Z][A-Za-z0-9_]*(?:Error|Exception|Timeout))\b")
_METHOD_PATH = re.compile(r"\b(GET|POST|PUT|DELETE|PATCH)\s+(/[\w\-./?=&%]*)")


def extract_info(message: str) -> Dict[str, Any]:
    """Pull out useful structured data from a free-text message."""
    info: Dict[str, Any] = {}
    if m := _IP.search(message):
        info["ip"] = m.group(0)
    if m := _STATUS.search(message):
        info["http_status"] = int(m.group(1))
    if m := _DURATION.search(message):
        info["duration_ms"] = float(m.group(1))
    if m := _REQ_ID.search(message):
        info["request_id"] = m.group(1)
    if m := _USER.search(message):
        info["user"] = m.group(1)
    if m := _EXC.search(message):
        info["exception"] = m.group(1)
    if m := _METHOD_PATH.search(message):
        info["http_method"], info["path"] = m.group(1), m.group(2)
    return info


_FP_PATTERNS = [
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "<uuid>"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "<ip>"),
    (re.compile(r"\b0x[0-9a-f]+\b", re.I), "<hex>"),
    (re.compile(r"\b[0-9a-f]{16,}\b", re.I), "<hash>"),
    (re.compile(r"\d+(?:\.\d+)?"), "<n>"),
]


def make_fingerprint(service: str, level: str, message: str) -> str:
    """Same error with different numbers/ids -> same fingerprint (used for 'repeated error' detection)."""
    template = message.lower()
    for pattern, repl in _FP_PATTERNS:
        template = pattern.sub(repl, template)
    template = re.sub(r"\s+", " ", template)[:300]
    return hashlib.sha1(f"{service}|{level}|{template}".encode()).hexdigest()


# ---------------------------------------------------------------- parsing
def _first(d: dict, keys) -> Any:
    lowered = {str(k).lower(): v for k, v in d.items()}
    for k in keys:
        if k in lowered and lowered[k] not in (None, ""):
            return lowered[k]
    return None


def parse_json_entry(entry: dict, default_service: Optional[str] = None,
                     max_message_length: int = 10000, source: Optional[str] = None) -> NormalizedLog:
    if not isinstance(entry, dict):
        raise LogParseError("entry must be a JSON object")

    message = _first(entry, MESSAGE_KEYS)
    if message is None:
        raise LogParseError("missing message")
    if not isinstance(message, str):
        message = json.dumps(message, default=str)
    message = _clean_text(message)
    if not message:
        raise LogParseError("empty message")
    message = message[:max_message_length]

    service = _first(entry, SERVICE_KEYS) or default_service
    service = normalize_service(service)

    level_raw = _first(entry, LEVEL_KEYS)
    level = normalize_level(level_raw) if level_raw is not None else infer_level(message)

    timestamp = parse_timestamp(_first(entry, TS_KEYS))

    used = {k.lower() for k in (*TS_KEYS, *LEVEL_KEYS, *SERVICE_KEYS, *MESSAGE_KEYS)}
    extra = {str(k)[:60]: v for k, v in entry.items() if str(k).lower() not in used}
    extra = dict(list(extra.items())[:MAX_FIELDS])
    src = _first(entry, SOURCE_KEYS)
    fields = {**extract_info(message), **extra}

    return NormalizedLog(
        timestamp=timestamp, level=level, service=service, message=message,
        source=str(src)[:100] if src else source,
        fingerprint=make_fingerprint(service, level, message),
        fields=json.loads(json.dumps(fields, default=str)),
        raw=json.dumps(entry, default=str)[:20000],
    )


# 2026-12-13 10:15:30,123 ERROR payment-service: Card declined for user=42
# 2026-12-13T10:15:30Z [WARN] api-gateway - Slow upstream
_TEXT_RE = re.compile(
    r"^\s*(?P<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+"
    r"\[?(?P<level>[A-Za-z]+)\]?\s*[:\-]?\s*"
    r"(?:\[?(?P<service>[A-Za-z0-9_.\-]+)\]?\s*(?::|-)\s+)?"
    r"(?P<msg>.+?)\s*$"
)
# Apache/nginx style or syslog style are handled by the fallback below.
_LEVEL_WORD = re.compile(r"\b(DEBUG|TRACE|INFO|NOTICE|WARN(?:ING)?|ERR(?:OR)?|SEVERE|CRIT(?:ICAL)?|FATAL|EMERG(?:ENCY)?|ALERT)\b", re.I)


def parse_text_line(line: str, default_service: Optional[str] = None,
                    max_message_length: int = 10000, source: Optional[str] = None) -> NormalizedLog:
    if not isinstance(line, str):
        raise LogParseError("line must be text")
    line = _clean_text(line)
    if not line:
        raise LogParseError("empty line")

    m = _TEXT_RE.match(line)
    if m and m.group("level").upper() in LEVEL_ALIASES:
        level = normalize_level(m.group("level"))
        service = normalize_service(m.group("service") or default_service)
        message = m.group("msg")
        timestamp = parse_timestamp(m.group("ts"))
    else:
        # Fallback: unstructured line. Find a level word anywhere, use "now" as the time.
        lm = _LEVEL_WORD.search(line)
        level = normalize_level(lm.group(1)) if lm else infer_level(line)
        service = normalize_service(default_service)
        message = line
        timestamp = datetime.utcnow()

    message = message[:max_message_length]
    return NormalizedLog(
        timestamp=timestamp, level=level, service=service, message=message, source=source,
        fingerprint=make_fingerprint(service, level, message),
        fields=extract_info(message), raw=line[:20000],
    )


def parse_entry(entry: Any, default_service: Optional[str] = None,
                max_message_length: int = 10000, source: Optional[str] = None) -> NormalizedLog:
    """Entry may be a dict (JSON log), a JSON string, or a plain-text line."""
    if isinstance(entry, dict):
        return parse_json_entry(entry, default_service, max_message_length, source)
    if isinstance(entry, str):
        stripped = entry.strip()
        if stripped.startswith("{"):
            try:
                return parse_json_entry(json.loads(stripped), default_service, max_message_length, source)
            except json.JSONDecodeError:
                pass  # fall back to plain text
        return parse_text_line(entry, default_service, max_message_length, source)
    raise LogParseError("entry must be a JSON object or a text line")
