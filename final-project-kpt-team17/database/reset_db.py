"""Hapus semua transaksi dan kembalikan saldo awal. Jalankan: python -m database.reset_db"""
from database.db import get_connection, init_db

if __name__ == "__main__":
    init_db()
    with get_connection() as conn:
        conn.execute("DELETE FROM mutations")
        conn.execute("DELETE FROM transactions")
        conn.execute("DELETE FROM accounts")
    init_db()
