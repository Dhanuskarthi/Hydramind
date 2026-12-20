# HydraMind Label Review Guide (`ml_models/labels/verification_queue.csv`)

This guide explains how to review `partial` rows in `ml_models/labels/verification_queue.csv` without modifying `events_real.csv` directly.

## 1. Review Steps
1. Open [verification_queue.csv](file:///C:/Users/dhanu/Downloads/mini%20project/hydramind/hydramind/hydramind/ml_models/labels/verification_queue.csv) in Excel, LibreOffice Calc, or VS Code.
2. For each row you want to resolve:
   - Open `source_url` (or the underlying GSI Bhukosh / SDMA incidence report for that `event_id`).
   - Check whether **both** the place (`district` / taluk / village) **and** the exact `date` (`YYYY-MM-DD`) appear in the source.
   - Copy a verbatim `<= 25`-word quote from the source into `evidence_quote` (required if setting `reviewer_decision = yes`).
   - Set `reviewer_decision` to one of:
     - `yes`: place and exact date confirmed with verbatim `evidence_quote`.
     - `partial`: place or year confirmed, but exact `MM-DD` or location is still unconfirmed.
     - `no`: source does not support the event or refers to a different place/date.
   - Optionally add short context in `reviewer_notes`.
   - Leave `reviewer_decision` **blank** for any row you have not reviewed yet.
3. Apply your reviewed decisions safely:
   ```powershell
   .\backend\venv\Scripts\python.exe scripts/apply_reviewed_labels.py
   ```
   This script:
   - Refuses any row where `reviewer_decision == "yes"` and `evidence_quote` is empty.
   - Saves a backup at `ml_models/labels/events_real.backup.csv`.
   - Updates only reviewed rows in `ml_models/labels/events_real.csv` (appending the quote and review date to `evidence_note`).
   - Writes an audit log to `ml_models/labels/ml_labels_changes.csv`.

## 2. Worked Example Row

| Column | Example Value |
|---|---|
| `event_id` | `GSI-NIL-2009-01` |
| `date` | `2009-08-15` |
| `district` | `Nilgiris` |
| `source_url` | `https://bhusanket.gsi.gov.in/...` |
| `evidence_quote` | `"Landslide triggered on 15 August 2009 near Coonoor, Nilgiris district following heavy monsoon rain."` |
| `reviewer_decision` | `yes` |
| `reviewer_notes` | `Exact date and Nilgiris location verified in GSI report.` |
