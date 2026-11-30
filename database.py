
import sqlite3

DB = "lottery.db"


def connect():
    return sqlite3.connect(DB)


def init_db():
    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                username TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)

        con.execute("""
            INSERT OR IGNORE INTO settings VALUES ('registration', 'open')
        """)

        con.execute("""
            CREATE TABLE IF NOT EXISTS winners (
                position INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL
            )
        """)


def register(user_id, name, username):
    with connect() as con:
        con.execute(
            "INSERT INTO users (user_id, name, username) VALUES (?, ?, ?)",
            (user_id, name, username)
        )


def get_user(user_id):
    with connect() as con:
        return con.execute(
            "SELECT * FROM users WHERE user_id=?",
            (user_id,)
        ).fetchone()


def get_users():
    with connect() as con:
        return con.execute(
            "SELECT user_id, name, username FROM users ORDER BY created_at"
        ).fetchall()


def count_users():
    with connect() as con:
        return con.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def registration_open():
    with connect() as con:
        result = con.execute(
            "SELECT value FROM settings WHERE key='registration'"
        ).fetchone()
        return result[0] == "open"


def toggle_registration():
    with connect() as con:
        current = registration_open()
        new = "closed" if current else "open"
        con.execute(
            "UPDATE settings SET value=? WHERE key='registration'",
            (new,)
        )
        return new == "open"


def save_winners(first, second):
    if first == second:
        raise ValueError("Winners must be different")

    with connect() as con:
        con.execute("DELETE FROM winners")

        for position, user_id in enumerate([first, second], 1):
            user = con.execute(
                "SELECT name FROM users WHERE user_id=?",
                (user_id,)
            ).fetchone()

            if not user:
                raise ValueError("User not found")

            con.execute(
                "INSERT INTO winners VALUES (?, ?, ?)",
                (position, user_id, user[0])
            )


def get_winners():
    with connect() as con:
        return con.execute(
            "SELECT position, user_id, name FROM winners ORDER BY position"
        ).fetchall()
