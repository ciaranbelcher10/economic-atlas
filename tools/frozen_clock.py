"""v2.0.40: fixed date for tests whose sample data ends on a fixed month.

    import frozen_clock; frozen_clock.freeze("2026-10-20", module, ...)

Each named module then sees that day from datetime.now() and date.today(). Without it a
freshness check that is right on the day the test is written fails a few weeks later.
"""
from datetime import date, datetime, timezone


def freeze(day, *modules):
    at = datetime.fromisoformat(day).replace(hour=12, tzinfo=timezone.utc)

    class Now(datetime):
        @classmethod
        def now(cls, tz=None):
            return at.astimezone(tz) if tz else at.replace(tzinfo=None)

        @classmethod
        def utcnow(cls):
            return at.replace(tzinfo=None)

    class Today(date):
        @classmethod
        def today(cls):
            return at.date()

    for m in modules:
        if getattr(m, "datetime", None) is datetime:
            m.datetime = Now
        if getattr(m, "date", None) is date:
            m.date = Today
