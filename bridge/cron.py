"""Five-field cron schedules in local time: parse, match one minute, find the next run.

Pure: no clock, no I/O. The fields are minute, hour, day of month, month, day of week. Each takes
`*`, a number, a range `a-b`, a list `a,b,c` and a step `*/n`, `a-b/n` or `a/n` (from a to the
field's end). Months and week days also take three-letter English names (`jan`, `mon`). Sunday is
0 or 7. When day of month and day of week are both restricted (neither starts with `*`), a day
matches when either does, as in cron. Aliases: see ALIASES.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

ALIASES = {
    "@hourly": "0 * * * *",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@weekdays": "0 9 * * 1-5",  # 09:00 Monday to Friday
    "@weekly": "0 0 * * 0",
    "@monthly": "0 0 1 * *",
}
_MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
_DAYS = {d: i for i, d in enumerate("sun mon tue wed thu fri sat".split())}
# name, lowest, highest, names
_FIELDS = (
    ("minute", 0, 59, {}),
    ("hour", 0, 23, {}),
    ("day of month", 1, 31, {}),
    ("month", 1, 12, _MONTHS),
    ("day of week", 0, 7, _DAYS),
)
SEARCH_DAYS = 366 * 8 + 2  # "0 0 29 2 *" can be eight years away (2096 -> 2104)


class CronError(ValueError):
    """The schedule text is not valid; the message says which field and why."""


def _number(text: str, name: str, lo: int, hi: int, names: dict[str, int]) -> int:
    key = text.strip().lower()
    if key in names:
        return names[key]
    if not (key.isascii() and key.isdigit()):  # "²".isdigit() is true and int() refuses it
        raise CronError(f"{name}: {text!r} is not a number")
    n = int(key)
    if not lo <= n <= hi:
        raise CronError(f"{name}: {n} is outside {lo}-{hi}")
    return n


def _field(text: str, name: str, lo: int, hi: int, names: dict[str, int]) -> frozenset[int]:
    values: set[int] = set()
    for part in text.split(","):
        if not part:
            raise CronError(f"{name}: empty entry in {text!r}")
        span, slash, step_text = part.partition("/")
        step = 1
        if slash:
            if not (step_text.isascii() and step_text.isdigit()) or int(step_text) < 1:
                raise CronError(f"{name}: step {step_text!r} must be a whole number above 0")
            step = int(step_text)
        if span == "*":
            first, last = lo, hi
        elif "-" in span:
            a, _, b = span.partition("-")
            first, last = _number(a, name, lo, hi, names), _number(b, name, lo, hi, names)
            if first > last:
                raise CronError(f"{name}: range {span!r} runs backwards")
        else:
            first = _number(span, name, lo, hi, names)
            last = hi if slash else first
        values.update(range(first, last + 1, step))
    return frozenset(values)


@dataclass(frozen=True)
class Schedule:
    text: str  # as the owner wrote it
    minutes: frozenset[int]
    hours: frozenset[int]
    days: frozenset[int]  # of the month, 1-31
    months: frozenset[int]
    weekdays: frozenset[int]  # 0 = Sunday ... 6 = Saturday
    day_restricted: bool
    weekday_restricted: bool

    def _day_matches(self, d: datetime) -> bool:
        if d.month not in self.months:
            return False
        dom = d.day in self.days
        dow = (d.weekday() + 1) % 7 in self.weekdays  # datetime: Monday = 0
        if self.day_restricted and self.weekday_restricted:
            return dom or dow
        return dom and dow

    def matches(self, when: datetime) -> bool:
        """True when the schedule runs in the minute `when` is in."""
        return when.minute in self.minutes and when.hour in self.hours and self._day_matches(when)

    def next_after(self, after: datetime) -> datetime | None:
        """The first matching minute strictly after `after`'s minute; None when no date ever
        matches (30 February)."""
        start = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
        day = start.replace(hour=0, minute=0)
        hours, minutes = sorted(self.hours), sorted(self.minutes)
        for _ in range(SEARCH_DAYS):
            if self._day_matches(day):
                for h in hours:
                    for m in minutes:
                        t = day.replace(hour=h, minute=m)
                        if t >= start:
                            return t
            day += timedelta(days=1)
        return None

    def count_between(self, after: datetime, before: datetime, limit: int = 1000) -> int:
        """How many runs fall strictly between the two minutes, counted up to `limit`."""
        n = 0
        end = before.replace(second=0, microsecond=0)
        t = self.next_after(after)
        while t is not None and t < end and n < limit:
            n += 1
            t = self.next_after(t)
        return n


def parse(text: str) -> Schedule:
    """The schedule for a cron line or an alias. Raises CronError with a message for the owner."""
    if not isinstance(text, str) or not text.strip():
        raise CronError("schedule is empty")
    raw = text.strip()
    expr = raw
    if raw.startswith("@"):
        if raw.lower() not in ALIASES:
            raise CronError(f"unknown alias {raw!r} (known: {' '.join(ALIASES)})")
        expr = ALIASES[raw.lower()]
    parts = expr.split()
    if len(parts) != 5:
        raise CronError(
            f"{len(parts)} field(s) in {raw!r}; expected 5: minute hour day-of-month month day-of-week"
        )
    sets = [_field(p, *spec) for p, spec in zip(parts, _FIELDS, strict=True)]
    weekdays = frozenset(d % 7 for d in sets[4])  # 7 is Sunday too
    return Schedule(
        raw,
        sets[0],
        sets[1],
        sets[2],
        sets[3],
        weekdays,
        not parts[2].startswith("*"),
        not parts[4].startswith("*"),
    )


def short_when(when: datetime | None, now: datetime) -> str:
    """A run time in at most 10 characters for the device: `in 5m` inside the hour, `09:00` in the
    next 24 hours, `Mon 09:00` in the next week, else `16 Nov`; `-` for no run."""
    if when is None:
        return "-"
    delta = when - now
    if delta < timedelta(0):
        return "-"
    if delta < timedelta(hours=1):
        return f"in {max(1, -(-int(delta.total_seconds()) // 60))}m"
    if delta < timedelta(hours=24):
        return when.strftime("%H:%M")
    if delta < timedelta(days=7):
        return f"{'Mon Tue Wed Thu Fri Sat Sun'.split()[when.weekday()]} {when:%H:%M}"
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return f"{when.day} {months[when.month - 1]}"
