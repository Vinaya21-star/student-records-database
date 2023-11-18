-- Third normal form: each fact is stored once. A student's average and the
-- number of taken places are calculated from enrolments, never stored.

CREATE TABLE students (
  id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,
  start_year INT  NOT NULL CHECK (start_year BETWEEN 2000 AND 2100)
);

CREATE TABLE courses (
  id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code    TEXT NOT NULL UNIQUE,
  title   TEXT NOT NULL,
  credits INT  NOT NULL CHECK (credits > 0)
);

-- year is the academic year: semester 1 starts in that September and
-- semester 2 in the January after it.
CREATE TABLE offerings (
  id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  course_id BIGINT NOT NULL REFERENCES courses(id),
  year      INT    NOT NULL,
  semester  INT    NOT NULL CHECK (semester IN (1, 2)),
  capacity  INT    NOT NULL CHECK (capacity > 0),
  UNIQUE (course_id, year, semester)
);

-- The primary key also stops a student enrolling twice in one offering.
-- A NULL grade means "not graded yet", which is different from zero.
CREATE TABLE enrolments (
  student_id  BIGINT NOT NULL REFERENCES students(id),
  offering_id BIGINT NOT NULL REFERENCES offerings(id),
  grade       NUMERIC(5, 2) CHECK (grade BETWEEN 0 AND 100),
  enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (student_id, offering_id)
);
