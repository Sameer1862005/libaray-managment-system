# The Library Ledger — Library Management System

A full-stack Library Management System built for a Software Construction &
Development course project.

- **Backend:** Python (Flask) — a REST API
- **Database:** SQLite (file-based, zero setup, created automatically)
- **Frontend:** HTML + CSS + JavaScript (vanilla, no frameworks) — a single
  page that calls the REST API with `fetch()`

## Features

- **Catalog (Books):** add, edit, search, and delete books; tracks total
  copies vs. copies currently available.
- **Members:** add, edit, search, and delete library members.
- **Issue & Return:** issue an available book to a member (14-day loan
  period), and return it later. Returning after the due date automatically
  calculates a fine (Rs 5/day late).
- **Loan History:** a full log of every issue/return transaction.
- **Dashboard:** live stats — total titles, total copies, copies available,
  books currently issued, registered members, and overdue count — plus a
  table of everything currently overdue.

## Project structure

```
library-management-system/
├── app.py                  # Flask app: routes, REST API, SQLite logic
├── requirements.txt        # Python dependencies (just Flask)
├── library.db               # SQLite database (auto-created on first run)
├── templates/
│   └── index.html           # Single-page frontend shell
├── static/
│   ├── css/style.css        # All styling
│   └── js/app.js            # All frontend logic (fetch calls to the API)
└── README.md
```

## How to run it

### Prerequisites

- Python 3.7+ installed
- pip package manager

### Setup & Run

1. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

2. **Start the Flask server:**

   ```bash
   python app.py
   ```

   You'll see:

   ```
   ============================================================
   Library Management System
   ============================================================
   Database: /path/to/library.db
   Starting server...
   Visit: http://127.0.0.1:5000
   ============================================================
   ```

3. **Open in browser:**
   ```
   http://127.0.0.1:5000
   ```

The SQLite database (`library.db`) is created automatically the first time
you run the app, pre-loaded with a few sample books and members so the UI
isn't empty. Delete `library.db` and restart the app any time you want a
clean slate.

## REST API reference

All endpoints return JSON. Base URL: `/api`

| Method | Endpoint                   | Description                                |
| ------ | -------------------------- | ------------------------------------------ |
| GET    | `/books?q=`                | List books (optional search)               |
| GET    | `/books/<id>`              | Get one book                               |
| POST   | `/books`                   | Add a book                                 |
| PUT    | `/books/<id>`              | Update a book                              |
| DELETE | `/books/<id>`              | Delete a book (blocked if copies are out)  |
| GET    | `/members?q=`              | List members (optional search)             |
| GET    | `/members/<id>`            | Get one member                             |
| POST   | `/members`                 | Add a member                               |
| PUT    | `/members/<id>`            | Update a member                            |
| DELETE | `/members/<id>`            | Delete a member (blocked if books are out) |
| GET    | `/transactions?status=`    | List loan transactions, optional filter    |
| POST   | `/issue`                   | Issue a book `{book_id, member_id}`        |
| POST   | `/return/<transaction_id>` | Return a book, computes fine if late       |
| GET    | `/dashboard`               | Summary statistics                         |

## Notes for your report / presentation

- The database schema has three tables: `books`, `members`, and
  `transactions` (the loan ledger), connected with foreign keys.
- Business rules enforced server-side: you can't issue a book with zero
  available copies, you can't delete a book or member that currently has an
  active loan, and lowering a book's total copies below the number already
  issued is rejected.
- The fine calculation and 14-day loan period are configurable at the top
  of `app.py` (`LOAN_PERIOD_DAYS`, `FINE_PER_DAY`).

## Recent Fixes & Improvements

✅ **Fixed Modal Bug** - Corrected the modal backdrop close handler that only worked once. Now you can close the modal multiple times without issues.

✅ **Updated Dependencies** - Added Werkzeug to requirements.txt for better Flask compatibility.

✅ **Improved Startup Info** - The Flask server now displays startup information including database location and server URL.

✅ **File Structure Verified** - All file connections are working correctly:

- `app.py` ↔ `templates/index.html` (Flask routing)
- `index.html` ↔ `static/css/style.css` (CSS linking via `url_for()`)
- `index.html` ↔ `static/js/app.js` (JS linking via `url_for()`)
- `app.js` ↔ Flask API endpoints (all routes properly connected)

✅ **Event Handling Cleaned Up** - Proper event listener management prevents memory leaks and ensures reliable modal interactions.
