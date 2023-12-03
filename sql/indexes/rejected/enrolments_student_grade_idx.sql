-- Everything the student averages need from enrolments, already in student
-- order. INCLUDE stores the grade in the index without sorting by it, so the
-- table itself is not read at all.
-- Rejected: it is two thirds of the size of the table, and every enrolment and
-- every new grade would have to update it, for a small gain on one report.
CREATE INDEX enrolments_student_grade_idx ON enrolments (student_id, offering_id) INCLUDE (grade);
