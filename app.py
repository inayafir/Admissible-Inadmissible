"""Medicine Admissible/Inadmissible Lookup System

Single-page Flask app with role-based access (Admin / User).
- Admin: full access (search, add, delete, toggle, import, export, manage users)
- User: search only (read-only, no DB changes)

Excel format: multiple sheets named by starting letter (A, B, C...).
Each sheet has Column A = Admissible, Column B = Inadmissible.
"""

from __future__ import annotations

import io
import os
import re
import string
from datetime import datetime
from functools import wraps
from typing import Dict, List, Optional, Tuple

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash
import pandas as pd

APP_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(APP_DIR, "database", "medicines.sqlite")
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")

os.makedirs(os.path.join(APP_DIR, "database"), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.urandom(32)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + DB_PATH.replace("\\", "/")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


# ── Models ───────────────────────────────────────────────────────────

class Medicine(db.Model):
    __tablename__ = "medicines"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), unique=True, nullable=False, index=True)
    category = db.Column(db.String(20), nullable=False)

    def to_dict(self):
        return {"id": self.id, "name": self.name, "category": self.category}


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="user")  # "admin" or "user"

    def to_dict(self):
        return {"id": self.id, "username": self.username, "role": self.role}


VALID_CATEGORIES = {"Admissible", "Inadmissible"}
VALID_SHEET_LETTERS = list(string.ascii_uppercase)  # A-Z


# ── Helpers ──────────────────────────────────────────────────────────

def normalize(s: str) -> str:
    return (s or "").strip()


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        user = db.session.get(User, session["user_id"])
        if not user or user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated


def current_user():
    if "user_id" in session:
        return db.session.get(User, session["user_id"])
    return None


# ── Excel I/O (multi-sheet A-Z) ─────────────────────────────────────

def read_excel_multi_sheet(filepath: str) -> Dict[str, Tuple[List[str], List[str]]]:
    """Read Excel with multiple sheets named by letter (A, B, C...).

    Each sheet has Column A = Admissible, Column B = Inadmissible.
    Returns dict: { "A": ([admissible], [inadmissible]), "B": ..., ... }
    """
    result: Dict[str, Tuple[List[str], List[str]]] = {}
    xls = pd.ExcelFile(filepath)

    for sheet_name in xls.sheet_names:
        # Map sheet name to a letter
        letter = sheet_name.strip().upper()
        if not letter or len(letter) > 2:
            # Try to extract first letter
            letter = sheet_name.strip().upper()[:1] if sheet_name.strip() else None
        if not letter or letter not in VALID_SHEET_LETTERS:
            continue

        df = pd.read_excel(filepath, sheet_name=sheet_name, header=0)
        if df is None or df.empty:
            continue

        admissible: List[str] = []
        inadmissible: List[str] = []

        cols = [str(c).strip().lower() for c in df.columns]

        adm_col = None
        inadm_col = None

        for i, c in enumerate(cols):
            if "admiss" in c and "in" not in c:
                adm_col = df.columns[i]
            elif "inadmiss" in c:
                inadm_col = df.columns[i]

        if adm_col is None and len(df.columns) >= 1:
            adm_col = df.columns[0]
        if inadm_col is None and len(df.columns) >= 2:
            inadm_col = df.columns[1]

        if adm_col is not None:
            for val in df[adm_col]:
                name = normalize(str(val)) if pd.notna(val) else ""
                if name:
                    admissible.append(name)

        if inadm_col is not None:
            for val in df[inadm_col]:
                name = normalize(str(val)) if pd.notna(val) else ""
                if name:
                    inadmissible.append(name)

        if admissible or inadmissible:
            result[letter] = (admissible, inadmissible)

    return result


def write_excel_multi_sheet(medicines: List[Medicine]) -> bytes:
    """Write Excel with multiple sheets A-Z.

    Each sheet has Column A = Admissible, Column B = Inadmissible.
    Medicines are grouped by first letter of name.
    """
    # Group medicines by first letter
    groups: Dict[str, Dict[str, List[str]]] = {}
    for m in medicines:
        first = m.name.upper()[:1] if m.name else None
        if not first or first not in VALID_SHEET_LETTERS:
            first = "OTHER"
        if first not in groups:
            groups[first] = {"Admissible": [], "Inadmissible": []}
        if m.category == "Admissible":
            groups[first]["Admissible"].append(m.name)
        else:
            groups[first]["Inadmissible"].append(m.name)

    # Sort within each group
    for g in groups.values():
        g["Admissible"].sort(key=str.lower)
        g["Inadmissible"].sort(key=str.lower)

    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        for letter in sorted(groups.keys()):
            g = groups[letter]
            max_len = max(len(g["Admissible"]), len(g["Inadmissible"]))
            col_a = g["Admissible"] + [""] * (max_len - len(g["Admissible"]))
            col_b = g["Inadmissible"] + [""] * (max_len - len(g["Inadmissible"]))
            df = pd.DataFrame({"Admissible": col_a, "Inadmissible": col_b})
            # Sheet name max 31 chars, no special chars
            sheet_name = letter[:31]
            df.to_excel(writer, index=False, sheet_name=sheet_name)

    bio.seek(0)
    return bio.read()


