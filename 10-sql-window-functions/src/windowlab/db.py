"""Load the CSV into an in-memory SQLite database and run exercise files."""
import csv
import sqlite3
from pathlib import Path

SQL_DIR = Path(__file__).parent / "sql"
DEFAULT_CSV = Path(__file__).resolve().parents[2] / "data" / "orders.csv"


def connect(csv_path=DEFAULT_CSV) -> sqlite3.Connection:
    """Return an in-memory DB with an `orders` table (window functions need SQLite >= 3.25)."""
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id TEXT NOT NULL,"
        " region TEXT NOT NULL, order_date TEXT NOT NULL, amount REAL NOT NULL)"
    )
    with open(csv_path, newline="") as f:
        rows = [(int(r["order_id"]), r["customer_id"], r["region"], r["order_date"], float(r["amount"]))
                for r in csv.DictReader(f)]
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", rows)
    return con


def exercises() -> list[str]:
    return sorted(p.stem for p in SQL_DIR.glob("*.sql"))


def run(con: sqlite3.Connection, name: str) -> list[dict]:
    sql = (SQL_DIR / f"{name}.sql").read_text()
    return [dict(r) for r in con.execute(sql)]
