# Parking Reservation System

A full-stack parking reservation app built with **Flask, Vue 2 and SQLite**. Drivers can book a spot by location and time. Administrators can manage lots and track occupancy, bookings and revenue.

[Quick start](#quick-start) ? [Try a booking](#try-a-booking) ? [Architecture](#architecture) ? [Tests](#tests) ? [Configuration](#configuration)

## Features

| Drivers | Administrators |
| --- | --- |
| Search by country, city and address | Create parking lots and adjust capacity and hourly rates |
| Reserve a spot, check in and release it | Review current bookings and parking history |
| Top up a simulated wallet and review charges | Track revenue by month and location |
| View spending and booking charts | Review customer activity and wallet transactions |

**How double booking is prevented**

The server checks for overlapping reservations inside a SQLite write transaction. If two drivers request the same spot for overlapping times, the second request sees the first reservation and is rejected before any wallet charge.

## Quick start

Use **Python 3.13** from the project root. The browser needs internet access to load Vue, Vue Router, Bootstrap and Chart.js. Redis and SMTP are optional.

### 1. Create a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS or Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies and create the administrator

Replace the example address with your own. The command prompts for a password of at least 12 characters. Run it once per new database.

```sh
python -m pip install -r requirements.txt
python -m flask --app app create-admin admin@example.com
```

### 3. Start the server

```sh
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). For subsequent sessions, activate the environment and run `python app.py`.

## Try a booking

A new database includes **29 spots across 8 lots** in Mumbai, Delhi, New York and San Francisco.

1. Register a separate driver account and sign in.
2. Add 500 to the demo wallet using fictional bank details. No money changes hands.
3. Choose **India ? Mumbai ? Gateway Road**. Select an available spot and book two hours at a future time.
4. Check your transaction history. At the default hourly rate of 50, the booking costs 100 and leaves a balance of 400.
5. During the reserved period, open parking history to check in and release the spot. Sign in as the administrator to review the booking.

## Architecture

```mermaid
flowchart LR
    UI[Vue 2 + Bootstrap] -->|JSON over HTTP| API[Flask API]
    API -->|SQLAlchemy| DB[(SQLite)]
    subgraph Optional email jobs
        Beat[Celery Beat] --> Redis --> Worker[Celery worker]
        Worker -->|Reminders and PDF reports| SMTP[Mail server]
    end
    Worker --> DB
```

| Source | Responsibility |
| --- | --- |
| [app.py](app.py) | Flask setup, sample lots and administrator creation |
| [backend/routes.py](backend/routes.py) | Authentication, reservations, payments and analytics |
| [backend/models.py](backend/models.py) | Database models and relationships |
| [frontend/pages](frontend/pages) | Driver and administrator screens |
| [backend/app_celery](backend/app_celery) | Scheduled reminders and monthly reports |
| [test_app.py](test_app.py) | Integration tests |

## Tests

```sh
python -m unittest -v
```

The suite uses a temporary SQLite database and mocks outgoing mail. It checks concurrent reservations, penalties, wallet validation, profile access, dashboard permissions, lot management, frontend assets and scheduled jobs. PDF generation is tested when `wkhtmltopdf` is on the system path.

[GitHub Actions](.github/workflows/tests.yml) runs the suite on pushes and pull requests.

## Configuration

The first run creates sample parking lots, a fresh database at `instance/parking.sqlite3` and random local secrets. Keep the instance directory private and back it up as a unit. An existing legacy database is left untouched. Changing the password salt can invalidate logins.

Optional environment variables are read at startup. Set them in the environment of every process.

| Variable | Purpose |
| --- | --- |
| DATABASE_URL | SQLite connection URL. Booking write serialization is tested with SQLite. |
| SECRET_KEY, SECURITY_PASSWORD_SALT | Stable private values to override generated local secrets |
| MAIL_USERNAME, MAIL_PASSWORD | SMTP credentials. Sending stays disabled unless both are provided. |
| MAIL_SERVER, MAIL_PORT | Defaults to smtp.gmail.com on port 587 with STARTTLS |
| CELERY_BROKER_URL | Defaults to redis://localhost:6379/0 |

### Optional scheduled email

Start Redis and install wkhtmltopdf on PATH for PDF reports. Run each command in its own activated terminal with the same environment. Run only one beat scheduler. Configure mail only with consenting test recipients.

```sh
python -m celery -A backend.app_celery:celery_app worker --pool=solo --loglevel=info
python -m celery -A backend.app_celery:celery_app beat --loglevel=info
```

The scheduler checks parking reminders every minute, sends daily reminders at noon in Asia/Kolkata and generates reports on the first of the month for the previous UTC calendar month.

## Demo scope

Use fictional driver and payment details. The wallet simulates transactions. Browser tokens are stored in local storage. Before public hosting, add session expiry and revocation, rate limiting, HTTPS and a production web server.

Keep `instance/`, SMTP credentials, personal reports and scheduler files private. The included [.gitignore](.gitignore) excludes local runtime data.

### Prevent accidental commits

Run `git config --local core.hooksPath .githooks` once per clone to enable the included pre-commit check. If you already use custom Git hooks, call `python scripts/check_privacy.py` from your existing pre-commit hook instead.

The check inspects staged files for ignored paths, SQLite and PDF headers, and common mail password assignments. GitHub Actions runs the same check after a push. Review staged changes before publishing because pattern checks cannot detect every secret.
