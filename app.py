"""CHSS Medicine Lookup System (local/internal Flask app)

Features:
- Fast case-insensitive partial search with autocomplete (no external services)
- Central SQLite database shared by all users
- Manage medicines (add/edit/delete) + import from Excel + export to Excel/PDF

Project structure:
- app.py
- templates/
- static/css/
- static/js/
- database/
- uploads/
"""

from __future__ import annotations

import io
import os
import re
from datetime import datetime
from typing import List, Optional, Tuple

from flask import Flask, jsonify, render_template, request, send_file

from flask_sqlalchemy import SQLAlchemy
import pandas as pd

# ReportLab for PDF export
from reportlab.lib.pagesizes import letter

from reportlab.pdfgen import canvas


APP_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(APP_DIR, "database", "chss_medicines.sqlite")
UPLOAD_DIR = os.path.join(APP_DIR, "uploads")

os.makedirs(os.path.join(APP_DIR, "database"), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)


app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + DB_PATH.replace("\\", "/")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Lightweight SQLAlchemy usage
db = SQLAlchemy(app)


class Medicine(db.Model):
    __tablename__ = "medicines"

    medicine_id = db.Column(db.Integer, primary_key=True)
    medicine_name = db.Column(db.String(255), unique=True, nullable=False, index=True)
    category = db.Column(db.String(20), nullable=False)

    def to_dict(self):
        return {
            "medicine_id": self.medicine_id,
            "medicine_name": self.medicine_name,
            "category": self.category,
        }


VALID_CATEGORIES = {"Admissible", "Inadmissible"}


def normalize_name(s: str) -> str:
    """Normalize user input for matching/validation."""
    return (s or "").strip()


def validate_category(category: str) -> str:
    category = normalize_name(category)
    if category not in VALID_CATEGORIES:
        raise ValueError("Invalid category")
    return category


def alphabetic_medicine_name_sort_key(name: str) -> str:
    # SQLite collation is fine; this keeps ordering consistent for exports.
    return (name or "").lower()


def get_medicines(q: Optional[str] = None, limit: int = 20) -> List[Medicine]:
    """Return medicines for autocomplete/search.

    Requirements:
    - case insensitive
    - ignore leading/trailing spaces
    - match partial words

    Implementation:
    - normalize q
    - query where medicine_name LIKE %q%
    - SQLite LIKE is case-insensitive for ASCII by default.
    """
    if not q:
        return (
            Medicine.query.order_by(Medicine.medicine_name.asc()).limit(limit).all()
        )

    qn = normalize_name(q)
    if not qn:
        return []

    # Partial match
    like_pattern = f"%{qn}%"
    # Using ilike for explicit case-insensitive behavior.
    return (
        Medicine.query.filter(Medicine.medicine_name.ilike(like_pattern))
        .order_by(Medicine.medicine_name.asc())
        .limit(limit)
        .all()
    )


def get_medicine_by_name_case_insensitive(name: str) -> Optional[Medicine]:
    n = normalize_name(name)
    if not n:
        return None
    return Medicine.query.filter(Medicine.medicine_name.ilike(n)).first()


# Flask 3 removed before_first_request; ensure DB schema exists on startup.
with app.app_context():
    db.create_all()

# Optional: auto-import from the provided sample Excel if DB is empty.
# This keeps the system usable immediately after first run.
_SAMPLE_EXCEL = os.path.join(APP_DIR, "CHSS_Medicine_Database.xlsx")
with app.app_context():
    try:
        existing_count = db.session.query(db.func.count(Medicine.medicine_id)).scalar() or 0
        if existing_count == 0 and os.path.exists(_SAMPLE_EXCEL):
            rows = read_excel_medicines(_SAMPLE_EXCEL)
            dedup = {}
            for name, cat in rows:
                dedup[name.strip().lower()] = (name.strip(), cat)
            for _, (name, cat) in dedup.items():
                existing = Medicine.query.filter(Medicine.medicine_name.ilike(name)).first()
                if existing:
                    existing.category = cat
                else:
                    db.session.add(Medicine(medicine_name=name, category=cat))
            db.session.commit()
    except Exception:
        # Do not block startup if sample import fails.
        pass




@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")


