"""Database layer for the Team Availability Tracker (all SQL lives here)."""
import sqlite3

# 8 sample members (the task asks for 5-8): name, role, available (1 = yes, 0 = no)
SAMPLE_MEMBERS = [
    ("Priya Nair", "Frontend Developer", 1),
    ("Arjun Mehta", "Backend Developer", 1),
    ("Sneha Iyer", "UI/UX Designer", 0),
    ("Rahul Sharma", "QA Engineer", 1),
    ("Kavya Reddy", "Product Manager", 0),
    ("Mohammed Ali", "DevOps Engineer", 1),
    ("Ananya Das", "Data Analyst", 0),
    ("Vikram Singh", "Tech Lead", 1),
]


def connect(path):
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path):
    """Create the members table and add the sample members only on the first run."""
    conn = connect(path)
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS members (
                    id        INTEGER PRIMARY KEY AUTOINCREMENT,
                    name      TEXT NOT NULL UNIQUE,
                    role      TEXT NOT NULL,
                    available INTEGER NOT NULL DEFAULT 0 CHECK (available IN (0, 1))
                )
                """
            )
            if conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0:
                conn.executemany(
                    "INSERT OR IGNORE INTO members (name, role, available) VALUES (?, ?, ?)",
                    SAMPLE_MEMBERS,
                )
    finally:
        conn.close()


def to_dict(row):
    """A database row as the JSON shape the API returns (available is a real boolean)."""
    return {
        "id": row["id"],
        "name": row["name"],
        "role": row["role"],
        "available": bool(row["available"]),
    }


def list_members(conn):
    rows = conn.execute("SELECT id, name, role, available FROM members ORDER BY id").fetchall()
    return [to_dict(r) for r in rows]


def set_availability(conn, member_id, available):
    """Set (not flip) a member's availability. Returns the updated member, or None if unknown."""
    with conn:
        cur = conn.execute(
            "UPDATE members SET available = ? WHERE id = ?",
            (1 if available else 0, member_id),
        )
        if cur.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT id, name, role, available FROM members WHERE id = ?", (member_id,)
        ).fetchone()
    return to_dict(row)
