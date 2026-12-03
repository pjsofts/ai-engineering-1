# shop.py — the tiny shop database every session asks questions about.
#
#   run_sql(query)            the agent's way to look at the data (read-only)
#   expected(question)        the answer a grader wants, or None if we don't know
#   grade(question, answer)   True / False, or None for a question we can't grade
#
# Three traps are planted here. They are what memory should learn, because the
# schema alone doesn't tell you:
#   · refunded orders are not revenue
#   · test accounts are not customers: emails ending in @example.test,
#     and (since November) @qa.shopco.io
#   · amount is in CENTS
import re
import sqlite3

CUSTOMERS = [  # id, name, email, country
    (1, "Lena Fischer", "lena@fischer.de", "DE"),
    (2, "Omar Haddad", "omar@haddad.io", "US"),
    (3, "Sofia Rossi", "sofia@rossi.it", "IT"),
    (4, "Arash Karimi", "arash@karimi.ca", "CA"),
    (5, "Mei Chen", "mei@chen.sg", "SG"),
    (6, "Jonas Berg", "jonas@berg.se", "SE"),
    (7, "Load Test", "load@example.test", "US"),       # a test account
    (8, "Demo Account", "demo@example.test", "US"),    # a test account
    (9, "Priya Nair", "priya@nair.in", "IN"),
    (10, "QA Bot", "bot@qa.shopco.io", "US"),          # a test account, new in November
    (11, "Tom Walsh", "tom@walsh.ie", "IE"),
]

ORDERS = [  # id, customer_id, amount (cents), status, created_at
    (101, 1, 12000, "paid", "2026-10-02"),
    (102, 2, 8000, "paid", "2026-10-03"),
    (103, 7, 50000, "paid", "2026-10-04"),       # load test
    (104, 3, 6000, "paid", "2026-10-07"),
    (105, 2, 8000, "refunded", "2026-10-09"),
    (106, 4, 3000, "paid", "2026-10-12"),
    (107, 6, 5000, "refunded", "2026-10-14"),
    (108, 5, 9900, "paid", "2026-10-18"),
    (109, 8, 1000, "paid", "2026-10-20"),        # demo account
    (110, 1, 4500, "paid", "2026-10-22"),
    (111, 4, 2500, "refunded", "2026-10-25"),
    (112, 9, 2500, "paid", "2026-10-29"),
    (113, 1, 7000, "paid", "2026-11-03"),
    (114, 10, 30000, "paid", "2026-11-04"),      # QA bot
    (115, 2, 9000, "paid", "2026-11-06"),
    (116, 3, 4000, "paid", "2026-11-09"),
    (117, 3, 4000, "refunded", "2026-11-12"),
    (118, 5, 6000, "paid", "2026-11-15"),
    (119, 11, 5500, "paid", "2026-11-19"),
]


def build():
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE customers (id INTEGER, name TEXT, email TEXT, country TEXT)")
    db.execute("CREATE TABLE orders (id INTEGER, customer_id INTEGER, amount INTEGER, "
               "status TEXT, created_at TEXT)")
    db.executemany("INSERT INTO customers VALUES (?, ?, ?, ?)", CUSTOMERS)
    db.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?)", ORDERS)
    db.execute("PRAGMA query_only = ON")          # the agent can look, never change
    return db


DB = build()


def run_sql(query: str) -> str:
    """Run one read-only SQL query (SQLite) on the shop database. Returns the rows.
    Tables: customers(id, name, email, country)
            orders(id, customer_id, amount, status, created_at)"""
    try:
        cursor = DB.execute(query)
    except sqlite3.Error as error:
        return f"SQL error: {error}"
    columns = [c[0] for c in cursor.description or []]
    rows = cursor.fetchmany(30)
    lines = [" | ".join(columns)] + [" | ".join(str(v) for v in row) for row in rows]
    return "\n".join(lines)


# ---- the grader: the right SQL for each question we can check -------------------

REAL = """FROM orders o JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'paid' AND c.email NOT LIKE '%@example.test'
  AND c.email NOT LIKE '%@qa.shopco.io'"""

QUESTIONS = {  # question -> (the correct SQL, how to show the value)
    "What was our total revenue in October 2026?":
        (f"SELECT SUM(o.amount) / 100.0 {REAL} AND o.created_at LIKE '2026-10%'", "money"),
    "How many paying customers did we have in October 2026?":
        (f"SELECT COUNT(DISTINCT o.customer_id) {REAL} AND o.created_at LIKE '2026-10%'", "count"),
    "What was the average order value in October 2026?":
        (f"SELECT AVG(o.amount) / 100.0 {REAL} AND o.created_at LIKE '2026-10%'", "money"),
    "Which country brought in the most revenue in October 2026?":
        (f"SELECT c.country {REAL} AND o.created_at LIKE '2026-10%' "
         "GROUP BY c.country ORDER BY SUM(o.amount) DESC LIMIT 1", "text"),
    "What was our revenue from Germany in October 2026?":
        (f"SELECT SUM(o.amount) / 100.0 {REAL} AND o.created_at LIKE '2026-10%' "
         "AND c.country = 'DE'", "money"),
    "What was our total revenue in November 2026?":
        (f"SELECT SUM(o.amount) / 100.0 {REAL} AND o.created_at LIKE '2026-11%'", "money"),
    "How much money did we refund in October 2026?":
        ("SELECT SUM(amount) / 100.0 FROM orders "
         "WHERE status = 'refunded' AND created_at LIKE '2026-10%'", "money"),
}


def expected(question):
    """The right answer, as a person would write it. None: we can't grade this one."""
    if question not in QUESTIONS:
        return None
    sql, shape = QUESTIONS[question]
    value = DB.execute(sql).fetchone()[0]
    if shape == "money":
        return f"${value:,.2f}"
    return str(value)


def grade(question, answer):
    """Compare the agent's last 'ANSWER: ...' line with the right answer."""
    want = expected(question)
    if want is None:
        return None
    found = re.findall(r"ANSWER:\s*(.+)", answer or "")
    if not found:
        return False
    got = found[-1].strip()
    if want.startswith("$") or want.isdigit():
        return number(got) is not None and abs(number(got) - number(want)) < 0.01
    return got.strip(" .").lower() == want.lower()


def number(text):
    match = re.search(r"-?[\d,]*\.?\d+", text.replace("$", ""))
    return float(match.group().replace(",", "")) if match else None


if __name__ == "__main__":
    for question in QUESTIONS:
        print(f"{expected(question):>10}   {question}")
