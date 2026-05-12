from datetime import date, datetime
from functools import wraps
from io import BytesIO
from urllib.parse import urlencode
import os
import sqlite3

from flask import Flask, flash, g, redirect, render_template, request, session, url_for
from flask import Response
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "smartsaver.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SMARTSAVER_SECRET_KEY", "change-this-secret-key")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            upi_id TEXT,
            upi_name TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            tx_date TEXT NOT NULL,
            notes TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            amount REAL NOT NULL,
            month TEXT NOT NULL,
            UNIQUE(user_id, category, month),
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            target_amount REAL NOT NULL,
            saved_amount REAL NOT NULL DEFAULT 0,
            deadline TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            amount REAL NOT NULL,
            due_date TEXT NOT NULL,
            category TEXT NOT NULL,
            is_paid INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """
    )
    db.commit()


@app.before_request
def ensure_database():
    init_db()
    g.user = None
    if session.get("user_id"):
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(**kwargs)

    return wrapped_view


def money(value):
    return f"Rs. {float(value or 0):,.2f}"


app.jinja_env.filters["money"] = money


def current_month():
    return date.today().strftime("%Y-%m")


def rows_to_dicts(rows):
    return [dict(row) for row in rows]


def upi_uri(amount, note="SmartSaver payment"):
    if not g.user or not g.user["upi_id"]:
        return ""
    params = {
        "pa": g.user["upi_id"],
        "pn": g.user["upi_name"] or g.user["name"],
        "am": f"{float(amount):.2f}",
        "cu": "INR",
        "tn": note,
    }
    return "upi://pay?" + urlencode(params)


def upi_qr_url(amount, note="SmartSaver payment"):
    if not g.user or not g.user["upi_id"]:
        return ""
    return url_for("upi_qr", amount=f"{float(amount):.2f}", note=note)


def upi_checkout_url(amount, note="SmartSaver payment"):
    if not g.user or not g.user["upi_id"]:
        return ""
    return url_for("upi_checkout", amount=f"{float(amount):.2f}", note=note)


@app.route("/upi/qr")
@login_required
def upi_qr():
    amount = float(request.args.get("amount", "0") or 0)
    note = request.args.get("note", "SmartSaver payment")
    uri = upi_uri(amount, note)
    if not uri:
        return Response("UPI ID is not configured.", status=400)
    try:
        import qrcode
    except ModuleNotFoundError:
        external_qr = "https://api.qrserver.com/v1/create-qr-code/?" + urlencode(
            {"size": "260x260", "data": uri}
        )
        return redirect(external_qr)
    qr = qrcode.QRCode(version=1, box_size=10, border=3)
    qr.add_data(uri)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#101828", back_color="white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return Response(buffer.getvalue(), mimetype="image/png")


@app.route("/pay")
@login_required
def upi_checkout():
    amount = float(request.args.get("amount", "0") or 0)
    note = request.args.get("note", "SmartSaver payment")
    link = upi_uri(amount, note)
    qr_url = upi_qr_url(amount, note)
    return render_template("pay.html", amount=amount, note=note, link=link, qr_url=qr_url)


@app.route("/")
def index():
    if g.user:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if not name or not email or len(password) < 6:
            flash("Use a name, valid email, and at least 6 password characters.", "danger")
            return redirect(url_for("register"))
        try:
            db = get_db()
            cursor = db.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            db.commit()
            session["user_id"] = cursor.lastrowid
            flash("Welcome to SmartSaver. Your dashboard is ready.", "success")
            return redirect(url_for("dashboard"))
        except sqlite3.IntegrityError:
            flash("An account with this email already exists.", "danger")
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("Logged in successfully.", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user_id = g.user["id"]
    totals = db.execute(
        """
        SELECT
            SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END) AS income,
            SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END) AS expense
        FROM transactions WHERE user_id = ?
        """,
        (user_id,),
    ).fetchone()
    income = totals["income"] or 0
    expense = totals["expense"] or 0
    balance = income - expense
    savings_rate = round((balance / income) * 100, 1) if income else 0

    recent = db.execute(
        "SELECT * FROM transactions WHERE user_id = ? ORDER BY tx_date DESC, id DESC LIMIT 8",
        (user_id,),
    ).fetchall()
    expense_by_category = db.execute(
        """
        SELECT category, SUM(amount) AS total
        FROM transactions
        WHERE user_id = ? AND type = 'expense'
        GROUP BY category ORDER BY total DESC
        """,
        (user_id,),
    ).fetchall()
    monthly = db.execute(
        """
        SELECT substr(tx_date, 1, 7) AS month,
            SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END) AS income,
            SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END) AS expense
        FROM transactions
        WHERE user_id = ?
        GROUP BY month
        ORDER BY month
        LIMIT 8
        """,
        (user_id,),
    ).fetchall()
    budgets = budget_status(user_id)
    goals = db.execute("SELECT * FROM goals WHERE user_id = ? ORDER BY deadline LIMIT 4", (user_id,)).fetchall()
    bills = db.execute(
        "SELECT * FROM bills WHERE user_id = ? AND is_paid = 0 ORDER BY due_date LIMIT 5",
        (user_id,),
    ).fetchall()

    return render_template(
        "dashboard.html",
        income=income,
        expense=expense,
        balance=balance,
        savings_rate=savings_rate,
        recent=recent,
        expense_by_category=rows_to_dicts(expense_by_category),
        monthly=rows_to_dicts(monthly),
        budgets=budgets,
        goals=goals,
        bills=bills,
        today=date.today().isoformat(),
    )


@app.route("/transactions", methods=["GET", "POST"])
@login_required
def transactions():
    db = get_db()
    if request.method == "POST":
        db.execute(
            """
            INSERT INTO transactions (user_id, type, title, category, amount, tx_date, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                g.user["id"],
                request.form["type"],
                request.form["title"].strip(),
                request.form["category"].strip(),
                float(request.form["amount"]),
                request.form["tx_date"],
                request.form.get("notes", "").strip(),
            ),
        )
        db.commit()
        flash("Transaction added.", "success")
        return redirect(url_for("transactions"))
    rows = db.execute(
        "SELECT * FROM transactions WHERE user_id = ? ORDER BY tx_date DESC, id DESC",
        (g.user["id"],),
    ).fetchall()
    return render_template("transactions.html", rows=rows, today=date.today().isoformat())


