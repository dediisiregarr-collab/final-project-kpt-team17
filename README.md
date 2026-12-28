# Transfer Saldo Anti-Dobel (KPT Tim 17, Tema 11)

Flask (gRPC client) + gRPC server + SQLite, dengan Idempotency Key dan lock.

## Menjalankan dengan Docker
    docker compose up -d --build
    docker compose logs -f grpc-service
Buka http://localhost:5000. Database dibuat otomatis.
Tombol di form: Kirim Transfer, Kirim 2x dengan ID Sama (retry), Serbu Saldo Bersamaan (5 request).

## Menjalankan lokal (untuk skrip uji)
Matikan Docker dulu (`docker compose down`).

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python -m grpc_service.server

Terminal kedua: `python -m web.app`

## Pengujian (server gRPC lokal harus aktif)
    python -m database.reset_db
    python -m tests.concurrency_test
    python -m pytest tests/test_transfer.py -v
    python -m tests.benchmark

`reset_db` menghapus seluruh riwayat transaksi.
