
# Workload List App (Windows, Portable)

A stand‑alone Windows desktop application that replaces an Excel workload tracker. Runs without local Python or admin rights when packaged (PyInstaller one‑folder build). Modern UI (Windows 11 look), robust validation, atomic sequential code generation per location, and weekly Excel summaries.

## Key Features
- Modern GUI (PySide6 + qfluentwidgets)
- Input fields with dropdowns; add new values on the fly
- Confirm/Save with validation and error dialogs
- Master data in shared SQLite DB (WAL mode for concurrency)
- Atomic, collision‑free code generation per **location** prefix (e.g., PZ‑001, GO‑017)
- Export **All** to Excel and **Weekly** (Sunday–Saturday) summaries
- Logging to rotating files

## Data Model
SQLite tables: `entries`, `locations`, `oems`, `statuses`, `sequences`.

Main fields align with the existing workbook: Code, CAE #, OEM, Program, Task Description, Location, Project Owner, Received Date, Date Closed, Status, Start Date, Due Date, Lead Group, Engineers, Remarks.

## Weekly Window
Weekly summary range is **Sunday–Saturday**. The app opportunistically creates the last completed week file if it’s missing.

## Getting Started (Developer)
```bash
cd workload_list_app
python -m venv .venv && .venv/Scripts/activate  # Windows PowerShell
pip install -r requirements.txt
python main.py
```
First run prompts for the **shared folder**. The app will create `workloads.db` there.

## Packaging (Portable .exe)
```bash
cd workload_list_app
pyinstaller -y build/workload_list_app.spec
# The portable app is in dist/WorkloadApp/
```
Distribute the `WorkloadListApp` folder to users. Launch `WorkloadListApp.exe` without installing Python/admin.

## Project Structure
```
>     workload_app/
>     ├─ app/                # GUI (PySide6/Qt) — windows, dialogs, widgets
>     ├─ domain/             # Core types & validations (UI-agnostic)
>     ├─ infra/              # Infrastructure: DB, config, exports, logging
>     ├─ services/           # Application services (codegen, weekly export)
>     ├─ tests/              # Pytest smoke tests
>     ├─ docs/               # Project docs and QA checklist
>     ├─ build/              # PyInstaller spec (packaging)
>     ├─ main.py             # App entrypoint
>     ├─ requirements.txt    # Dev dependencies
>     ├─ pyproject.toml      # Test/config metadata
>     └─ README.md           # How to run/package (human docs)

```

## Notes
- Concurrency: SQLite WAL + `BEGIN IMMEDIATE` transactions and `UPSERT` on `sequences` help prevent duplicate codes when multiple users save concurrently.
- Do **not** import any sensitive content from legacy sheets.

## Roadmap
- Replace free‑text fields with editable dropdowns bound to `locations/oems/statuses`
- Add edit‑in‑place and filters on the grid
- Enhance weekly scheduling (optional background timer)

## In %APPDATA%\WorkloadListApp\config.json, add a folders section (edit year/paths as needed):
{
  "shared_root": "C:/Users/jlavilla/OneDrive - Lear Corporation/temp_server",
  "weekly_day": "Sunday",
  "export": {
    "all_filename": "All_Workloads.xlsx",
    "weekly_subfolder": "Weekly_Summaries"
  },
  "folders": {
    "source_template": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Z_Common_Folders\\CODE-XXX_YYY",
    "region_roots": {
      "FR": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\France\\2026",
      "S": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Southfield\\2026",
      "IT": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Italy\\2026",
      "GO": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Oberding\\2026",
      "PZ": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Plzen\\2026",
      "PR": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Presov\\2026",
      "CH": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\China\\2026",
      "I": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\India\\2026",
      "TH": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Thailand\\2026",
      "BR": "\\\\PHPET-UNITYDM01\\nasvol1\\feaw\\ecs\\Workloads\\00_SEAT\\Brazil\\2026"
    },
    "sharepoint_file": "\\\\teams.lear.com@SSL\\DavWWWRoot\\sites\\petc_aqms\\FEA\\Shared Documents\\Loadcase Model Checklist.xlsm",
    "overwrite_sp_file": false,
    "require_sp_file": false
  }
}