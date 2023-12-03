-- Pairs of courses often taken by the same students.
-- A student who repeated a course must count once. Keeping only the first
-- attempt does that before the join, where count(DISTINCT) had to sort all
-- 5.4 million joined rows. A plain count(*) can also be split among parallel
-- workers, which count(DISTINCT) cannot.
WITH first_attempts AS NOT MATERIALIZED (
  SELECT e.student_id, o.course_id
  FROM enrolments e
  JOIN offerings o ON o.id = e.offering_id
  WHERE NOT EXISTS (
    SELECT 1
    FROM enrolments earlier
    JOIN offerings eo ON eo.id = earlier.offering_id
    WHERE earlier.student_id = e.student_id
      AND eo.course_id = o.course_id
      AND earlier.offering_id < e.offering_id
  )
), pairs AS (
  -- a < b lists each pair once and never pairs a course with itself.
  SELECT a.course_id AS course_id, b.course_id AS other_id, count(*) AS students
  FROM first_attempts a
  JOIN first_attempts b ON b.student_id = a.student_id AND a.course_id < b.course_id
  GROUP BY a.course_id, b.course_id
)
SELECT c1.code AS course, c2.code AS other_course, pairs.students
FROM pairs
JOIN courses c1 ON c1.id = pairs.course_id
JOIN courses c2 ON c2.id = pairs.other_id
ORDER BY students DESC, course, other_course
LIMIT %(pairs)s;
