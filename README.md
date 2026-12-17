# Amoeba ASI SDK for Python

Paket Python mandiri tanpa dependensi tambahan. Instal dari checkout repo:

```sh
python -m pip install ./sdks/python
```

```python
from amoeba_asi import AmoebaClient

client = AmoebaClient("https://registry.example.com", token="...", fail_open_discovery=True)
client.register({
    "service": {"id": "orders-prod-1", "name": "orders", "environment": "production", "version": "1.0.0"},
    "runtime": {"language": "python"},
    "network": {"address": "orders.internal", "port": 8080, "protocol": "http"},
    "health": {},
})
client.start_heartbeat_loop()
```

Metode utama: `register`, `heartbeat`, `report_health`, `update_metadata`, `discover`, `deregister`, `close`. Metadata yang mengandung nama field rahasia ditolak. Discovery mendukung filter environment dan cache TTL; `fail_open_discovery=True` mengembalikan cache (atau daftar kosong) jika registry gagal. Untuk Python runtime profile, kirim `sys.version`, `platform.python_implementation()`, OS, dan arsitektur pada objek `runtime` bila dibutuhkan.

Versi awal `0.1.0`; pasang dari path lokal sampai paket diterbitkan ke PyPI.
