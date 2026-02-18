#!/usr/bin/env python3
"""
Simple auth backend for static e-commerce pages.

Run:
  python3 auth_server.py
Then open:
  http://localhost:8000/home-page.html
"""

from __future__ import annotations

import calendar
import hashlib
import json
import os
import secrets
import sqlite3
from html import escape
from datetime import datetime, timezone
from http.cookies import SimpleCookie
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode


HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", "8000"))
DB_PATH = Path(__file__).with_name("users.db")
PBKDF2_ITERATIONS = 120_000
SESSIONS: dict[str, int] = {}
ADMIN_USERNAME = "udoy395"
ADMIN_PASSWORD = "udoy395"
ADMIN_SESSIONS: set[str] = set()


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_db() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                title TEXT NOT NULL,
                first_name TEXT NOT NULL,
                last_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                email_opt_in INTEGER NOT NULL DEFAULT 0,
                brands_opt_in INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                price REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS cart_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                price REAL NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
            """
        )


def hash_password(password: str, salt: bytes) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return digest.hex()


def verify_password(password: str, salt_hex: str, expected_hash: str) -> bool:
    salt = bytes.fromhex(salt_hex)
    computed = hash_password(password, salt)
    return secrets.compare_digest(computed, expected_hash)


def first_value(form: dict[str, list[str]], key: str) -> str:
    value = form.get(key, [""])[0].strip()
    return value


def seed_orders_for_user(user_id: int) -> None:
    with get_db() as conn:
        existing = conn.execute(
            "SELECT COUNT(1) AS c FROM orders WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if existing and existing["c"] > 0:
            return

        now = datetime.now(timezone.utc).isoformat()
        sample_orders = [
            (user_id, "Organic apples pack", 2.80, "Processing", now),
            (user_id, "Household bundle", 8.50, "Delivered", now),
            (user_id, "Bakery favorites", 4.20, "Shipped", now),
        ]
        conn.executemany(
            """
            INSERT INTO orders (user_id, product_name, price, status, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_orders,
        )


