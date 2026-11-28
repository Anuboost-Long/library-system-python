# Library Borrow System

A console-based library system that stores members, items, and loans in CSV
files. It supports member registration, item creation, borrowing, returns, CSV
persistence, and pandas/matplotlib analytics.

## Requirements

- Python 3.10 or later

## Setup

Create a virtual environment:

```bash
python3 -m venv .venv
```

Activate it on macOS or Linux:

```bash
source .venv/bin/activate
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the required packages:

```bash
python -m pip install -r requirements.txt
```

## Run the application

With the virtual environment activated:

```bash
python main.py
```

Without activating it, use the environment directly on macOS/Linux:

```bash
.venv/bin/python main.py
```

## Standalone submission file

`library_borrow_system.py` contains the complete application in one file, with
no imports from the project's local modules. Run it after installing the
requirements:

```bash
python library_borrow_system.py
```

## Run the tests

```bash
python -m unittest discover -s tests -v
```

The suite covers loan rules, member types, CSV validation,
persistence after a restart, and report/chart creation.

## CSV storage

The application stores its data in:

- `data/members.csv`
- `data/items.csv`
- `data/loans.csv`

All three CSV files must be included with the project. If one is missing or
malformed, the application displays an error that identifies the file and row.

`loans.csv` stores the relationships using `member_id` and `item_id` values.
The app validates that those IDs exist and that active loans match item
availability.

## Analytics

Choose **CSV Analytics Report** from the main menu to print grouped pandas
counts for categories, members, most-borrowed items, and loan status. The
matplotlib chart is saved as:

```text
reports/most_borrowed.png
```

## Assessment documentation

- `TESTING.md` — automated and manual test evidence
- `PRESENTATION.md` — 6–7 minute group presentation outline
- `GENAI_USAGE_LOG.md` — individual appendix log template
