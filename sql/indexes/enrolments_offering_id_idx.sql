-- Finds the enrolments of one offering. The primary key starts with
-- student_id, so it cannot, and PostgreSQL does not index a foreign key itself.
CREATE INDEX enrolments_offering_id_idx ON enrolments (offering_id);
