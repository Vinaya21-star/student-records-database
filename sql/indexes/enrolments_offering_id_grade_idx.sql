-- Lists the graded enrolments of an offering, best first.
-- offering_id comes first because the query fixes it and then reads grades in
-- order. With grade first, one offering's rows would be spread over the index.
-- Partial: a new enrolment has no grade yet, so enrolling never touches it.
CREATE INDEX enrolments_offering_id_grade_idx ON enrolments (offering_id, grade DESC)
WHERE grade IS NOT NULL;