@app.post("/transactions/<int:transaction_id>/delete")
@login_required
def delete_transaction(transaction_id):
    get_db().execute(
        "DELETE FROM transactions WHERE id = ? AND user_id = ?", (transaction_id, g.user["id"])
    )
    get_db().commit()
    flash("Transaction deleted.", "info")
    return redirect(url_for("transactions"))


def budget_status(user_id):
    db = get_db()
    month = current_month()
    budgets = db.execute(
        "SELECT * FROM budgets WHERE user_id = ? AND month = ? ORDER BY category",
        (user_id, month),
    ).fetchall()
    statuses = []
    for item in budgets:
        spent = db.execute(
            """
            SELECT SUM(amount) AS total FROM transactions
            WHERE user_id = ? AND type = 'expense' AND category = ? AND substr(tx_date, 1, 7) = ?
            """,
            (user_id, item["category"], month),
        ).fetchone()["total"] or 0
        percent = round((spent / item["amount"]) * 100, 1) if item["amount"] else 0
        statuses.append({"budget": item, "spent": spent, "percent": min(percent, 140), "raw_percent": percent})
    return statuses


@app.route("/budgets", methods=["GET", "POST"])
@login_required
def budgets():
    db = get_db()
    if request.method == "POST":
        db.execute(
            """
            INSERT INTO budgets (user_id, category, amount, month)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, category, month)
            DO UPDATE SET amount = excluded.amount
            """,
            (g.user["id"], request.form["category"].strip(), float(request.form["amount"]), request.form["month"]),
        )
        db.commit()
        flash("Budget saved.", "success")
        return redirect(url_for("budgets"))
    return render_template("budgets.html", budgets=budget_status(g.user["id"]), month=current_month())


@app.post("/budgets/<int:budget_id>/delete")
@login_required
def delete_budget(budget_id):
    get_db().execute("DELETE FROM budgets WHERE id = ? AND user_id = ?", (budget_id, g.user["id"]))
    get_db().commit()
    flash("Budget removed.", "info")
    return redirect(url_for("budgets"))


