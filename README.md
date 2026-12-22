# Student Records Database

A PostgreSQL exercise in modeling students, courses, and enrolments. The example uses generated data so the joins are easy to repeat.

## Run it

On Linux, install Python 3, PostgreSQL’s server tools, and Make.

```bash
make database
make queries
make test
make stop
```

The default build creates 200 students, 10 courses, 100 offerings, and 800 enrolments. It recreates the demo tables, so run it against the local demo database.

## How it works

Start with [schema.sql](sql/schema.sql). An enrolment joins a student to a particular offering of a course. The [example queries](sql/queries) list a student’s courses, count enrolments, find free places, and compute grade averages.

## Try changing it

Pick a student from the generated data and trace their courses through the four tables. Change the student ID in [queries.py](records/queries.py) and compare the rows.

## Scope

Covers table constraints, joins, and aggregation. The schema and queries are the main exercise; the Python code sets up the demo data.
