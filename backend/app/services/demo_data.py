"""Demo mode: realistic sample logs for 5 services + a live simulator.

Used by (a) the DEMO_MODE seeder, (b) scripts/generate_sample_logs.py, (c) the live simulator.
"""
import random
import uuid
from datetime import datetime, timedelta
from typing import Dict, List

SERVICES = {
    "auth-service": {
        "weight": 25, "hosts": ["auth-1", "auth-2"],
        "DEBUG": ["Token cache lookup for user={u} took {ms}ms", "Session store ping ok ({ms}ms)"],
        "INFO": ["User {u} logged in from {ip}", "Token refreshed for user={u}", "User {u} logged out", "Password reset email queued for user={u}"],
        "WARNING": ["Multiple failed login attempts for user={u} from {ip}", "Token for user={u} expires in 30s", "Rate limit close to threshold for {ip}"],
        "ERROR": ["Invalid credentials for user={u} from {ip}", "JWT signature verification failed: InvalidSignatureError", "LDAP connection timeout after {ms}ms"],
        "CRITICAL": ["Auth database unreachable: ConnectionRefusedError", "Signing key rotation failed, all logins blocked"],
    },
    "payment-service": {
        "weight": 18, "hosts": ["pay-1", "pay-2"],
        "DEBUG": ["Building payment request order={o}", "Gateway response parsed in {ms}ms"],
        "INFO": ["Payment succeeded order={o} amount={a} USD", "Refund issued for order={o}", "Invoice generated for order={o}"],
        "WARNING": ["Payment gateway slow: {ms}ms", "Retrying charge for order={o} (attempt 2)", "Card expiring soon for user={u}"],
        "ERROR": ["Card declined for order={o} status 402", "Payment gateway timeout after {ms}ms", "Duplicate transaction detected order={o}"],
        "CRITICAL": ["Payment gateway unavailable: all charges failing", "Ledger write failed: IntegrityError, payments halted"],
    },
    "user-service": {
        "weight": 20, "hosts": ["usr-1", "usr-2", "usr-3"],
        "DEBUG": ["Loaded profile for user={u} in {ms}ms", "Cache hit for user={u}"],
        "INFO": ["User {u} updated profile", "New user registered user={u}", "Avatar uploaded by user={u}"],
        "WARNING": ["Profile image too large for user={u}", "Email bounce for user={u}"],
        "ERROR": ["Failed to update profile for user={u}: ValidationError", "User {u} not found status 404", "Search index sync failed: TimeoutError"],
        "CRITICAL": ["User database replica lag exceeded 60s", "Data corruption detected in users table"],
    },
    "api-gateway": {
        "weight": 30, "hosts": ["gw-1", "gw-2"],
        "DEBUG": ["Routing request_id={r} to upstream", "Header validation passed request_id={r}"],
        "INFO": ["GET /api/products status 200 in {ms}ms from {ip}", "POST /api/orders status 201 in {ms}ms from {ip}", "GET /api/users/{u} status 200 in {ms}ms"],
        "WARNING": ["Slow upstream response {ms}ms for GET /api/orders", "Rate limit exceeded for {ip}", "Deprecated API version v1 used by {ip}"],
        "ERROR": ["GET /api/orders status 500 in {ms}ms", "Upstream payment-service returned status 502", "Bad gateway: upstream connect error"],
        "CRITICAL": ["All upstreams down, returning 503 to every client", "TLS certificate expired"],
    },
    "database-service": {
        "weight": 12, "hosts": ["db-1"],
        "DEBUG": ["Query plan cached for statement {o}", "Connection pool size={a}"],
        "INFO": ["Checkpoint completed in {ms}ms", "Backup finished successfully", "Vacuum completed on table orders"],
        "WARNING": ["Slow query detected: {ms}ms", "Connection pool 80% used", "Disk usage at 82%"],
        "ERROR": ["Deadlock detected between transactions {o}", "Query failed: OperationalError too many connections", "Replication slot lag {ms}ms"],
        "CRITICAL": ["Disk full on /var/lib/postgresql, writes blocked", "Primary database crashed, failover started"],
    },
}
LEVEL_WEIGHTS = {"DEBUG": 22, "INFO": 50, "WARNING": 14, "ERROR": 11, "CRITICAL": 1.5}


def _fill(template: str, rng: random.Random) -> str:
    return template.format(
        u=rng.randint(100, 999), ip=f"10.{rng.randint(0, 3)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}",
        ms=rng.randint(5, 4800), o=rng.randint(10000, 99999), a=round(rng.uniform(5, 900), 2),
        r=uuid.UUID(int=rng.getrandbits(128)).hex[:12])


def make_entry(rng: random.Random, when: datetime, service: str = None, level: str = None) -> Dict:
    service = service or rng.choices(list(SERVICES), [s["weight"] for s in SERVICES.values()])[0]
    level = level or rng.choices(list(LEVEL_WEIGHTS), list(LEVEL_WEIGHTS.values()))[0]
    spec = SERVICES[service]
    return {
        "timestamp": when.strftime("%Y-%m-%dT%H:%M:%S.") + f"{when.microsecond // 1000:03d}Z",
        "level": level, "service": service,
        "message": _fill(rng.choice(spec[level]), rng),
        "host": rng.choice(spec["hosts"]),
    }


def generate(count: int, days: float = 3, seed: int = 42, end: datetime = None) -> List[Dict]:
    """Make `count` entries spread over the last `days` days, with a few error bursts mixed in."""
    rng = random.Random(seed)
    end = end or datetime.utcnow()
    start = end - timedelta(days=days)
    span = (end - start).total_seconds()
    recent = int(count * 0.25)   # a denser stream in the last 3 hours so live charts look populated
    entries = [make_entry(rng, start + timedelta(seconds=rng.uniform(0, span))) for _ in range(count - recent)]
    entries += [make_entry(rng, end - timedelta(seconds=rng.uniform(0, 3 * 3600))) for _ in range(recent)]
    # a few incident bursts: many errors from one service in a short time
    for _ in range(4):
        svc = rng.choice(list(SERVICES))
        t0 = start + timedelta(seconds=rng.uniform(0, span * 0.95))
        for _ in range(rng.randint(12, 25)):
            lvl = rng.choices(["ERROR", "CRITICAL"], [8, 1])[0]
            entries.append(make_entry(rng, t0 + timedelta(seconds=rng.uniform(0, 240)), svc, lvl))
    entries.sort(key=lambda e: e["timestamp"])
    return entries