@app.route("/goals", methods=["GET", "POST"])
@login_required
def goals():
    db = get_db()
    if request.method == "POST":
        db.execute(
            "INSERT INTO goals (user_id, title, target_amount, saved_amount, deadline) VALUES (?, ?, ?, ?, ?)",
            (
                g.user["id"],
                request.form["title"].strip(),
                float(request.form["target_amount"]),
                float(request.form.get("saved_amount") or 0),
                request.form["deadline"],
            ),
        )
        db.commit()
        flash("Savings goal added.", "success")
        return redirect(url_for("goals"))
    rows = db.execute("SELECT * FROM goals WHERE user_id = ? ORDER BY deadline", (g.user["id"],)).fetchall()
    return render_template(
        "goals.html",
        rows=rows,
        upi_uri=upi_uri,
        upi_qr_url=upi_qr_url,
        upi_checkout_url=upi_checkout_url,
    )


@app.post("/goals/<int:goal_id>/contribute")
@login_required
def contribute_goal(goal_id):
    amount = float(request.form["amount"])
    get_db().execute(
        "UPDATE goals SET saved_amount = saved_amount + ? WHERE id = ? AND user_id = ?",
        (amount, goal_id, g.user["id"]),
    )
    get_db().commit()
    flash("Goal progress updated.", "success")
    return redirect(url_for("goals"))


@app.post("/goals/<int:goal_id>/delete")
@login_required
def delete_goal(goal_id):
    get_db().execute("DELETE FROM goals WHERE id = ? AND user_id = ?", (goal_id, g.user["id"]))
    get_db().commit()
    flash("Goal removed.", "info")
    return redirect(url_for("goals"))


@app.route("/bills", methods=["GET", "POST"])
@login_required
def bills():
    db = get_db()
    if request.method == "POST":
        db.execute(
            "INSERT INTO bills (user_id, title, amount, due_date, category) VALUES (?, ?, ?, ?, ?)",
            (
                g.user["id"],
                request.form["title"].strip(),
                float(request.form["amount"]),
                request.form["due_date"],
                request.form["category"].strip(),
            ),
        )
        db.commit()
        flash("Bill reminder added.", "success")
        return redirect(url_for("bills"))
    rows = db.execute("SELECT * FROM bills WHERE user_id = ? ORDER BY is_paid, due_date", (g.user["id"],)).fetchall()
    return render_template(
        "bills.html",
        rows=rows,
        today=date.today().isoformat(),
        upi_uri=upi_uri,
        upi_qr_url=upi_qr_url,
        upi_checkout_url=upi_checkout_url,
    )


@app.post("/bills/<int:bill_id>/toggle")
@login_required
def toggle_bill(bill_id):
    get_db().execute(
        "UPDATE bills SET is_paid = CASE is_paid WHEN 1 THEN 0 ELSE 1 END WHERE id = ? AND user_id = ?",
        (bill_id, g.user["id"]),
    )
    get_db().commit()
    flash("Bill status updated.", "success")
    return redirect(url_for("bills"))


@app.post("/bills/<int:bill_id>/delete")
@login_required
def delete_bill(bill_id):
    get_db().execute("DELETE FROM bills WHERE id = ? AND user_id = ?", (bill_id, g.user["id"]))
    get_db().commit()
    flash("Bill removed.", "info")
    return redirect(url_for("bills"))


@app.route("/upi", methods=["GET", "POST"])
@login_required
def upi_settings():
    if request.method == "POST":
        get_db().execute(
            "UPDATE users SET upi_id = ?, upi_name = ? WHERE id = ?",
            (request.form["upi_id"].strip(), request.form["upi_name"].strip(), g.user["id"]),
        )
        get_db().commit()
        flash("UPI payment settings saved.", "success")
        return redirect(url_for("upi_settings"))
    sample = upi_uri(100, "SmartSaver sample payment")
    sample_qr = upi_qr_url(100, "SmartSaver sample payment") if sample else ""
    sample_checkout = upi_checkout_url(100, "SmartSaver sample payment") if sample else ""
    return render_template(
        "upi.html",
        sample=sample,
        sample_qr=sample_qr,
        sample_checkout=sample_checkout,
    )


@app.context_processor
def inject_helpers():
    def goal_percent(goal):
        if goal["target_amount"] <= 0:
            return 0
        return min(round((goal["saved_amount"] / goal["target_amount"]) * 100, 1), 100)

    def due_label(due_date):
        due = datetime.strptime(due_date, "%Y-%m-%d").date()
        diff = (due - date.today()).days
        if diff < 0:
            return "Overdue"
        if diff == 0:
            return "Due today"
        if diff <= 3:
            return f"Due in {diff} days"
        return due.strftime("%d %b %Y")

    return {"goal_percent": goal_percent, "due_label": due_label}


if __name__ == "__main__":
    app.run(debug=True)
