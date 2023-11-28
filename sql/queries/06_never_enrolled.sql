-- Students who never enrolled in anything.
SELECT s.id, s.name, s.start_year
FROM students s
WHERE NOT EXISTS (SELECT 1 FROM enrolments e WHERE e.student_id = s.id)
ORDER BY s.id;
