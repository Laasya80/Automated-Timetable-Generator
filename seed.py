from models import db, Faculty, Section, Room, Subject, Course, Unavailable


def seed_data(owner_id):
    faculty = [Faculty(name=name, max_daily=4, max_weekly=22) for name in
               ("Dr. Ananya Rao", "Prof. Vikram Reddy", "Dr. Meera Shah", "Prof. Arjun Kumar", "Dr. Kavya Nair")]
    sections = [Section(name="CSE · III A", size=60), Section(name="CSE · III B", size=56)]
    rooms = [Room(name="C-201", capacity=70, kind="classroom"), Room(name="C-202", capacity=60, kind="classroom"),
             Room(name="Computing Lab 1", capacity=65, kind="lab"), Room(name="Computing Lab 2", capacity=60, kind="lab")]
    specs = [("Database Management Systems", "CS301", "classroom", 1), ("Operating Systems", "CS302", "classroom", 1),
             ("Computer Networks", "CS303", "classroom", 1), ("Software Engineering", "CS304", "classroom", 1),
             ("Python Programming", "CS305", "classroom", 1), ("Database Laboratory", "CS351", "lab", 2),
             ("Python Laboratory", "CS352", "lab", 2)]
    subjects = [Subject(name=n, code=c, room_type=r, duration=d) for n, c, r, d in specs]
    for obj in faculty + sections + rooms + subjects:
        obj.owner_id = owner_id
    db.session.add_all(faculty + sections + rooms + subjects)
    db.session.flush()
    for section in sections:
        for i, subject in enumerate(subjects):
            teacher = faculty[i if i < 5 else (0 if i == 5 else 4)]
            db.session.add(Course(owner_id=owner_id, subject_id=subject.id, section_id=section.id, faculty_id=teacher.id, sessions=3 if i < 5 else 2))
    db.session.add(Unavailable(owner_id=owner_id, faculty_id=faculty[0].id, day=0, period=0))
    db.session.add(Unavailable(owner_id=owner_id, faculty_id=faculty[2].id, day=2, period=5))
    db.session.commit()
