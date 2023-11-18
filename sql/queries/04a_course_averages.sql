-- Average grade for each course, over all its offerings. AVG skips NULL.
SELECT c.code, c.title, round(avg(e.grade), 2) AS average, count(e.grade) AS graded
FROM courses c
LEFT JOIN offerings o ON o.course_id = c.id
LEFT JOIN enrolments e ON e.offering_id = o.id
GROUP BY c.id
ORDER BY c.code;
