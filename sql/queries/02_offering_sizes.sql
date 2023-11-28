-- Number of students in each offering.
-- Counting before joining: the joins then handle 2,000 rows, not 1,000,000.
-- LEFT JOIN keeps offerings nobody chose, and COALESCE turns their NULL into 0.
SELECT o.id AS offering_id, c.code, o.year, o.semester, coalesce(taken.students, 0) AS students
FROM offerings o
JOIN courses c ON c.id = o.course_id
LEFT JOIN (
  SELECT offering_id, count(*) AS students
  FROM enrolments
  GROUP BY offering_id
) AS taken ON taken.offering_id = o.id
ORDER BY o.id;
