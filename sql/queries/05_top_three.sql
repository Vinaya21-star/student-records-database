-- Top 3 students in each offering.
-- RANK() gives equal grades the same rank, so a tie for third place returns
-- everybody who shares it. ROW_NUMBER() would drop one of them at random.
-- Ungraded rows are filtered out, because DESC sorts NULL above every grade.
SELECT offering_id, place, student_id, grade
FROM (
  SELECT offering_id, student_id, grade,
         rank() OVER (PARTITION BY offering_id ORDER BY grade DESC) AS place
  FROM enrolments
  WHERE grade IS NOT NULL
) AS ranked
WHERE place <= 3
ORDER BY offering_id, place, student_id;
