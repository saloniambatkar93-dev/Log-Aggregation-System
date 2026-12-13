from datetime import datetime, timedelta

import pytest


def now_iso(offset_seconds=0):
    return (datetime.utcnow() + timedelta(seconds=offset_seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


def send(client, **kw):
    entry = {"timestamp": now_iso(), "level": "INFO", "service": "api-gateway", "message": "ok"}
    entry.update(kw)
    return client.post("/api/v1/ingest", json=entry)


# ---------------------------------------------------------- security
def test_ingest_requires_api_key(client):
    r = client.post("/api/v1/ingest", json={"message": "x", "service": "a"}, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401
    r = client.get("/api/v1/logs", headers={"X-API-Key": ""})
    assert r.status_code == 401


def test_health_is_public(client):
    assert client.get("/health", headers={"X-API-Key": ""}).json()["status"] == "ok"


# ---------------------------------------------------------- ingestion + storage
def test_ingest_single_json_log_is_stored(client):
    r = send(client, message="user logged in")
    assert r.status_code == 202 and r.json()["accepted"] == 1
    logs = client.get("/api/v1/logs").json()
    assert logs["total"] == 1
    item = logs["items"][0]
    assert item["message"] == "user logged in" and item["level"] == "INFO" and item["service"] == "api-gateway"
    assert client.get(f"/api/v1/logs/{item['id']}").json()["raw"]


def test_ingest_batch_with_some_invalid_entries(client):
    body = {"logs": [
        {"message": "good 1", "service": "a", "level": "info"},
        {"message": "", "service": "a"},
        {"message": "bad level", "service": "a", "level": "loud"},
        {"message": "good 2", "service": "b", "level": "warn"},
    ]}
    r = client.post("/api/v1/ingest", json=body).json()
    assert r["accepted"] == 2 and r["rejected"] == 2 and len(r["errors"]) == 2
    assert client.get("/api/v1/logs").json()["total"] == 2


def test_ingest_all_invalid_returns_422(client):
    r = client.post("/api/v1/ingest", json=[{"message": "", "service": "a"}])
    assert r.status_code == 422


def test_ingest_malformed_json_returns_400(client):
    r = client.post("/api/v1/ingest", content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400


def test_ingest_plain_text(client):
    text = ("2026-12-13 10:00:00 ERROR auth-service: login failed user=7\n"
            "2026-12-13 10:00:01 INFO auth-service: login ok user=8\n\n")
    r = client.post("/api/v1/ingest/text?service=auth-service", content=text, headers={"Content-Type": "text/plain"})
    assert r.status_code == 202 and r.json()["accepted"] == 2
    assert client.get("/api/v1/logs?level=ERROR").json()["total"] == 1


def test_batch_size_limit(client):
    r = client.post("/api/v1/ingest", json=[{"message": "x", "service": "a"}] * 1001)
    assert r.status_code == 413


# ---------------------------------------------------------- search + filtering + pagination
@pytest.fixture()
def populated(client):
    entries = [
        {"timestamp": now_iso(-3600), "level": "INFO", "service": "auth-service", "message": "login ok"},
        {"timestamp": now_iso(-1800), "level": "WARNING", "service": "auth-service", "message": "slow login 100% cpu"},
        {"timestamp": now_iso(-900), "level": "ERROR", "service": "payment-service", "message": "card declined"},
        {"timestamp": now_iso(-60), "level": "DEBUG", "service": "api-gateway", "message": "routing request"},
        {"timestamp": now_iso(-30), "level": "CRITICAL", "service": "database-service", "message": "disk full"},
    ]
    assert client.post("/api/v1/ingest", json=entries).status_code == 202
    return client


def test_filter_by_level_service_and_search(populated):
    c = populated
    assert c.get("/api/v1/logs?level=ERROR&level=CRITICAL").json()["total"] == 2
    assert c.get("/api/v1/logs?service=auth-service").json()["total"] == 2
    assert c.get("/api/v1/logs?search=declined").json()["total"] == 1
    assert c.get("/api/v1/logs?search=LOGIN").json()["total"] == 2         # case-insensitive
    assert c.get("/api/v1/logs?search=100%25").json()["total"] == 1       # % is not a wildcard
    assert c.get("/api/v1/logs?search=nothing-like-this").json()["total"] == 0


def test_filter_by_date_range(populated):
    start = (datetime.utcnow() - timedelta(minutes=20)).isoformat()
    assert populated.get("/api/v1/logs", params={"start": start}).json()["total"] == 3
    end = (datetime.utcnow() - timedelta(minutes=20)).isoformat()
    assert populated.get("/api/v1/logs", params={"end": end}).json()["total"] == 2


def test_unknown_level_filter_is_rejected(populated):
    assert populated.get("/api/v1/logs?level=LOUD").status_code == 422


def test_pagination_and_ordering(populated):
    page1 = populated.get("/api/v1/logs?page_size=2&page=1").json()
    page3 = populated.get("/api/v1/logs?page_size=2&page=3").json()
    assert page1["pages"] == 3 and len(page1["items"]) == 2 and len(page3["items"]) == 1
    assert page1["items"][0]["message"] == "disk full"          # newest first


def test_log_not_found(client):
    assert client.get("/api/v1/logs/999").status_code == 404


def test_export_csv_and_json(populated):
    csv_resp = populated.get("/api/v1/logs/export?format=csv&level=ERROR")
    assert csv_resp.headers["content-type"].startswith("text/csv")
    assert "card declined" in csv_resp.text and "login ok" not in csv_resp.text
    json_resp = populated.get("/api/v1/logs/export?format=json")
    assert len(json_resp.json()) == 5


def test_csv_export_neutralizes_formulas(client):
    send(client, message="=HYPERLINK('http://evil')")
    assert "'=HYPERLINK" in client.get("/api/v1/logs/export?format=csv").text


# ---------------------------------------------------------- dashboard APIs
def test_overview_and_service_stats(populated):
    o = populated.get("/api/v1/stats/overview").json()
    assert o["total"] == 5 and o["errors"] == 1 and o["warnings"] == 1 and o["critical"] == 1
    assert o["by_level"]["INFO"] == 1 and o["services"] == 4
    services = {s["service"]: s for s in populated.get("/api/v1/stats/services").json()}
    assert services["auth-service"]["total"] == 2
    assert services["database-service"]["health"] == "critical"      # has a recent CRITICAL log
    assert services["api-gateway"]["health"] == "healthy"


def test_timeseries_has_buckets(populated):
    series = populated.get("/api/v1/stats/timeseries?hours=2&bucket_minutes=30").json()
    assert len(series) >= 4
    assert sum(b["total"] for b in series) == 5
    assert set(series[0]) >= {"time", "total", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}


def test_top_errors_groups_same_error(client):
    for n in (1, 2, 3):
        send(client, level="ERROR", message=f"Timeout after {n * 100}ms calling db")
    send(client, level="ERROR", message="Disk full")
    top = client.get("/api/v1/stats/top-errors").json()
    assert top[0]["count"] == 3 and top[0]["message"].startswith("Timeout")


def test_error_distribution(populated):
    dist = populated.get("/api/v1/stats/error-distribution").json()["by_service"]
    assert {d["service"] for d in dist} == {"payment-service", "database-service"}


def test_anomaly_endpoint_detects_spike(client):
    base = datetime.utcnow()
    entries = []
    for minutes_ago in range(300, 15, -5):                    # quiet baseline: 1 log per 5 minutes
        ts = (base - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
        entries.append({"timestamp": ts, "level": "INFO", "service": "a", "message": "tick"})
    for i in range(60):                                         # sudden burst in the latest bucket
        entries.append({"timestamp": now_iso(-i), "level": "INFO", "service": "a", "message": f"burst {i}"})
    for chunk in (entries[:500],):
        client.post("/api/v1/ingest", json=chunk)
    result = client.get("/api/v1/stats/anomalies").json()
    assert result["anomalies"], result


# ---------------------------------------------------------- alerts
def test_critical_log_creates_alert(client):
    r = send(client, level="CRITICAL", service="database-service", message="disk full")
    assert r.json()["alerts_created"] >= 1
    alerts = client.get("/api/v1/alerts?status=active").json()
    assert any(a["severity"] == "CRITICAL" and a["service"] == "database-service" for a in alerts["items"])


def test_error_creates_alert_but_info_does_not(client):
    send(client, level="INFO")
    assert client.get("/api/v1/alerts").json()["total"] == 0
    send(client, level="ERROR", message="boom")
    assert client.get("/api/v1/alerts").json()["total"] == 1


def test_duplicate_errors_update_one_alert(client):
    for i in range(3):
        send(client, level="ERROR", message=f"timeout after {i}00 ms")
    items = client.get("/api/v1/alerts?severity=ERROR").json()["items"]
    level_alerts = [a for a in items if a["rule_name"] == "Error logged"]
    assert len(level_alerts) == 1 and level_alerts[0]["count"] == 3


def test_error_burst_threshold_rule(client):
    rule = client.post("/api/v1/alert-rules", json={
        "name": "Test burst", "kind": "threshold", "level": "ERROR", "service": "payment-service",
        "threshold": 3, "window_seconds": 120, "severity": "CRITICAL"}).json()
    for i in range(3):
        send(client, level="ERROR", service="payment-service", message=f"declined {i}x")
    alerts = client.get("/api/v1/alerts").json()["items"]
    assert any(a["rule_id"] == rule["id"] for a in alerts)


def test_repeated_error_rule_fires_after_threshold(client):
    for i in range(5):
        send(client, level="ERROR", service="user-service", message=f"user {i} not found")
    names = {a["rule_name"] for a in client.get("/api/v1/alerts").json()["items"]}
    assert "Repeated error" in names


def test_acknowledge_and_resolve_alert(client):
    send(client, level="CRITICAL", message="down")
    alert = client.get("/api/v1/alerts").json()["items"][0]
    assert client.post(f"/api/v1/alerts/{alert['id']}/acknowledge").json()["status"] == "acknowledged"
    assert client.post(f"/api/v1/alerts/{alert['id']}/resolve").json()["status"] == "resolved"
    assert client.get("/api/v1/alerts?status=resolved").json()["total"] >= 1
    assert client.post("/api/v1/alerts/9999/resolve").status_code == 404


def test_alert_rule_crud_and_validation(client):
    bad = client.post("/api/v1/alert-rules", json={"name": "x", "kind": "weird"})
    assert bad.status_code == 422
    rule = client.post("/api/v1/alert-rules", json={"name": "Mine", "kind": "level", "level": "warning"}).json()
    assert rule["level"] == "WARNING"
    rule["enabled"] = False
    assert client.put(f"/api/v1/alert-rules/{rule['id']}", json=rule).json()["enabled"] is False
    assert client.delete(f"/api/v1/alert-rules/{rule['id']}").status_code == 204
    assert client.delete(f"/api/v1/alert-rules/{rule['id']}").status_code == 404


def test_disabled_rules_do_not_fire(client):
    for rule in client.get("/api/v1/alert-rules").json():
        rule["enabled"] = False
        client.put(f"/api/v1/alert-rules/{rule['id']}", json=rule)
    send(client, level="CRITICAL")
    assert client.get("/api/v1/alerts").json()["total"] == 0


# ---------------------------------------------------------- settings + retention
def test_settings_update_and_validation(client):
    assert client.put("/api/v1/settings", json={"retention_days": 0}).status_code == 422
    out = client.put("/api/v1/settings", json={"retention_days": 7, "stale_minutes": 3}).json()["values"]
    assert out["retention_days"] == 7 and out["stale_minutes"] == 3
    assert client.get("/api/v1/settings").json()["values"]["retention_days"] == 7


def test_retention_purge_deletes_only_old_logs(client):
    send(client, timestamp=now_iso(-40 * 86400), message="ancient")
    send(client, message="fresh")
    client.put("/api/v1/settings", json={"retention_days": 30})
    assert client.post("/api/v1/settings/purge").json()["deleted"] == 1
    assert client.get("/api/v1/logs").json()["total"] == 1


# ---------------------------------------------------------- websocket
def test_websocket_streams_new_logs_and_rejects_bad_key(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/logs?api_key=nope"):
            pass
    with client.websocket_connect("/ws/logs?api_key=test-key") as ws:
        send(client, message="live message")
        msg = ws.receive_json()
        assert msg["type"] == "log" and msg["data"]["message"] == "live message"


def test_settings_sync_builtin_alert_rules(client):
    client.put("/api/v1/settings", json={"error_alert_threshold": 3, "repeated_alert_threshold": 2})
    rules = {r["name"]: r for r in client.get("/api/v1/alert-rules").json()}
    assert rules["Error burst"]["threshold"] == 3 and rules["Repeated error"]["threshold"] == 2


def test_date_filter_accepts_timezone_suffix(populated):
    start = (datetime.utcnow() - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    assert populated.get("/api/v1/logs", params={"start": start}).json()["total"] == 3
