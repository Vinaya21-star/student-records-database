-- Each student's average, weighted by credits.
-- SUM skips a NULL grade, but the credits next to it are not NULL. Without
-- the FILTER they would stay in the divisor and pull the average down.
-- A student with no grades at all gets NULL, not zero.
SELECT e.student_id,
       round(sum(e.grade * c.credits) / sum(c.credits) FILTER (WHERE e.grade IS NOT NULL), 2) AS average,
       coalesce(sum(c.credits) FILTER (WHERE e.grade IS NOT NULL), 0) AS graded_credits
FROM enrolments e
JOIN offerings o ON o.id = e.offering_id
JOIN courses c ON c.id = o.course_id
GROUP BY e.student_id
ORDER BY e.student_id;
