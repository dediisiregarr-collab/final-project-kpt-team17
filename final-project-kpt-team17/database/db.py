
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "transfer.db"


def get_connection():
    conn = sqlite3.connect(
        DB_PATH,
        timeout=30,
        check_same_thread=False
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS accounts (
                account_id TEXT PRIMARY KEY,
                account_name TEXT NOT NULL,
                balance INTEGER NOT NULL CHECK(balance >= 0)
            );

            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                idempotency_key TEXT NOT NULL UNIQUE,
                sender_id TEXT NOT NULL,
                receiver_id TEXT NOT NULL,
                amount INTEGER NOT NULL CHECK(amount > 0),
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(sender_id) REFERENCES accounts(account_id),
                FOREIGN KEY(receiver_id) REFERENCES accounts(account_id)
            );

            CREATE TABLE IF NOT EXISTS mutations (
                mutation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_id TEXT NOT NULL,
                account_id TEXT NOT NULL,
                transaction_type TEXT NOT NULL,
                amount INTEGER NOT NULL,
                balance_after INTEGER NOT NULL,
                description TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(transaction_id)
                    REFERENCES transactions(transaction_id),
                FOREIGN KEY(account_id)
                    REFERENCES accounts(account_id)
            );
        """)

        conn.execute("""
            INSERT OR IGNORE INTO accounts
            (account_id, account_name, balance)
            VALUES ('A001', 'Pengirim', 1000000)
        """)

        conn.execute("""
            INSERT OR IGNORE INTO accounts
            (account_id, account_name, balance)
            VALUES ('A002', 'Penerima', 500000)
        """)

    print("Database berhasil diinisialisasi.")