# ── DB Init ──────────────────────────────────────────────────────────

with app.app_context():
    db.create_all()

    # Create default admin if no users exist
    user_count = db.session.query(db.func.count(User.id)).scalar() or 0
    if user_count == 0:
        admin = User(
            username="admin",
            password_hash=generate_password_hash("admin123"),
            role="admin",
        )
        db.session.add(admin)
        db.session.commit()

    # Auto-import sample Excel if DB is empty
    _SAMPLE = os.path.join(APP_DIR, "CHSS_Medicine_Database.xlsx")
    try:
        med_count = db.session.query(db.func.count(Medicine.id)).scalar() or 0
        if med_count == 0 and os.path.exists(_SAMPLE):
            sheets = read_excel_multi_sheet(_SAMPLE)
            seen = set()
            for letter, (adm_list, inadm_list) in sheets.items():
                for name in adm_list:
                    key = name.lower()
                    if key not in seen:
                        db.session.add(Medicine(name=name, category="Admissible"))
                        seen.add(key)
                for name in inadm_list:
                    key = name.lower()
                    if key not in seen:
                        db.session.add(Medicine(name=name, category="Inadmissible"))
                        seen.add(key)
            db.session.commit()
    except Exception:
        pass


# ── Auth Routes ──────────────────────────────────────────────────────

@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        username = normalize(request.form.get("username", ""))
        password = request.form.get("password", "")

        user = User.query.filter(User.username.ilike(username)).first()
        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.id
            session["username"] = user.username
            session["role"] = user.role
            return redirect(url_for("index"))

        error = "Invalid username or password."

    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ── Pages ────────────────────────────────────────────────────────────

@app.route("/")
@login_required
def index():
    user = current_user()
    return render_template("index.html", user=user)


# ── API: Auth ────────────────────────────────────────────────────────

@app.route("/api/whoami")
@login_required
def api_whoami():
    user = current_user()
    if not user:
        return jsonify({"error": "Not authenticated"}), 401
    return jsonify(user.to_dict())


# ── API: Medicines ───────────────────────────────────────────────────

@app.route("/api/search")
@login_required
def api_search():
    q = normalize(request.args.get("q", ""))
    if not q:
        return jsonify([])

    like = f"%{q}%"
    meds = (
        Medicine.query.filter(Medicine.name.ilike(like))
        .order_by(Medicine.name.asc())
        .limit(50)
        .all()
    )
    return jsonify([m.to_dict() for m in meds])


@app.route("/api/all")
@login_required
def api_all():
    meds = Medicine.query.order_by(Medicine.name.asc()).all()
    return jsonify([m.to_dict() for m in meds])


@app.route("/api/stats")
@login_required
def api_stats():
    total = db.session.query(db.func.count(Medicine.id)).scalar() or 0
    admissible = (
        db.session.query(db.func.count(Medicine.id))
        .filter(Medicine.category == "Admissible")
        .scalar()
        or 0
    )
    return jsonify({"total": total, "admissible": admissible, "inadmissible": total - admissible})


@app.route("/api/add", methods=["POST"])
@admin_required
def api_add():
    data = request.get_json(force=True, silent=True) or {}
    name = normalize(data.get("name", ""))
    category = normalize(data.get("category", ""))

    if not name:
        return jsonify({"error": "Medicine name is required."}), 400
    if category not in VALID_CATEGORIES:
        return jsonify({"error": "Category must be Admissible or Inadmissible."}), 400

    existing = Medicine.query.filter(Medicine.name.ilike(name)).first()
    if existing:
        return jsonify({"error": f"Medicine already exists as {existing.category}."}), 400

    med = Medicine(name=name, category=category)
    db.session.add(med)
    db.session.commit()
    return jsonify({"message": f"{name} added as {category}.", "medicine": med.to_dict()})


@app.route("/api/delete", methods=["POST"])
@admin_required
def api_delete():
    data = request.get_json(force=True, silent=True) or {}
    med_id = data.get("id")
    if med_id is None:
        return jsonify({"error": "Medicine ID is required."}), 400

    med = db.session.get(Medicine, int(med_id))
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    db.session.delete(med)
    db.session.commit()
    return jsonify({"message": f"{med.name} deleted."})