@app.route("/search", methods=["GET"])
def search():
    q = request.args.get("q", "")
    med = get_medicine_by_name_case_insensitive(q)
    if not med:
        return render_template("result.html", found=False, medicine=None)
    return render_template("result.html", found=True, medicine=med)


@app.route("/manage", methods=["GET"])
def manage():
    return render_template("manage.html")


# ---------- API: Stats + Autocomplete + Manage ----------

@app.route("/api/stats", methods=["GET"])
def api_stats():
    total = db.session.query(db.func.count(Medicine.medicine_id)).scalar() or 0
    admissible = (
        db.session.query(db.func.count(Medicine.medicine_id))
        .filter(Medicine.category == "Admissible")
        .scalar()
        or 0
    )
    inadmissible = total - admissible

    return jsonify({
        "total": total,
        "admissible": admissible,
        "inadmissible": inadmissible,
    })


@app.route("/api/autocomplete", methods=["GET"])
def api_autocomplete():
    q = request.args.get("q", "")
    items = get_medicines(q=q, limit=12)

    # Return medicine_name + category
    return jsonify([
        {"medicine_name": m.medicine_name, "category": m.category} for m in items
    ])


@app.route("/api/medicines", methods=["GET"])
def api_list_medicines():
    q = request.args.get("q", "")
    if q and normalize_name(q):
        items = get_medicines(q=q, limit=2000)
    else:
        items = Medicine.query.order_by(Medicine.medicine_name.asc()).limit(2000).all()

    return jsonify([m.to_dict() for m in items])


@app.route("/api/medicines/save", methods=["POST"])
def api_save_medicine():
    data = request.get_json(force=True, silent=True) or {}

    medicine_id = data.get("medicine_id")
    medicine_name = normalize_name(data.get("medicine_name", ""))
    category = data.get("category", "")

    if not medicine_name:
        return jsonify({"error": "Medicine Name cannot be empty."}), 400

    try:
        category = validate_category(category)
    except ValueError:
        return jsonify({"error": "Invalid category."}), 400

    # Duplicate name validation (case-insensitive)
    existing = Medicine.query.filter(Medicine.medicine_name.ilike(medicine_name)).first()
    if existing and (medicine_id is None or int(medicine_id) != existing.medicine_id):
        return jsonify({"error": "Medicine name already exists."}), 400

    if medicine_id:
        med = Medicine.query.get(int(medicine_id))
        if not med:
            return jsonify({"error": "Medicine not found."}), 404
        med.medicine_name = medicine_name
        med.category = category
        db.session.commit()
        return jsonify({"message": "Medicine updated."})

    med = Medicine(medicine_name=medicine_name, category=category)
    db.session.add(med)
    db.session.commit()
    return jsonify({"message": "Medicine added."})


@app.route("/api/medicines/delete", methods=["POST"])
def api_delete_medicine():
    data = request.get_json(force=True, silent=True) or {}
    medicine_id = data.get("medicine_id")
    if medicine_id is None:
        return jsonify({"error": "medicine_id is required."}), 400

    med = Medicine.query.get(int(medicine_id))
    if not med:
        return jsonify({"error": "Medicine not found."}), 404

    db.session.delete(med)
    db.session.commit()
    return jsonify({"message": "Medicine deleted."})


# ---------- Import/Export ----------

def read_excel_medicines(excel_path: str) -> List[Tuple[str, str]]:
    """Read an uploaded Excel and return (name, category) rows.

    Rules:
    - Insert new medicines
    - Update existing medicines
    - Prevent duplicates
    - Ignore blank rows

    Assumes columns named like: Medicine Name / Name and Category.
    """
    df = pd.read_excel(excel_path)
    if df is None or df.empty:
        return []

    # Attempt to locate columns
    cols_lower = {c.lower().strip(): c for c in df.columns}

    name_col = None
    for key in ["medicine name", "medicine", "name", "medicine_name"]:
        if key in cols_lower:
            name_col = cols_lower[key]
            break

    cat_col = None
    for key in ["category", "cat"]:
        if key in cols_lower:
            cat_col = cols_lower[key]
            break

    if not name_col or not cat_col:
        raise ValueError("Excel must contain columns for Medicine Name and Category.")

    rows: List[Tuple[str, str]] = []
    for _, r in df.iterrows():
        raw_name = r.get(name_col)
        raw_cat = r.get(cat_col)
        name = normalize_name(str(raw_name)) if pd.notna(raw_name) else ""
        cat = normalize_name(str(raw_cat)) if pd.notna(raw_cat) else ""
        if not name:
            continue
        # Only accept valid categories
        if cat not in VALID_CATEGORIES:
            continue
        rows.append((name, cat))

    return rows