class AuthHandler(SimpleHTTPRequestHandler):
    def get_session_user_id(self) -> int | None:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return None
        cookie = SimpleCookie()
        cookie.load(raw_cookie)
        sid = cookie.get("sid")
        if sid is None:
            return None
        return SESSIONS.get(sid.value)

    def set_session_cookie(self, user_id: int) -> None:
        sid = secrets.token_urlsafe(24)
        SESSIONS[sid] = user_id
        self.send_header("Set-Cookie", f"sid={sid}; Path=/; HttpOnly; SameSite=Lax")

    def clear_session_cookie(self) -> None:
        raw_cookie = self.headers.get("Cookie", "")
        if raw_cookie:
            cookie = SimpleCookie()
            cookie.load(raw_cookie)
            sid = cookie.get("sid")
            if sid is not None:
                SESSIONS.pop(sid.value, None)
        self.send_header("Set-Cookie", "sid=deleted; Path=/; Max-Age=0")

    def is_admin_authenticated(self) -> bool:
        raw_cookie = self.headers.get("Cookie", "")
        if not raw_cookie:
            return False
        cookie = SimpleCookie()
        cookie.load(raw_cookie)
        aid = cookie.get("aid")
        if aid is None:
            return False
        return aid.value in ADMIN_SESSIONS

    def set_admin_cookie(self) -> None:
        aid = secrets.token_urlsafe(24)
        ADMIN_SESSIONS.add(aid)
        self.send_header("Set-Cookie", f"aid={aid}; Path=/; HttpOnly; SameSite=Lax")

    def clear_admin_cookie(self) -> None:
        raw_cookie = self.headers.get("Cookie", "")
        if raw_cookie:
            cookie = SimpleCookie()
            cookie.load(raw_cookie)
            aid = cookie.get("aid")
            if aid is not None:
                ADMIN_SESSIONS.discard(aid.value)
        self.send_header("Set-Cookie", "aid=deleted; Path=/; Max-Age=0")

    def do_GET(self) -> None:
        if self.path == "/api/session":
            self.handle_api_session()
            return
        if self.path == "/admin":
            if self.is_admin_authenticated():
                self.redirect("/admin/dashboard")
            else:
                self.redirect("/admin/login")
            return
        if self.path.startswith("/admin/login"):
            self.handle_admin_login_page()
            return
        if self.path.startswith("/admin/dashboard"):
            self.handle_admin_dashboard_page()
            return
        if self.path.startswith("/account"):
            self.handle_account_page()
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path == "/admin/login":
            self.handle_admin_login()
            return
        if self.path == "/admin/logout":
            self.handle_admin_logout()
            return
        if self.path == "/register":
            self.handle_register()
            return
        if self.path == "/login":
            self.handle_login()
            return
        if self.path == "/profile/update":
            self.handle_profile_update()
            return
        if self.path == "/order/cancel":
            self.handle_order_status_update("Cancelled")
            return
        if self.path == "/order/return":
            self.handle_order_status_update("Returned")
            return
        if self.path == "/logout":
            self.handle_logout()
            return
        if self.path == "/cart/add":
            self.handle_cart_add()
            return
        if self.path == "/cart/remove":
            self.handle_cart_remove()
            return
        if self.path == "/cart/checkout":
            self.handle_cart_checkout()
            return
        self.send_error(HTTPStatus.NOT_FOUND, "Unknown POST endpoint")

    def parse_form(self) -> dict[str, list[str]]:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8")
        return parse_qs(body, keep_blank_values=True)

    def redirect(self, location: str) -> None:
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", location)
        self.end_headers()

    def send_json(self, payload: dict) -> None:
        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def redirect_back(self, default: str = "/account") -> None:
        referer = self.headers.get("Referer")
        if referer and referer.startswith(("http://127.0.0.1", "http://localhost")):
            self.redirect(referer)
            return
        self.redirect(default)

    def handle_admin_login_page(self) -> None:
        params = parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
        error_html = ""
        if "error" in params:
            error_html = '<p class="error">Invalid admin credentials.</p>'

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Admin Login</title>
  <style>
    body {{ margin:0; font-family: Arial, sans-serif; background:linear-gradient(135deg,#0b1f3a,#203a5f); min-height:100vh; display:flex; align-items:center; justify-content:center; }}
    .box {{ width:100%; max-width:420px; background:#ffffff; padding:28px; border-radius:14px; box-shadow:0 10px 30px rgba(0,0,0,.2); }}
    h2 {{ margin:0 0 16px; color:#0b3a82; }}
    label {{ display:block; margin-top:10px; font-size:14px; color:#374151; }}
    input {{ width:100%; padding:10px; margin-top:6px; border:1px solid #d1d5db; border-radius:8px; }}
    button {{ width:100%; margin-top:16px; background:#0b3a82; color:#fff; border:none; padding:11px; border-radius:8px; cursor:pointer; font-weight:600; }}
    .hint {{ font-size:12px; color:#6b7280; margin-top:10px; }}
    .error {{ color:#b91c1c; font-size:14px; margin:8px 0; }}
  </style>
</head>
<body>
  <div class="box">
    <h2>Admin Portal Login</h2>
    {error_html}
    <form method="post" action="/admin/login">
      <label>Admin User ID</label>
      <input type="text" name="username" required>
      <label>Password</label>
      <input type="password" name="password" required>
      <button type="submit">Login</button>
    </form>
    <p class="hint">Configured admin ID: <strong>{ADMIN_USERNAME}</strong></p>
  </div>
</body>
</html>"""
        encoded = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def handle_api_session(self) -> None:
        user_id = self.get_session_user_id()
        if user_id is None:
            self.send_json({"logged_in": False})
            return
        with get_db() as conn:
            user = conn.execute(
                "SELECT email, first_name FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if user is None:
            self.send_json({"logged_in": False})
            return
        self.send_json(
            {
                "logged_in": True,
                "user_id": user["email"],
                "first_name": user["first_name"],
            }
        )

    def handle_admin_login(self) -> None:
        form = self.parse_form()
        username = first_value(form, "username")
        password = first_value(form, "password")
        if username != ADMIN_USERNAME or password != ADMIN_PASSWORD:
            self.redirect("/admin/login?error=invalid")
            return
        self.send_response(HTTPStatus.SEE_OTHER)
        self.set_admin_cookie()
        self.send_header("Location", "/admin/dashboard")
        self.end_headers()

    def handle_admin_logout(self) -> None:
        self.send_response(HTTPStatus.SEE_OTHER)
        self.clear_admin_cookie()
        self.send_header("Location", "/admin/login")
        self.end_headers()

    def handle_admin_dashboard_page(self) -> None:
        if not self.is_admin_authenticated():
            self.redirect("/admin/login")
            return

        now = datetime.now(timezone.utc)
        month_key = now.strftime("%Y-%m")
        month_title = now.strftime("%B %Y")
        days_in_month = calendar.monthrange(now.year, now.month)[1]

        with get_db() as conn:
            totals = conn.execute(
                """
                SELECT
                  COUNT(1) AS total_orders,
                  COALESCE(SUM(price), 0) AS revenue
                FROM orders
                WHERE substr(created_at, 1, 7) = ?
                  AND status NOT IN ('Cancelled', 'Returned')
                """,
                (month_key,),
            ).fetchone()
            day_rows = conn.execute(
                """
                SELECT
                  CAST(substr(created_at, 9, 2) AS INTEGER) AS day_num,
                  COUNT(1) AS order_count,
                  COALESCE(SUM(price), 0) AS day_revenue
                FROM orders
                WHERE substr(created_at, 1, 7) = ?
                  AND status NOT IN ('Cancelled', 'Returned')
                GROUP BY day_num
                ORDER BY day_num
                """,
                (month_key,),
            ).fetchall()

        revenue_by_day = [0.0] * days_in_month
        orders_by_day = [0] * days_in_month
        for row in day_rows:
            day_idx = int(row["day_num"]) - 1
            if 0 <= day_idx < days_in_month:
                revenue_by_day[day_idx] = round(float(row["day_revenue"]), 2)
                orders_by_day[day_idx] = int(row["order_count"])

        labels = [str(d) for d in range(1, days_in_month + 1)]
        labels_json = json.dumps(labels)
        revenue_json = json.dumps(revenue_by_day)
        orders_json = json.dumps(orders_by_day)
        total_orders = int(totals["total_orders"]) if totals else 0
        total_revenue = float(totals["revenue"]) if totals else 0.0

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Admin Dashboard</title>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>
    body {{ margin:0; font-family: Arial, sans-serif; background:#f3f4f6; color:#111827; }}
    .wrap {{ max-width:1100px; margin:24px auto; padding:0 16px; }}
    .top {{ display:flex; justify-content:space-between; align-items:center; gap:10px; }}
    .cards {{ display:grid; grid-template-columns:repeat(2, minmax(220px, 1fr)); gap:16px; margin:18px 0; }}
    .card {{ background:#fff; border-radius:12px; padding:18px; box-shadow:0 3px 12px rgba(0,0,0,.08); }}
    .num {{ font-size:28px; font-weight:700; color:#0b3a82; }}
    .chart-card {{ background:#fff; border-radius:12px; padding:18px; box-shadow:0 3px 12px rgba(0,0,0,.08); }}
    .muted {{ color:#6b7280; font-size:14px; }}
    button {{ background:#0b3a82; color:#fff; border:none; padding:10px 14px; border-radius:8px; cursor:pointer; }}
    @media (max-width: 760px) {{ .cards {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div>
        <h2 style="margin:0;">Admin Dashboard</h2>
        <p class="muted" style="margin:4px 0 0;">Monthly Business Report: {escape(month_title)}</p>
      </div>
      <form method="post" action="/admin/logout">
        <button type="submit">Logout</button>
      </form>
    </div>

    <div class="cards">
      <div class="card">
        <p class="muted" style="margin:0 0 8px;">How many orders this month</p>
        <div class="num">{total_orders}</div>
      </div>
      <div class="card">
        <p class="muted" style="margin:0 0 8px;">Business this month (USD)</p>
        <div class="num">${total_revenue:.2f}</div>
      </div>
    </div>

    <div class="chart-card">
      <h3 style="margin-top:0;">Monthly Revenue Graph</h3>
      <canvas id="monthlyChart" height="120"></canvas>
    </div>
  </div>

  <script>
    const labels = {labels_json};
    const revenueData = {revenue_json};
    const ordersData = {orders_json};

    new Chart(document.getElementById('monthlyChart'), {{
      data: {{
        labels: labels,
        datasets: [
          {{
            type: 'bar',
            label: 'Revenue ($)',
            data: revenueData,
            backgroundColor: 'rgba(11,58,130,0.55)',
            borderColor: 'rgba(11,58,130,1)',
            borderWidth: 1
          }},
          {{
            type: 'line',
            label: 'Orders',
            data: ordersData,
            borderColor: '#16a34a',
            backgroundColor: '#16a34a',
            yAxisID: 'y1',
            tension: 0.25
          }}
        ]
      }},
      options: {{
        responsive: true,
        scales: {{
          y: {{
            beginAtZero: true,
            title: {{ display: true, text: 'Revenue ($)' }}
          }},
          y1: {{
            beginAtZero: true,
            position: 'right',
            grid: {{ drawOnChartArea: false }},
            title: {{ display: true, text: 'Orders' }}
          }}
        }}
      }}
    }});
  </script>
</body>
</html>"""
        encoded = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def handle_register(self) -> None:
        form = self.parse_form()
        email = first_value(form, "email").lower()
        password = first_value(form, "password")
        title = first_value(form, "title")
        first_name = first_value(form, "first_name")
        last_name = first_value(form, "last_name")
        phone = first_value(form, "phone")
        address = first_value(form, "address")
        email_opt_in = 1 if form.get("email_opt_in") else 0
        brands_opt_in = 1 if form.get("brands_opt_in") else 0

        if not all([email, password, title, first_name, last_name, phone, address]):
            self.redirect("/registrationPage.html?error=missing")
            return

        if len(password) < 6:
            self.redirect("/registrationPage.html?error=weak")
            return

        salt = os.urandom(16)
        password_hash = hash_password(password, salt)

        try:
            with get_db() as conn:
                cursor = conn.execute(
                    """
                    INSERT INTO users (
                        email, password_hash, salt, title, first_name, last_name,
                        phone, address, email_opt_in, brands_opt_in, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        email,
                        password_hash,
                        salt.hex(),
                        title,
                        first_name,
                        last_name,
                        phone,
                        address,
                        email_opt_in,
                        brands_opt_in,
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )
                user_id = int(cursor.lastrowid)
        except sqlite3.IntegrityError:
            self.redirect("/registrationPage.html?error=exists")
            return

        seed_orders_for_user(user_id)
        self.redirect("/login-page.html?status=registered")

    def handle_login(self) -> None:
        form = self.parse_form()
        email = first_value(form, "email").lower()
        password = first_value(form, "password")

        if not email or not password:
            self.redirect("/login-page.html?error=missing")
            return

        with get_db() as conn:
            row = conn.execute(
                "SELECT id, email, password_hash, salt FROM users WHERE email = ?",
                (email,),
            ).fetchone()

        if row is None or not verify_password(password, row["salt"], row["password_hash"]):
            self.redirect("/login-page.html?error=invalid")
            return

        seed_orders_for_user(int(row["id"]))
        self.send_response(HTTPStatus.SEE_OTHER)
        self.set_session_cookie(int(row["id"]))
        self.send_header("Location", "/account")
        self.end_headers()

    def handle_account_page(self) -> None:
        user_id = self.get_session_user_id()
        if user_id is None:
            self.redirect("/login-page.html?error=missing")
            return

        with get_db() as conn:
            user = conn.execute(
                """
                SELECT id, email, title, first_name, last_name, phone, address
                FROM users
                WHERE id = ?
                """,
                (user_id,),
            ).fetchone()
            orders = conn.execute(
                """
                SELECT id, product_name, price, status, created_at
                FROM orders
                WHERE user_id = ?
                ORDER BY id DESC
                """,
                (user_id,),
            ).fetchall()
            cart_items = conn.execute(
                """
                SELECT id, product_name, price, quantity
                FROM cart_items
                WHERE user_id = ?
                ORDER BY id DESC
                """,
                (user_id,),
            ).fetchall()

        if user is None:
            self.redirect("/login-page.html?error=invalid")
            return

        params = parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
        status_msg = ""
        if "profile" in params:
            status_msg = "Profile updated successfully."
        elif "cancelled" in params:
            status_msg = "Order cancelled successfully."
        elif "returned" in params:
            status_msg = "Order return submitted successfully."
        elif "cart" in params:
            status_msg = "Product added to cart."
        elif "removed" in params:
            status_msg = "Cart item removed."
        elif "checkout" in params:
            status_msg = "Order placed from cart."
        elif "error" in params:
            status_msg = "Action failed. Please try again."

        order_cards = []
        for o in orders:
            order_id = int(o["id"])
            o_status = escape(o["status"])
            cancel_btn = ""
            return_btn = ""
            if o["status"] not in {"Cancelled", "Returned"}:
                cancel_btn = (
                    f'<form method="post" action="/order/cancel" style="display:inline">'
                    f'<input type="hidden" name="order_id" value="{order_id}">'
                    '<button type="submit">Cancel</button></form>'
                )
            if o["status"] == "Delivered":
                return_btn = (
                    f'<form method="post" action="/order/return" style="display:inline;margin-left:8px">'
                    f'<input type="hidden" name="order_id" value="{order_id}">'
                    '<button type="submit">Return</button></form>'
                )
            order_cards.append(
                f"""
                <div class="order">
                  <h4>{escape(o['product_name'])}</h4>
                  <p>Price: £{float(o['price']):.2f}</p>
                  <p>Status: <strong>{o_status}</strong></p>
                  <p>Ordered: {escape(o['created_at'][:10])}</p>
                  {cancel_btn}{return_btn}
                </div>
                """
            )

        cart_cards = []
        cart_total = 0.0
        for c in cart_items:
            item_total = float(c["price"]) * int(c["quantity"])
            cart_total += item_total
            cart_cards.append(
                f"""
                <div class="order">
                  <h4>{escape(c['product_name'])}</h4>
                  <p>Qty: {int(c['quantity'])}</p>
                  <p>Price: £{float(c['price']):.2f}</p>
                  <p>Line Total: <strong>£{item_total:.2f}</strong></p>
                  <form method="post" action="/cart/remove">
                    <input type="hidden" name="cart_id" value="{int(c['id'])}">
                    <button type="submit">Remove</button>
                  </form>
                </div>
                """
            )

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>My Account</title>
  <style>
    body {{ font-family: Arial, sans-serif; background:#f4f6f8; margin:0; }}
    .wrap {{ max-width: 1000px; margin: 30px auto; padding: 0 16px; }}
    .top {{ display:flex; justify-content:space-between; align-items:center; }}
    .card {{ background:#fff; border-radius:10px; padding:16px; box-shadow:0 3px 10px rgba(0,0,0,.08); margin-top:16px; }}
    .order {{ border:1px solid #e5e7eb; border-radius:8px; padding:12px; margin-bottom:10px; }}
    input, select {{ width:100%; padding:8px; margin:6px 0 10px; }}
    button {{ background:#00539f; color:#fff; border:none; padding:8px 12px; border-radius:6px; cursor:pointer; }}
    .msg {{ color:#0a7f2e; }}
    .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:16px; }}
    .cart-actions {{ margin-top: 10px; }}
    .muted {{ color:#6b7280; }}
    @media (max-width: 760px) {{ .grid {{ grid-template-columns:1fr; }} }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <h2>Welcome, {escape(user['first_name'])}</h2>
      <form method="post" action="/logout"><button type="submit">Logout</button></form>
    </div>
    <p>{escape(user['email'])}</p>
    {'<p class="msg">' + escape(status_msg) + '</p>' if status_msg else ''}
    <div class="grid">
      <div class="card">
        <h3>My Cart</h3>
        {''.join(cart_cards) if cart_cards else '<p class="muted">Your cart is empty.</p>'}
        {'<p><strong>Cart Total: £' + format(cart_total, '.2f') + '</strong></p>' if cart_cards else ''}
        {'<form method="post" action="/cart/checkout" class="cart-actions"><button type="submit">Place Order</button></form>' if cart_cards else ''}
      </div>
      <div class="card">
        <h3>All Order Products</h3>
        {''.join(order_cards) if order_cards else '<p>No orders yet.</p>'}
      </div>
      <div class="card">
        <h3>Edit Profile</h3>
        <form method="post" action="/profile/update">
          <label>Title</label>
          <select name="title" required>
            <option value="mr" {'selected' if user['title']=='mr' else ''}>Mr</option>
            <option value="mrs" {'selected' if user['title']=='mrs' else ''}>Mrs</option>
            <option value="ms" {'selected' if user['title']=='ms' else ''}>Ms</option>
            <option value="miss" {'selected' if user['title']=='miss' else ''}>Miss</option>
          </select>
          <label>First Name</label>
          <input type="text" name="first_name" value="{escape(user['first_name'])}" required>
          <label>Last Name</label>
          <input type="text" name="last_name" value="{escape(user['last_name'])}" required>
          <label>Phone</label>
          <input type="text" name="phone" value="{escape(user['phone'])}" required>
          <label>Address</label>
          <input type="text" name="address" value="{escape(user['address'])}" required>
          <button type="submit">Save Profile</button>
        </form>
      </div>
    </div>
  </div>
</body>
</html>"""
        encoded = html.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def handle_profile_update(self) -> None:
        user_id = self.get_session_user_id()
        if user_id is None:
            self.redirect("/login-page.html?error=missing")
            return
        form = self.parse_form()
        title = first_value(form, "title")
        first_name = first_value(form, "first_name")
        last_name = first_value(form, "last_name")
        phone = first_value(form, "phone")
        address = first_value(form, "address")
        if not all([title, first_name, last_name, phone, address]):
            self.redirect("/account?error=invalid")
            return
        with get_db() as conn:
            conn.execute(
                """
                UPDATE users
                SET title = ?, first_name = ?, last_name = ?, phone = ?, address = ?
                WHERE id = ?
                """,
                (title, first_name, last_name, phone, address, user_id),
            )
        self.redirect("/account?profile=updated")

    def handle_order_status_update(self, target_status: str) -> None:
        user_id = self.get_session_user_id()
        if user_id is None:
            self.redirect("/login-page.html?error=missing")
            return
        form = self.parse_form()
        order_id_raw = first_value(form, "order_id")
        if not order_id_raw.isdigit():
            self.redirect("/account?error=invalid")
            return
        order_id = int(order_id_raw)
        with get_db() as conn:
            order = conn.execute(
                "SELECT status FROM orders WHERE id = ? AND user_id = ?",
                (order_id, user_id),
            ).fetchone()
            if order is None:
                self.redirect("/account?error=invalid")
                return
            current = order["status"]
            if current in {"Cancelled", "Returned"}:
                self.redirect("/account?error=invalid")
                return
            if target_status == "Returned" and current != "Delivered":
                self.redirect("/account?error=invalid")
                return
            conn.execute(
                "UPDATE orders SET status = ? WHERE id = ? AND user_id = ?",
                (target_status, order_id, user_id),
            )
        query_key = "cancelled" if target_status == "Cancelled" else "returned"
        self.redirect(f"/account?{query_key}=1")

    def handle_logout(self) -> None:
        self.send_response(HTTPStatus.SEE_OTHER)
        self.clear_session_cookie()
        self.send_header("Location", "/login-page.html")
        self.end_headers()

    def handle_cart_add(self) -> None:
        user_id = self.get_session_user_id()
        if user_id is None:
            self.redirect("/login-page.html?error=missing")
            return
        form = self.parse_form()
        product_name = first_value(form, "product_name")
        price_raw = first_value(form, "price")
        if not product_name:
            self.redirect("/account?error=invalid")
            return
        try:
            price = float(price_raw)
        except ValueError:
            self.redirect("/account?error=invalid")
            return
        with get_db() as conn:
            existing = conn.execute(
                """
                SELECT id, quantity FROM cart_items
                WHERE user_id = ? AND product_name = ? AND price = ?
                """,
                (user_id, product_name, price),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE cart_items SET quantity = quantity + 1 WHERE id = ?",
                    (int(existing["id"]),),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO cart_items (user_id, product_name, price, quantity, created_at)
                    VALUES (?, ?, ?, 1, ?)
                    """,
                    (user_id, product_name, price, datetime.now(timezone.utc).isoformat()),
                )
        self.redirect_back("/account?cart=1")

    def handle_cart_remove(self) -> None:
        user_id = self.get_session_user_id()
        if user_id is None:
            self.redirect("/login-page.html?error=missing")
            return
        form = self.parse_form()
        cart_id_raw = first_value(form, "cart_id")
        if not cart_id_raw.isdigit():
            self.redirect("/account?error=invalid")
            return
        cart_id = int(cart_id_raw)
        with get_db() as conn:
            conn.execute(
                "DELETE FROM cart_items WHERE id = ? AND user_id = ?",
                (cart_id, user_id),
            )
        self.redirect("/account?removed=1")

    def handle_cart_checkout(self) -> None:
        user_id = self.get_session_user_id()
        if user_id is None:
            self.redirect("/login-page.html?error=missing")
            return
        with get_db() as conn:
            items = conn.execute(
                "SELECT product_name, price, quantity FROM cart_items WHERE user_id = ?",
                (user_id,),
            ).fetchall()
            if not items:
                self.redirect("/account?error=invalid")
                return
            now = datetime.now(timezone.utc).isoformat()
            for item in items:
                for _ in range(int(item["quantity"])):
                    conn.execute(
                        """
                        INSERT INTO orders (user_id, product_name, price, status, created_at)
                        VALUES (?, ?, ?, 'Processing', ?)
                        """,
                        (user_id, item["product_name"], float(item["price"]), now),
                    )
            conn.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
        self.redirect("/account?checkout=1")


def main() -> None:
    init_db()
    try:
        server = ThreadingHTTPServer((HOST, PORT), AuthHandler)
    except OSError as exc:
        print(f"Failed to start server on {HOST}:{PORT}: {exc}")
        print("Try another port, e.g. PORT=8001 python3 auth_server.py")
        raise SystemExit(1) from exc

    print(f"Auth server running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop")
    server.serve_forever()


if __name__ == "__main__":
    main()
