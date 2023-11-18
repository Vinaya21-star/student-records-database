-- All courses one student has taken, with grades. NULL means not graded yet.
SELECT c.code, c.title, o.year, o.semester, e.grade
FROM enrolments e
JOIN offerings o ON o.id = e.offering_id
JOIN courses c ON c.id = o.course_id
WHERE e.student_id = %(student_id)s
ORDER BY o.year, o.semester, c.code;
