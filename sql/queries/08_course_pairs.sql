-- Pairs of courses often taken by the same students.
-- c1.id < c2.id lists each pair once and never pairs a course with itself.
-- DISTINCT, because a student who repeated a course still counts once.
SELECT c1.code AS course, c2.code AS other_course, count(DISTINCT e1.student_id) AS students
FROM enrolments e1
JOIN enrolments e2 ON e2.student_id = e1.student_id
JOIN offerings o1 ON o1.id = e1.offering_id
JOIN offerings o2 ON o2.id = e2.offering_id
JOIN courses c1 ON c1.id = o1.course_id
JOIN courses c2 ON c2.id = o2.course_id
WHERE c1.id < c2.id
GROUP BY c1.id, c2.id
ORDER BY students DESC, course, other_course
LIMIT %(pairs)s;
