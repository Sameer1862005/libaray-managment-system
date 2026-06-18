/* =========================================================================
   The Library Ledger — frontend logic
   Talks to the Flask REST API (see app.py) using fetch().
   No frameworks — plain JS, organized by view.
   ========================================================================= */

const API = (window.location.hostname === "127.0.0.1" || window.location.hostname === "localhost") && window.location.port === "5000"
  ? "/api"
  : "http://127.0.0.1:5000/api";

/* ------------------------------------------------------------------ */
/* Small helpers                                                       */
/* ------------------------------------------------------------------ */

function $(selector, scope = document) {
  return scope.querySelector(selector);
}
function $all(selector, scope = document) {
  return Array.from(scope.querySelectorAll(selector));
}

async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(API + path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch (err) {
    throw new Error(`Unable to connect to the backend API at ${API}. Start the Flask server and open the app from http://127.0.0.1:5000`);
  }

  let body = null;
  try { body = await res.json(); } catch (_) { /* no body */ }
  if (!res.ok) {
    const message = (body && body.error) || `Request failed (${res.status})`;
    throw new Error(message);
  }
  return body;
}

function showToast(message, isError = false) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.hidden = false;
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => { toast.hidden = true; }, 3200);
}

function escapeHtml(str) {
  return String(str ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

function formatDate(isoDateString) {
  if (!isoDateString) return "—";
  const d = new Date(isoDateString + "T00:00:00");
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

/* ------------------------------------------------------------------ */
/* Navigation between views (Dashboard / Catalog / Members / ...)      */
/* ------------------------------------------------------------------ */

function goToView(viewName) {
  $all(".drawer").forEach((btn) => btn.classList.toggle("active", btn.dataset.view === viewName));
  $all(".view").forEach((section) => section.classList.toggle("active", section.id === `view-${viewName}`));

  if (viewName === "dashboard") loadDashboard();
  if (viewName === "books") loadBooks();
  if (viewName === "members") loadMembers();
  if (viewName === "issue") loadIssueView();
  if (viewName === "history") loadHistory();
}

$all(".drawer").forEach((btn) => {
  btn.addEventListener("click", () => goToView(btn.dataset.view));
});

/* ------------------------------------------------------------------ */
/* DASHBOARD                                                            */
/* ------------------------------------------------------------------ */

async function loadDashboard() {
  try {
    const stats = await api("/dashboard");
    const grid = $("#stat-grid");
    grid.innerHTML = "";
    const cards = [
      { label: "Titles in Catalog", value: stats.total_titles },
      { label: "Total Copies", value: stats.total_books },
      { label: "Available Now", value: stats.available_books },
      { label: "Currently Issued", value: stats.issued_books },
      { label: "Registered Members", value: stats.total_members },
      { label: "Overdue", value: stats.overdue_books, warn: stats.overdue_books > 0 },
    ];
    cards.forEach((c) => {
      const el = document.createElement("div");
      el.className = "stat-card" + (c.warn ? " warn" : "");
      el.innerHTML = `<div class="stat-value">${c.value}</div><div class="stat-label">${c.label}</div>`;
      grid.appendChild(el);
    });

    const txns = await api("/transactions?status=ISSUED");
    const overdue = txns.filter((t) => t.overdue_days > 0);
    const tbody = $("#overdue-table tbody");
    tbody.innerHTML = "";
    overdue.forEach((t) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHtml(t.book_title)}</td>
        <td>${escapeHtml(t.member_name)}</td>
        <td class="mono">${formatDate(t.due_date)}</td>
        <td><span class="stamp stamp-late">${t.overdue_days} day(s)</span></td>
        <td class="mono">Rs ${t.current_fine}</td>
      `;
      tbody.appendChild(tr);
    });
    $("#overdue-empty").hidden = overdue.length !== 0;
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ------------------------------------------------------------------ */
/* BOOKS / CATALOG                                                      */
/* ------------------------------------------------------------------ */

let booksCache = [];

async function loadBooks(query = "") {
  try {
    const books = await api("/books" + (query ? `?q=${encodeURIComponent(query)}` : ""));
    booksCache = books;
    const tbody = $("#books-tbody");
    tbody.innerHTML = "";
    books.forEach((b) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHtml(b.title)}</td>
        <td>${escapeHtml(b.author)}</td>
        <td class="mono">${escapeHtml(b.isbn || "—")}</td>
        <td>${escapeHtml(b.category || "—")}</td>
        <td class="mono">${b.total_copies}</td>
        <td class="mono">${b.available_copies}</td>
        <td>
          <div class="row-actions">
            <button class="btn btn-ghost btn-sm" data-edit="${b.id}">Edit</button>
            <button class="btn btn-danger btn-sm" data-delete="${b.id}">Delete</button>
          </div>
        </td>
      `;
      tbody.appendChild(tr);
    });
    $("#books-empty").hidden = books.length !== 0;
  } catch (err) {
    showToast(err.message, true);
  }
}

$("#book-search").addEventListener("input", (e) => loadBooks(e.target.value));

$("#books-tbody").addEventListener("click", async (e) => {
  const editId = e.target.dataset.edit;
  const deleteId = e.target.dataset.delete;

  if (editId) {
    const book = booksCache.find((b) => String(b.id) === editId);
    openBookModal(book);
  }
  if (deleteId) {
    if (!confirm("Withdraw this title from the catalog? This cannot be undone.")) return;
    try {
      await api(`/books/${deleteId}`, { method: "DELETE" });
      showToast("Book deleted");
      loadBooks($("#book-search").value);
    } catch (err) {
      showToast(err.message, true);
    }
  }
});

$("#btn-new-book").addEventListener("click", () => openBookModal(null));

function openBookModal(book) {
  const isEdit = Boolean(book);
  openModal(isEdit ? "Edit Book" : "Add Book", `
    <div class="field">
      <label for="f-title">Title</label>
      <input id="f-title" required value="${isEdit ? escapeHtml(book.title) : ""}">
    </div>
    <div class="field">
      <label for="f-author">Author</label>
      <input id="f-author" required value="${isEdit ? escapeHtml(book.author) : ""}">
    </div>
    <div class="field">
      <label for="f-isbn">ISBN</label>
      <input id="f-isbn" value="${isEdit ? escapeHtml(book.isbn || "") : ""}">
    </div>
    <div class="field">
      <label for="f-category">Category</label>
      <input id="f-category" value="${isEdit ? escapeHtml(book.category || "") : ""}">
    </div>
    <div class="field">
      <label for="f-copies">Total Copies</label>
      <input id="f-copies" type="number" min="1" required value="${isEdit ? book.total_copies : 1}">
      ${isEdit ? `<span class="field-hint">Lowering this below the number currently issued will be rejected.</span>` : ""}
    </div>
    <div class="modal-actions">
      <button type="button" class="btn btn-ghost" id="modal-cancel">Cancel</button>
      <button type="submit" class="btn btn-primary">${isEdit ? "Save Changes" : "Add Book"}</button>
    </div>
  `, async () => {
    const payload = {
      title: $("#f-title").value.trim(),
      author: $("#f-author").value.trim(),
      isbn: $("#f-isbn").value.trim(),
      category: $("#f-category").value.trim(),
      total_copies: Number($("#f-copies").value),
    };
    if (isEdit) {
      await api(`/books/${book.id}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Book updated");
    } else {
      await api("/books", { method: "POST", body: JSON.stringify(payload) });
      showToast("Book added to catalog");
    }
    loadBooks($("#book-search").value);
  });
}

/* ------------------------------------------------------------------ */
/* MEMBERS                                                              */
/* ------------------------------------------------------------------ */

let membersCache = [];

async function loadMembers(query = "") {
  try {
    const members = await api("/members" + (query ? `?q=${encodeURIComponent(query)}` : ""));
    membersCache = members;
    const tbody = $("#members-tbody");
    tbody.innerHTML = "";
    members.forEach((m) => {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHtml(m.name)}</td>
        <td>${escapeHtml(m.email)}</td>
        <td class="mono">${escapeHtml(m.phone || "—")}</td>
        <td class="mono">${formatDate(m.joined_on)}</td>
        <td>
          <div class="row-actions">
            <button class="btn btn-ghost btn-sm" data-edit="${m.id}">Edit</button>
            <button class="btn btn-danger btn-sm" data-delete="${m.id}">Delete</button>
          </div>
        </td>
      `;
      tbody.appendChild(tr);
    });
    $("#members-empty").hidden = members.length !== 0;
  } catch (err) {
    showToast(err.message, true);
  }
}

$("#member-search").addEventListener("input", (e) => loadMembers(e.target.value));

$("#members-tbody").addEventListener("click", async (e) => {
  const editId = e.target.dataset.edit;
  const deleteId = e.target.dataset.delete;

  if (editId) {
    const member = membersCache.find((m) => String(m.id) === editId);
    openMemberModal(member);
  }
  if (deleteId) {
    if (!confirm("Remove this member? This cannot be undone.")) return;
    try {
      await api(`/members/${deleteId}`, { method: "DELETE" });
      showToast("Member removed");
      loadMembers($("#member-search").value);
    } catch (err) {
      showToast(err.message, true);
    }
  }
});

$("#btn-new-member").addEventListener("click", () => openMemberModal(null));

function openMemberModal(member) {
  const isEdit = Boolean(member);
  openModal(isEdit ? "Edit Member" : "Add Member", `
    <div class="field">
      <label for="f-name">Full Name</label>
      <input id="f-name" required value="${isEdit ? escapeHtml(member.name) : ""}">
    </div>
    <div class="field">
      <label for="f-email">Email</label>
      <input id="f-email" type="email" required value="${isEdit ? escapeHtml(member.email) : ""}">
    </div>
    <div class="field">
      <label for="f-phone">Phone</label>
      <input id="f-phone" value="${isEdit ? escapeHtml(member.phone || "") : ""}">
    </div>
    <div class="modal-actions">
      <button type="button" class="btn btn-ghost" id="modal-cancel">Cancel</button>
      <button type="submit" class="btn btn-primary">${isEdit ? "Save Changes" : "Add Member"}</button>
    </div>
  `, async () => {
    const payload = {
      name: $("#f-name").value.trim(),
      email: $("#f-email").value.trim(),
      phone: $("#f-phone").value.trim(),
    };
    if (isEdit) {
      await api(`/members/${member.id}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Member updated");
    } else {
      await api("/members", { method: "POST", body: JSON.stringify(payload) });
      showToast("Member added");
    }
    loadMembers($("#member-search").value);
  });
}

/* ------------------------------------------------------------------ */
/* ISSUE & RETURN                                                       */
/* ------------------------------------------------------------------ */

async function loadIssueView() {
  try {
    const [books, members, issued] = await Promise.all([
      api("/books"),
      api("/members"),
      api("/transactions?status=ISSUED"),
    ]);

    const bookSelect = $("#issue-book");
    bookSelect.innerHTML = books
      .filter((b) => b.available_copies > 0)
      .map((b) => `<option value="${b.id}">${escapeHtml(b.title)} (${b.available_copies} available)</option>`)
      .join("") || `<option disabled selected>No copies available</option>`;

    const memberSelect = $("#issue-member");
    memberSelect.innerHTML = members
      .map((m) => `<option value="${m.id}">${escapeHtml(m.name)} — ${escapeHtml(m.email)}</option>`)
      .join("") || `<option disabled selected>No members registered</option>`;

    const tbody = $("#issued-tbody");
    tbody.innerHTML = "";
    issued.forEach((t) => {
      const stampClass = t.overdue_days > 0 ? "stamp-late" : "stamp-ok";
      const stampText = t.overdue_days > 0 ? `${t.overdue_days} day(s) late` : "On time";
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHtml(t.book_title)}</td>
        <td>${escapeHtml(t.member_name)}</td>
        <td class="mono">${formatDate(t.issue_date)}</td>
        <td class="mono">${formatDate(t.due_date)}</td>
        <td><span class="stamp ${stampClass}">${stampText}</span></td>
        <td><button class="btn btn-primary btn-sm" data-return="${t.id}">Return</button></td>
      `;
      tbody.appendChild(tr);
    });
    $("#issued-empty").hidden = issued.length !== 0;
  } catch (err) {
    showToast(err.message, true);
  }
}

$("#issue-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const book_id = $("#issue-book").value;
  const member_id = $("#issue-member").value;
  if (!book_id || !member_id) return;
  try {
    const result = await api("/issue", {
      method: "POST",
      body: JSON.stringify({ book_id: Number(book_id), member_id: Number(member_id) }),
    });
    showToast(`${result.message}. Due ${formatDate(result.due_date)}.`);
    loadIssueView();
  } catch (err) {
    showToast(err.message, true);
  }
});

$("#issued-tbody").addEventListener("click", async (e) => {
  const txnId = e.target.dataset.return;
  if (!txnId) return;
  try {
    const result = await api(`/return/${txnId}`, { method: "POST" });
    const fineNote = result.fine > 0 ? ` A fine of Rs ${result.fine} applies (${result.overdue_days} day(s) late).` : "";
    showToast(`Book returned.${fineNote}`);
    loadIssueView();
  } catch (err) {
    showToast(err.message, true);
  }
});

/* ------------------------------------------------------------------ */
/* HISTORY                                                              */
/* ------------------------------------------------------------------ */

async function loadHistory() {
  try {
    const txns = await api("/transactions");
    const tbody = $("#history-tbody");
    tbody.innerHTML = "";
    txns.forEach((t) => {
      let statusCell;
      if (t.status === "RETURNED") {
        statusCell = `<span class="stamp stamp-done">Returned</span>`;
      } else if (t.overdue_days > 0) {
        statusCell = `<span class="stamp stamp-late">${t.overdue_days} day(s) late</span>`;
      } else {
        statusCell = `<span class="stamp stamp-ok">Issued</span>`;
      }
      const fine = t.status === "RETURNED" ? t.fine : (t.current_fine || 0);
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHtml(t.book_title)}</td>
        <td>${escapeHtml(t.member_name)}</td>
        <td class="mono">${formatDate(t.issue_date)}</td>
        <td class="mono">${formatDate(t.due_date)}</td>
        <td class="mono">${t.return_date ? formatDate(t.return_date) : "—"}</td>
        <td class="mono">Rs ${fine}</td>
        <td>${statusCell}</td>
      `;
      tbody.appendChild(tr);
    });
    $("#history-empty").hidden = txns.length !== 0;
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ------------------------------------------------------------------ */
/* Shared modal                                                         */
/* ------------------------------------------------------------------ */

function openModal(title, formHtml, onSubmit) {
  const backdrop = $("#modal-backdrop");
  $("#modal-title").textContent = title;
  const form = $("#modal-form");
  form.innerHTML = formHtml;
  backdrop.hidden = false;

  function close() {
    backdrop.hidden = true;
    form.onsubmit = null;
    cancelBtn.removeEventListener("click", close);
    backdrop.removeEventListener("click", backdropClickHandler);
  }

  const cancelBtn = $("#modal-cancel");
  const backdropClickHandler = (e) => { if (e.target === backdrop) close(); };
  
  cancelBtn.addEventListener("click", close);
  backdrop.addEventListener("click", backdropClickHandler);

  form.onsubmit = async (e) => {
    e.preventDefault();
    try {
      await onSubmit();
      close();
    } catch (err) {
      showToast(err.message, true);
    }
  };
}

/* ------------------------------------------------------------------ */
/* Init                                                                  */
/* ------------------------------------------------------------------ */

goToView("dashboard");
