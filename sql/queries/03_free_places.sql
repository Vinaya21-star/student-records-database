-- Offerings in one semester that still have free places.
SELECT o.id AS offering_id, c.code, o.capacity, o.capacity - count(e.student_id) AS free_places
FROM offerings o
JOIN courses c ON c.id = o.course_id
LEFT JOIN enrolments e ON e.offering_id = o.id
WHERE o.year = %(year)s AND o.semester = %(semester)s
GROUP BY o.id, c.code
HAVING count(e.student_id) < o.capacity
ORDER BY free_places DESC, o.id;
