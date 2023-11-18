"""Invent a university. The same seed and sizes always give the same rows.

Nothing here touches the database, so it can be tested on its own.
"""

import random
from datetime import UTC, datetime, timedelta
from itertools import accumulate
from typing import NamedTuple

YEARS = range(2016, 2026)
DEGREE_YEARS = 4
# The newest semester has been taught but not marked yet.
UNGRADED_SEMESTER = (2025, 2)
PASS_MARK = 40

NEVER_ENROLLED = 0.03  # share of students who registered and never took a course
MISSING_GRADE = 0.02  # withdrew or did not submit, in semesters already marked
OWN_DEPARTMENT = 0.75  # share of courses a student takes in their own department
FULL_OFFERING = 0.25  # share of offerings with no free place

DEPARTMENTS = {
    "BI": "Biology", "BU": "Business", "CH": "Chemistry", "CS": "Computing", "EC": "Economics",
    "EN": "English", "HI": "History", "MA": "Mathematics", "PH": "Physics", "PS": "Psychology",
}
TOPICS = ["Foundations", "Methods", "Theory", "Practice", "Analysis"]
LEVELS = ["Introduction", "Intermediate", "Advanced", "Seminar"]
FIRST_NAMES = """Aisha Ben Chiara Daniel Elif Finn Grace Hugo Ines Jack Kavya Liam Maeve Noah Orla
Priya Quentin Rosa Sean Tara Umar Vera Wei Ximena Yusuf Zoe""".split()
LAST_NAMES = """Ahmed Byrne Chen Doyle Evans Fischer Garcia Haddad Ivanov Jones Kelly Lopez Murphy
Nguyen Okafor Patel Quinn Rossi Singh Tanaka Usman Virtanen Walsh Xu Young Zhang""".split()


class Student(NamedTuple):
    id: int
    name: str
    email: str
    start_year: int


class Course(NamedTuple):
    id: int
    code: str
    title: str
    credits: int


class Offering(NamedTuple):
    id: int
    course_id: int
    year: int
    semester: int
    capacity: int


class Enrolment(NamedTuple):
    student_id: int
    offering_id: int
    grade: float | None
    enrolled_at: datetime


class University(NamedTuple):
    students: list[Student]
    courses: list[Course]
    offerings: list[Offering]
    enrolments: list[Enrolment]


def generate(seed=42, students=100_000, courses=200, enrolments=1_000_000):
    """There are always ten offerings per course, one for each year on average."""
    rng = random.Random(seed)
    student_rows = make_students(rng, students)
    course_rows = make_courses(rng, courses)
    slots = make_slots(rng, course_rows)
    enrolment_rows = make_enrolments(rng, student_rows, course_rows, slots, enrolments)
    offering_rows = make_offerings(rng, slots, enrolment_rows)
    return University(student_rows, course_rows, offering_rows, enrolment_rows)


def make_students(rng, count):
    # The oldest cohort is in its final year when the records begin.
    start_years = range(YEARS[0] - DEGREE_YEARS + 1, YEARS[-1] + 1)
    rows = []
    for id in range(1, count + 1):
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        email = f"{first}.{last}{id}@students.example.org".lower()
        rows.append(Student(id, f"{first} {last}", email, rng.choice(start_years)))
    return rows


