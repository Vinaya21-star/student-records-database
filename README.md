# Student records database

A PostgreSQL database of 100,000 students, 200 courses, 2,000 offerings and
1,000,000 enrolments, with eight queries that were measured and then made faster.
Its enrolment function never overfills a course, even when 50 students try to take
the last 10 places at the same moment.

## Build, run and test

Needs Python 3.12+, `make` and the PostgreSQL server programs (`initdb`, `pg_ctl`).
Built and tested with PostgreSQL 18.7 and Python 3.14.

```bash
make database   # create and fill everything: about 30 seconds
make queries    # run the eight queries and show their first rows
make test       # 89 tests, in a throwaway database
make measure    # time the queries again and rewrite plans/
make race       # repeat the last-places experiment
make stop       # stop the server; "make destroy" also deletes the data
```

`make` starts a private server from `scripts/cluster.sh`, with its data in `.pg/` and
its own free port, so it cannot touch another PostgreSQL on the machine.

To use Docker instead (**not run**: only the file's syntax was checked, because
Docker was not available here):

```bash
docker compose up -d --wait
export DATABASE_URL=postgresql://records:records@127.0.0.1:54329/postgres
make database
```

`DATABASE_URL` can point at any server. `make database` drops and recreates the tables
`students`, `courses`, `offerings` and `enrolments` there.

## Design

- **Schema** (`sql/schema.sql`): third normal form. Averages and taken places are
  calculated, never stored. Constraints reject bad rows whatever program sends them.
- **Generator** (`records/generate.py`): the same seed gives the same rows. Courses differ
  in popularity, a quarter of offerings are full, 3% of students never enrolled, and 7%
  of grades are missing, mostly because the newest semester is not marked yet.
- **Queries** (`sql/queries/`): plain SQL files. Values are always parameters. The first
  wording of each rewritten query is kept in `sql/before/`.
- **Enrolment** (`records/enrol.py`): `SELECT ... FOR UPDATE` on the offering makes rivals
  for the same offering wait. The count is a separate statement after the lock, because
  READ COMMITTED takes a new snapshot per statement. A count inside the locking
  statement, or under REPEATABLE READ, uses the snapshot from before the wait and misses
  the place just taken. `tests/test_enrol.py` shows both mistakes.

## Results

Median of 9 runs after one discarded run. The full `EXPLAIN (ANALYZE, BUFFERS)` output is in
`plans/`. After each change the original was measured again and was still slow, so the
gain is not a warmer cache.

| Query | Before | After | Before, again | Reason |
|---|---|---|---|---|
| Course pairs (8) | 2794 ms | 1031 ms | 2909 ms | Rewrite: dropping repeat attempts first avoids sorting 5.4 million joined rows on disk |
| Offering sizes (2) | 499 ms | 46 ms | 499 ms | Rewrite: count first, then join 2,000 rows instead of 1,000,000 |
| Top three (5) | 476 ms | 12 ms | 475 ms | Index on `(offering_id, grade DESC)` plus rewrite: read about 4 entries per offering |
| Free places (3) | 81 ms | 10 ms | 81 ms | Index on `(offering_id)`: read one semester, from the index alone |
| Student averages (4) | 367 ms | 298 ms | 376 ms | Covering index, **rejected**: 39 MB to maintain for a fifth less time |

- An index is not always the answer. For offering sizes it reached only 392 ms, and the
  rewrite ignores it: a query that needs every row is cheaper with a full scan.
- For the top three, the index alone reached 209 ms. The rest came from the rewrite.

50 connections competing for the last 10 places, 500 rounds each (`results/overfill.txt`):

| | Overfilled rounds | Students accepted for 10 places |
|---|---|---|
| With `FOR UPDATE` | 0 of 500 | always 10 |
| Without it | 500 of 500 | 35 to 50 |

Measured on an Intel Core i7-14700HX (mixed performance and efficiency cores), Linux 7.3,
PostgreSQL 18.7 with default settings, on a laptop with a desktop session running. All data
fitted in memory, so these times do not include reading from disk.

## Known limits

- Only `enrol()` checks the capacity. A direct `INSERT`, or lowering a capacity below the
  number of students, can still overfill an offering.
- Enrolments in one offering happen one at a time, which is the price of the lock.
- A repeated course counts in the average once per attempt.
- The query files use psycopg's `%(name)s` parameters, so `psql` cannot run them as they are.
