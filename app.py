import csv
import io
import os
import secrets
import hmac
from datetime import timedelta
from functools import wraps

import click
from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for, Response
from sqlalchemy import URL, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import Engine
from werkzeug.security import check_password_hash, generate_password_hash

from models import db, User, Faculty, Section, Room, Subject, Course, Unavailable, Entry, Schedule
from scheduler import DAYS, PERIODS, generate, SchedulingError

load_dotenv()


@event.listens_for(Engine, "connect")
def sqlite_foreign_keys(connection, _):
    if connection.__class__.__module__.startswith("sqlite3"):
        connection.execute("PRAGMA foreign_keys=ON")


ENTITIES = {
    "faculty": (Faculty, "Faculty", [("name", "Full name", "text"), ("max_daily", "Max periods / day", "number"), ("max_weekly", "Max periods / week", "number")]),
    "sections": (Section, "Classes & sections", [("class_name", "Class / department", "text"), ("year", "Year of study", "year"), ("name", "Section name", "text"), ("size", "Students", "number")]),
    "rooms": (Room, "Classrooms", [("name", "Room name", "text"), ("capacity", "Capacity", "number"), ("kind", "Room type", "room_type")]),
    "subjects": (Subject, "Subjects", [("name", "Subject name", "text"), ("code", "Subject code", "text"), ("room_type", "Room type", "room_type"), ("duration", "Periods / session", "duration")]),
    "allocations": (Course, "Teaching allocations", [("subject_id", "Subject", "subject"), ("section_id", "Section", "section"), ("faculty_id", "Faculty", "faculty"), ("sessions", "Sessions / week", "number")]),
    "availability": (Unavailable, "Faculty availability", [("faculty_id", "Faculty", "faculty"), ("day", "Unavailable day", "day"), ("period", "Unavailable period", "period")]),
}


