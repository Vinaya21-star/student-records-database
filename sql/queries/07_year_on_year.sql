-- Each course's average compared with the previous year.
-- LAG() returns the previous row, which is an older year if the course paused.
-- The CASE turns that into NULL instead of calling it "last year".
WITH yearly AS (
  SELECT o.course_id, o.year, avg(e.grade) AS average
  FROM offerings o
  JOIN enrolments e ON e.offering_id = o.id
  WHERE e.grade IS NOT NULL
  GROUP BY o.course_id, o.year
), with_previous AS (
  SELECT course_id, year, average,
         CASE WHEN lag(year) OVER by_year = year - 1 THEN lag(average) OVER by_year END AS previous
  FROM yearly
  WINDOW by_year AS (PARTITION BY course_id ORDER BY year)
)
SELECT c.code, p.year,
       round(p.average, 2) AS average,
       round(p.previous, 2) AS previous_year,
       round(p.average - p.previous, 2) AS change
FROM with_previous p
JOIN courses c ON c.id = p.course_id
ORDER BY c.code, p.year;
