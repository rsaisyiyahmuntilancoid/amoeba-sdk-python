"""Small dependency-free ASI client. Network failures can be handled by the host app."""

import json
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


class AmoebaHTTPError(RuntimeError):
    def __init__(self, status, body):
        super().__init__(f"Amoeba control plane returned HTTP {status}: {body}")
        self.status_code = status
        self.body = body


_SECRET_MARKERS = ("password", "passwd", "secret", "private_key", "api_key", "_token", ".env")


class AmoebaClient:
    def __init__(self, base_url, token="", timeout=5, max_retries=2,
                 retry_base_delay=0.1, discovery_cache_ttl=15,
                 fail_open_discovery=False, consumer_service=""):
        if not base_url:
            raise ValueError("base_url is required")
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self.retry_base_delay = retry_base_delay
        self.discovery_cache_ttl = discovery_cache_ttl
        self.fail_open_discovery = fail_open_discovery
        self.consumer_service = consumer_service
        self.service_id = ""
        self.lease_id = ""
        self._cache = {}
        self._timer = None
        self._stop = threading.Event()

    @staticmethod
    def _check_metadata(metadata):
        for key in (metadata or {}):
            if any(marker in str(key).lower().strip() for marker in _SECRET_MARKERS):
                raise ValueError(f"Metadata key {key!r} violates ASI secret exclusion policy")

    def _request(self, method, path, body=None):
        payload = None if body is None else json.dumps(body).encode()
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if payload is not None:
            headers["Content-Type"] = "application/json"
        last_error = None
        for attempt in range(self.max_retries + 1):
            if attempt:
                delay = self.retry_base_delay * (2 ** (attempt - 1))
                time.sleep(delay + random.uniform(0, delay / 2))
            request = urllib.request.Request(self.base_url + path, payload, headers, method=method)
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    raw = response.read().decode()
                    return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode(errors="replace")
                err = AmoebaHTTPError(exc.code, raw)
                if exc.code < 500 and exc.code != 429:
                    raise err from exc
                last_error = err
            except Exception as exc:
                last_error = exc
        raise last_error or RuntimeError("Amoeba request failed")

    def register(self, registration):
        self._check_metadata(registration.get("metadata"))
        response = self._request("POST", "/api/v1/services/register", registration)
        self.service_id = response.get("service_id", "")
        self.lease_id = response.get("lease_id", "")
        if not self.consumer_service:
            self.consumer_service = registration.get("service", {}).get("name", "")
        return response

    def heartbeat(self, payload=None):
        payload = dict(payload or {})
        self._check_metadata(payload.get("metadata"))
        if not self.service_id:
            raise RuntimeError("service not registered")
        payload.setdefault("lease_id", self.lease_id)
        path = "/api/v1/services/{}/heartbeat".format(urllib.parse.quote(self.service_id, safe=""))
        response = self._request("POST", path, payload)
        self.lease_id = response.get("lease_id", self.lease_id)
        return response

    def report_health(self, status):
        return self.heartbeat({"health_status": status})

    def update_metadata(self, metadata, dependencies=None):
        body = {"metadata": metadata}
        if dependencies is not None:
            body["dependencies"] = dependencies
        return self.heartbeat(body)

    def discover(self, service_name, environment="", healthy_only=True):
        key = (service_name, environment, healthy_only)
        cached = self._cache.get(key)
        if cached and time.monotonic() < cached[0]:
            return list(cached[1])
        query = {"healthy_only": str(healthy_only).lower()}
        if environment:
            query["env"] = environment
        if self.consumer_service:
            query["consumer"] = self.consumer_service
        path = "/api/v1/discovery/services/{}?{}".format(
            urllib.parse.quote(service_name, safe=""), urllib.parse.urlencode(query))
        try:
            instances = self._request("GET", path).get("instances", [])
            self._cache[key] = (time.monotonic() + self.discovery_cache_ttl, instances)
            return list(instances)
        except Exception:
            if self.fail_open_discovery:
                return list(cached[1]) if cached else []
            raise

    def start_heartbeat_loop(self, interval=15):
        self.close_heartbeat_loop()
        self._stop = threading.Event()
        def run():
            while not self._stop.wait(interval):
                try:
                    self.heartbeat()
                except Exception:
                    pass  # Registry failures never escape the background loop.
        self._timer = threading.Thread(target=run, name="amoeba-asi-heartbeat", daemon=True)
        self._timer.start()

    def close_heartbeat_loop(self):
        self._stop.set()
        if self._timer and self._timer is not threading.current_thread():
            self._timer.join(timeout=0.2)
        self._timer = None

    def deregister(self):
        self.close_heartbeat_loop()
        if self.service_id:
            service_id, self.service_id = self.service_id, ""
            self._request("DELETE", "/api/v1/services/{}/registration".format(
                urllib.parse.quote(service_id, safe="")))

    close = deregister