@app.route("/api/toggle", methods=["POST"])
@admin_required
def api_toggle():
    data = request.get_json(force=True, silent=True) or {}
    med_id = data.get("id")
    if med_id is None:
        return jsonify({"error": "Medicine ID is required."}), 400

    med = db.session.get(Medicine, int(med_id))
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    med.category = "Inadmissible" if med.category == "Admissible" else "Admissible"
    db.session.commit()
    return jsonify({"message": f"{med.name} changed to {med.category}.", "medicine": med.to_dict()})


@app.route("/api/import", methods=["POST"])
@admin_required
def api_import():
    """Import multi-sheet Excel. Each sheet = letter (A, B, C...), Col A = Admissible, Col B = Inadmissible."""
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded."}), 400

    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "No file selected."}), 400

    if not f.filename.lower().endswith((".xlsx", ".xls")):
        return jsonify({"error": "Only Excel files (.xlsx, .xls) are supported."}), 400

    stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    saved = os.path.join(UPLOAD_DIR, f"import_{stamp}.xlsx")
    f.save(saved)

    try:
        sheets = read_excel_multi_sheet(saved)
    except Exception as e:
        return jsonify({"error": f"Failed to read Excel: {e}"}), 400
    finally:
        try:
            os.remove(saved)
        except OSError:
            pass

    if not sheets:
        return jsonify({"error": "No valid sheets found. Sheets must be named A, B, C, etc."}), 400

    # Replace entire database
    Medicine.query.delete()
    seen = set()
    added = 0
    for letter, (adm_list, inadm_list) in sheets.items():
        for name in adm_list:
            key = name.lower()
            if key not in seen:
                db.session.add(Medicine(name=name, category="Admissible"))
                seen.add(key)
                added += 1
        for name in inadm_list:
            key = name.lower()
            if key not in seen:
                db.session.add(Medicine(name=name, category="Inadmissible"))
                seen.add(key)
                added += 1

    db.session.commit()
    return jsonify({"message": f"Database replaced. {added} medicines imported from {len(sheets)} sheets.", "count": added})


@app.route("/api/export")
@login_required
def api_export():
    """Export as multi-sheet Excel: sheets A-Z, each with Col A = Admissible, Col B = Inadmissible."""
    meds = Medicine.query.order_by(Medicine.name.asc()).all()
    data = write_excel_multi_sheet(meds)

    return send_file(
        io.BytesIO(data),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="Medicine_List.xlsx",
    )


# ── API: User Management (admin only) ───────────────────────────────

@app.route("/api/users")
@admin_required
def api_users():
    users = User.query.order_by(User.username.asc()).all()
    return jsonify([u.to_dict() for u in users])


@app.route("/api/users/add", methods=["POST"])
@admin_required
def api_add_user():
    data = request.get_json(force=True, silent=True) or {}
    username = normalize(data.get("username", ""))
    password = data.get("password", "")
    role = normalize(data.get("role", "user"))

    if not username:
        return jsonify({"error": "Username is required."}), 400
    if not password or len(password) < 4:
        return jsonify({"error": "Password must be at least 4 characters."}), 400
    if role not in ("admin", "user"):
        return jsonify({"error": "Role must be admin or user."}), 400

    existing = User.query.filter(User.username.ilike(username)).first()
    if existing:
        return jsonify({"error": f"Username '{username}' already exists."}), 400

    user = User(
        username=username,
        password_hash=generate_password_hash(password),
        role=role,
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": f"User '{username}' created as {role}.", "user": user.to_dict()})


@app.route("/api/users/delete", methods=["POST"])
@admin_required
def api_delete_user():
    data = request.get_json(force=True, silent=True) or {}
    user_id = data.get("id")

    if user_id is None:
        return jsonify({"error": "User ID is required."}), 400

    user = db.session.get(User, int(user_id))
    if not user:
        return jsonify({"error": "User not found."}), 404

    # Prevent deleting yourself
    if user.id == session.get("user_id"):
        return jsonify({"error": "Cannot delete your own account."}), 400

    db.session.delete(user)
    db.session.commit()
    return jsonify({"message": f"User '{user.username}' deleted."})


@app.route("/api/users/change-password", methods=["POST"])
@admin_required
def api_change_password():
    data = request.get_json(force=True, silent=True) or {}
    user_id = data.get("id")
    new_password = data.get("password", "")

    if user_id is None:
        return jsonify({"error": "User ID is required."}), 400
    if not new_password or len(new_password) < 4:
        return jsonify({"error": "Password must be at least 4 characters."}), 400

    user = db.session.get(User, int(user_id))
    if not user:
        return jsonify({"error": "User not found."}), 404

    user.password_hash = generate_password_hash(new_password)
    db.session.commit()
    return jsonify({"message": f"Password updated for '{user.username}'."})


@app.route("/health")
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
