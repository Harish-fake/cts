import sqlite3
import os
from app_paths import get_app_data_dir
DB_PATH = os.path.join(get_app_data_dir(), "github_accounts.db")


def init_accounts():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            token TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def add_account(username, token):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO accounts (username, token) VALUES (?, ?)",
        (username, token)
    )
    conn.commit()
    conn.close()


def get_accounts():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT id, username FROM accounts")
    rows = cur.fetchall()
    conn.close()
    return rows


def get_token_by_id(acc_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "SELECT token, username FROM accounts WHERE id = ?",
        (acc_id,)
    )
    row = cur.fetchone()
    conn.close()
    return row


# ✅ NEW: DELETE ACCOUNT
def delete_account_by_id(acc_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM accounts WHERE id = ?", (acc_id,))
    deleted = cur.rowcount
    conn.commit()
    conn.close()
    return deleted > 0
