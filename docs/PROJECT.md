# Project explanation

## Problem and objective

Engineering-college coordinators must schedule subjects for multiple sections while sharing faculty, rooms, and laboratories. Manual schedules can double-book resources or ignore faculty availability. This project centralizes academic data and generates a complete timetable under explicit constraints.

## Technology stack

| Layer | Technology | Responsibility |
|---|---|---|
| Interface | HTML, Jinja templates, CSS | Forms, dashboard, timetable, print layout |
| Enhancements | Vanilla JavaScript | Delete confirmation and print action |
| Backend | Python and Flask | Authentication, validation, routes, exports |
| Scheduling | Python constraint search | Conflict checks and slot allocation |
| Persistence | MySQL, SQLAlchemy, PyMySQL | Academic data and generated timetable |
| Server | Waitress | Run Flask on Windows or Linux |

## Architecture

```mermaid
flowchart LR
    A[Coordinator browser: HTML and CSS] --> B[Flask routes]
    B --> C[Input validation and authentication]
    B --> D[Python scheduler]
    B <--> E[SQLAlchemy and PyMySQL]
    E <--> F[(MySQL)]
    D --> G[Complete feasible assignments]
    G --> E
    B --> H[Timetable views / CSV / Print]
```

## Data model

```mermaid
erDiagram
    FACULTY ||--o{ COURSE : teaches
    SECTION ||--o{ COURSE : studies
    SUBJECT ||--o{ COURSE : defines
    FACULTY ||--o{ UNAVAILABLE : has
    COURSE ||--o{ ENTRY : schedules
    ROOM ||--o{ ENTRY : hosts
```

`User` holds administrator credentials. `Schedule` records the generation timestamp and session count for the single current timetable. `Entry` stores a session's course, room, day, starting period, and duration. An allocation (`Course`) links a subject, section, and faculty member with a weekly session count.

## Generation flow

1. Read academic data and unavailable periods from the database.
2. Check room suitability, total section capacity, and faculty workload limits.
3. Pick the remaining allocation with the fewest feasible choices.
4. Prefer less-loaded days, place one session, and reserve all occupied periods.
5. Continue recursively; undo a placement when the remaining problem cannot fit.
6. Save only a full solution, replacing the previous timetable in one transaction.
7. If infeasible or timed out, show the reason and save nothing.

## Useful viva answers

**Why backtracking?** A greedy choice can block later laboratories or shared faculty. Backtracking can revisit earlier choices. Most-constrained-first selection helps reduce unnecessary search.

**How are clashes prevented?** Occupied periods are tracked separately for each faculty member, section, and room. Every period of a proposed session is checked before placement.

**How are labs handled?** A lab requires a room of type `lab` and reserves two adjacent periods. It cannot span lunch or the short breaks.

**Is this artificial intelligence?** It is a constraint-satisfaction search algorithm. It does not train a machine-learning model or call a generative AI service.

**Is the result optimal?** It satisfies hard constraints if generation succeeds. Balancing uses a preference heuristic; no global optimality claim is made.

**Why MySQL?** Relational tables and foreign keys fit linked academic data. Transactions keep changes and timetable replacement consistent.

**How is it tested?** Scheduler tests check all collisions, durations, capacity, workload, blocked slots, infeasibility, and timeout. Application tests cover login, CSRF, CRUD validation, transaction behavior, timetable filters, and export safety.

## Future scope from the presentation

Soft faculty preferences, automatic rescheduling, mobile access, ERP integration, and advanced optimization remain future extensions. This implementation includes hard unavailability constraints and a responsive browser interface, but does not claim those broader integrations are complete.
