# Issue Escalation & SLA Tracker (Django)

A production-style Django full-stack application for managing operational issues, SLAs, and escalation workflows.

## Features

- Authentication (Django auth login/logout)
- Issue lifecycle management (New -> In Progress -> Resolved -> Closed)
- SLA tracking with due dates and overdue highlighting
- Escalation workflow with audit timeline entries
- Team-aware issue ownership with explicit team memberships
- Dashboard filters (status, severity, team, overdue, mine) with pagination
- Admin dashboard for operational control
- Automated tests for model and workflow behavior

## Tech Stack

- Python 3.11
- Django 5.2
- SQLite (default)
- Bootstrap 5 (CDN)

## Run Locally

```bash
python3.11 manage.py migrate
python3.11 manage.py createsuperuser
python3.11 manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Test

```bash
python3.11 manage.py test
```

## Lint

```bash
ruff check .
```

If you want automatic fixes for simple issues:

```bash
ruff check . --fix
```