def create_app(config=None):
    app = Flask(__name__)
    demo = os.getenv("DEMO_SQLITE") == "1"
    secret = os.getenv("SECRET_KEY")
    if not secret and not demo and not (config and config.get("TESTING")):
        raise RuntimeError("Set SECRET_KEY in .env. See .env.example and README.md.")
    uri = os.getenv("DATABASE_URL") or os.getenv("MYSQL_URL") or ("sqlite:///accounts.db" if demo else URL.create(
        "mysql+pymysql", username=os.getenv("DB_USER", "timetable"), password=os.getenv("DB_PASSWORD", ""),
        host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME", "timetable"), query={"charset": "utf8mb4"}))
    if isinstance(uri, str) and uri.startswith("mysql://"):
        uri = uri.replace("mysql://", "mysql+pymysql://", 1)
    if isinstance(uri, str) and uri.startswith(("postgres://", "postgresql://")):
        uri = "postgresql+psycopg://" + uri.split("://", 1)[1]
    app.config.update(SECRET_KEY=secret or secrets.token_hex(32), SQLALCHEMY_DATABASE_URI=uri,
                      SQLALCHEMY_TRACK_MODIFICATIONS=False, SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True},
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE") == "1",
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=8), MAX_CONTENT_LENGTH=65536,
                      DEMO_MODE=demo)
    if config:
        app.config.update(config)
    db.init_app(app)

    def owned(model):
        return select(model).where(model.owner_id == session["user_id"])

    def record(model, item_id):
        item = db.session.scalar(owned(model).where(model.id == item_id))
        if item is None:
            abort(404)
        return item

    def all_rows(model):
        return db.session.scalars(owned(model).order_by(model.id)).all()

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(24)
        return session["csrf"]

    @app.before_request
    def protect_forms():
        if request.method == "POST":
            expected, actual = session.get("csrf", ""), request.form.get("csrf_token", "")
            if not expected or not hmac.compare_digest(expected, actual):
                abort(400, description="Your form expired. Reload the page and try again.")

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        return response

    def login_required(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not session.get("user_id") or db.session.get(User, session["user_id"]) is None:
                session.clear()
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapper

    @app.context_processor
    def context():
        return dict(csrf_token=csrf_token, entities=ENTITIES, days=DAYS, periods=PERIODS, demo_mode=app.config["DEMO_MODE"])

    def invalidate():
        db.session.execute(db.delete(Entry).where(Entry.owner_id == session["user_id"]))
        db.session.execute(db.delete(Schedule).where(Schedule.owner_id == session["user_id"]))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            if not 3 <= len(name) <= 80 or not 10 <= len(password) <= 256:
                flash("Use 3–80 characters for your username and 10–256 for your password.", "error")
            else:
                user = User(username=name, password_hash=generate_password_hash(password))
                db.session.add(user)
                try:
                    db.session.commit()
                except IntegrityError:
                    db.session.rollback()
                    flash("That username is taken. Choose another.", "error")
                else:
                    session.clear()
                    session.update(user_id=user.id, username=user.username)
                    session.permanent = True
                    return redirect(url_for("dashboard"))
        return render_template("login.html", registering=True)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = db.session.scalar(select(User).where(User.username == request.form.get("username", "").strip()))
            if user and check_password_hash(user.password_hash, request.form.get("password", "")):
                session.clear()
                session.update(user_id=user.id, username=user.username)
                session.permanent = True
                return redirect(url_for("dashboard"))
            flash("Incorrect username or password.", "error")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def dashboard():
        courses = all_rows(Course)
        return render_template("dashboard.html", counts={k: db.session.query(v[0]).filter_by(owner_id=session["user_id"]).count() for k, v in ENTITIES.items()},
                               schedule=db.session.scalar(owned(Schedule)), courses=courses,
                               hours=sum(c.sessions * c.subject.duration for c in courses),
                               faculty=all_rows(Faculty), sections=all_rows(Section))

    def choices():
        return {"faculty": [(x.id, x.name) for x in all_rows(Faculty)], "section": [(x.id, x.display_name) for x in all_rows(Section)],
                "subject": [(x.id, f"{x.code} Â· {x.name}") for x in all_rows(Subject)],
                "room_type": [("classroom", "Classroom"), ("lab", "Laboratory")],
                "duration": [(1, "1 period"), (2, "2 consecutive periods")],
                "year": [(i, f"Year {i}") for i in range(1, 7)],
                "day": list(enumerate(DAYS)), "period": [(i, f"P{i+1} Â· {p}") for i, p in enumerate(PERIODS)]}

    def parse_fields(fields):
        result = {}
        limits = {"max_daily": (1, 6), "max_weekly": (1, 30), "size": (1, 1000), "capacity": (1, 1000), "sessions": (1, 5)}
        opts = choices()
        for name, label, kind in fields:
            raw = request.form.get(name, "").strip()
            if not raw:
                raise ValueError(f"{label} is required.")
            if kind == "text":
                if len(raw) > (20 if name == "code" else 100):
                    raise ValueError(f"{label} is too long.")
                result[name] = raw
            elif kind == "number":
                try:
                    value = int(raw)
                except ValueError:
                    raise ValueError(f"{label} must be a whole number.")
                lo, hi = limits[name]
                if not lo <= value <= hi:
                    raise ValueError(f"{label} must be between {lo} and {hi}.")
                result[name] = value
            else:
                valid = {str(key): key for key, _ in opts[kind]}
                if raw not in valid:
                    raise ValueError(f"Choose a valid {label.lower()}.")
                result[name] = valid[raw]
        return result

    @app.route("/manage/<entity>", methods=["GET", "POST"])
    @login_required
    def manage(entity):
        if entity not in ENTITIES:
            abort(404)
        model, title, fields = ENTITIES[entity]
        editing = record(model, request.args.get("edit", type=int)) if request.args.get("edit", type=int) else None
        if request.method == "POST":
            try:
                values = parse_fields(fields)
                raw_id = request.form.get("id")
                item = record(model, int(raw_id)) if raw_id else model(owner_id=session["user_id"])
                if item is None:
                    abort(404)
                for key, value in values.items():
                    setattr(item, key, value)
                db.session.add(item)
                invalidate()
                db.session.commit()
                flash(f"{title} saved. Generate a timetable to apply your changes.", "success")
                return redirect(url_for("manage", entity=entity))
            except ValueError as exc:
                db.session.rollback()
                flash(str(exc), "error")
            except IntegrityError:
                db.session.rollback()
                flash("This record already exists or references missing data. Check names, codes, and allocation combinations.", "error")
        options = choices()
        labels = {kind: {str(k): v for k, v in values} for kind, values in options.items()}
        return render_template("manage.html", entity=entity, title=title, fields=fields,
                               rows=all_rows(model), editing=editing, options=options, labels=labels)

    @app.post("/manage/<entity>/<int:item_id>/delete")
    @login_required
    def delete(entity, item_id):
        if entity not in ENTITIES:
            abort(404)
        model = ENTITIES[entity][0]
        item = record(model, item_id)
        if model in (Faculty, Section, Subject):
            column = {Faculty: Course.faculty_id, Section: Course.section_id, Subject: Course.subject_id}[model]
            if db.session.scalar(select(Course.id).where(Course.owner_id == session["user_id"], column == item_id).limit(1)):
                flash("Remove the related teaching allocations first.", "error")
                return redirect(url_for("manage", entity=entity))
        try:
            invalidate()
            if model is Faculty:
                db.session.execute(db.delete(Unavailable).where(Unavailable.owner_id == session["user_id"]).where(Unavailable.faculty_id == item_id))
            db.session.delete(item)
            db.session.commit()
            flash("Record deleted. Regenerate the timetable after making changes.", "success")
        except IntegrityError:
            db.session.rollback()
            flash("This record is still in use. Remove related records first.", "error")
        return redirect(url_for("manage", entity=entity))

    @app.post("/generate")
    @login_required
    def generate_schedule():
        try:
            courses = [dict(id=c.id, section_id=c.section_id, faculty_id=c.faculty_id, size=c.section.size,
                            room_type=c.subject.room_type, duration=c.subject.duration, sessions=c.sessions,
                            label=f"{c.section.display_name} / {c.subject.code}") for c in all_rows(Course)]
            faculty = [dict(id=f.id, name=f.name, max_daily=f.max_daily, max_weekly=f.max_weekly) for f in all_rows(Faculty)]
            rooms = [dict(id=r.id, capacity=r.capacity, kind=r.kind) for r in all_rows(Room)]
            blocked = [(b.faculty_id, b.day, b.period) for b in all_rows(Unavailable)]
            result = generate(courses, rooms, faculty, blocked)
            invalidate()
            for a in result:
                db.session.add(Entry(owner_id=session["user_id"], course_id=a.course_id, room_id=a.room_id, day=a.day, period=a.period, duration=a.duration))
            db.session.add(Schedule(owner_id=session["user_id"], meetings=len(result)))
            db.session.commit()
            flash(f"Timetable generated: {len(result)} sessions, with all scheduling constraints satisfied.", "success")
            return redirect(url_for("timetable"))
        except SchedulingError as exc:
            flash(str(exc), "error")
            return redirect(url_for("dashboard"))

    def timetable_data():
        view = request.args.get("view", "section")
        if view not in ("section", "faculty", "room"):
            abort(400)
        model = {"section": Section, "faculty": Faculty, "room": Room}[view]
        items = all_rows(model)
        selected = request.args.get("id", type=int) or (items[0].id if items else None)
        if selected is not None and selected not in [item.id for item in items]:
            abort(404)
        entries = all_rows(Entry)
        filtered = [e for e in entries if (e.room_id if view == "room" else getattr(e.course, f"{view}_id")) == selected]
        grid = {(e.day, p): e for e in filtered for p in range(e.period, e.period + e.duration)}
        return dict(view=view, items=items, selected=selected, grid=grid, filtered=filtered,
                    schedule=db.session.scalar(owned(Schedule)))

    @app.get("/timetable")
    @login_required
    def timetable():
        return render_template("timetable.html", **timetable_data())

    @app.get("/export.csv")
    @login_required
    def export_csv():
        data = timetable_data()
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["Day", "Start period", "Duration (periods)", "Subject code", "Subject", "Section", "Faculty", "Room"])
        def safe(value):
            text = str(value)
            return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")) else text
        for e in sorted(data["filtered"], key=lambda e: (e.day, e.period)):
            writer.writerow([safe(v) for v in (DAYS[e.day], e.period+1, e.duration, e.course.subject.code, e.course.subject.name, e.course.section.display_name, e.course.faculty.name, e.room.name)])
        return Response("\ufeff" + output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=timetable.csv"})

    @app.get("/health")
    def health():
        db.session.execute(db.text("SELECT 1"))
        return {"status": "ok"}

    @app.errorhandler(400)
    @app.errorhandler(404)
    def friendly_error(error):
        return render_template("error.html", error=error), error.code

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables without removing existing data."""
        db.create_all()
        password = os.getenv("INITIAL_ADMIN_PASSWORD")
        if password and db.session.scalar(select(User.id).limit(1)) is None:
            if len(password) < 16:
                raise click.ClickException("INITIAL_ADMIN_PASSWORD must contain at least 16 characters.")
            db.session.add(User(username="admin", password_hash=generate_password_hash(password)))
            db.session.commit()
        click.echo("Database tables ready.")

    @app.cli.command("create-admin")
    @click.option("--username", default="admin")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin(username, password):
        """Create an administrator; existing accounts are never overwritten."""
        if len(password) < 10:
            raise click.ClickException("Use a password of at least 10 characters.")
        if db.session.scalar(select(User).where(User.username == username)):
            raise click.ClickException("That username already exists.")
        db.session.add(User(username=username, password_hash=generate_password_hash(password)))
        db.session.commit()
        click.echo(f"Administrator {username} created.")

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