def make_courses(rng, count):
    departments = list(DEPARTMENTS)
    rows = []
    for index in range(count):
        # Deal the courses out to the departments like cards.
        department = departments[index % len(departments)]
        number = index // len(departments)
        level = LEVELS[number // len(TOPICS) % len(LEVELS)]
        title = f"{DEPARTMENTS[department]} {TOPICS[number % len(TOPICS)]}: {level}"
        rows.append(Course(index + 1, f"{department}{101 + number}", title, rng.choice([5, 5, 10, 10, 15])))
    return rows


def make_slots(rng, courses):
    """Decide which course runs when. Returns (offering id, course id, year, semester)."""
    usual_semester = {course.id: rng.choice([1, 2]) for course in courses}
    course_years = [(course.id, year) for course in courses for year in YEARS]
    # Some courses pause for a year. As many others run twice in a year, which
    # keeps the total at ten offerings per course.
    changed = rng.sample(course_years, len(course_years) // 12 * 2)
    paused = set(changed[: len(changed) // 2])
    doubled = set(changed[len(changed) // 2 :])

    slots = []
    for year in YEARS:
        for semester in (1, 2):
            for course in courses:
                key = (course.id, year)
                runs = key not in paused and usual_semester[course.id] == semester
                if runs or key in doubled:
                    slots.append((len(slots) + 1, course.id, year, semester))
    return slots


class Menu:
    """Offerings to choose from, where popular courses are chosen more often."""

    def __init__(self, slots, popularity):
        self.slots = slots
        self.cumulative = list(accumulate(popularity[course_id] for _, course_id, _, _ in slots))

    def pick(self, rng):
        return rng.choices(self.slots, cum_weights=self.cumulative)[0]


def make_enrolments(rng, students, courses, slots, count):
    department_of = {course.id: course.code[:2] for course in courses}
    popularity = {course.id: rng.uniform(0.3, 3.0) for course in courses}
    difficulty = {course.id: rng.gauss(62, 5) for course in courses}

    menus = {}  # (year, department) -> Menu, with department None for all courses
    for year in YEARS:
        this_year = [slot for slot in slots if slot[2] == year]
        menus[year, None] = Menu(this_year, popularity)
        for department in DEPARTMENTS:
            own = [slot for slot in this_year if department_of[slot[1]] == department]
            if own:
                menus[year, department] = Menu(own, popularity)

    active = [s for s in students if rng.random() >= NEVER_ENROLLED]
    study_years = [
        (student.id, year) for student in active for year in YEARS if 0 <= year - student.start_year < DEGREE_YEARS
    ]
    # Share the enrolments out evenly, then give the remainder to random years,
    # so the total is exact.
    each, remainder = divmod(count, len(study_years))
    extra = set(rng.sample(range(len(study_years)), remainder))

    department = {student.id: rng.choice(list(DEPARTMENTS)) for student in active}
    ability = {student.id: rng.gauss(0, 7) for student in active}
    closed = {student.id: set() for student in active}  # courses the student may not take again

    rows = []
    for index, (student_id, year) in enumerate(study_years):
        failed = set()
        for _ in range(each + (index in extra)):
            slot_id, course_id, _, semester = pick_course(
                rng, menus, year, department[student_id], closed[student_id]
            )
            grade = make_grade(rng, year, semester, difficulty[course_id] + ability[student_id])
            closed[student_id].add(course_id)
            if grade is not None and grade < PASS_MARK:
                failed.add(course_id)
            rows.append(Enrolment(student_id, slot_id, grade, enrolment_time(rng, year, semester)))
        # A failed course may be taken again, but not before the next year.
        closed[student_id] -= failed

    # Real enrolments are stored in the order they happen, not student by
    # student. The order on disk affects how well an index performs.
    rows.sort(key=lambda row: (row.enrolled_at, row.student_id, row.offering_id))
    return rows


def pick_course(rng, menus, year, department, closed):
    # Bounded, so sizes that cannot work fail instead of looping for ever.
    for _ in range(10_000):
        own = rng.random() < OWN_DEPARTMENT and (year, department) in menus
        slot = menus[year, department if own else None].pick(rng)
        if slot[1] not in closed:
            return slot
    raise ValueError("Too few courses for this many enrolments per student")


def make_grade(rng, year, semester, expected):
    if (year, semester) == UNGRADED_SEMESTER or rng.random() < MISSING_GRADE:
        return None
    # Half marks, so that ties happen as they do in real results.
    return min(100.0, max(0.0, round(rng.gauss(expected, 9) * 2) / 2))


def enrolment_time(rng, year, semester):
    """Registration is open for the four weeks before the semester starts."""
    starts = datetime(year, 9, 1, tzinfo=UTC) if semester == 1 else datetime(year + 1, 1, 15, tzinfo=UTC)
    return starts - timedelta(seconds=rng.randrange(1, 28 * 24 * 3600))


def make_offerings(rng, slots, enrolments):
    """Set capacities last, when it is known how many places are taken."""
    taken = dict.fromkeys((slot[0] for slot in slots), 0)
    for enrolment in enrolments:
        taken[enrolment.offering_id] += 1

    rows = []
    for id, course_id, year, semester in slots:
        if taken[id] and rng.random() < FULL_OFFERING:
            capacity = taken[id]
        else:
            capacity = taken[id] + rng.randint(1, 60)
        rows.append(Offering(id, course_id, year, semester, capacity))
    return rows
