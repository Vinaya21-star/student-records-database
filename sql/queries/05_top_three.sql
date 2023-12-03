-- Top 3 students in each offering.
-- With an index sorted by grade, the best rows of an offering come first, so
-- each offering needs only a few index entries instead of all its rows.
-- WITH TIES also returns everybody who shares third place, which is the same
-- as RANK() <= 3. RANK() itself is still there to number the places.
-- Ungraded rows are filtered out, because DESC sorts NULL above every grade.
SELECT o.id AS offering_id, best.place, best.student_id, best.grade
FROM offerings o
CROSS JOIN LATERAL (
  SELECT e.student_id, e.grade, rank() OVER (ORDER BY e.grade DESC) AS place
  FROM enrolments e
  WHERE e.offering_id = o.id AND e.grade IS NOT NULL
  ORDER BY e.grade DESC
  FETCH FIRST 3 ROWS WITH TIES
) AS best
ORDER BY offering_id, place, student_id;
