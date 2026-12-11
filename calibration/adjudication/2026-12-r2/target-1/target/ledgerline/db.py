import json
import sqlite3

_conn = sqlite3.connect("ledgerline.db", check_same_thread=False)
_conn.execute("CREATE TABLE IF NOT EXISTS invoices (id TEXT PRIMARY KEY, customer TEXT, body TEXT)")


def save(inv):
    _conn.execute(
        "INSERT OR REPLACE INTO invoices VALUES (?, ?, ?)",
        (inv["id"], inv.get("customer_email", ""), json.dumps(inv)),
    )
    _conn.commit()


def all_invoices():
    return [json.loads(r[0]) for r in _conn.execute("SELECT body FROM invoices")]


def query(sql):
    return [list(r) for r in _conn.execute(sql)]
