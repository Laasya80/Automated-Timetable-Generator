"""Bounded constraint-search scheduler, independent of Flask and the database."""
from collections import Counter
from dataclasses import dataclass
from time import monotonic

DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")
PERIODS = ("09:00–10:00", "10:00–11:00", "11:15–12:15", "13:00–14:00", "14:00–15:00", "15:15–16:15")


class SchedulingError(ValueError):
    pass


@dataclass(frozen=True)
class Assignment:
    course_id: int
    section_id: int
    faculty_id: int
    room_id: int
    day: int
    period: int
    duration: int


def generate(courses, rooms, faculty, blocked=(), timeout=10):
    """Return a complete timetable or raise; never return a partial schedule.

    Inputs are dictionaries. A course has id, section_id, faculty_id, size,
    room_type, sessions, duration and label. Availability is (faculty, day, period).
    Minimum-remaining-values backtracking prioritizes constrained sessions;
    candidate ordering spreads section and faculty loads across the week.
    """
    if not courses:
        raise SchedulingError("Add at least one teaching allocation before generating.")
    people = {f["id"]: f for f in faculty}
    blocked = set(blocked)
    room_options = {}
    section_load, faculty_load = Counter(), Counter()
    for c in courses:
        if c["faculty_id"] not in people or c["duration"] not in (1, 2, 3) or not 1 <= c["sessions"] <= 5:
            raise SchedulingError("Invalid teaching allocation or faculty reference.")
        section_load[c["section_id"]] += c["sessions"] * c["duration"]
        faculty_load[c["faculty_id"]] += c["sessions"] * c["duration"]
        room_options[c["id"]] = [r["id"] for r in rooms if r["kind"] == c["room_type"] and r["capacity"] >= c["size"]]
        if not room_options[c["id"]]:
            raise SchedulingError(f"{c['label']}: no {c['room_type']} with capacity for {c['size']} students.")
    for sid, hours in section_load.items():
        if hours > 30:
            raise SchedulingError(f"Section {sid} requires {hours} periods; only 30 are available.")
    for fid, hours in faculty_load.items():
        f = people[fid]
        available = 30 - len({(d, p) for i, d, p in blocked if i == fid})
        limit = min(f["max_weekly"], 5 * f["max_daily"], available)
        if hours > limit:
            raise SchedulingError(f"{f['name']} needs {hours} periods but their workload/availability limit is {limit}.")

    # Identical meetings are represented as a count to avoid permutation blowup.
    remaining = {c["id"]: c["sessions"] for c in courses}
    used_section, used_faculty, used_room, course_days = set(), set(), set(), set()
    daily_section, daily_faculty = Counter(), Counter()
    result = []
    deadline = monotonic() + timeout

    def options(c):
        sid, fid, duration = c["section_id"], c["faculty_id"], c["duration"]
        choices = []
        for day in range(5):
            if (c["id"], day) in course_days or daily_faculty[fid, day] + duration > people[fid]["max_daily"]:
                continue
            for start in range(7 - duration):
                periods = range(start, start + duration)
                # Consecutive labs cannot span lunch or the short breaks.
                if duration > 1 and any(start < boundary < start + duration for boundary in (2, 3, 5)):
                    continue
                if any((sid, day, p) in used_section or (fid, day, p) in used_faculty or (fid, day, p) in blocked for p in periods):
                    continue
                for room in room_options[c["id"]]:
                    if all((room, day, p) not in used_room for p in periods):
                        score = daily_section[sid, day] * 4 + daily_faculty[fid, day] * 2 + start * .1 + day * .01
                        choices.append((score, day, start, room))
        return sorted(choices)

    def search():
        if monotonic() >= deadline:
            raise SchedulingError("Search time limit reached. Try fewer allocations, more rooms, or wider faculty availability. No partial timetable was saved.")
        pending = [c for c in courses if remaining[c["id"]]]
        if not pending:
            return True
        best, candidates = None, None
        for c in pending:
            opts = options(c)
            if not opts:
                return False
            if candidates is None or len(opts) < len(candidates):
                best, candidates = c, opts
        c = best
        sid, fid, duration = c["section_id"], c["faculty_id"], c["duration"]
        for _, day, start, room in candidates:
            keys_s = {(sid, day, p) for p in range(start, start + duration)}
            keys_f = {(fid, day, p) for p in range(start, start + duration)}
            keys_r = {(room, day, p) for p in range(start, start + duration)}
            used_section.update(keys_s)
            used_faculty.update(keys_f)
            used_room.update(keys_r)
            course_days.add((c["id"], day))
            daily_section[sid, day] += duration
            daily_faculty[fid, day] += duration
            remaining[c["id"]] -= 1
            result.append(Assignment(c["id"], sid, fid, room, day, start, duration))
            if search():
                return True
            result.pop()
            remaining[c["id"]] += 1
            daily_section[sid, day] -= duration
            daily_faculty[fid, day] -= duration
            course_days.remove((c["id"], day))
            used_section.difference_update(keys_s)
            used_faculty.difference_update(keys_f)
            used_room.difference_update(keys_r)
        return False

    if not search():
        raise SchedulingError("No feasible timetable for these constraints. Check room types/capacities, faculty availability, and daily limits. Each allocation meets at most once per day.")
    return result
