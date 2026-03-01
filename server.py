#!/usr/bin/env python3
import os
import sqlite3
import secrets
import hmac
import hashlib
import json
import html
from http import cookies
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse, urlencode
from datetime import datetime, timedelta
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = Path(os.environ.get("AHA_DB_PATH", str(BASE_DIR / "aha.db")))
BACKUP_DIR = Path(os.environ.get("AHA_BACKUP_DIR", str(BASE_DIR / "backups")))
MAX_BACKUPS = int(os.environ.get("AHA_MAX_BACKUPS", "120"))
SECRET_KEY = os.environ.get("AHA_SECRET", "change-this-secret")
SESSION_COOKIE = "sid"
SESSION_TTL = timedelta(days=2)
APP_VERSION = "2026-02-28.7"
STATUS_LABELS = {
    "pending": "Chờ nhân viên xử lý",
    "accepted": "Nhân viên đã nhận",
    "approved": "Nhân viên đã nhận",
    "rejected": "Nhân viên từ chối",
    "completed": "Đã hoàn thành",
    "no-show": "Khách không đến",
    "cancelled": "Đã hủy",
}
ARCHIVE_SERVICE_NAME = "Dịch vụ lưu trữ (không còn bán)"
CALENDAR_STATUS_META = {
    "pending": {"label": "Đặt lịch", "tone": "pending"},
    "accepted": {"label": "Duyệt", "tone": "approved"},
    "rejected": {"label": "Từ chối", "tone": "rejected"},
    "completed": {"label": "Hoàn thành", "tone": "completed"},
    "no-show": {"label": "Không đến", "tone": "no-show"},
    "cancelled": {"label": "Đã hủy", "tone": "cancelled"},
}
CALENDAR_VISIBLE_STATUSES = set(CALENDAR_STATUS_META.keys())
CALENDAR_LEGEND_ORDER = ("pending", "accepted", "rejected", "completed", "no-show", "cancelled")
CALENDAR_WEEKDAYS = ("T2", "T3", "T4", "T5", "T6", "T7", "CN")
BOOKING_STATUS_TRANSITIONS = {
    "pending": ("accepted", "rejected"),
    "accepted": ("rejected", "completed", "no-show"),
    "rejected": (),
    "completed": (),
    "no-show": (),
    "cancelled": (),
}

# ---------- helpers ----------

def dict_factory(cursor, row):
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


def get_conn():
    ensure_storage()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = dict_factory
    return conn


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000)
    return hmac.compare_digest(dk.hex(), digest)


