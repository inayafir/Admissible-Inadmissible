# Medicine Admissible / Inadmissible Lookup System

A single-page web application for managing admissible and inadmissible medicine lists. Designed for local deployment by non-technical users.

---

## Features

| Feature | Description |
|---------|-------------|
| **Search** | Type a medicine name and see live results with partial matching (e.g., typing "ken" finds "KENADION", "KENTRUFF LOTION", etc.) |
| **Status Display** | Every search result shows whether the medicine is **Admissible** (green) or **Inadmissible** (red) |
| **Add Medicine** | Add a new medicine to either the Admissible or Inadmissible list |
| **Delete Medicine** | Remove a medicine from the database entirely |
| **Toggle Status** | Swap a medicine between Admissible and Inadmissible with one click |
| **Import Excel** | Upload an Excel file to **replace** the entire database with new data |
| **Download Excel** | Export the current database as an Excel file in the same format |
| **Live Statistics** | Header bar shows total, admissible, and inadmissible counts at all times |
| **Filter List** | The full medicine list can be filtered locally for quick browsing |

---

## Quick Start

### Prerequisites

- Python 3.7 or higher
- pip (Python package manager)

### Installation

1. **Clone the repository:**

   ```bash
   git clone https://github.com/inayafir/Admissible-Inadmissible.git
   cd Admissible-Inadmissible
   ```

2. **Install dependencies:**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application:**

   ```bash
   python app.py
   ```

4. **Open your browser** and go to:

   ```
   http://localhost:5000
   ```

That's it. The application is ready to use.

---

## Excel File Format

When importing or exporting, the Excel file uses this format:

| Column A (Admissible) | Column B (Inadmissible) |
|------------------------|--------------------------|
| Medicine Name 1        | Medicine Name 1          |
| Medicine Name 2        | Medicine Name 2          |
| Medicine Name 3        | Medicine Name 3          |
| ...                    | ...                      |

- **Column A**: List of admissible medicines (one per row)
- **Column B**: List of inadmissible medicines (one per row)
- The first row should contain headers (e.g., "Admissible" and "Inadmissible")
- Blank cells are ignored
- Duplicate names across columns are deduplicated (last occurrence wins)

### Importing

- Click **"Upload Excel"** in the Import section
- Select your `.xlsx` or `.xls` file
- The entire database is **replaced** with the contents of the file
- A success message shows how many medicines were imported

### Exporting

- Click **"Download Excel"** in the Download section
- The file `Medicine_List.xlsx` is downloaded with Column A = Admissible, Column B = Inadmissible

---

## How to Use

### Searching for a Medicine

1. Type a medicine name in the search bar at the top
2. Results appear automatically as you type (live autocomplete)
3. Each result shows the medicine name and its status (Admissible/Inadmissible)
4. From the search results, you can:
   - Click **"Swap"** to change its status
   - Click **"Delete"** to remove it from the database

### Adding a New Medicine

1. Find the **"Add New Medicine"** section
2. Type the medicine name in the text field
3. Select **Admissible** or **Inadmissible** from the dropdown
4. Click **"Add"**
5. A confirmation message appears

### Changing a Medicine's Status (Admissible ↔ Inadmissible)

1. Find the medicine using the search bar or the full list
2. Click the **"Swap"** button next to it
3. The status toggles between Admissible and Inadmissible
4. A confirmation message appears

### Deleting a Medicine

1. Find the medicine using the search bar or the full list
2. Click the **"Delete"** button next to it
3. Confirm the deletion when prompted
4. A confirmation message appears

### Browsing the Full List

1. Scroll down to the **"All Medicines"** section
2. All medicines are listed alphabetically with their status
3. Use the **"Filter list..."** field to narrow down by name
4. Each entry has **Swap** and **Delete** buttons for quick actions

---

## Project Structure

```
Admissible-Inadmissible/
├── app.py                         # Flask application (backend + API)
├── requirements.txt               # Python dependencies
├── CHSS_Medicine_Database.xlsx    # Sample medicine database
├── README.md                      # This file
├── database/
│   └── medicines.sqlite           # SQLite database (auto-created on first run)
├── templates/
│   └── index.html                 # Single-page HTML template
├── static/
│   ├── css/
│   │   └── styles.css             # Application styling
│   └── js/
│       └── app.js                 # Frontend logic (search, add, delete, etc.)
└── uploads/                       # Temporary folder for file uploads (auto-cleaned)
```

---

## Technology Stack

| Component | Technology |
|-----------|------------|
| Backend | Python, Flask 2.3.3 |
| Database | SQLite (via SQLAlchemy) |
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Excel I/O | pandas, openpyxl |

**Total dependencies: 5** (Flask, Flask-SQLAlchemy, SQLAlchemy, pandas, openpyxl)

---

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Serves the single-page application |
| `/api/search?q=...` | GET | Search medicines (partial match, case-insensitive) |
| `/api/all` | GET | Return all medicines sorted alphabetically |
| `/api/stats` | GET | Return counts: total, admissible, inadmissible |
| `/api/add` | POST | Add a new medicine (JSON body: `name`, `category`) |
| `/api/delete` | POST | Delete a medicine (JSON body: `id`) |
| `/api/toggle` | POST | Toggle status (JSON body: `id`) |
| `/api/import` | POST | Import Excel file (multipart form: `file`) |
| `/api/export` | GET | Download current database as Excel |
| `/health` | GET | Health check endpoint |

---

## Configuration

- The application runs on **port 5000** by default
- To change the port, edit the last line of `app.py`:
  ```python
  app.run(host="0.0.0.0", port=5000, debug=True)
  ```
- The database is stored in `database/medicines.sqlite`
- On first run, the sample Excel file (`CHSS_Medicine_Database.xlsx`) is automatically imported if the database is empty

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| "Port already in use" | Change the port in `app.py` or stop the other process |
| "Module not found" | Run `pip install -r requirements.txt` |
| Excel import fails | Ensure the file has Column A = Admissible, Column B = Inadmissible |
| Database is corrupted | Delete `database/medicines.sqlite` and restart the app (re-imports sample data) |
| Search not working | Make sure JavaScript is enabled in your browser |

---

## License

This project is for internal/educational use.
