import sqlite3
import os
from app_paths import get_app_data_dir

# ✅ Correct DB path (AppData)
DB_PATH = os.path.join(get_app_data_dir(), "memory.db")


def init_memory():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            value TEXT
        )
    """)
    conn.commit()
    conn.close()


def save_memory(value):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO memory (value) VALUES (?)",
        (value,)
    )
    conn.commit()
    conn.close()


def recall_last_memory():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT value FROM memory ORDER BY id DESC LIMIT 1"
    )
    row = cursor.fetchone()
    conn.close()
    return row[0] if row else None
