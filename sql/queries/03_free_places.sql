-- Offerings in one semester that still have free places.
-- Counting e.offering_id, not e.student_id, keeps the query inside the index on
-- offering_id. Both are NULL only for an offering nobody chose, so the count is
-- the same.
SELECT o.id AS offering_id, c.code, o.capacity, o.capacity - count(e.offering_id) AS free_places
FROM offerings o
JOIN courses c ON c.id = o.course_id
LEFT JOIN enrolments e ON e.offering_id = o.id
WHERE o.year = %(year)s AND o.semester = %(semester)s
GROUP BY o.id, c.code
HAVING count(e.offering_id) < o.capacity
ORDER BY free_places DESC, o.id;
