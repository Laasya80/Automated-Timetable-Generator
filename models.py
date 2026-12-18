from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


class Owned:
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)


class Faculty(Owned, db.Model):
    __table_args__ = (db.UniqueConstraint('owner_id', 'name'),)
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    max_daily = db.Column(db.Integer, nullable=False, default=4)
    max_weekly = db.Column(db.Integer, nullable=False, default=20)


class Section(Owned, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    class_name = db.Column(db.String(100), nullable=False, default="")
    year = db.Column(db.Integer, nullable=False, default=1)
    size = db.Column(db.Integer, nullable=False)
    __table_args__ = (db.UniqueConstraint('owner_id', 'class_name', 'year', 'name'),)

    @property
    def display_name(self):
        return f"{self.class_name} · Year {self.year} · {self.name}"


class Room(Owned, db.Model):
    __table_args__ = (db.UniqueConstraint('owner_id', 'name'),)
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(20), nullable=False)


class Subject(Owned, db.Model):
    __table_args__ = (db.UniqueConstraint('owner_id', 'name'), db.UniqueConstraint('owner_id', 'code'),)
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), nullable=False)
    room_type = db.Column(db.String(20), nullable=False)
    duration = db.Column(db.Integer, nullable=False, default=1)


class Course(Owned, db.Model):
    """One subject taught to one section by a designated faculty member."""
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subject.id'), nullable=False)
    section_id = db.Column(db.Integer, db.ForeignKey('section.id'), nullable=False)
    faculty_id = db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=False)
    sessions = db.Column(db.Integer, nullable=False)
    subject = db.relationship(Subject)
    section = db.relationship(Section)
    faculty = db.relationship(Faculty)
    __table_args__ = (db.UniqueConstraint('owner_id', 'subject_id', 'section_id'),)


class Unavailable(Owned, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    faculty_id = db.Column(db.Integer, db.ForeignKey('faculty.id'), nullable=False)
    day = db.Column(db.Integer, nullable=False)
    period = db.Column(db.Integer, nullable=False)
    faculty = db.relationship(Faculty)
    __table_args__ = (db.UniqueConstraint('owner_id', 'faculty_id', 'day', 'period'),)


class Schedule(Owned, db.Model):
    __table_args__ = (db.UniqueConstraint('owner_id'),)
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    meetings = db.Column(db.Integer, nullable=False)


class Entry(Owned, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('room.id'), nullable=False)
    day = db.Column(db.Integer, nullable=False)
    period = db.Column(db.Integer, nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    course = db.relationship(Course)
    room = db.relationship(Room)
