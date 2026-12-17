# Amoeba ASI SDK for Python

SDK Python dependency-free untuk registrasi service, heartbeat/lease, discovery, metadata, dan shutdown deregistration.

## Persyaratan

- Python 3.9+
- Registry Amoeba yang dapat dijangkau
- Credential `asi_*` khusus service
- `network.host_id` stabil untuk setiap instance

## Instalasi dari checkout

```sh
python -m pip install /path/to/amoeba/SDKs/python
```

Versi paket saat ini `0.1.0`. Paket belum dipublikasikan ke PyPI.

## Konfigurasi

```dotenv
AMOEBA_REGISTRY_URL=http://192.168.30.121:8080
AMOEBA_CREDENTIAL=asi_xxx
AMOEBA_SERVICE_NAME=orders-api
AMOEBA_SERVICE_ID=orders-api-prod-01
AMOEBA_ENVIRONMENT=production
AMOEBA_VERSION=1.0.0
AMOEBA_HOST_ID=host-orders-01
AMOEBA_ADVERTISED_ADDRESS=192.168.30.240
AMOEBA_PORT=9696
```

Jangan commit credential.

## Penggunaan

```python
import os
import platform

from amoeba_asi import AmoebaClient

client = AmoebaClient(
    os.environ["AMOEBA_REGISTRY_URL"],
    token=os.environ["AMOEBA_CREDENTIAL"],
    timeout=5,
    fail_open_discovery=True,
)

client.register({
    "service": {
        "id": os.environ["AMOEBA_SERVICE_ID"],
        "name": os.environ["AMOEBA_SERVICE_NAME"],
        "environment": os.environ["AMOEBA_ENVIRONMENT"],
        "version": os.environ["AMOEBA_VERSION"],
    },
    "runtime": {
        "language": "python",
        "language_version": platform.python_version(),
        "framework": "",
    },
    "network": {
        "host_id": os.environ["AMOEBA_HOST_ID"],
        "address": os.environ["AMOEBA_ADVERTISED_ADDRESS"],
        "port": int(os.environ["AMOEBA_PORT"]),
        "protocol": "http",
    },
    "health": {
        "liveness": "/health/live",
        "readiness": "/health/ready",
    },
})

client.start_heartbeat_loop(interval=15)
```

Saat shutdown:

```python
client.close()
```

`close()` menghentikan thread heartbeat dan melakukan deregister jika service terregistrasi.

## API

- `register(registration)`
- `heartbeat(payload)`
- `report_health(status)`
- `update_metadata(metadata, dependencies)`
- `discover(service_name, environment, healthy_only)`
- `start_heartbeat_loop(interval)`
- `close_heartbeat_loop()`
- `deregister()`
- `close()`

## Health dan metadata

```python
client.report_health("healthy")
client.report_health("degraded")

client.update_metadata(
    {"owner": "team-orders", "region": "rsam"},
    [{"target_service_name": "payment-api", "dependency_type": "http", "confidence": 1.0}],
)
```

Status valid: `healthy`, `degraded`, `unhealthy`. Kunci metadata yang mengandung `password`, `secret`, `api_key`, `_token`, atau `.env` ditolak.

## Discovery

```python
instances = client.discover(
    "payment-api",
    environment="production",
    healthy_only=True,
)
```

Discovery cache selama 15 detik secara default. Dengan `fail_open_discovery=True`, kegagalan registry mengembalikan cache lama atau daftar kosong.

## Troubleshooting

- `401`: credential salah, revoked, atau expired.
- `403`: service name/environment berbeda dengan identity.
- `400 service.id is required`: isi `service.id`.
- `400 network.host_id is required`: isi `network.host_id`.
- Instance expired: thread heartbeat mati atau interval lebih lama dari lease.

Test:

```sh
cd SDKs/python
python -m pip install -e .
python -m pytest
```
