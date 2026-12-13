"""Example of how a Python app can ship its logs here using the standard `logging` module.

  python scripts/example_client.py
"""
import json
import logging
import os
import threading
import urllib.request


class AggregatorHandler(logging.Handler):
    """A logging handler that POSTs every record to the Log Aggregation System."""

    def __init__(self, service, url="http://localhost:8000", api_key="demo-api-key-change-me"):
        super().__init__()
        self.service, self.url, self.api_key = service, url.rstrip("/"), api_key

    def emit(self, record):
        entry = {"timestamp": record.created, "level": record.levelname, "service": self.service,
                 "message": self.format(record)}
        threading.Thread(target=self._send, args=(entry,), daemon=True).start()   # do not block the app

    def _send(self, entry):
        try:
            req = urllib.request.Request(self.url + "/api/v1/ingest", data=json.dumps(entry).encode(),
                                         method="POST", headers={"X-API-Key": self.api_key,
                                                                 "Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            pass   # logging must never crash the application


if __name__ == "__main__":
    import time
    log = logging.getLogger("checkout-app")
    log.setLevel(logging.DEBUG)
    log.addHandler(AggregatorHandler("checkout-app", os.getenv("LOG_SERVER_URL", "http://localhost:8000"),
                                     os.getenv("API_KEY", "demo-api-key-change-me")))
    log.info("Checkout app started")
    log.warning("Inventory service is slow (850ms)")
    log.error("Could not charge card: PaymentError")
    log.critical("Order database is down")
    time.sleep(1.5)
    print("Sent 4 demo logs for service 'checkout-app'.")
