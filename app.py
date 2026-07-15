"""Medicine Admissible/Inadmissible Lookup System

Single-page Flask app for managing admissible/inadmissible medicine lists.
- Search medicines with live autocomplete
- Add, delete, toggle status (admissible ↔ inadmissible)
- Import Excel (Column A = admissible, Column B = inadmissible) — replaces database
- Export current list as Excel in the same format
"""

from __future__ import annotations

import io
import os
from datetime import datetime
from typing import List, Optional, Tuple

from flask import Flask, jsonify, render_template, request, send_file
from flask_sqlalchemy import SQLAlchemy
import pandas as pd

APP_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(APP_DIR, "database", "medicines.sqlite")
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")

os.makedirs(os.path.join(APP_DIR, "database"), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + DB_PATH.replace("\\", "/")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)


class Medicine(db.Model):
    __tablename__ = "medicines"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), unique=True, nullable=False, index=True)
    category = db.Column(db.String(20), nullable=False)  # "Admissible" or "Inadmissible"

    def to_dict(self):
        return {"id": self.id, "name": self.name, "category": self.category}


VALID_CATEGORIES = {"Admissible", "Inadmissible"}


def normalize(s: str) -> str:
    return (s or "").strip()


def read_excel(filepath: str) -> Tuple[List[str], List[str]]:
    """Read Excel where Column A = admissible medicines, Column B = inadmissible medicines.

    Returns (admissible_list, inadmissible_list).
    """
    # Try reading with header row first (Column A = Admissible, Column B = Inadmissible)
    df = pd.read_excel(filepath, header=0)
    if df is None or df.empty:
        # Fallback: read without header
        df = pd.read_excel(filepath, header=None)
        if df is None or df.empty:
            return [], []

    admissible = []
    inadmissible = []

    # Find columns by name or position
    cols = [str(c).strip().lower() for c in df.columns]

    adm_col = None
    inadm_col = None

    # Try to find columns by name
    for i, c in enumerate(cols):
        if "admiss" in c and "in" not in c:
            adm_col = df.columns[i]
        elif "inadmiss" in c:
            inadm_col = df.columns[i]

    # Fallback to first two columns if names not found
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

    return admissible, inadmissible


with app.app_context():
    db.create_all()

    # Auto-import sample Excel if DB is empty
    _SAMPLE = os.path.join(APP_DIR, "CHSS_Medicine_Database.xlsx")
    try:
        count = db.session.query(db.func.count(Medicine.id)).scalar() or 0
        if count == 0 and os.path.exists(_SAMPLE):
            admissible, inadmissible = read_excel(_SAMPLE)
            seen = set()
            for name in admissible:
                key = name.lower()
                if key not in seen:
                    db.session.add(Medicine(name=name, category="Admissible"))
                    seen.add(key)
            for name in inadmissible:
                key = name.lower()
                if key not in seen:
                    db.session.add(Medicine(name=name, category="Inadmissible"))
                    seen.add(key)
            db.session.commit()
    except Exception:
        pass


# ── Pages ────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ── API ──────────────────────────────────────────────────────────────

@app.route("/api/search")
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
def api_all():
    meds = Medicine.query.order_by(Medicine.name.asc()).all()
    return jsonify([m.to_dict() for m in meds])


@app.route("/api/stats")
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
def api_delete():
    data = request.get_json(force=True, silent=True) or {}
    med_id = data.get("id")
    if med_id is None:
        return jsonify({"error": "Medicine ID is required."}), 400

    med = Medicine.query.get(int(med_id))
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    db.session.delete(med)
    db.session.commit()
    return jsonify({"message": f"{med.name} deleted."})


@app.route("/api/toggle", methods=["POST"])
def api_toggle():
    """Toggle a medicine between Admissible ↔ Inadmissible."""
    data = request.get_json(force=True, silent=True) or {}
    med_id = data.get("id")
    if med_id is None:
        return jsonify({"error": "Medicine ID is required."}), 400

    med = Medicine.query.get(int(med_id))
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    med.category = "Inadmissible" if med.category == "Admissible" else "Admissible"
    db.session.commit()
    return jsonify({"message": f"{med.name} changed to {med.category}.", "medicine": med.to_dict()})


@app.route("/api/import", methods=["POST"])
def api_import():
    """Import Excel: Column A = admissible, Column B = inadmissible. Replaces entire database."""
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
        admissible, inadmissible = read_excel(saved)
    except Exception as e:
        return jsonify({"error": f"Failed to read Excel: {e}"}), 400
    finally:
        try:
            os.remove(saved)
        except OSError:
            pass

    # Replace entire database
    Medicine.query.delete()
    seen = set()
    added = 0
    for name in admissible:
        key = name.lower()
        if key not in seen:
            db.session.add(Medicine(name=name, category="Admissible"))
            seen.add(key)
            added += 1
    for name in inadmissible:
        key = name.lower()
        if key not in seen:
            db.session.add(Medicine(name=name, category="Inadmissible"))
            seen.add(key)
            added += 1

    db.session.commit()
    return jsonify({"message": f"Database replaced. {added} medicines imported.", "count": added})


@app.route("/api/export")
def api_export():
    """Export current database as Excel: Column A = admissible, Column B = inadmissible."""
    admissible = (
        Medicine.query.filter(Medicine.category == "Admissible")
        .order_by(Medicine.name.asc())
        .all()
    )
    inadmissible = (
        Medicine.query.filter(Medicine.category == "Inadmissible")
        .order_by(Medicine.name.asc())
        .all()
    )

    max_len = max(len(admissible), len(inadmissible))
    col_a = [m.name for m in admissible] + [""] * (max_len - len(admissible))
    col_b = [m.name for m in inadmissible] + [""] * (max_len - len(inadmissible))

    df = pd.DataFrame({"Admissible": col_a, "Inadmissible": col_b})

    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Medicines")
    bio.seek(0)

    return send_file(
        bio,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="Medicine_List.xlsx",
    )


@app.route("/health")
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
