from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


class Faculty(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    max_daily = db.Column(db.Integer, nullable=False, default=4)
    max_weekly = db.Column(db.Integer, nullable=False, default=20)


class Section(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    class_name = db.Column(db.String(100), nullable=False, default="")
    year = db.Column(db.Integer, nullable=False, default=1)
    size = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint('class_name', 'year', 'name'),)

    @property
    def display_name(self):
        return f"{self.class_name} · Year {self.year} · {self.name}"


class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(20), nullable=False)


class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    code = db.Column(db.String(20), unique=True, nullable=False)
    room_type = db.Column(db.String(20), nullable=False)
    duration = db.Column(db.Integer, nullable=False, default=1)


class Course(db.Model):
    """One subject taught to one section by a designated faculty member."""
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    section_id = db.Column(db.Integer, db.ForeignKey('section.id'), nullable=False)
    faculty_id = db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=False)
    sessions = db.Column(db.Integer, nullable=False)
    subject = db.relationship(Subject)
    section = db.relationship(Section)
    faculty = db.relationship(Faculty)
    __table_args__ = (db.UniqueConstraint('subject_id', 'section_id'),)


class Unavailable(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=False)
    day = db.Column(db.Integer, nullable=False)
    period = db.Column(db.Integer, nullable=False)
    faculty = db.relationship(Faculty)
    __table_args__ = (db.UniqueConstraint('faculty_id', 'day', 'period'),)


class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    meetings = db.Column(db.Integer, nullable=False)


class Entry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    day = db.Column(db.Integer, nullable=False)
    period = db.Column(db.Integer, nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    course = db.relationship(Course)
    room = db.relationship(Room)