def status_text(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def normalize_booking_status(status: str) -> str:
    return "accepted" if status == "approved" else status


def normalize_phone(value: str) -> str:
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if digits.startswith("84") and len(digits) >= 10:
        digits = "0" + digits[2:]
    return digits


def split_service_name(raw_name: str):
    name = str(raw_name or "").strip()
    for sep in (" – ", " - ", "–", "-"):
        if sep in name:
            base, package = name.split(sep, 1)
            return base.strip(), package.strip()
    return name, ""


def fallback_service_thumbnail(service_name: str) -> str:
    name = str(service_name or "").lower()
    if "gội" in name or "tóc" in name:
        query = "hair,spa,shampoo"
    elif "mụn" in name or "nám" in name or "meso" in name or "peel" in name or "sẹo" in name:
        query = "facial,skincare,spa"
    elif "diện chẩn" in name:
        query = "acupressure,therapy,face"
    elif "olylife" in name or "máy" in name:
        query = "wellness,machine,therapy"
    elif "siết eo" in name or "body" in name:
        query = "body,wellness,spa"
    else:
        query = "spa,wellness,therapy"
    return f"https://source.unsplash.com/1280x720/?{query}"


def service_thumbnail_url(service: dict, size: str = "1280x720") -> str:
    thumbnail = str(service.get("thumbnail") or "").strip()
    if thumbnail:
        return thumbnail
    return fallback_service_thumbnail(service.get("name")).replace("1280x720", size, 1)


def ensure_storage():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def backup_db(reason: str = "manual"):
    ensure_storage()
    if not DB_PATH.exists():
        return None
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
    backup_file = BACKUP_DIR / f"aha_{reason}_{ts}.db"
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(backup_file)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    backups = sorted(BACKUP_DIR.glob("aha_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in backups[MAX_BACKUPS:]:
        try:
            stale.unlink()
        except OSError:
            pass
    return backup_file


def commit_and_backup(conn, reason: str):
    conn.commit()
    conn.close()
    backup_db(reason)


def init_db():
    ensure_storage()
    if DB_PATH.exists():
        backup_db("startup")
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            name TEXT,
            phone TEXT,
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            duration_minutes INTEGER NOT NULL DEFAULT 60,
            price REAL NOT NULL DEFAULT 0,
            thumbnail TEXT,
            gallery TEXT -- JSON list of media urls
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            service_id INTEGER NOT NULL,
            start_at TEXT NOT NULL,
            end_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            note TEXT,
            customer_name TEXT,
            customer_phone TEXT,
            customer_email TEXT,
            assigned_staff_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (service_id) REFERENCES services(id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            sid TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            staff_id INTEGER NOT NULL,
            status TEXT NOT NULL, -- checkin/checkout
            ts TEXT NOT NULL,
            FOREIGN KEY (staff_id) REFERENCES users(id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_user_id INTEGER NOT NULL,
            to_user_id INTEGER NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (from_user_id) REFERENCES users(id),
            FOREIGN KEY (to_user_id) REFERENCES users(id)
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL,
            staff_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (booking_id) REFERENCES bookings(id),
            FOREIGN KEY (staff_id) REFERENCES users(id)
        )
        """
    )
    conn.commit()
    seed_defaults(conn)
    conn.close()


def seed_defaults(conn):
    cur = conn.cursor()
    # migrate columns if missing
    try:
        cur.execute("ALTER TABLE users ADD COLUMN name TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE users ADD COLUMN phone TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE services ADD COLUMN price REAL NOT NULL DEFAULT 0")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE services ADD COLUMN thumbnail TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE services ADD COLUMN gallery TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE bookings ADD COLUMN customer_name TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE bookings ADD COLUMN customer_phone TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE bookings ADD COLUMN customer_email TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE bookings ADD COLUMN assigned_staff_id INTEGER")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE attendance ADD COLUMN note TEXT")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE users ADD COLUMN staff_can_invoice INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass
    try:
        cur.execute("ALTER TABLE users ADD COLUMN staff_can_view_today INTEGER DEFAULT 1")
    except sqlite3.OperationalError:
        pass
    admin_row = cur.execute("SELECT id FROM users WHERE role='admin' LIMIT 1").fetchone()
    if not admin_row:
        cur.execute(
            "INSERT INTO users (email, password_hash, role, phone, created_at) VALUES (?,?,?,?,?)",
            (
                "admin@ahashine.local",
                hash_password("admin123"),
                "admin",
                "admin",
                datetime.utcnow().isoformat(),
            ),
        )
    else:
        cur.execute("UPDATE users SET phone='admin' WHERE id=?", (admin_row["id"],))
    cur.execute("SELECT COUNT(1) AS c FROM services")
    if cur.fetchone()["c"] == 0:
        services = [
            ("Chăm sóc da mặt chuyên sâu", "Làm sạch, tẩy tế bào chết, đắp mặt nạ và massage thư giãn", 60),
            ("Massage body đá nóng", "Thư giãn toàn thân với đá nóng, giảm căng cơ", 90),
            ("Gội đầu dưỡng sinh", "Gội đầu, massage cổ vai gáy, tinh dầu thư giãn", 45),
            ("Triệt lông công nghệ cao", "An toàn, nhanh chóng cho các vùng cơ thể", 40),
        ]
        cur.executemany(
            "INSERT INTO services (name, description, duration_minutes) VALUES (?,?,?)",
            services,
        )
    conn.commit()


def render_page(title: str, body_html: str, user=None, message: str = "") -> bytes:
    display_id = ""
    if user:
        if user.get("role") == "admin":
            display_id = "admin"
        else:
            display_id = user.get("phone") or user.get("email") or f"uid-{user['id']}"
    user_block = (
        f"<div class='user'>Xin chào, {display_id} | <form method='POST' action='/logout' style='display:inline'><button class='link-btn'>Đăng xuất</button></form></div>"
        if user
        else "<div class='user'><a href='/login'>Đăng nhập</a> · <a href='/register'>Đăng ký</a></div>"
    )
    nav_links = ["<a href='/'>Trang chủ</a>"]
    if user:
        role = user.get("role")
        if role == "user":
            nav_links.append("<a href='/dashboard'>Đặt lịch</a>")
        elif role == "staff":
            nav_links.append("<a href='/staff'>Lịch làm việc</a>")
        elif role == "admin":
            nav_links.append("<a href='/admin'>Admin</a>")
    nav_html = "<nav class='nav'>" + " | ".join(nav_links) + "</nav>"
    banner = "<div class='flash'>{}</div>".format(message) if message else ""
    html = f"""<!doctype html>
<html lang='vi'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>{title}</title>
  <link rel='stylesheet' href='/static/style.css?v={APP_VERSION}'>
  <script src='/static/calendar.js?v={APP_VERSION}'></script>
  <script>
    // theme toggle + device detection
    document.addEventListener('DOMContentLoaded', () => {{
      const detectDevice = () => {{
        const mobileUA = /Android|iPhone|iPad|iPod|Windows Phone|Mobi/i.test(navigator.userAgent || '');
        const compact = window.matchMedia('(max-width: 900px)').matches;
        document.documentElement.dataset.device = (mobileUA || compact) ? 'mobile' : 'desktop';
      }};
      detectDevice();
      window.addEventListener('resize', detectDevice);
      const saved = localStorage.getItem('theme') || 'light';
      document.documentElement.dataset.theme = saved;
      const btn = document.getElementById('theme-toggle');
      if (btn) btn.textContent = saved === 'dark' ? '🌙 Tối' : '☀️ Sáng';
      btn && btn.addEventListener('click', () => {{
        const current = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
        document.documentElement.dataset.theme = current;
        localStorage.setItem('theme', current);
        btn.textContent = current === 'dark' ? '🌙 Tối' : '☀️ Sáng';
      }});
    }});
  </script>
</head>
<body>
  <header>
    <div class='brand'><a href='/' aria-label='Trang chủ AhaShine'>AhaShine Booking</a></div>
    {nav_html}
    <button id='theme-toggle' class='btn ghost small' type='button'>☀️ Sáng</button>
    {user_block}
  </header>
  {banner}
  <main>{body_html}</main>
  <footer>Demo hệ thống đặt lịch AhaShine · Server thuần Python + SQLite · v{APP_VERSION}</footer>
</body>
</html>"""
    return html.encode("utf-8")


def parse_form(body: bytes):
    return {k: v[0] for k, v in parse_qs(body.decode()).items()}


def read_cookie(headers):
    if "Cookie" not in headers:
        return None
    jar = cookies.SimpleCookie()
    jar.load(headers.get("Cookie"))
    if SESSION_COOKIE in jar:
        return jar[SESSION_COOKIE].value
    return None


def set_cookie(handler, sid: str, expires: datetime):
    jar = cookies.SimpleCookie()
    jar[SESSION_COOKIE] = sid
    jar[SESSION_COOKIE]["path"] = "/"
    jar[SESSION_COOKIE]["httponly"] = True
    jar[SESSION_COOKIE]["expires"] = expires.strftime("%a, %d %b %Y %H:%M:%S GMT")
    handler.send_header("Set-Cookie", jar.output(header=""))


def clear_cookie(handler):
    jar = cookies.SimpleCookie()
    jar[SESSION_COOKIE] = ""
    jar[SESSION_COOKIE]["path"] = "/"
    jar[SESSION_COOKIE]["expires"] = "Thu, 01 Jan 1970 00:00:00 GMT"
    handler.send_header("Set-Cookie", jar.output(header=""))


def add_notification(user_id: int, message: str):
    conn = get_conn()
    conn.execute(
        "INSERT INTO notifications (user_id, message, created_at) VALUES (?,?,?)",
        (user_id, message, datetime.utcnow().isoformat()),
    )
    commit_and_backup(conn, "notification")


def fetch_notifications(user_id: int, limit: int = 10):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM notifications WHERE user_id=? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    conn.close()
    return rows


def calendar_visible_booking(status: str) -> bool:
    return normalize_booking_status(status) in CALENDAR_VISIBLE_STATUSES


def booking_transition_targets(status: str):
    return BOOKING_STATUS_TRANSITIONS.get(normalize_booking_status(status), ())


def can_transition_booking_status(current_status: str, target_status: str) -> bool:
    normalized_target = normalize_booking_status(target_status)
    return normalized_target in booking_transition_targets(current_status)


def format_time_range(start_at: str, end_at: str) -> str:
    try:
        start_dt = datetime.fromisoformat(str(start_at))
        end_dt = datetime.fromisoformat(str(end_at))
        return f"{start_dt.strftime('%H:%M')} - {end_dt.strftime('%H:%M')}"
    except ValueError:
        return f"{str(start_at)[11:16]} - {str(end_at)[11:16]}"


def build_calendar_event(
    row: dict,
    title: str,
    meta: str = "",
    status_actions=None,
    action_path: str = "",
    return_to: str = "",
    extra=None,
) -> dict:
    status = normalize_booking_status(str(row.get("status") or ""))
    status_meta = CALENDAR_STATUS_META.get(status, {"label": status_text(status), "tone": status})
    event = {
        "id": row.get("id"),
        "title": title or "Lịch hẹn",
        "meta": meta or "",
        "status": status,
        "status_label": status_meta["label"],
        "service_name": row.get("service_name") or "",
        "start_at": row.get("start_at") or "",
        "end_at": row.get("end_at") or "",
        "time_label": format_time_range(row.get("start_at") or "", row.get("end_at") or ""),
        "status_actions": status_actions or [],
        "action_path": action_path or "",
        "return_to": return_to or "",
    }
    if extra:
        event.update(extra)
    return event


def booking_staff_label(row: dict) -> str:
    return row.get("staff_name") or row.get("staff_phone") or "Chưa gán nhân viên"


def fetch_booking_calendar_row(conn, booking_id: int):
    return conn.execute(
        """
        SELECT b.*, s.name AS service_name,
               COALESCE(b.customer_name, u.name, '') AS customer_name,
               COALESCE(b.customer_phone, u.phone, '') AS customer_phone,
               st.name AS staff_name,
               st.phone AS staff_phone
        FROM bookings b
        JOIN services s ON s.id = b.service_id
        JOIN users u ON u.id = b.user_id
        LEFT JOIN users st ON st.id = b.assigned_staff_id
        WHERE b.id=?
        LIMIT 1
        """,
        (int(booking_id),),
    ).fetchone()


def build_admin_calendar_event(row: dict) -> dict:
    staff_label = booking_staff_label(row)
    return build_calendar_event(
        row,
        row.get("customer_name") or row.get("customer_phone") or "Khách đặt lịch",
        f"{row['service_name']} · {staff_label}",
        status_actions=[
            {
                "value": action,
                "label": CALENDAR_STATUS_META.get(action, {}).get("label", status_text(action)),
            }
            for action in booking_transition_targets(row["status"])
        ],
        action_path="/admin/booking/status",
        return_to="/admin#calendar",
        extra={
            "staff_label": staff_label,
            "assigned_staff_id": row.get("assigned_staff_id") or "",
            "assign_enabled": normalize_booking_status(row["status"]) in ("pending", "accepted"),
            "assign_path": "/admin/booking/assign",
        },
    )


def render_booking_month_calendar(
    calendar_id: str,
    title: str,
    events: list,
    empty_day_message: str = "Không có lịch trong ngày đang chọn.",
    empty_month_message: str = "Tháng này chưa có lịch phù hợp.",
    client_options=None,
) -> str:
    weekdays_html = "".join(f"<span>{day}</span>" for day in CALENDAR_WEEKDAYS)
    legend_html = "".join(
        (
            f"<div class='calendar-legend-item' data-status-key='{status_key}'>"
            f"<span class='calendar-status-dot calendar-status-dot--{CALENDAR_STATUS_META[status_key]['tone']}'></span>"
            f"<span>{CALENDAR_STATUS_META[status_key]['label']}</span>"
            "</div>"
        )
        for status_key in CALENDAR_LEGEND_ORDER
    )
    events_json = json.dumps(events, ensure_ascii=False).replace("</", "<\\/")
    calendar_data_id = f"{calendar_id}-data"
    init_options = {
        "rootId": calendar_id,
        "dataId": calendar_data_id,
        "emptyDayMessage": empty_day_message,
        "emptyMonthMessage": empty_month_message,
    }
    if client_options:
        init_options.update(client_options)
    return f"""
    <section class='booking-calendar-panel'>
      <div class='booking-calendar-simple' id='{calendar_id}'>
        <div class='booking-calendar-topbar'>
          <div class='booking-calendar-nav'>
            <button class='btn ghost small' type='button' data-action='today'>Hôm nay</button>
            <button class='calendar-icon-btn' type='button' data-action='prev-month' aria-label='Tháng trước'>‹</button>
            <button class='calendar-icon-btn' type='button' data-action='next-month' aria-label='Tháng sau'>›</button>
          </div>
          <div class='booking-calendar-main-title'>
            <h3>{html.escape(title)}</h3>
            <p data-role='month-title'>Tháng hiện tại</p>
          </div>
        </div>
        <div class='booking-calendar-board'>
          <div class='booking-calendar-weekdays'>{weekdays_html}</div>
          <div class='booking-calendar-grid' data-role='month-grid'></div>
        </div>
        <div class='calendar-legend'>
          {legend_html}
        </div>
        <div class='booking-calendar-feedback' data-role='feedback' hidden></div>
        <div class='booking-calendar-detail'>
          <div class='booking-calendar-agenda-title' data-role='agenda-title'></div>
          <ul class='booking-calendar-agenda' data-role='agenda-list'></ul>
        </div>
      </div>
    </section>
    <script type='application/json' id='{calendar_data_id}'>{events_json}</script>
    <script>
      window.AhaBookingCalendar && window.AhaBookingCalendar.init({json.dumps(init_options, ensure_ascii=False)});
    </script>
    """


# ---------- core logic ----------

class App(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # keep output clean
        pass

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        user = self.current_user()

        if path.startswith("/static/"):
            return self.serve_static(path)

        if path == "/":
            return self.home(user)
        if path == "/service":
            return self.service_detail(user, parsed)
        if path == "/login":
            return self.login_page(user)
        if path == "/register":
            return self.register_page(user)
        if path == "/health":
            return self.health()
        if path == "/dashboard":
            return self.dashboard(user)
        if path == "/admin":
            return self.admin_page(user)
        if path == "/admin/service/edit":
            return self.admin_service_edit_page(user, parsed)
        if path == "/staff":
            return self.staff_page(user)

        self.send_response(404)
        self.end_headers()
        self.wfile.write(b"Not found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b""
        data = parse_form(body)
        user = self.current_user()

        if path == "/login":
            return self.handle_login(data)
        if path == "/register":
            return self.handle_register(data)
        if path == "/book":
            return self.handle_book(user, data)
        if path == "/logout":
            return self.handle_logout()
        if path == "/cancel":
            return self.handle_cancel(user, data)
        if path == "/staff/accept":
            return self.handle_staff_booking_action(user, data, "accepted")
        if path == "/staff/reject":
            return self.handle_staff_booking_action(user, data, "rejected")
        if path == "/staff/complete":
            return self.handle_staff_booking_action(user, data, "completed")
        if path == "/staff/no_show":
            return self.handle_staff_booking_action(user, data, "no-show")
        if path == "/admin/service/add":
            return self.handle_service_add(user, data)
        if path == "/admin/booking/status":
            return self.handle_admin_booking_status(user, data)
        if path == "/admin/booking/assign":
            return self.handle_admin_booking_assign(user, data)
        if path == "/admin/service/update":
            return self.handle_service_update(user, data)
        if path == "/admin/staff/create":
            return self.handle_staff_create(user, data)
        if path == "/invoice/create":
            return self.handle_invoice_create(user, data)

        self.send_response(404)
        self.end_headers()
        self.wfile.write(b"Not found")

    # ----- route handlers -----

    def home(self, user):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        preselect = qs.get("service", [None])[0]
        booked_phone = qs.get("booked_phone", [""])[0]
        booking_done = qs.get("booked", ["0"])[0] == "1"
        conn = get_conn()
        services = conn.execute(
            "SELECT * FROM services WHERE name != ? ORDER BY id",
            (ARCHIVE_SERVICE_NAME,),
        ).fetchall()
        featured_services = conn.execute(
            """
            SELECT s.*, COUNT(b.id) AS booking_count
            FROM services s
            LEFT JOIN bookings b
              ON b.service_id = s.id
             AND b.status NOT IN ('rejected', 'cancelled')
            WHERE s.name != ?
            GROUP BY s.id
            ORDER BY booking_count DESC, s.id ASC
            LIMIT 5
            """,
            (ARCHIVE_SERVICE_NAME,),
        ).fetchall()
        conn.close()
        featured_items = "".join(
            (
                "<li class='featured-item'>"
                f"<div class='thumb' style=\"background-image:url('{service_thumbnail_url(s, '240x160')}')\"></div>"
                "<div>"
                f"<div class='featured-title'>{split_service_name(s['name'])[0]}</div>"
                f"<div class='featured-meta'>Gói: {split_service_name(s['name'])[1] or 'Tiêu chuẩn'}</div>"
                f"<div class='featured-meta'>{s['duration_minutes']} phút · {s.get('price',0):,.0f} VND</div>"
                "</div>"
                "</li>"
            )
            for s in featured_services
        )
        if not featured_items:
            featured_items = "<li class='muted'>Chưa có dữ liệu đặt lịch.</li>"
        cards = "".join(
            (
                f"<div class='card service-grid-card' data-name='{s['name'].lower()}'>"
                f"<div class='thumb' style=\"background-image:url('{service_thumbnail_url(s, '480x300')}')\"></div>"
                f"<h3>{s['name']}</h3>"
                f"<p>{s['description']}</p>"
                f"<div class='pill'>{s['duration_minutes']} phút · {s.get('price',0):,.0f} VND</div>"
                "<div class='card-actions'>"
                f"<a class='btn ghost small' href='/service?id={s['id']}'>Xem chi tiết</a>"
                + (
                    f"<a class='btn ghost small' href='/admin/service/edit?id={s['id']}'>Chỉnh sửa</a>"
                    if user and user.get("role") == "admin"
                    else ""
                )
                + "</div></div>"
            )
            for s in services
        )
        cta = "<a class='btn' href='#quick-book'>Đặt lịch ngay</a>"
        service_suggestions = []
        preselected_display = ""
        preselected_service_id = ""
        for s in services:
            base_name, package_name = split_service_name(s["name"])
            display = f"{s['name']} · {s.get('price',0):,.0f} VND · {s['duration_minutes']} phút"
            service_suggestions.append(
                {
                    "id": s["id"],
                    "name": s["name"],
                    "base": base_name,
                    "package": package_name or "Tiêu chuẩn",
                    "duration": int(s["duration_minutes"]),
                    "price": float(s.get("price", 0)),
                    "display": display,
                }
            )
            if preselect and str(preselect) == str(s["id"]):
                preselected_display = display
                preselected_service_id = str(s["id"])
        service_datalist_options = "".join(
            f"<option value='{html.escape(item['display'], quote=True)}'></option>"
            for item in service_suggestions
        )
        service_suggestions_json = json.dumps(service_suggestions, ensure_ascii=False)
        guest_fields = ""
        if not user:
            guest_fields = """
            <label>Họ tên<input name='customer_name' required></label>
            <label>Số điện thoại<input name='customer_phone' type='tel' required></label>
            """
        success_hint = ""
        if booking_done and booked_phone:
            success_hint = (
                "<section class='card'>"
                "<h3>Đặt lịch thành công</h3>"
                "<p>Bạn có thể tạo tài khoản bằng số điện thoại này để lưu lịch sử và nhận voucher cho lần đặt tiếp theo.</p>"
                f"<a class='btn small' href='/register?phone={booked_phone}&from_booking=1'>Tạo tài khoản bằng {booked_phone}</a>"
                "</section>"
            )
        body = f"""
        <section class='hero'>
          <div>
            <p class='eyebrow'>Trải nghiệm AhaShine</p>
            <h1>Đặt lịch spa, chăm sóc sắc đẹp nhanh chóng</h1>
            <p>Chọn dịch vụ, chọn giờ, AhaShine xác nhận – không còn chờ đợi.</p>
            {cta}
          </div>
          <div class='hero-card'>
            <p>Top {len(featured_services)} dịch vụ nổi bật</p>
            <ul class='featured-list'>{featured_items}</ul>
          </div>
        </section>
        <section>
          <h2>Dịch vụ</h2>
          <div class='search-wrap'>
            <input type='search' id='search-service' placeholder='Tìm kiếm dịch vụ...' aria-label='Tìm kiếm dịch vụ'>
          </div>
          <div class='grid' id='service-grid'>{cards}</div>
        </section>
        <section id='quick-book'>
          <h2>Đặt lịch không cần tài khoản</h2>
          <form method='POST' action='/book' class='form' id='quick-book-form'>
            {guest_fields}
            <label>Tìm dịch vụ
              <input type='search' id='home-service-search' list='home-service-list' name='service_search'
                     placeholder='Nhập tên hoặc gói dịch vụ để tìm...' autocomplete='off'
                     value='{html.escape(preselected_display, quote=True)}' required>
              <datalist id='home-service-list'>{service_datalist_options}</datalist>
            </label>
            <input type='hidden' name='service_id' id='home-service-id' value='{preselected_service_id}'>
            <label>Thời gian bắt đầu<input type='datetime-local' name='start_at' required></label>
            <label>Ghi chú (tuỳ chọn)<textarea name='note' rows='2'></textarea></label>
            <p class='muted' id='home-quote'></p>
            <button class='btn' type='submit'>Xác nhận đặt lịch</button>
          </form>
        </section>
        {success_hint}
        <script>
          (function() {{
            const input = document.getElementById('search-service');
            const cards = Array.from(document.querySelectorAll('#service-grid .card'));
            const serviceInput = document.getElementById('home-service-search');
            const serviceIdInput = document.getElementById('home-service-id');
            const quickBookForm = document.getElementById('quick-book-form');
            const quote = document.getElementById('home-quote');
            const serviceData = {service_suggestions_json};
            input?.addEventListener('input', (e) => {{
              const q = (e.target.value || '').toLowerCase();
              cards.forEach(c => {{
                const name = c.dataset.name || '';
                c.style.display = name.includes(q) ? '' : 'none';
              }});
            }});

            function norm(v) {{
              return String(v || '').toLowerCase().trim();
            }}

            function findPickedService(raw) {{
              const q = norm(raw);
              if (!q) return null;
              const exact = serviceData.find(s => norm(s.display) === q || norm(s.name) === q);
              if (exact) return exact;
              const matches = serviceData.filter(s =>
                norm(s.display).includes(q) ||
                norm(s.name).includes(q) ||
                norm(s.base).includes(q) ||
                norm(s.package).includes(q)
              );
              return matches.length === 1 ? matches[0] : null;
            }}

            function updateQuote(service) {{
              if (!quote) return;
              if (!service) {{
                quote.textContent = 'Nhập và chọn dịch vụ từ danh sách gợi ý để xem báo giá.';
                return;
              }}
              const price = Number(service.price || 0).toLocaleString('vi-VN');
              quote.textContent = `Báo giá: ${{price}} VND · Thời lượng: ${{service.duration}} phút`;
            }}

            function syncPickedService() {{
              if (!serviceInput || !serviceIdInput) return;
              const picked = findPickedService(serviceInput.value);
              if (picked) {{
                serviceIdInput.value = String(picked.id);
                serviceInput.setCustomValidity('');
                updateQuote(picked);
                return;
              }}
              serviceIdInput.value = '';
              if (serviceInput.value.trim()) {{
                serviceInput.setCustomValidity('Vui lòng chọn đúng dịch vụ trong danh sách gợi ý.');
              }} else {{
                serviceInput.setCustomValidity('');
              }}
              updateQuote(null);
            }}

            serviceInput?.addEventListener('input', syncPickedService);
            serviceInput?.addEventListener('change', syncPickedService);
            quickBookForm?.addEventListener('submit', (e) => {{
              syncPickedService();
              if (!serviceIdInput?.value) {{
                e.preventDefault();
                serviceInput?.reportValidity();
              }}
            }});
            syncPickedService();
          }})();
        </script>
        """
        flash_message = "Đặt lịch thành công." if booking_done else ""
        self.respond_html(render_page("AhaShine Booking", body, user, flash_message))

    def service_detail(self, user, parsed):
        qs = parse_qs(parsed.query)
        service_id = qs.get("id", [None])[0]
        if not service_id:
            return self.redirect("/")
        conn = get_conn()
        service = conn.execute(
            "SELECT * FROM services WHERE id=? AND name != ?",
            (service_id, ARCHIVE_SERVICE_NAME),
        ).fetchone()
        if not service:
            conn.close()
            return self.redirect("/")
        gallery = []
        if service.get("gallery"):
            try:
                gallery = json.loads(service["gallery"])
            except Exception:
                gallery = []
        # recommendations: top 3 booked in last 30 days
        start_range = datetime.utcnow() - timedelta(days=30)
        recs = conn.execute(
            """
            SELECT s.id, s.name, s.price, s.thumbnail, COUNT(*) as c
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            WHERE b.start_at >= ? AND s.name != ?
            GROUP BY s.id
            ORDER BY c DESC
            LIMIT 3
            """,
            (start_range.isoformat(), ARCHIVE_SERVICE_NAME),
        ).fetchall()
        if len(recs) < 3:
            extra = conn.execute(
                "SELECT id, name, price, thumbnail FROM services WHERE id != ? AND name != ? LIMIT 3",
                (service_id, ARCHIVE_SERVICE_NAME),
            ).fetchall()
            recs = recs + [r for r in extra if r not in recs]
        conn.close()
        rec_cards = "".join(
            f"<div class='card mini'><div class='thumb' style=\"background-image:url('{service_thumbnail_url(r, '240x160')}')\"></div>"
            f"<h4>{r['name']}</h4><p class='muted'>{r.get('price',0):,.0f} VND</p>"
            f"<a class='btn ghost small' href='/service?id={r['id']}'>Xem</a></div>"
            for r in recs
        )
        media_html = ""
        if gallery:
            def render_media(url):
                media_url = str(url or "").strip()
                lower = media_url.lower().split("?", 1)[0]
                if lower.endswith((".mp4", ".webm", ".ogg", ".mov", ".m4v")):
                    return f"<div class='media-item'><video controls preload='metadata' src='{media_url}'></video></div>"
                return f"<div class='media-item'><img src='{media_url}' alt='media'></div>"

            thumbs = "".join(render_media(m) for m in gallery[:5])
            media_html = f"<div class='media-grid'>{thumbs}</div>"
        booking_cta = f"<a class='btn' href='/?service={service_id}#quick-book'>Đặt ngay</a>"
        body = f"""
        <article class='service-detail'>
          <div class='detail-hero'>
            <div class='thumb large' style="background-image:url('{service_thumbnail_url(service, '640x380')}')"></div>
            <div>
              <p class='pill'>{service['duration_minutes']} phút</p>
              <h1>{service['name']}</h1>
              <p class='price'>{service.get('price',0):,.0f} VND</p>
              <p>{service['description']}</p>
              {booking_cta}
            </div>
          </div>
          {media_html}
          <section>
            <h3>Dịch vụ liên quan / được đặt nhiều</h3>
            <div class='grid recs'>{rec_cards}</div>
          </section>
        </article>
        """
        self.respond_html(render_page(service["name"], body, user))

    def login_page(self, user):
        if user:
            return self.redirect("/")
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        prefill = (qs.get("id", [""])[0] or "").strip()
        notice = ""
        if qs.get("registered", ["0"])[0] == "1":
            notice = "<p class='flash'>Tạo tài khoản thành công. Đăng nhập bằng số điện thoại để xem lịch sử và voucher.</p>"
        form = """
        """ + notice + f"""
        <h2>Đăng nhập</h2>
        <form method='POST' action='/login' class='form'>
          <label>ID đăng nhập (admin hoặc số điện thoại)<input name='login_id' value='{prefill}' required></label>
          <label>Mật khẩu<input name='password' type='password' required></label>
          <button class='btn' type='submit'>Đăng nhập</button>
        </form>
        <p>Chưa có tài khoản? <a href='/register'>Tạo tài khoản bằng số điện thoại</a></p>
        """
        self.respond_html(render_page("Đăng nhập", form, user))

    def register_page(self, user):
        if user:
            return self.redirect("/")
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        prefill_phone = (qs.get("phone", [""])[0] or "").strip()
        from_booking = qs.get("from_booking", ["0"])[0] == "1"
        voucher_hint = (
            "<p class='flash'>Bạn vừa đặt lịch thành công. Tạo tài khoản để lưu lịch sử và nhận voucher cho lần đặt tiếp theo.</p>"
            if from_booking
            else ""
        )
        form = """
        """ + voucher_hint + f"""
        <h2>Tạo tài khoản khách hàng</h2>
        <form method='POST' action='/register' class='form'>
          <label>Họ tên<input name='name' required></label>
          <label>Số điện thoại<input name='phone' type='tel' value='{prefill_phone}' required></label>
          <label>Mật khẩu<input name='password' type='password' required></label>
          <button class='btn' type='submit'>Đăng ký</button>
        </form>
        <p class='muted'>Lưu ý: nếu số điện thoại này đã từng đặt lịch, lịch sử cũ sẽ tự động gắn vào tài khoản mới.</p>
        """
        self.respond_html(render_page("Đăng ký", form, user))

    def health(self):
        payload = json.dumps({"ok": True, "db_path": str(DB_PATH), "version": APP_VERSION}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def dashboard(self, user):
        if not user:
            return self.redirect("/login")
        if user.get("role") == "admin":
            return self.redirect("/admin")
        if user.get("role") == "staff":
            return self.redirect("/staff")
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        preselect = qs.get("service", [None])[0]
        conn = get_conn()
        services = conn.execute(
            "SELECT * FROM services WHERE name != ? ORDER BY id",
            (ARCHIVE_SERVICE_NAME,),
        ).fetchall()
        user_phone = normalize_phone(user.get("phone") or "")
        bookings = conn.execute(
            """
            SELECT b.*, s.name AS service_name, s.price,
                   st.phone AS staff_phone, st.name AS staff_name,
                   COALESCE(inv.total_amount, 0) AS invoice_amount
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            LEFT JOIN users st ON st.id = b.assigned_staff_id
            LEFT JOIN (
                SELECT booking_id, SUM(amount) AS total_amount
                FROM invoices
                GROUP BY booking_id
            ) inv ON inv.booking_id = b.id
            WHERE b.user_id = ? OR b.customer_phone = ?
            ORDER BY b.start_at DESC
            """,
            (user["id"], user_phone),
        ).fetchall()
        status_rows = conn.execute(
            "SELECT status, COUNT(*) AS c FROM bookings WHERE user_id=? OR customer_phone=? GROUP BY status",
            (user["id"], user_phone),
        ).fetchall()
        spending = conn.execute(
            """
            SELECT COALESCE(SUM(i.amount), 0) AS total
            FROM invoices i
            JOIN bookings b ON b.id = i.booking_id
            WHERE b.user_id = ? OR b.customer_phone = ?
            """,
            (user["id"], user_phone),
        ).fetchone()["total"]
        notifications = fetch_notifications(user["id"], 10)
        conn.close()
        status_counts = {r["status"]: r["c"] for r in status_rows}
        options = "".join(
            f"<option value='{s['id']}' data-duration='{s['duration_minutes']}' {'selected' if preselect and str(preselect)==str(s['id']) else ''}>{s['name']} ({s['duration_minutes']} phút)</option>"
            for s in services
        )

        def booking_row(b):
            normalized = "accepted" if b["status"] == "approved" else b["status"]
            cancel_btn = (
                f"<form method='POST' action='/cancel' class='inline'>"
                f"<input type='hidden' name='id' value='{b['id']}'>"
                f"<button class='btn ghost small' type='submit'>Huỷ</button>"
                f"</form>"
                if normalized == "pending"
                else ""
            )
            staff_name = b.get("staff_name") or b.get("staff_phone") or "-"
            invoice_value = f"{b['invoice_amount']:,.0f} VND" if b["invoice_amount"] else "-"
            return (
                f"<tr><td>{b['service_name']}</td><td>{b['start_at']}</td><td>{b['end_at']}</td>"
                f"<td>{staff_name}</td><td>{status_text(normalized)}</td><td>{invoice_value}</td><td>{cancel_btn}</td></tr>"
            )
        rows = "".join(booking_row(b) for b in bookings) or "<tr><td colspan='7'>Chưa có lịch nào</td></tr>"
        notif_list = "".join(
            f"<li><strong>{n['created_at']}</strong>: {n['message']}</li>" for n in notifications
        ) or "<li>Chưa có thông báo</li>"
        calendar_events = [
            build_calendar_event(
                b,
                b["service_name"],
                f"Nhân viên: {b.get('staff_name') or b.get('staff_phone') or 'Chưa gán'}",
            )
            for b in bookings
            if calendar_visible_booking(b["status"])
        ]
        customer_calendar_html = render_booking_month_calendar(
            "customer-approved-calendar",
            "Lịch booking của bạn",
            calendar_events,
            empty_day_message="Ngày này chưa có booking nào.",
            empty_month_message="Tháng này chưa có booking nào.",
        )
        body = f"""
        <section>
          <h2>Đặt lịch mới</h2>
          <form method='POST' action='/book' class='form'>
            <label>Dịch vụ<select name='service_id'>{options}</select></label>
            <label>Thời gian bắt đầu<input type='datetime-local' name='start_at' required></label>
            <label>Ghi chú (tuỳ chọn)<textarea name='note' rows='3'></textarea></label>
            <button class='btn' type='submit'>Gửi yêu cầu</button>
          </form>
        </section>
        <section>
          <h2>Báo cáo chi tiêu của bạn</h2>
          <div class='stats-grid'>
            <div class='stat-card'><p class='muted'>Tổng chi tiêu</p><h3>{spending:,.0f} VND</h3></div>
            <div class='stat-card'><p class='muted'>Đang chờ xử lý</p><h3>{status_counts.get('pending', 0)}</h3></div>
            <div class='stat-card'><p class='muted'>Đã được nhận</p><h3>{status_counts.get('accepted', 0) + status_counts.get('approved', 0)}</h3></div>
            <div class='stat-card'><p class='muted'>Hoàn thành</p><h3>{status_counts.get('completed', 0)}</h3></div>
            <div class='stat-card'><p class='muted'>Không đến</p><h3>{status_counts.get('no-show', 0)}</h3></div>
          </div>
        </section>
        {customer_calendar_html}
        <section>
          <h2>Lịch của bạn</h2>
          <table class='table'>
            <thead><tr><th>Dịch vụ</th><th>Bắt đầu</th><th>Kết thúc</th><th>Nhân viên</th><th>Trạng thái</th><th>Hoá đơn</th><th></th></tr></thead>
            <tbody>{rows}</tbody>
          </table>
        </section>
        <section>
          <h2>Thông báo</h2>
          <ul class='notif-list'>{notif_list}</ul>
        </section>
        """
        self.respond_html(render_page("Trang cá nhân", body, user))

    def admin_page(self, user):
        if not user or user.get("role") != "admin":
            return self.redirect("/login")
        esc = lambda value: html.escape(str(value or ""), quote=True)
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        range_q = qs.get("range", ["30d"])[0]
        start_q = qs.get("start", [None])[0]
        end_q = qs.get("end", [None])[0]
        today = datetime.utcnow().date()
        if start_q and end_q:
            try:
                start_range = datetime.fromisoformat(start_q).date()
                end_range = datetime.fromisoformat(end_q).date()
            except ValueError:
                start_range = today - timedelta(days=30)
                end_range = today
        else:
            days = 30 if range_q == "30d" else 7 if range_q == "7d" else 365
            start_range = today - timedelta(days=days)
            end_range = today
        start_iso = datetime.combine(start_range, datetime.min.time()).isoformat()
        end_iso = datetime.combine(end_range + timedelta(days=1), datetime.min.time()).isoformat()
        conn = get_conn()
        staff = conn.execute("SELECT id, name, phone FROM users WHERE role='staff' ORDER BY phone").fetchall()
        revenue_total = conn.execute(
            """
            SELECT COALESCE(SUM(i.amount), 0) AS total
            FROM invoices i
            JOIN bookings b ON b.id = i.booking_id
            WHERE b.start_at >= ? AND b.start_at < ?
            """,
            (start_iso, end_iso),
        ).fetchone()["total"]
        booking_rows = conn.execute(
            """
            SELECT b.*, s.name AS service_name,
                   COALESCE(b.customer_phone, c.phone, '') AS customer_phone,
                   COALESCE(b.customer_name, c.name, '') AS customer_name,
                   st.phone AS staff_phone, st.name AS staff_name
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            JOIN users c ON c.id = b.user_id
            LEFT JOIN users st ON st.id = b.assigned_staff_id
            WHERE b.start_at >= ? AND b.start_at < ?
            ORDER BY b.start_at DESC
            LIMIT 400
            """,
            (start_iso, end_iso),
        ).fetchall()
        invoice_rows = conn.execute(
            """
            SELECT i.*, b.start_at, s.name AS service_name,
                   COALESCE(b.customer_phone, c.phone, '') AS customer_phone,
                   COALESCE(b.customer_name, c.name, '') AS customer_name,
                   st.phone AS staff_phone, st.name AS staff_name
            FROM invoices i
            JOIN bookings b ON b.id = i.booking_id
            JOIN services s ON s.id = b.service_id
            JOIN users c ON c.id = b.user_id
            JOIN users st ON st.id = i.staff_id
            WHERE b.start_at >= ? AND b.start_at < ?
            ORDER BY i.created_at DESC
            LIMIT 400
            """,
            (start_iso, end_iso),
        ).fetchall()
        staff_report = conn.execute(
            """
            SELECT u.id, u.phone, u.name,
                   COUNT(DISTINCT b.id) AS total_jobs,
                   COALESCE(SUM(i.amount), 0) AS revenue
            FROM users u
            LEFT JOIN bookings b
              ON b.assigned_staff_id = u.id
             AND b.start_at >= ? AND b.start_at < ?
            LEFT JOIN invoices i
              ON i.booking_id = b.id AND i.staff_id = u.id
            WHERE u.role = 'staff'
            GROUP BY u.id
            ORDER BY revenue DESC, total_jobs DESC, u.phone
            """,
            (start_iso, end_iso),
        ).fetchall()
        calendar_rows = conn.execute(
            """
            SELECT b.*, s.name AS service_name,
                   COALESCE(b.customer_phone, c.phone, '') AS customer_phone,
                   COALESCE(b.customer_name, c.name, '') AS customer_name,
                   st.phone AS staff_phone, st.name AS staff_name
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            JOIN users c ON c.id = b.user_id
            LEFT JOIN users st ON st.id = b.assigned_staff_id
            ORDER BY b.start_at ASC
            LIMIT 1500
            """
        ).fetchall()
        conn.close()
        completed_count = sum(1 for b in booking_rows if b["status"] == "completed")
        no_show_count = sum(1 for b in booking_rows if b["status"] == "no-show")
        staff_report_rows = "".join(
            (
                f"<tr class='filter-row'><td>{sr['name'] or ''}</td><td>{sr['phone'] or ''}</td><td>{sr['total_jobs']}</td><td>{sr['revenue']:,.0f} VND</td></tr>"
            )
            for sr in staff_report
        ) or "<tr><td colspan='4'>Chưa có dữ liệu nhân viên</td></tr>"
        staff_options = [
            {
                "id": st["id"],
                "label": (f"{st['name']} · {st['phone']}" if st.get("name") and st.get("phone") else (st.get("name") or st.get("phone") or f"Nhân viên #{st['id']}")),
            }
            for st in staff
        ]
        invoice_history_rows = "".join(
            (
                f"<tr class='filter-row'><td>{r['service_name']}</td><td>{r['customer_name'] or '-'}</td><td>{r['customer_phone'] or '-'}</td>"
                f"<td>{r['staff_name'] or r['staff_phone'] or '-'}</td><td>{r['amount']:,.0f} VND</td><td>{r['created_at']}</td></tr>"
            )
            for r in invoice_rows
        ) or "<tr><td colspan='6'>Chưa có hóa đơn</td></tr>"
        booking_history_rows = "".join(
            (
                f"<tr class='filter-row'><td>{b['service_name']}</td><td>{b['customer_name'] or '-'}</td><td>{b['customer_phone'] or '-'}</td>"
                f"<td>{b['staff_name'] or b['staff_phone'] or '-'}</td><td>{b['start_at']}</td><td>{b['end_at']}</td>"
                f"<td>{status_text('accepted' if b['status']=='approved' else b['status'])}</td></tr>"
            )
            for b in booking_rows
        ) or "<tr><td colspan='7'>Chưa có lịch</td></tr>"
        admin_calendar_events = [build_admin_calendar_event(row) for row in calendar_rows]
        admin_calendar_html = render_booking_month_calendar(
            "admin-approved-calendar",
            "Lịch booking toàn hệ thống",
            admin_calendar_events,
            empty_day_message="Ngày này chưa có booking nào trên hệ thống.",
            empty_month_message="Tháng này chưa có booking nào trên hệ thống.",
            client_options={"staffOptions": staff_options},
        )
        body = f"""
        <div class='admin-layout'>
          <aside class='admin-menu'>
            <h3>Danh mục</h3>
            <a href='/'>Trang chủ</a>
            <a href='#calendar' data-admin-tab='calendar'>Lịch booking</a>
            <a href='#history' data-admin-tab='history'>Lịch sử</a>
            <a href='#reports' data-admin-tab='reports'>Báo cáo doanh thu</a>
            <a href='#services' data-admin-tab='services'>Dịch vụ</a>
            <a href='#staff' data-admin-tab='staff'>Nhân viên</a>
          </aside>
          <div class='admin-main'>
            <section class='admin-empty-state' id='admin-empty-state'>
              <h2>Chọn một mục trong danh mục</h2>
              <p class='muted'>Chỉ hiển thị đúng phần bạn cần thao tác để giao diện gọn hơn và tránh tải quá nhiều nội dung cùng lúc.</p>
            </section>
            <section id='reports' class='admin-section' data-admin-section='reports' hidden>
              <h2>Báo cáo hệ thống</h2>
              <form class='form inline-form' method='GET' action='/admin'>
                <label>Khoảng thời gian
                  <select name='range'>
                    <option value='7d' {'selected' if range_q=='7d' else ''}>7 ngày</option>
                    <option value='30d' {'selected' if range_q=='30d' else ''}>30 ngày</option>
                    <option value='365d' {'selected' if range_q=='365d' else ''}>1 năm</option>
                    <option value='custom' {'selected' if start_q and end_q else ''}>Tùy chọn</option>
                  </select>
                </label>
                <label>Từ ngày<input type='date' name='start' value='{start_q or ''}'></label>
                <label>Đến ngày<input type='date' name='end' value='{end_q or ''}'></label>
                <button class='btn small' type='submit'>Xem</button>
              </form>
              <div class='stats-grid'>
                <div class='stat-card'><p class='muted'>Tổng doanh thu</p><h3>{revenue_total:,.0f} VND</h3></div>
                <div class='stat-card'><p class='muted'>Tổng lịch phát sinh</p><h3>{len(booking_rows)}</h3></div>
                <div class='stat-card'><p class='muted'>Đã hoàn thành</p><h3>{completed_count}</h3></div>
                <div class='stat-card'><p class='muted'>Không đến</p><h3>{no_show_count}</h3></div>
              </div>
              <h3>Doanh thu theo nhân viên</h3>
              <table class='table'>
                <thead><tr><th>Tên</th><th>SĐT</th><th>Số lịch nhận</th><th>Doanh thu</th></tr></thead>
                <tbody>{staff_report_rows}</tbody>
              </table>
            </section>
            <section id='calendar' class='admin-section' data-admin-section='calendar' hidden>
              {admin_calendar_html}
            </section>
            <section id='history' class='admin-section' data-admin-section='history' hidden>
              <h2>Lịch sử chi tiết</h2>
              <div class='admin-search'>
                <input type='search' id='admin-search-input' placeholder='Tìm theo tên khách, số điện thoại, dịch vụ hoặc trạng thái...' aria-label='Tìm kiếm'>
              </div>
              <table class='table'>
                <thead><tr><th>Dịch vụ</th><th>Tên khách</th><th>SĐT khách</th><th>Nhân viên</th><th>Bắt đầu</th><th>Kết thúc</th><th>Trạng thái</th></tr></thead>
                <tbody>{booking_history_rows}</tbody>
              </table>
              <h3>Lịch sử hoá đơn</h3>
              <table class='table'>
                <thead><tr><th>Dịch vụ</th><th>Tên khách</th><th>SĐT khách</th><th>Nhân viên</th><th>Số tiền</th><th>Thời điểm</th></tr></thead>
                <tbody>{invoice_history_rows}</tbody>
              </table>
            </section>
            <section id='services' class='admin-section' data-admin-section='services' hidden>
              <h2>Quản lý dịch vụ</h2>
              <form class='form' method='POST' action='/admin/service/add'>
                <label>Tên dịch vụ<input name='name' required></label>
                <label>Mô tả<textarea name='description' rows='2'></textarea></label>
                <label>Thời lượng (phút)<input type='number' name='duration' min='10' max='300' value='60' required></label>
                <label>Giá (VND)<input type='number' step='5000' name='price' value='0' min='0' required></label>
                <label>Ảnh đại diện (URL)<input name='thumbnail' placeholder='https://...'></label>
                <label>Gallery (tối đa 5 URL, cách nhau bởi dấu phẩy)<input name='gallery' placeholder='https://img1, https://img2'></label>
                <button class='btn small' type='submit'>Thêm dịch vụ</button>
              </form>
              <div class='admin-empty-state'>
                <h3>Chỉnh sửa hiển thị ngoài trang chủ</h3>
                <p class='muted'>Danh sách dịch vụ trong admin đã được ẩn để giao diện gọn hơn. Khi đăng nhập bằng admin, bạn sẽ thấy nút <strong>Chỉnh sửa</strong> nằm cạnh <strong>Xem chi tiết</strong> trên từng card dịch vụ ở trang chủ.</p>
                <a class='btn ghost small' href='/'>Ra trang chủ để chỉnh sửa</a>
              </div>
            </section>
            <section id='staff' class='admin-section' data-admin-section='staff' hidden>
              <h2>Tạo tài khoản nhân viên</h2>
              <form class='form' method='POST' action='/admin/staff/create'>
                <label>Tên nhân viên<input type='text' name='name'></label>
                <label>Số điện thoại đăng nhập<input type='tel' name='phone' required></label>
                <label>Mật khẩu tạm thời<input type='text' name='password' required></label>
                <button class='btn small' type='submit'>Tạo tài khoản</button>
              </form>
              <h3>Danh sách nhân viên</h3>
              <table class='table'>
                <thead><tr><th>Tên</th><th>Điện thoại</th></tr></thead>
                <tbody>
                  {"".join(f"<tr class='filter-row'><td>{st['name'] or ''}</td><td>{st.get('phone') or ''}</td></tr>" for st in staff) or "<tr><td colspan='2'>Chưa có nhân viên</td></tr>"}
                </tbody>
              </table>
            </section>
          </div>
        </div>
        <script>
          (function() {{
            const tabLinks = Array.from(document.querySelectorAll('[data-admin-tab]'));
            const sections = Array.from(document.querySelectorAll('[data-admin-section]'));
            const emptyState = document.getElementById('admin-empty-state');
            const searchInput = document.getElementById('admin-search-input');
            const filterRows = Array.from(document.querySelectorAll('.filter-row'));
            function activateTab(tabName, updateHash) {{
              let hasMatch = false;
              sections.forEach(section => {{
                const isActive = section.dataset.adminSection === tabName;
                section.hidden = !isActive;
                if (isActive) hasMatch = true;
              }});
              tabLinks.forEach(link => {{
                link.classList.toggle('active', link.dataset.adminTab === tabName);
              }});
              if (emptyState) emptyState.hidden = hasMatch;
              if (updateHash) {{
                if (hasMatch) {{
                  window.location.hash = tabName;
                }} else {{
                  history.replaceState(null, '', window.location.pathname + window.location.search);
                }}
              }}
            }}
            function doFilter() {{
              const q = (searchInput?.value || '').toLowerCase();
              filterRows.forEach(r => {{
                const text = r.textContent.toLowerCase();
                r.style.display = text.includes(q) ? '' : 'none';
              }});
            }}
            tabLinks.forEach(link => {{
              link.addEventListener('click', (e) => {{
                e.preventDefault();
                activateTab(link.dataset.adminTab || '', true);
              }});
            }});
            searchInput?.addEventListener('input', doFilter);
            const initialTab = (window.location.hash || '').replace('#', '') || 'calendar';
            activateTab(initialTab, false);
            window.addEventListener('hashchange', () => {{
              activateTab((window.location.hash || '').replace('#', ''), false);
            }});
          }})();
        </script>
        """
        self.respond_html(render_page("Admin", body, user))

    def admin_service_edit_page(self, user, parsed):
        if not user or user.get("role") != "admin":
            return self.redirect("/login")
        esc = lambda value: html.escape(str(value or ""), quote=True)
        qs = parse_qs(parsed.query)
        service_id = qs.get("id", [None])[0]
        if not service_id:
            return self.redirect("/admin#services")
        conn = get_conn()
        service = conn.execute(
            "SELECT * FROM services WHERE id=? AND name != ?",
            (service_id, ARCHIVE_SERVICE_NAME),
        ).fetchone()
        conn.close()
        if not service:
            return self.redirect("/admin#services")
        body = f"""
        <section class='service-edit-page'>
          <div class='detail-hero'>
            <div class='thumb large' style="background-image:url('{service_thumbnail_url(service, '640x380')}')"></div>
            <div>
              <p class='pill'>{int(service['duration_minutes'])} phút · {float(service.get('price', 0)):,.0f} VND</p>
              <h1>Chỉnh sửa dịch vụ</h1>
              <p class='muted'>{esc(service['name'])}</p>
              <div class='service-manage-actions'>
                <a class='btn ghost small' href='/service?id={service["id"]}'>Xem chi tiết</a>
                <a class='btn ghost small' href='/admin#services'>Quay lại danh mục dịch vụ</a>
              </div>
            </div>
          </div>
          <form class='form' method='POST' action='/admin/service/update'>
            <input type='hidden' name='id' value='{service["id"]}'>
            <input type='hidden' name='return_to' value='/admin#services'>
            <label>Tên<input name='name' value='{esc(service['name'])}' required></label>
            <label>Mô tả<textarea name='description' rows='4'>{html.escape(str(service.get('description') or ''))}</textarea></label>
            <label>Thời lượng (phút)<input type='number' name='duration' value='{int(service['duration_minutes'])}' min='10' max='300' required></label>
            <label>Giá (VND)<input type='number' step='5000' name='price' value='{float(service.get('price', 0)):.0f}' min='0' required></label>
            <label>Ảnh đại diện (URL)<input name='thumbnail' value='{esc(service.get('thumbnail') or '')}'></label>
            <label>Gallery (tối đa 5 URL, cách nhau bởi dấu phẩy)<input name='gallery' value='{esc(service.get('gallery') or '')}'></label>
            <button class='btn small' type='submit'>Lưu thay đổi</button>
          </form>
        </section>
        """
        self.respond_html(render_page("Chỉnh sửa dịch vụ", body, user))

    def staff_page(self, user):
        if not user or user.get("role") != "staff":
            return self.redirect("/login")
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        range_q = qs.get("range", ["30d"])[0]
        start_q = qs.get("start", [None])[0]
        end_q = qs.get("end", [None])[0]
        today = datetime.utcnow().date()
        if start_q and end_q:
            try:
                start_range = datetime.fromisoformat(start_q).date()
                end_range = datetime.fromisoformat(end_q).date()
            except ValueError:
                start_range = today - timedelta(days=30)
                end_range = today
        else:
            days = 30 if range_q == "30d" else 7 if range_q == "7d" else 365
            start_range = today - timedelta(days=days)
            end_range = today
        start_iso = datetime.combine(start_range, datetime.min.time()).isoformat()
        end_iso = datetime.combine(end_range + timedelta(days=1), datetime.min.time()).isoformat()
        conn = get_conn()
        pending = conn.execute(
            """
            SELECT b.*, s.name AS service_name, s.price,
                   COALESCE(b.customer_phone, u.phone, '') AS customer_phone,
                   COALESCE(b.customer_name, u.name, '') AS customer_name
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            JOIN users u ON u.id = b.user_id
            WHERE b.status='pending' AND (b.assigned_staff_id IS NULL OR b.assigned_staff_id=?)
            ORDER BY b.start_at ASC
            LIMIT 200
            """,
            (user["id"],),
        ).fetchall()
        bookings = conn.execute(
            """
            SELECT b.*, s.name AS service_name, s.price,
                   COALESCE(b.customer_phone, u.phone, '') AS customer_phone,
                   COALESCE(b.customer_name, u.name, '') AS customer_name,
                   COALESCE(inv.total_amount, 0) AS invoice_amount
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            JOIN users u ON u.id = b.user_id
            LEFT JOIN (
                SELECT booking_id, SUM(amount) AS total_amount
                FROM invoices
                GROUP BY booking_id
            ) inv ON inv.booking_id = b.id
            WHERE b.assigned_staff_id=? AND b.start_at >= ? AND b.start_at < ?
            ORDER BY b.start_at DESC
            """,
            (user["id"], start_iso, end_iso),
        ).fetchall()
        stats_rows = conn.execute(
            """
            SELECT b.status, COUNT(*) AS c
            FROM bookings b
            WHERE b.assigned_staff_id=? AND b.start_at >= ? AND b.start_at < ?
            GROUP BY b.status
            """,
            (user["id"], start_iso, end_iso),
        ).fetchall()
        revenue_total = conn.execute(
            """
            SELECT COALESCE(SUM(i.amount), 0) AS total
            FROM invoices i
            JOIN bookings b ON b.id = i.booking_id
            WHERE i.staff_id=? AND b.start_at >= ? AND b.start_at < ?
            """,
            (user["id"], start_iso, end_iso),
        ).fetchone()["total"]
        invoices = conn.execute(
            """
            SELECT i.*, b.start_at, s.name AS service_name,
                   COALESCE(b.customer_phone, u.phone, '') AS customer_phone,
                   COALESCE(b.customer_name, u.name, '') AS customer_name
            FROM invoices i
            JOIN bookings b ON b.id = i.booking_id
            JOIN services s ON s.id = b.service_id
            JOIN users u ON u.id = b.user_id
            WHERE i.staff_id = ?
            ORDER BY i.created_at DESC
            LIMIT 200
            """,
            (user["id"],),
        ).fetchall()
        calendar_rows = conn.execute(
            """
            SELECT b.*, s.name AS service_name,
                   COALESCE(b.customer_phone, u.phone, '') AS customer_phone,
                   COALESCE(b.customer_name, u.name, '') AS customer_name
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            JOIN users u ON u.id = b.user_id
            WHERE b.assigned_staff_id=? AND b.status IN ('pending', 'accepted', 'approved', 'rejected', 'completed', 'no-show', 'cancelled')
            ORDER BY b.start_at ASC
            LIMIT 1200
            """,
            (user["id"],),
        ).fetchall()
        notifications = fetch_notifications(user["id"], 10)
        conn.close()
        stats = {r["status"]: r["c"] for r in stats_rows}
        pending_rows = "".join(
            (
                f"<tr><td>{p['service_name']}</td><td>{p['customer_name'] or '-'}</td><td>{p['customer_phone'] or '-'}</td>"
                f"<td>{p['start_at']}</td><td>{p['end_at']}</td><td>"
                f"<form method='POST' action='/staff/accept' class='inline'><input type='hidden' name='id' value='{p['id']}'><button class='btn small' type='submit'>Nhận lịch</button></form>"
                f"<form method='POST' action='/staff/reject' class='inline'><input type='hidden' name='id' value='{p['id']}'><button class='btn ghost small' type='submit'>Từ chối</button></form>"
                "</td></tr>"
            )
            for p in pending
        ) or "<tr><td colspan='6'>Không có yêu cầu chờ</td></tr>"

        active_rows = "".join(
            (
                f"<tr><td>{b['service_name']}</td><td>{b['customer_name'] or '-'}</td><td>{b['customer_phone'] or '-'}</td><td>{b['start_at']}</td><td>{b['end_at']}</td><td>"
                f"<form method='POST' action='/staff/complete' class='inline'><input type='hidden' name='id' value='{b['id']}'><button class='btn small' type='submit'>Hoàn thành</button></form>"
                f"<form method='POST' action='/staff/no_show' class='inline'><input type='hidden' name='id' value='{b['id']}'><button class='btn ghost small' type='submit'>Khách không đến</button></form>"
                "</td></tr>"
            )
            for b in bookings
            if b["status"] in ("accepted", "approved")
        ) or "<tr><td colspan='6'>Không có lịch cần cập nhật</td></tr>"

        invoice_create_rows = "".join(
            (
                f"<tr><td>{b['service_name']}</td><td>{b['customer_phone'] or '-'}</td><td>{b['start_at']}</td><td>{b['price']:,.0f} VND</td><td>"
                + (
                    f"<form class='inline' method='POST' action='/invoice/create'>"
                    f"<input type='hidden' name='booking_id' value='{b['id']}'>"
                    f"<input type='number' step='1000' name='amount' value='{b.get('price',0)}' min='0' class='inline-input'>"
                    f"<button class='btn ghost small' type='submit'>Tạo hoá đơn</button></form>"
                    if b["status"] == "completed" and not b["invoice_amount"]
                    else (f"{b['invoice_amount']:,.0f} VND" if b["invoice_amount"] else "-")
                )
                + "</td></tr>"
            )
            for b in bookings
            if b["status"] in ("completed", "no-show")
        ) or "<tr><td colspan='5'>Chưa có lịch hoàn tất</td></tr>"

        invoice_rows = "".join(
            f"<tr><td>{i['service_name']}</td><td>{i['customer_name'] or '-'}</td><td>{i['customer_phone'] or '-'}</td><td>{i['amount']:,.0f} VND</td><td>{i['created_at']}</td></tr>"
            for i in invoices
        ) or "<tr><td colspan='5'>Chưa có hoá đơn</td></tr>"

        notif_list = "".join(
            f"<li><strong>{n['created_at']}</strong>: {n['message']}</li>"
            for n in notifications
        ) or "<li>Chưa có thông báo</li>"

        calendar_events = [
            build_calendar_event(
                row,
                row.get("customer_name") or row.get("customer_phone") or "Khách đặt lịch",
                row["service_name"],
            )
            for row in calendar_rows
        ]
        staff_calendar_html = render_booking_month_calendar(
            "staff-approved-calendar",
            "Lịch booking của bạn",
            calendar_events,
            empty_day_message="Ngày này bạn chưa có booking nào.",
            empty_month_message="Tháng này bạn chưa có booking nào.",
        )
        body = f"""
        <section>
          <h2>Yêu cầu khách hàng chờ xử lý</h2>
          <table class='table'>
            <thead><tr><th>Dịch vụ</th><th>Tên khách</th><th>SĐT khách</th><th>Bắt đầu</th><th>Kết thúc</th><th>Thao tác</th></tr></thead>
            <tbody>{pending_rows}</tbody>
          </table>
        </section>
        {staff_calendar_html}
        <section>
          <h2>Cập nhật trạng thái thực hiện</h2>
          <table class='table'>
            <thead><tr><th>Dịch vụ</th><th>Tên khách</th><th>SĐT khách</th><th>Bắt đầu</th><th>Kết thúc</th><th>Thao tác</th></tr></thead>
            <tbody>{active_rows}</tbody>
          </table>
        </section>
        <section>
          <h2>Tạo hoá đơn theo lịch đã làm</h2>
          <table class='table'>
            <thead><tr><th>Dịch vụ</th><th>SĐT khách</th><th>Thời gian</th><th>Giá dịch vụ</th><th>Hoá đơn</th></tr></thead>
            <tbody>{invoice_create_rows}</tbody>
          </table>
        </section>
        <section>
          <h2>Báo cáo doanh thu của bạn</h2>
          <form class='form inline-form' method='GET' action='/staff'>
            <label>Khoảng thời gian
              <select name='range'>
                <option value='7d' {'selected' if range_q=='7d' else ''}>7 ngày</option>
                <option value='30d' {'selected' if range_q=='30d' else ''}>30 ngày</option>
                <option value='365d' {'selected' if range_q=='365d' else ''}>1 năm</option>
                <option value='custom' {'selected' if start_q and end_q else ''}>Tùy chọn</option>
              </select>
            </label>
            <label>Từ ngày<input type='date' name='start' value='{start_q or ''}'></label>
            <label>Đến ngày<input type='date' name='end' value='{end_q or ''}'></label>
            <button class='btn small' type='submit'>Lọc</button>
          </form>
          <div class='stats-grid'>
            <div class='stat-card'><p class='muted'>Tổng doanh thu</p><h3>{revenue_total:,.0f} VND</h3></div>
            <div class='stat-card'><p class='muted'>Lịch đã nhận</p><h3>{stats.get('accepted', 0) + stats.get('approved', 0)}</h3></div>
            <div class='stat-card'><p class='muted'>Lịch hoàn thành</p><h3>{stats.get('completed', 0)}</h3></div>
            <div class='stat-card'><p class='muted'>Khách không đến</p><h3>{stats.get('no-show', 0)}</h3></div>
          </div>
          <table class='table'>
            <thead><tr><th>Dịch vụ</th><th>Tên khách</th><th>SĐT khách</th><th>Số tiền</th><th>Thời gian tạo</th></tr></thead>
            <tbody>{invoice_rows}</tbody>
          </table>
        </section>
        <section>
          <h2>Thông báo</h2>
          <ul class='notif-list'>{notif_list}</ul>
        </section>
        """
        self.respond_html(render_page("Lịch nhân viên", body, user))

    # ----- actions -----

    def handle_login(self, data):
        login_id = (data.get("login_id") or "").strip()
        password = data.get("password", "")
        if not login_id or not password:
            return self.respond_html(render_page("Đăng nhập", "<p class='error'>Thiếu thông tin đăng nhập</p>", None), status=400)
        conn = get_conn()
        if login_id == "admin":
            user = conn.execute("SELECT * FROM users WHERE role='admin' LIMIT 1").fetchone()
        else:
            phone = normalize_phone(login_id)
            user = conn.execute(
                "SELECT * FROM users WHERE phone=? AND role IN ('user','staff') LIMIT 1",
                (phone,),
            ).fetchone()
        conn.close()
        if not user or not verify_password(password, user["password_hash"]):
            return self.respond_html(render_page("Đăng nhập", "<p class='error'>Sai ID đăng nhập hoặc mật khẩu</p>", None), status=401)
        sid = secrets.token_hex(24)
        expires = datetime.utcnow() + SESSION_TTL
        conn = get_conn()
        conn.execute(
            "INSERT OR REPLACE INTO sessions (sid, user_id, expires_at) VALUES (?,?,?)",
            (sid, user["id"], expires.isoformat()),
        )
        conn.commit()
        conn.close()
        self.send_response(302)
        set_cookie(self, sid, expires)
        self.send_header("Location", "/")
        self.end_headers()

    def handle_register(self, data):
        name = (data.get("name") or "").strip()
        phone = normalize_phone(data.get("phone", ""))
        password = data.get("password", "")
        if not name or not phone or not password:
            return self.respond_html(render_page("Đăng ký", "<p class='error'>Thiếu họ tên, số điện thoại hoặc mật khẩu</p>", None), status=400)
        if phone == "admin":
            return self.respond_html(render_page("Đăng ký", "<p class='error'>Số điện thoại không hợp lệ</p>", None), status=400)
        conn = get_conn()
        existing = conn.execute(
            "SELECT * FROM users WHERE phone=? AND role IN ('user','staff','admin') LIMIT 1",
            (phone,),
        ).fetchone()
        if existing:
            conn.close()
            return self.respond_html(render_page("Đăng ký", "<p class='error'>Số điện thoại đã tồn tại</p>", None), status=400)
        try:
            pseudo_email = f"user_{phone}_{secrets.token_hex(4)}@ahashine.local"
            conn.execute(
                "INSERT INTO users (email, password_hash, role, name, phone, created_at) VALUES (?,?,?,?,?,?)",
                (pseudo_email, hash_password(password), "user", name, phone, datetime.utcnow().isoformat()),
            )
            new_user_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
            guest_ids = conn.execute(
                "SELECT id FROM users WHERE role='guest' AND phone=?",
                (phone,),
            ).fetchall()
            for guest in guest_ids:
                conn.execute("UPDATE bookings SET user_id=? WHERE user_id=?", (new_user_id, guest["id"]))
            conn.execute("UPDATE bookings SET user_id=? WHERE customer_phone=?", (new_user_id, phone))
            commit_and_backup(conn, "register")
        except sqlite3.IntegrityError:
            conn.close()
            return self.respond_html(render_page("Đăng ký", "<p class='error'>Không thể tạo tài khoản</p>", None), status=400)
        self.send_response(302)
        self.send_header("Location", f"/login?{urlencode({'registered': '1', 'id': phone})}")
        self.end_headers()

    def handle_book(self, user, data):
        if user and user.get("role") == "admin":
            return self.redirect("/admin")
        if user and user.get("role") == "staff":
            return self.redirect("/staff")
        service_id = data.get("service_id")
        start_raw = data.get("start_at")
        note = data.get("note", "").strip()
        guest_name = (data.get("customer_name") or "").strip()
        guest_phone = normalize_phone(data.get("customer_phone", ""))
        if not service_id or not start_raw:
            return self.respond_html(render_page("Đặt lịch", "<p class='error'>Thiếu thông tin đặt lịch</p>", user), status=400)
        try:
            start_dt = datetime.fromisoformat(start_raw)
        except ValueError:
            return self.respond_html(render_page("Đặt lịch", "<p class='error'>Thời gian không hợp lệ</p>", user), status=400)

        conn = get_conn()
        if user:
            customer_name = (user.get("name") or guest_name or "").strip() or "Khách hàng"
            customer_phone = normalize_phone(user.get("phone") or guest_phone)
            user_id = user["id"]
            if not customer_phone:
                conn.close()
                return self.respond_html(
                    render_page("Đặt lịch", "<p class='error'>Tài khoản chưa có số điện thoại. Vui lòng đăng ký lại bằng số điện thoại.</p>", user),
                    status=400,
                )
        else:
            if not guest_name or not guest_phone:
                conn.close()
                return self.respond_html(render_page("Đặt lịch", "<p class='error'>Vui lòng nhập họ tên và số điện thoại</p>", None), status=400)
            customer_name = guest_name
            customer_phone = guest_phone
            existing_account = conn.execute(
                "SELECT * FROM users WHERE phone=? AND role IN ('user','staff','admin') LIMIT 1",
                (customer_phone,),
            ).fetchone()
            if existing_account and existing_account["role"] == "user":
                user_id = existing_account["id"]
                conn.execute("UPDATE users SET name=COALESCE(NULLIF(?, ''), name) WHERE id=?", (customer_name, user_id))
            elif existing_account:
                conn.close()
                return self.respond_html(render_page("Đặt lịch", "<p class='error'>Số điện thoại này không thể dùng để đặt lịch khách hàng.</p>", None), status=400)
            else:
                guest_user = conn.execute(
                    "SELECT * FROM users WHERE role='guest' AND phone=? LIMIT 1",
                    (customer_phone,),
                ).fetchone()
                if guest_user:
                    user_id = guest_user["id"]
                    conn.execute("UPDATE users SET name=? WHERE id=?", (customer_name, user_id))
                else:
                    conn.execute(
                        "INSERT INTO users (email, password_hash, role, name, phone, created_at) VALUES (?,?,?,?,?,?)",
                        (
                            f"guest_{customer_phone}_{secrets.token_hex(4)}@ahashine.local",
                            hash_password(secrets.token_hex(8)),
                            "guest",
                            customer_name,
                            customer_phone,
                            datetime.utcnow().isoformat(),
                        ),
                    )
                    user_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        service = conn.execute(
            "SELECT * FROM services WHERE id=? AND name != ?",
            (service_id, ARCHIVE_SERVICE_NAME),
        ).fetchone()
        if not service:
            conn.close()
            return self.respond_html(render_page("Đặt lịch", "<p class='error'>Dịch vụ không tồn tại</p>", user), status=404)
        end_dt = start_dt + timedelta(minutes=service["duration_minutes"])

        # Customer can only keep one booking per time slot (including pending)
        user_conflict = conn.execute(
            """
            SELECT 1 FROM bookings
            WHERE customer_phone=? AND status IN ('pending','accepted','approved','completed')
              AND start_at < ? AND ? < end_at
            LIMIT 1
            """,
            (customer_phone, end_dt.isoformat(), start_dt.isoformat()),
        ).fetchone()
        if user_conflict:
            conn.close()
            return self.respond_html(render_page("Đặt lịch", "<p class='error'>Bạn đã có lịch khác trong khung giờ này.</p>", user), status=409)

        conn.execute(
            """
            INSERT INTO bookings (user_id, service_id, start_at, end_at, status, note, customer_name, customer_phone, created_at)
            VALUES (?,?,?,?,?,?,?,?,?)
            """,
            (
                user_id,
                service_id,
                start_dt.isoformat(),
                end_dt.isoformat(),
                "pending",
                note,
                customer_name,
                customer_phone,
                datetime.utcnow().isoformat(),
            ),
        )
        commit_and_backup(conn, "booking")
        if user:
            return self.redirect("/dashboard")
        return self.redirect(f"/?{urlencode({'booked': '1', 'booked_phone': customer_phone})}")

    def handle_logout(self):
        sid = read_cookie(self.headers)
        if sid:
            conn = get_conn()
            conn.execute("DELETE FROM sessions WHERE sid=?", (sid,))
            conn.commit()
            conn.close()
        self.send_response(302)
        clear_cookie(self)
        self.send_header("Location", "/")
        self.end_headers()

    def handle_cancel(self, user, data):
        if not user:
            return self.redirect("/login")
        booking_id = data.get("id")
        if not booking_id:
            return self.redirect("/dashboard")
        conn = get_conn()
        user_phone = normalize_phone(user.get("phone") or "")
        booking = conn.execute(
            "SELECT * FROM bookings WHERE id=? AND (user_id=? OR customer_phone=?)",
            (booking_id, user["id"], user_phone),
        ).fetchone()
        if not booking:
            conn.close()
            return self.redirect("/dashboard")
        if booking["status"] not in ("pending", "accepted", "approved"):
            conn.close()
            return self.redirect("/dashboard")
        conn.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,))
        commit_and_backup(conn, "booking_cancel")
        if booking.get("assigned_staff_id"):
            add_notification(int(booking["assigned_staff_id"]), f"Khách đã hủy lịch lúc {booking['start_at']}.")
        return self.redirect("/dashboard")

    def handle_admin_booking_status(self, user, data):
        wants_json = self.request_wants_json()
        if not user or user.get("role") != "admin":
            if wants_json:
                return self.respond_json({"ok": False, "message": "Bạn cần đăng nhập admin để thao tác."}, status=403)
            return self.redirect("/login")
        booking_id = (data.get("id") or "").strip()
        target_status = normalize_booking_status((data.get("status") or "").strip())
        return_to = (data.get("return_to") or "/admin#calendar").strip()
        if not return_to.startswith("/"):
            return_to = "/admin#calendar"
        if not booking_id.isdigit() or target_status not in CALENDAR_STATUS_META:
            if wants_json:
                return self.respond_json({"ok": False, "message": "Thiếu dữ liệu đổi trạng thái."}, status=400)
            return self.redirect(return_to)
        conn = get_conn()
        booking = conn.execute(
            """
            SELECT b.*, s.name AS service_name
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            WHERE b.id=?
            """,
            (int(booking_id),),
        ).fetchone()
        if not booking:
            conn.close()
            if wants_json:
                return self.respond_json({"ok": False, "message": "Không tìm thấy booking cần cập nhật."}, status=404)
            return self.redirect(return_to)
        if not can_transition_booking_status(booking["status"], target_status):
            conn.close()
            if wants_json:
                return self.respond_json({"ok": False, "message": "Không thể chuyển booking theo thứ tự trạng thái này."}, status=409)
            return self.redirect(return_to)
        conn.execute("UPDATE bookings SET status=? WHERE id=?", (target_status, booking["id"]))
        conn.commit()
        refreshed_booking = fetch_booking_calendar_row(conn, booking["id"]) if wants_json else None
        conn.close()
        backup_db("booking_admin_status")
        message = (
            f"Lịch {booking['service_name']} lúc {booking['start_at']} đã được cập nhật thành "
            f"{CALENDAR_STATUS_META[target_status]['label'].lower()}."
        )
        add_notification(
            booking["user_id"],
            message,
        )
        if wants_json:
            return self.respond_json(
                {
                    "ok": True,
                    "message": message,
                    "event": build_admin_calendar_event(refreshed_booking or booking),
                }
            )
        return self.redirect(return_to)

    def handle_admin_booking_assign(self, user, data):
        wants_json = self.request_wants_json()
        if not user or user.get("role") != "admin":
            if wants_json:
                return self.respond_json({"ok": False, "message": "Bạn cần đăng nhập admin để thao tác."}, status=403)
            return self.redirect("/login")
        booking_id = (data.get("id") or "").strip()
        staff_id = (data.get("staff_id") or "").strip()
        return_to = (data.get("return_to") or "/admin#calendar").strip()
        if not return_to.startswith("/"):
            return_to = "/admin#calendar"
        if not booking_id.isdigit() or not staff_id.isdigit():
            if wants_json:
                return self.respond_json({"ok": False, "message": "Thiếu dữ liệu gán nhân viên."}, status=400)
            return self.redirect(return_to)
        conn = get_conn()
        booking = conn.execute(
            """
            SELECT b.*, s.name AS service_name
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            WHERE b.id=?
            """,
            (int(booking_id),),
        ).fetchone()
        if not booking:
            conn.close()
            if wants_json:
                return self.respond_json({"ok": False, "message": "Không tìm thấy booking cần gán nhân viên."}, status=404)
            return self.redirect(return_to)
        normalized_status = normalize_booking_status(booking["status"])
        if normalized_status not in ("pending", "accepted"):
            conn.close()
            if wants_json:
                return self.respond_json({"ok": False, "message": "Chỉ được gán nhân viên khi booking đang ở trạng thái đặt lịch hoặc duyệt."}, status=409)
            return self.redirect(return_to)
        staff = conn.execute(
            "SELECT id, name, phone FROM users WHERE id=? AND role='staff' LIMIT 1",
            (int(staff_id),),
        ).fetchone()
        if not staff:
            conn.close()
            if wants_json:
                return self.respond_json({"ok": False, "message": "Nhân viên được chọn không tồn tại."}, status=404)
            return self.redirect(return_to)
        previous_staff_id = booking.get("assigned_staff_id")
        if previous_staff_id and int(previous_staff_id) == int(staff["id"]):
            current_booking = fetch_booking_calendar_row(conn, booking["id"]) if wants_json else None
            conn.close()
            if wants_json:
                return self.respond_json(
                    {
                        "ok": True,
                        "message": "Booking đã đang được gán cho nhân viên này.",
                        "event": build_admin_calendar_event(current_booking or booking),
                    }
                )
            return self.redirect(return_to)
        if normalized_status == "accepted":
            conflict = conn.execute(
                """
                SELECT 1 FROM bookings
                WHERE assigned_staff_id=? AND status IN ('accepted','approved','completed')
                  AND id != ?
                  AND start_at < ? AND ? < end_at
                LIMIT 1
                """,
                (staff["id"], booking["id"], booking["end_at"], booking["start_at"]),
            ).fetchone()
            if conflict:
                conn.close()
                if wants_json:
                    return self.respond_json({"ok": False, "message": "Nhân viên này đang bị trùng lịch đã duyệt."}, status=409)
                return self.respond_html(
                    render_page("Admin", "<p class='error'>Nhân viên này đang bị trùng lịch đã duyệt.</p>", user),
                    status=409,
                )
        conn.execute("UPDATE bookings SET assigned_staff_id=? WHERE id=?", (staff["id"], booking["id"]))
        conn.commit()
        refreshed_booking = fetch_booking_calendar_row(conn, booking["id"]) if wants_json else None
        conn.close()
        backup_db("booking_admin_assign")
        staff_label = staff.get("name") or staff.get("phone") or f"Nhân viên #{staff['id']}"
        message = f"Lịch {booking['service_name']} lúc {booking['start_at']} đã được gán cho {staff_label}."
        add_notification(
            booking["user_id"],
            message,
        )
        if previous_staff_id and int(previous_staff_id) != int(staff["id"]):
            add_notification(int(previous_staff_id), f"Lịch {booking['service_name']} lúc {booking['start_at']} đã được chuyển cho nhân viên khác.")
        add_notification(int(staff["id"]), f"Bạn được gán lịch {booking['service_name']} lúc {booking['start_at']}.")
        if wants_json:
            return self.respond_json(
                {
                    "ok": True,
                    "message": message,
                    "event": build_admin_calendar_event(refreshed_booking or booking),
                }
            )
        return self.redirect(return_to)

    def handle_staff_booking_action(self, user, data, action):
        if not user or user.get("role") != "staff":
            return self.redirect("/login")
        booking_id = (data.get("id") or "").strip()
        if not booking_id.isdigit():
            return self.redirect("/staff")
        conn = get_conn()
        booking = conn.execute(
            """
            SELECT b.*, s.name AS service_name
            FROM bookings b
            JOIN services s ON s.id = b.service_id
            WHERE b.id=?
            """,
            (int(booking_id),),
        ).fetchone()
        if not booking:
            conn.close()
            return self.redirect("/staff")
        current_status = "accepted" if booking["status"] == "approved" else booking["status"]

        if action in ("accepted", "rejected"):
            if not can_transition_booking_status(current_status, action):
                conn.close()
                return self.redirect("/staff")
            if booking.get("assigned_staff_id") and booking["assigned_staff_id"] != user["id"]:
                conn.close()
                return self.respond_html(render_page("Nhân viên", "<p class='error'>Lịch này đã được nhân viên khác nhận.</p>", user), status=409)
            if action == "accepted":
                conflict = conn.execute(
                    """
                    SELECT 1 FROM bookings
                    WHERE assigned_staff_id=? AND status IN ('accepted','approved','completed')
                      AND id != ?
                      AND start_at < ? AND ? < end_at
                    LIMIT 1
                    """,
                    (user["id"], booking["id"], booking["end_at"], booking["start_at"]),
                ).fetchone()
                if conflict:
                    conn.close()
                    return self.respond_html(render_page("Nhân viên", "<p class='error'>Lịch này trùng với lịch bạn đã nhận.</p>", user), status=409)
                new_status = "accepted"
                note = "đã được nhân viên nhận"
            else:
                new_status = "rejected"
                note = "đã bị nhân viên từ chối"
            conn.execute(
                "UPDATE bookings SET status=?, assigned_staff_id=? WHERE id=?",
                (new_status, user["id"], booking["id"]),
            )
            commit_and_backup(conn, "booking_staff_action")
            add_notification(booking["user_id"], f"Lịch {booking['service_name']} lúc {booking['start_at']} {note}.")
            return self.redirect("/staff")

        if action in ("completed", "no-show"):
            if booking.get("assigned_staff_id") != user["id"]:
                conn.close()
                return self.redirect("/staff")
            if not can_transition_booking_status(current_status, action):
                conn.close()
                return self.redirect("/staff")
            conn.execute(
                "UPDATE bookings SET status=? WHERE id=?",
                (action, booking["id"]),
            )
            commit_and_backup(conn, "booking_staff_action")
            message = "đã hoàn thành" if action == "completed" else "được đánh dấu khách không đến"
            add_notification(booking["user_id"], f"Lịch {booking['service_name']} lúc {booking['start_at']} {message}.")
            return self.redirect("/staff")

        conn.close()
        return self.redirect("/staff")

    def handle_service_add(self, user, data):
        if not user or user.get("role") != "admin":
            return self.redirect("/login")
        name = data.get("name", "").strip()
        description = data.get("description", "").strip()
        duration = data.get("duration", "").strip()
        price = data.get("price", "0").strip()
        thumbnail = (data.get("thumbnail") or "").strip()
        gallery_raw = (data.get("gallery") or "").strip()
        gallery_json = None
        if gallery_raw:
            parts = [p.strip() for p in gallery_raw.split(",") if p.strip()]
            gallery_json = json.dumps(parts[:5])
        if not name or not duration.isdigit():
            return self.respond_html(render_page("Admin", "<p class='error'>Thiếu tên hoặc thời lượng không hợp lệ</p>", user), status=400)
        conn = get_conn()
        conn.execute(
            "INSERT INTO services (name, description, duration_minutes, price, thumbnail, gallery) VALUES (?,?,?,?,?,?)",
            (name, description, int(duration), float(price or 0), thumbnail or None, gallery_json),
        )
        commit_and_backup(conn, "service_add")
        return self.redirect("/admin#services")

    def handle_service_update(self, user, data):
        if not user or user.get("role") != "admin":
            return self.redirect("/login")
        service_id = data.get("id")
        name = data.get("name", "").strip()
        description = data.get("description", "").strip()
        duration = data.get("duration", "").strip()
        price = data.get("price", "0").strip()
        thumbnail = (data.get("thumbnail") or "").strip()
        gallery_raw = (data.get("gallery") or "").strip()
        gallery_json = None
        if gallery_raw:
            parts = [p.strip() for p in gallery_raw.split(",") if p.strip()]
            gallery_json = json.dumps(parts[:5])
        if not service_id or not name or not duration.isdigit():
            return self.respond_html(render_page("Admin", "<p class='error'>Thiếu thông tin dịch vụ</p>", user), status=400)
        return_to = (data.get("return_to") or "/admin#services").strip()
        if not return_to.startswith("/"):
            return_to = "/admin#services"
        conn = get_conn()
        conn.execute(
            "UPDATE services SET name=?, description=?, duration_minutes=?, price=?, thumbnail=?, gallery=? WHERE id=?",
            (name, description, int(duration), float(price or 0), thumbnail or None, gallery_json, service_id),
        )
        commit_and_backup(conn, "service_update")
        return self.redirect(return_to)

    def handle_staff_create(self, user, data):
        if not user or user.get("role") != "admin":
            return self.redirect("/login")
        name = (data.get("name") or "").strip()
        phone = normalize_phone(data.get("phone") or "")
        password = data.get("password", "")
        can_view_today = 1
        can_invoice = 1
        if not phone or not password:
            return self.respond_html(render_page("Admin", "<p class='error'>Thiếu số điện thoại hoặc mật khẩu</p>", user), status=400)
        if phone == "admin":
            return self.respond_html(render_page("Admin", "<p class='error'>Số điện thoại không hợp lệ</p>", user), status=400)
        conn = get_conn()
        existing = conn.execute("SELECT id FROM users WHERE phone=? LIMIT 1", (phone,)).fetchone()
        if existing:
            conn.close()
            return self.respond_html(render_page("Admin", "<p class='error'>Số điện thoại đã tồn tại</p>", user), status=400)
        try:
            conn.execute(
                """
                INSERT INTO users (
                    email, password_hash, role, name, phone, staff_can_view_today, staff_can_invoice, created_at
                ) VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    f"staff_{phone}_{secrets.token_hex(4)}@ahashine.local",
                    hash_password(password),
                    "staff",
                    name,
                    phone,
                    can_view_today,
                    can_invoice,
                    datetime.utcnow().isoformat(),
                ),
            )
            commit_and_backup(conn, "staff_create")
        except sqlite3.IntegrityError:
            conn.close()
            return self.respond_html(render_page("Admin", "<p class='error'>Số điện thoại đã tồn tại</p>", user), status=400)
        return self.redirect("/admin")

    def handle_invoice_create(self, user, data):
        if not user or user.get("role") != "staff":
            return self.redirect("/login")
        booking_id = data.get("booking_id")
        amount = data.get("amount", "0").strip()
        if not booking_id or not amount.replace(".","",1).isdigit():
            return self.redirect("/staff")
        conn = get_conn()
        booking = conn.execute(
            "SELECT * FROM bookings WHERE id=?",
            (booking_id,),
        ).fetchone()
        if not booking or booking.get("assigned_staff_id") != user["id"]:
            conn.close()
            return self.redirect("/staff")
        normalized = "accepted" if booking["status"] == "approved" else booking["status"]
        if normalized != "completed":
            conn.close()
            return self.redirect("/staff")
        existing = conn.execute(
            "SELECT id FROM invoices WHERE booking_id=? AND staff_id=? LIMIT 1",
            (booking_id, user["id"]),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE invoices SET amount=?, created_at=? WHERE id=?",
                (float(amount), datetime.utcnow().isoformat(), existing["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO invoices (booking_id, staff_id, amount, created_at) VALUES (?,?,?,?)",
                (booking_id, user["id"], float(amount), datetime.utcnow().isoformat()),
            )
        commit_and_backup(conn, "invoice")
        add_notification(booking["user_id"], f"Hoá đơn cho lịch lúc {booking['start_at']} đã được cập nhật.")
        return self.redirect("/staff")

    # ----- utils -----

    def respond_html(self, body: bytes, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def respond_json(self, payload, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def redirect(self, location: str):
        self.send_response(302)
        self.send_header("Location", location)
        self.end_headers()

    def request_wants_json(self):
        accept = self.headers.get("Accept", "")
        requested_with = self.headers.get("X-Requested-With", "")
        return "application/json" in accept or requested_with.lower() == "xmlhttprequest"

    def current_user(self):
        sid = read_cookie(self.headers)
        if not sid:
            return None
        conn = get_conn()
        session = conn.execute(
            "SELECT * FROM sessions WHERE sid=?",
            (sid,),
        ).fetchone()
        if not session:
            conn.close()
            return None
        if datetime.fromisoformat(session["expires_at"]) < datetime.utcnow():
            conn.execute("DELETE FROM sessions WHERE sid=?", (sid,))
            conn.commit()
            conn.close()
            return None
        user = conn.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
        conn.close()
        return user

    def serve_static(self, path):
        file_path = BASE_DIR / path.lstrip("/")
        if not file_path.exists():
            self.send_response(404)
            self.end_headers()
            return
        mime = "text/plain"
        if str(file_path).endswith(".css"):
            mime = "text/css"
        elif str(file_path).endswith(".js"):
            mime = "application/javascript"
        elif str(file_path).endswith(".png"):
            mime = "image/png"
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run():
    init_db()
    port = int(os.environ.get("PORT", 8000))
    server = HTTPServer(("0.0.0.0", port), App)
    print(f"Server chạy tại http://localhost:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