@app.route("/api/import", methods=["POST"])
def api_import():
    if "file" not in request.files:
        return jsonify({"error": "Missing file."}), 400

    f = request.files["file"]
    if not f or f.filename == "":
        return jsonify({"error": "Missing file."}), 400

    filename = f.filename
    if not filename.lower().endswith(".xlsx"):
        return jsonify({"error": "Only .xlsx files are supported."}), 400

    # Save upload locally
    stamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    saved_path = os.path.join(UPLOAD_DIR, f"import_{stamp}.xlsx")
    f.save(saved_path)

    try:
        rows = read_excel_medicines(saved_path)
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    finally:
        # Keep file for debugging? Requirement doesn't mention; remove.
        try:
            os.remove(saved_path)
        except OSError:
            pass

    inserted = 0
    updated = 0

    # Deduplicate within file by lowercased name keeping last
    dedup = {}
    for name, cat in rows:
        dedup[name.strip().lower()] = (name.strip(), cat)

    for _, (name, cat) in dedup.items():
        existing = Medicine.query.filter(Medicine.medicine_name.ilike(name)).first()
        if existing:
            existing.category = cat
            updated += 1
        else:
            db.session.add(Medicine(medicine_name=name, category=cat))
            inserted += 1

    db.session.commit()

    return jsonify({"message": f"Import completed. Inserted {inserted}, updated {updated}."})


def export_dataframe_to_excel(df: pd.DataFrame) -> bytes:
    bio = io.BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Medicines")
    bio.seek(0)
    return bio.read()


def export_to_pdf_bytes(df: pd.DataFrame) -> bytes:
    bio = io.BytesIO()

    # Use a built-in font (no external font files) for portability.
    # Draw simple table.
    c = canvas.Canvas(bio, pagesize=letter)
    width, height = letter

    x_margin = 40
    y = height - 50

    # Headers
    c.setFont("Helvetica-Bold", 12)
    c.drawString(x_margin, y, "Medicine Name")
    c.drawString(x_margin + 320, y, "Category")
    y -= 18

    c.setFont("Helvetica", 10)

    for _, row in df.iterrows():
        if y < 50:
            c.showPage()
            y = height - 50
            c.setFont("Helvetica", 10)

        name = str(row["medicine_name"])
        cat = str(row["category"])

        c.drawString(x_margin, y, name[:58])
        c.drawString(x_margin + 320, y, cat)
        y -= 14

    c.save()
    bio.seek(0)
    return bio.read()


@app.route("/api/export/excel", methods=["POST"])
def api_export_excel():
    meds = Medicine.query.order_by(Medicine.medicine_name.asc()).all()
    df = pd.DataFrame([{"medicine_name": m.medicine_name, "category": m.category} for m in meds])
    df = df.sort_values(by="medicine_name", key=lambda s: s.str.lower())

    data = export_dataframe_to_excel(df)
    return send_file(
        io.BytesIO(data),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="CHSS_Medicines.xlsx",
    )


@app.route("/api/export/pdf", methods=["POST"])
def api_export_pdf():
    meds = Medicine.query.order_by(Medicine.medicine_name.asc()).all()
    df = pd.DataFrame([{"medicine_name": m.medicine_name, "category": m.category} for m in meds])
    df = df.sort_values(by="medicine_name", key=lambda s: s.str.lower())

    data = export_to_pdf_bytes(df)
    return send_file(
        io.BytesIO(data),
        mimetype="application/pdf",
        as_attachment=True,
        download_name="CHSS_Medicines.pdf",
    )


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True})


if __name__ == "__main__":
    # Bind to all interfaces for internal network usage
    app.run(host="0.0.0.0", port=5000, debug=True)

