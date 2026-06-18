"""
Library Management System
--------------------------
A Software Construction & Development course project.

Backend: Python (Flask) + SQLite
Frontend: HTML / CSS / JavaScript (consumes the REST API below)

Run with:  python app.py
Then open: http://127.0.0.1:5000
"""

from flask import Flask, request, jsonify, render_template, g
import sqlite3
import os
from datetime import date, timedelta

# ---------------------------------------------------------------------------
# App & Database configuration
# ---------------------------------------------------------------------------

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "library.db")
LOAN_PERIOD_DAYS = 14          # how many days a member can keep a book
FINE_PER_DAY = 5               # fine charged per day overdue (in currency units)

app = Flask(__name__, 
            static_folder=os.path.join(APP_DIR, "static"),
            template_folder=os.path.join(APP_DIR, "templates"))


# Enable CORS for development (allow requests from Live Server)
@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response


@app.route("/<path:path>", methods=["OPTIONS"])
@app.route("/", methods=["OPTIONS"])
def handle_preflight(path=''):
    """Handle CORS preflight requests."""
    return '', 204


def get_db():
    """Return a SQLite connection for the current request (cached on g)."""
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create tables (if they don't exist yet) and seed a few sample rows."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS books (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            title           TEXT NOT NULL,
            author          TEXT NOT NULL,
            isbn            TEXT UNIQUE,
            category        TEXT,
            total_copies    INTEGER NOT NULL DEFAULT 1,
            available_copies INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS members (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT NOT NULL,
            email           TEXT UNIQUE NOT NULL,
            phone           TEXT,
            joined_on       TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id         INTEGER NOT NULL REFERENCES books(id),
            member_id       INTEGER NOT NULL REFERENCES members(id),
            issue_date      TEXT NOT NULL,
            due_date        TEXT NOT NULL,
            return_date     TEXT,
            fine            REAL NOT NULL DEFAULT 0,
            status          TEXT NOT NULL DEFAULT 'ISSUED'
        );
        """
    )

    # Seed sample data only if the books table is empty (first run)
    cur.execute("SELECT COUNT(*) FROM books")
    if cur.fetchone()[0] == 0:
        sample_books = [
            ("The Pragmatic Programmer", "Andrew Hunt & David Thomas", "9780135957059", "Software Engineering", 3, 3),
            ("Clean Code", "Robert C. Martin", "9780132350884", "Software Engineering", 2, 2),
            ("Introduction to Algorithms", "Cormen, Leiserson, Rivest, Stein", "9780262046305", "Computer Science", 2, 2),
            ("1984", "George Orwell", "9780451524935", "Fiction", 4, 4),
            ("A Brief History of Time", "Stephen Hawking", "9780553380163", "Science", 2, 2),
        ]
        cur.executemany(
            "INSERT INTO books (title, author, isbn, category, total_copies, available_copies) VALUES (?,?,?,?,?,?)",
            sample_books,
        )

        sample_members = [
            ("Ayesha Khan", "ayesha.khan@example.com", "0300-1234567", str(date.today())),
            ("Bilal Ahmed", "bilal.ahmed@example.com", "0301-9876543", str(date.today())),
        ]
        cur.executemany(
            "INSERT INTO members (name, email, phone, joined_on) VALUES (?,?,?,?)",
            sample_members,
        )

    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def row_to_dict(row):
    return {k: row[k] for k in row.keys()} if row else None


def rows_to_list(rows):
    return [row_to_dict(r) for r in rows]


def error(message, status_code=400):
    return jsonify({"error": message}), status_code


# ---------------------------------------------------------------------------
# Frontend route (serves the single-page UI)
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


# ---------------------------------------------------------------------------
# BOOKS API
# ---------------------------------------------------------------------------

@app.route("/api/books", methods=["GET"])
def get_books():
    """List books, optionally filtered with ?q=search_term."""
    db = get_db()
    q = request.args.get("q", "").strip()
    if q:
        like = f"%{q}%"
        rows = db.execute(
            "SELECT * FROM books WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ? OR category LIKE ? ORDER BY title",
            (like, like, like, like),
        ).fetchall()
    else:
        rows = db.execute("SELECT * FROM books ORDER BY title").fetchall()
    return jsonify(rows_to_list(rows))


@app.route("/api/books/<int:book_id>", methods=["GET"])
def get_book(book_id):
    db = get_db()
    row = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not row:
        return error("Book not found", 404)
    return jsonify(row_to_dict(row))


@app.route("/api/books", methods=["POST"])
def add_book():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    author = (data.get("author") or "").strip()
    isbn = (data.get("isbn") or "").strip() or None
    category = (data.get("category") or "").strip()
    try:
        total_copies = int(data.get("total_copies", 1))
    except (ValueError, TypeError):
        return error("total_copies must be a number")

    if not title or not author:
        return error("Title and author are required")
    if total_copies < 1:
        return error("total_copies must be at least 1")

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO books (title, author, isbn, category, total_copies, available_copies) VALUES (?,?,?,?,?,?)",
            (title, author, isbn, category, total_copies, total_copies),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return error("A book with that ISBN already exists")

    new_book = db.execute("SELECT * FROM books WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(row_to_dict(new_book)), 201


@app.route("/api/books/<int:book_id>", methods=["PUT"])
def update_book(book_id):
    db = get_db()
    existing = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not existing:
        return error("Book not found", 404)

    data = request.get_json(silent=True) or {}
    title = (data.get("title") or existing["title"]).strip()
    author = (data.get("author") or existing["author"]).strip()
    isbn = data.get("isbn", existing["isbn"])
    category = data.get("category", existing["category"])

    try:
        total_copies = int(data.get("total_copies", existing["total_copies"]))
    except (ValueError, TypeError):
        return error("total_copies must be a number")

    issued_out = existing["total_copies"] - existing["available_copies"]
    if total_copies < issued_out:
        return error(f"Cannot set total copies below {issued_out}; that many are currently issued")

    new_available = total_copies - issued_out

    try:
        db.execute(
            """UPDATE books SET title=?, author=?, isbn=?, category=?, total_copies=?, available_copies=?
               WHERE id=?""",
            (title, author, isbn, category, total_copies, new_available, book_id),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return error("A book with that ISBN already exists")

    updated = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    return jsonify(row_to_dict(updated))


@app.route("/api/books/<int:book_id>", methods=["DELETE"])
def delete_book(book_id):
    db = get_db()
    existing = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not existing:
        return error("Book not found", 404)

    active_loan = db.execute(
        "SELECT 1 FROM transactions WHERE book_id = ? AND status = 'ISSUED'", (book_id,)
    ).fetchone()
    if active_loan:
        return error("Cannot delete a book that currently has copies issued")

    db.execute("DELETE FROM books WHERE id = ?", (book_id,))
    db.commit()
    return jsonify({"message": "Book deleted"})


# ---------------------------------------------------------------------------
# MEMBERS API
# ---------------------------------------------------------------------------

@app.route("/api/members", methods=["GET"])
def get_members():
    db = get_db()
    q = request.args.get("q", "").strip()
    if q:
        like = f"%{q}%"
        rows = db.execute(
            "SELECT * FROM members WHERE name LIKE ? OR email LIKE ? ORDER BY name", (like, like)
        ).fetchall()
    else:
        rows = db.execute("SELECT * FROM members ORDER BY name").fetchall()
    return jsonify(rows_to_list(rows))


@app.route("/api/members/<int:member_id>", methods=["GET"])
def get_member(member_id):
    db = get_db()
    row = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not row:
        return error("Member not found", 404)
    return jsonify(row_to_dict(row))


@app.route("/api/members", methods=["POST"])
def add_member():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    phone = (data.get("phone") or "").strip()

    if not name or not email:
        return error("Name and email are required")

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO members (name, email, phone, joined_on) VALUES (?,?,?,?)",
            (name, email, phone, str(date.today())),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return error("A member with that email already exists")

    new_member = db.execute("SELECT * FROM members WHERE id = ?", (cur.lastrowid,)).fetchone()
    return jsonify(row_to_dict(new_member)), 201


@app.route("/api/members/<int:member_id>", methods=["PUT"])
def update_member(member_id):
    db = get_db()
    existing = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not existing:
        return error("Member not found", 404)

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or existing["name"]).strip()
    email = (data.get("email") or existing["email"]).strip()
    phone = data.get("phone", existing["phone"])

    try:
        db.execute(
            "UPDATE members SET name=?, email=?, phone=? WHERE id=?",
            (name, email, phone, member_id),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return error("A member with that email already exists")

    updated = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    return jsonify(row_to_dict(updated))


@app.route("/api/members/<int:member_id>", methods=["DELETE"])
def delete_member(member_id):
    db = get_db()
    existing = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not existing:
        return error("Member not found", 404)

    active_loan = db.execute(
        "SELECT 1 FROM transactions WHERE member_id = ? AND status = 'ISSUED'", (member_id,)
    ).fetchone()
    if active_loan:
        return error("Cannot delete a member who currently has books issued")

    db.execute("DELETE FROM members WHERE id = ?", (member_id,))
    db.commit()
    return jsonify({"message": "Member deleted"})


# ---------------------------------------------------------------------------
# ISSUE / RETURN / TRANSACTIONS API
# ---------------------------------------------------------------------------

@app.route("/api/transactions", methods=["GET"])
def get_transactions():
    """List all transactions (loans), newest first, with book/member names joined in."""
    db = get_db()
    status = request.args.get("status")  # optional filter: ISSUED or RETURNED
    base_query = """
        SELECT t.*, b.title AS book_title, b.author AS book_author, m.name AS member_name
        FROM transactions t
        JOIN books b ON b.id = t.book_id
        JOIN members m ON m.id = t.member_id
    """
    params = ()
    if status:
        base_query += " WHERE t.status = ?"
        params = (status.upper(),)
    base_query += " ORDER BY t.issue_date DESC, t.id DESC"

    rows = db.execute(base_query, params).fetchall()
    results = rows_to_list(rows)

    # Compute "live" overdue status / fine for anything still issued
    today = date.today()
    for r in results:
        if r["status"] == "ISSUED":
            due = date.fromisoformat(r["due_date"])
            if today > due:
                r["overdue_days"] = (today - due).days
                r["current_fine"] = r["overdue_days"] * FINE_PER_DAY
            else:
                r["overdue_days"] = 0
                r["current_fine"] = 0
    return jsonify(results)


@app.route("/api/issue", methods=["POST"])
def issue_book():
    """Issue a book to a member."""
    data = request.get_json(silent=True) or {}
    book_id = data.get("book_id")
    member_id = data.get("member_id")

    if not book_id or not member_id:
        return error("book_id and member_id are required")

    db = get_db()
    book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if not book:
        return error("Book not found", 404)
    member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not member:
        return error("Member not found", 404)

    if book["available_copies"] < 1:
        return error("No copies of this book are currently available")

    issue_date = date.today()
    due_date = issue_date + timedelta(days=LOAN_PERIOD_DAYS)

    db.execute(
        "INSERT INTO transactions (book_id, member_id, issue_date, due_date, status) VALUES (?,?,?,?, 'ISSUED')",
        (book_id, member_id, str(issue_date), str(due_date)),
    )
    db.execute(
        "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (book_id,)
    )
    db.commit()

    return jsonify({"message": f"'{book['title']}' issued to {member['name']}", "due_date": str(due_date)}), 201


@app.route("/api/return/<int:transaction_id>", methods=["POST"])
def return_book(transaction_id):
    """Mark a loan as returned, release the copy, and calculate any fine."""
    db = get_db()
    txn = db.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,)).fetchone()
    if not txn:
        return error("Transaction not found", 404)
    if txn["status"] == "RETURNED":
        return error("This book has already been returned")

    return_date = date.today()
    due_date = date.fromisoformat(txn["due_date"])
    overdue_days = max((return_date - due_date).days, 0)
    fine = overdue_days * FINE_PER_DAY

    db.execute(
        "UPDATE transactions SET return_date=?, status='RETURNED', fine=? WHERE id=?",
        (str(return_date), fine, transaction_id),
    )
    db.execute(
        "UPDATE books SET available_copies = available_copies + 1 WHERE id = ?", (txn["book_id"],)
    )
    db.commit()

    return jsonify({"message": "Book returned", "overdue_days": overdue_days, "fine": fine})


# ---------------------------------------------------------------------------
# DASHBOARD / STATS API
# ---------------------------------------------------------------------------

@app.route("/api/dashboard", methods=["GET"])
def dashboard_stats():
    db = get_db()
    total_books = db.execute("SELECT COALESCE(SUM(total_copies),0) FROM books").fetchone()[0]
    available_books = db.execute("SELECT COALESCE(SUM(available_copies),0) FROM books").fetchone()[0]
    total_titles = db.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    total_members = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    issued_count = db.execute("SELECT COUNT(*) FROM transactions WHERE status='ISSUED'").fetchone()[0]

    today = str(date.today())
    overdue_count = db.execute(
        "SELECT COUNT(*) FROM transactions WHERE status='ISSUED' AND due_date < ?", (today,)
    ).fetchone()[0]

    return jsonify(
        {
            "total_titles": total_titles,
            "total_books": total_books,
            "available_books": available_books,
            "issued_books": issued_count,
            "total_members": total_members,
            "overdue_books": overdue_count,
        }
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    print("\n" + "="*60)
    print("Library Management System")
    print("="*60)
    print(f"Database: {DB_PATH}")
    print("Starting server...")
    print("Visit: http://127.0.0.1:5000")
    print("="*60 + "\n")
    app.run(debug=True)
