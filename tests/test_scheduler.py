from collections import Counter
import pytest
from scheduler import generate, SchedulingError


def sample():
    people = [dict(id=i, name=f"Faculty {i}", max_daily=4, max_weekly=22) for i in range(1, 6)]
    rooms = [dict(id=1, capacity=60, kind="classroom"), dict(id=2, capacity=60, kind="classroom"),
             dict(id=3, capacity=60, kind="lab"), dict(id=4, capacity=60, kind="lab")]
    courses = []
    for sid in (1, 2):
        for i in range(7):
            courses.append(dict(id=len(courses)+1, section_id=sid, faculty_id=i+1 if i<5 else (1 if i==5 else 5),
                                size=60, room_type="classroom" if i<5 else "lab", duration=1 if i<5 else 2,
                                sessions=3 if i<5 else 2, label=f"Section {sid} Subject {i}"))
    return courses, rooms, people


def test_complete_schedule_respects_every_constraint():
    courses, rooms, people = sample()
    blocked = {(1, 0, 0), (3, 2, 5)}
    result = generate(courses, rooms, people, blocked)
    assert len(result) == sum(c['sessions'] for c in courses)
    by_id = {c['id']: c for c in courses}
    room_map = {r['id']: r for r in rooms}
    counts, daily, weekly = Counter(), Counter(), Counter()
    section_slots, faculty_slots, room_slots, course_days = set(), set(), set(), set()
    for a in result:
        c, r = by_id[a.course_id], room_map[a.room_id]
        assert r['kind'] == c['room_type'] and r['capacity'] >= c['size']
        assert a.duration == c['duration']
        assert 0 <= a.day < 5 and 0 <= a.period <= 6-a.duration
        assert not any(a.period < b < a.period+a.duration for b in (2, 3, 5))
        assert (a.course_id, a.day) not in course_days
        course_days.add((a.course_id, a.day))
        for p in range(a.period, a.period+a.duration):
            s, f, rkey = (a.section_id,a.day,p), (a.faculty_id,a.day,p), (a.room_id,a.day,p)
            assert s not in section_slots and f not in faculty_slots and rkey not in room_slots
            assert f not in blocked
            section_slots.add(s); faculty_slots.add(f); room_slots.add(rkey)
        counts[a.course_id] += 1
        daily[a.faculty_id, a.day] += a.duration
        weekly[a.faculty_id] += a.duration
    assert counts == Counter({c['id']:c['sessions'] for c in courses})
    for f in people:
        assert weekly[f['id']] <= f['max_weekly']
        assert all(daily[f['id'], d] <= f['max_daily'] for d in range(5))


def test_insufficient_capacity_is_explained():
    courses, rooms, people = sample()
    for r in rooms:
        r['capacity'] = 10
    with pytest.raises(SchedulingError, match='capacity'):
        generate(courses, rooms, people)


def test_workload_overflow_is_explained():
    courses, rooms, people = sample()
    people[0]['max_weekly'] = 1
    with pytest.raises(SchedulingError, match='workload'):
        generate(courses, rooms, people)


def test_exhaustive_infeasibility():
    course = dict(id=1, section_id=1, faculty_id=1, size=10, room_type='lab', sessions=2, duration=2, label='Lab')
    # Plenty of total free periods, but all possible consecutive pairs are blocked.
    blocked = {(1,d,p) for d in range(5) for p in (0,3)}
    with pytest.raises(SchedulingError, match='No feasible timetable'):
        generate([course], [dict(id=1,capacity=30,kind='lab')], [dict(id=1,name='A',max_daily=4,max_weekly=20)], blocked)


def test_timeout_does_not_return_partial_result():
    with pytest.raises(SchedulingError, match='time limit'):
        generate(*sample(), timeout=0)


def test_empty_allocations():
    with pytest.raises(SchedulingError, match='at least one'):
        generate([], [], [])
