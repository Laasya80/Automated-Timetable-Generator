
Timetable Studio — Automated Timetable Generator

A working engineering-college scheduling project using **Python, Flask, HTML, CSS, and MySQL**, matching the supplied project presentation. Small vanilla JavaScript enhancements handle delete confirmations and printing; no frontend framework is required.

## Private accounts on Render

[Deploy on Render](https://dashboard.render.com/blueprint/new?repo=https://github.com/Laasya80/Automated-Timetable-Generator) using the free Flask web service and free PostgreSQL database defined in `render.yaml`. Review both plans before applying the Blueprint. The database expires 30 days after creation. Export timetables before expiry or migrate the database to retain all records.

Open the web service URL and choose **Create your own account**. Each user starts with an empty workspace. Sign in with the same credentials on another device to access saved data. Editing academic records clears only your own generated schedule.

Use a fresh database for this version. Older single-workspace databases need a separate migration to assign records to their owners. The SQLite preview uses a separate file so the previous database stays intact.

## Netlify browser edition

The standalone version in `web/` starts empty and runs entirely in the browser. Connect this repository to Netlify with no build command and publish directory `web`, or drag that folder to Netlify Drop. No backend or environment variables are needed.

Add faculty, classes and sections, rooms, subjects, then teaching allocations. Set unavailable periods if needed and choose **Generate timetable**. Use **Weekly timetable** to filter by class, teacher or room, export CSV or print.

Data stays in local storage for this browser profile and site. Clearing site data deletes the workspace. This edition has no login, shared database or synchronization. The Flask edition below supports administrator access and MySQL.

## Flask edition features

- Registration and sign-in with hashed passwords, private workspaces and CSRF-protected forms.
- Add, edit, and delete faculty, sections, subjects, classrooms, and laboratories.
- Allocate a subject and faculty member to a section with weekly session requirements.
- Block individual faculty availability slots; configure daily and weekly workload limits.
- Generate a complete timetable without overlapping faculty, rooms, or sections.
- Enforce classroom capacity, matching room type, consecutive lab periods, and breaks.
- View by section, faculty, or room; download CSV; print or save as PDF.
- Optional SQLite demo, Docker Compose setup, automated tests, and GitHub Actions with MySQL.

## Fastest local demo (Windows)

Install Python 3.12+ first if `python --version` does not work. Open PowerShell in this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DEMO_SQLITE = '1'
$env:SECRET_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app create-admin
.\.venv\Scripts\waitress-serve.exe --host=127.0.0.1 --port=5000 --call app:create_app
```

Choose a password of at least 10 characters when prompted. Open **http://127.0.0.1:5000**, sign in as `admin`, and click **Generate timetable**. The workspace starts empty. Enter your own faculty, classes/departments, year of study, sections, subjects, rooms, and teaching allocations before generating. The demo stores data in `instance/accounts.db`. It is explicitly a SQLite convenience mode; use the next setup for the required MySQL stack. In a new terminal, set `DEMO_SQLITE` and `SECRET_KEY` again before starting the server, or keep them in an ignored `.env` file.

## MySQL setup (required project stack)

1. Install Python 3.12+ and MySQL 8.0 or 8.4. Create a virtual environment and install `requirements.txt` as above.
2. Create an empty database and a dedicated application user in MySQL. Replace the example password:

```sql
CREATE DATABASE timetable CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'timetable'@'localhost' IDENTIFIED BY 'your-strong-database-password';
GRANT ALL PRIVILEGES ON timetable.* TO 'timetable'@'localhost';
```

3. Copy `.env.example` to `.env`. Set `DB_PASSWORD`, a randomly generated `SECRET_KEY`, and `DEMO_SQLITE=0`. Set host, port, and database name if yours differ. Clear a prior PowerShell demo override with `Remove-Item Env:DEMO_SQLITE -ErrorAction SilentlyContinue`; environment variables override `.env`.
4. Initialize tables, create an administrator, then start the application:

```powershell
.\.venv\Scripts\python.exe -m flask --app app init-db
.\.venv\Scripts\python.exe -m flask --app app create-admin
.\.venv\Scripts\waitress-serve.exe --host=127.0.0.1 --port=5000 --call app:create_app
```

On macOS/Linux use `python3`, `.venv/bin/python`, and `.venv/bin/waitress-serve`. The app connects through SQLAlchemy's `mysql+pymysql` driver. Tables are created by `init-db`; no manual table import is needed. `init-db` does not migrate existing schemas. No academic data is automatically added.

## Run with Docker and MySQL

With Docker Desktop running, copy `.env.example` to `.env` and replace `SECRET_KEY`, `DB_PASSWORD`, and `MYSQL_ROOT_PASSWORD` with unique values:

```sh
docker compose up --build -d
docker compose exec web flask --app app create-admin
```

Open http://127.0.0.1:5000. The database persists in the `mysql_data` volume. Stop with `docker compose down`; this retains the data. The web app is bound to localhost by default. `docker compose logs web` shows startup errors.

## Demo walkthrough

1. Sign in and add your faculty, classes/departments, years, sections, subjects, and rooms.
2. Open **Teaching allocations** and assign teachers, subjects, sections, and weekly sessions.
3. Open **Faculty availability** to block a faculty member's busy period.
4. Click **Generate timetable** on the overview.
5. Switch between **By section**, **By faculty**, and **By room**.
6. Export CSV or choose **Print / PDF** and select Save as PDF in your browser.
7. For a validation demonstration, lower a faculty member's weekly limit below their assigned load and generate again. Restore the limit afterward.

Any academic data change clears the generated timetable inside the same transaction. Generate again after editing. A generation failure does not save a partial result or replace an existing result.

## Scheduling algorithm

The scheduler uses **constraint satisfaction with backtracking**, selecting the allocation with the fewest currently feasible placements. It sorts candidate slots to favor a balanced day, then backtracks when a placement blocks a later requirement.

Hard constraints:

- A section, faculty member, and room each occupy at most one class per period.
- The assigned faculty member is available and within daily and weekly limits.
- The room has enough capacity and matches classroom/laboratory requirements.
- Two-period laboratory sessions stay consecutive without crossing breaks.
- Each allocation appears at most once per day; all requested sessions must fit.

Load distribution is a heuristic, not a guarantee of an optimal timetable. Search is bounded to 10 seconds, and reports an explicit error on timeout or infeasibility. The fixed week is Monday–Friday with six periods per day; time labels and break rules are in `scheduler.py`. Periods are 09:00–10:00, 10:00–11:00, 11:15–12:15, 13:00–14:00, 14:00–15:00, and 15:15–16:15. A session is one period or two consecutive periods. Team teaching, multiple campuses, custom calendars, and automatic rescheduling are not implemented.

## Code structure

```text
app.py                 Flask factory, routes, validation, authentication, CLI
models.py              SQLAlchemy database models
scheduler.py           Pure-Python constraint search
seed.py                Fictional demo academic data
templates/             HTML/Jinja pages
static/                CSS and small JavaScript enhancements
tests/                 Scheduler and application integration tests
docs/PROJECT.md        Architecture and viva explanation
.github/workflows/     SQLite, PostgreSQL and MySQL CI checks
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use an isolated in-memory SQLite database by default. The same application tests run against MySQL in GitHub Actions. For local MySQL testing, set `TEST_DATABASE_URL` to a **dedicated disposable test database**; test teardown drops its application tables. Never use your real application database for this variable.

## Push to GitHub

Create an empty GitHub repository without initializing a README. Open a terminal in this project folder:

```sh
git init -b main
git add .
git commit -m "Build automated timetable generator with Flask and MySQL"
git remote add origin https://github.com/YOUR_USERNAME/timetable-generator.git
git push -u origin main
```

Replace the repository URL with yours. If Git asks for your identity, set your own `git config user.name` and `git config user.email`. Use GitHub's browser credential sign-in, a personal access token, or SSH; account passwords do not authenticate Git pushes. The `.gitignore` excludes `.env`, databases, caches, and virtual environments. Check `git status` before committing. **GitHub Pages cannot run Flask or MySQL**; the repository stores the project, while the application runs locally or on a Python-capable host.

## Deployment scope

This is an academic project for multiple users, each managing one current weekly timetable. Use HTTPS and `COOKIE_SECURE=1` for a hosted deployment; set unique credentials and a stable secret key. A public production deployment also needs sign-in rate limiting, database backups, schema migrations, and concurrency controls for multiple coordinators. The app does not implement those operational features.

## Reference documentation

- [Flask installation and environments](https://flask.palletsprojects.com/en/stable/installation/)
- [SQLAlchemy MySQL/PyMySQL connection documentation](https://docs.sqlalchemy.org/en/20/dialects/mysql.html#module-sqlalchemy.dialects.mysql.pymysql)
