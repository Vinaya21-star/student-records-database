-- Number of students in each offering.
-- LEFT JOIN keeps offerings nobody chose. count(e.student_id) then gives 0
-- for them, where count(*) would count the empty joined row and give 1.
SELECT o.id AS offering_id, c.code, o.year, o.semester, count(e.student_id) AS students
FROM offerings o
JOIN courses c ON c.id = o.course_id
LEFT JOIN enrolments e ON e.offering_id = o.id
GROUP BY o.id, c.code
ORDER BY o.id;
