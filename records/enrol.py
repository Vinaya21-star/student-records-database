"""Enrol a student without ever overfilling the offering."""

from enum import Enum

from psycopg import errors
from psycopg.pq import TransactionStatus

# The default, but a server or a connection can be set up differently. REPEATABLE
# READ would keep one snapshot for the whole transaction and count too few rows
# after waiting for the lock.
READ_COMMITTED = "SET TRANSACTION ISOLATION LEVEL READ COMMITTED"

# FOR UPDATE makes every other enrolment in this offering wait here until our
# transaction ends. Other offerings are different rows, so they do not wait.
LOCK_OFFERING = "SELECT capacity FROM offerings WHERE id = %s FOR UPDATE"

ALREADY_ENROLLED = "SELECT 1 FROM enrolments WHERE student_id = %s AND offering_id = %s"

# This must stay a separate statement, sent after the lock is held. READ
# COMMITTED takes a new snapshot for each statement, so this count sees the
# rows of whoever held the lock before us. A count inside LOCK_OFFERING would
# use the snapshot from before the wait and miss them.
COUNT_TAKEN = "SELECT count(*) FROM enrolments WHERE offering_id = %s"

INSERT = "INSERT INTO enrolments (student_id, offering_id) VALUES (%s, %s)"


class Result(Enum):
    ENROLLED = "enrolled"
    FULL = "full"
    ALREADY_ENROLLED = "already enrolled"
    NO_SUCH_OFFERING = "no such offering"
    NO_SUCH_STUDENT = "no such student"


def enrol(conn, student_id, offering_id):
    """Take one place, or say why not. Runs as its own transaction."""
    return enrol_reading_capacity_with(LOCK_OFFERING, conn, student_id, offering_id)


def enrol_reading_capacity_with(capacity_query, conn, student_id, offering_id):
    """The steps of enrol(). Only the overfill experiment passes another query,
    so that the missing FOR UPDATE is the one thing that differs."""
    # Inside a caller's transaction we could not choose the isolation level,
    # and the lock would be held until the caller finished.
    if conn.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("enrol() needs a connection with no open transaction")

    try:
        # Commits at the end of the block, or rolls back if it raises. The
        # early returns have written nothing, so committing only frees the lock.
        with conn.transaction():
            conn.execute(READ_COMMITTED)
            offering = conn.execute(capacity_query, (offering_id,)).fetchone()
            if offering is None:
                return Result.NO_SUCH_OFFERING
            # Asked before the count, so that a student who already has a place
            # in a full offering is not told that it is full.
            if conn.execute(ALREADY_ENROLLED, (student_id, offering_id)).fetchone():
                return Result.ALREADY_ENROLLED
            taken = conn.execute(COUNT_TAKEN, (offering_id,)).fetchone()[0]
            if taken >= offering[0]:
                return Result.FULL
            conn.execute(INSERT, (student_id, offering_id))
            return Result.ENROLLED
    except errors.ForeignKeyViolation:
        # The offering exists and is locked, so only the student can be missing.
        return Result.NO_SUCH_STUDENT
