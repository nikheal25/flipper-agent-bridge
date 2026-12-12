"""bridge.cron: parsing, matching a minute, the next run, the short text for the device."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from bridge import cron


def dt(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%d %H:%M")


# 2025-01-01 is a Wednesday; 2025-01-05 a Sunday; 2025-01-06 a Monday.


def test_star_matches_every_minute():
    s = cron.parse("* * * * *")
    assert s.matches(dt("2025-01-01 00:00")) and s.matches(dt("2025-07-19 13:37"))
    assert s.next_after(dt("2025-01-01 10:00")) == dt("2025-01-01 10:01")


def test_fixed_time_on_weekdays():
    s = cron.parse("0 9 * * 1-5")
    assert s.matches(dt("2025-01-06 09:00"))  # Monday
    assert not s.matches(dt("2025-01-06 09:01"))
    assert not s.matches(dt("2025-01-05 09:00"))  # Sunday
    assert s.next_after(dt("2025-01-03 09:00")) == dt("2025-01-06 09:00")  # Friday 09:00 -> Monday
    assert s.next_after(dt("2025-01-06 08:59")) == dt("2025-01-06 09:00")


def test_seconds_do_not_matter():
    s = cron.parse("30 14 * * *")
    assert s.matches(datetime(2025, 1, 1, 14, 30, 59, 999))
    assert s.next_after(datetime(2025, 1, 1, 14, 29, 59)) == dt("2025-01-01 14:30")
    assert s.next_after(datetime(2025, 1, 1, 14, 30, 1)) == dt("2025-01-02 14:30")  # strictly after


def test_lists_ranges_and_steps():
    s = cron.parse("0,15,30-32 */6 * * *")
    assert s.minutes == {0, 15, 30, 31, 32}
    assert s.hours == {0, 6, 12, 18}
    assert cron.parse("*/15 * * * *").minutes == {0, 15, 30, 45}
    assert cron.parse("10-30/10 * * * *").minutes == {10, 20, 30}
    assert cron.parse("50/5 * * * *").minutes == {50, 55}  # from 50 to the end of the field
    assert cron.parse("* * 1-31/10 * *").days == {1, 11, 21, 31}


def test_sunday_is_zero_and_seven():
    for text in ("0 8 * * 0", "0 8 * * 7", "0 8 * * sun", "0 8 * * SUN"):
        s = cron.parse(text)
        assert s.weekdays == {0}, text
        assert s.matches(dt("2025-01-05 08:00")) and not s.matches(dt("2025-01-06 08:00"))
    assert cron.parse("0 8 * * 5-7").weekdays == {5, 6, 0}
    assert cron.parse("0 8 * * mon-fri").weekdays == {1, 2, 3, 4, 5}


def test_month_names_and_numbers():
    assert cron.parse("0 0 1 jan,Jul *").months == {1, 7}
    s = cron.parse("0 0 1 12 *")
    assert s.next_after(dt("2025-01-01 00:00")) == dt("2025-12-01 00:00")


def test_day_of_month_and_day_of_week_both_set_is_or():
    s = cron.parse("0 12 13 * 5")  # the 13th, or any Friday
    assert s.matches(dt("2025-01-13 12:00"))  # a Monday, the 13th
    assert s.matches(dt("2025-01-03 12:00"))  # a Friday, not the 13th
    assert not s.matches(dt("2025-01-14 12:00"))
    assert s.next_after(dt("2025-01-03 12:00")) == dt("2025-01-10 12:00")


def test_only_one_day_field_set_is_and():
    assert not cron.parse("0 12 13 * *").matches(dt("2025-01-03 12:00"))
    assert not cron.parse("0 12 * * 5").matches(dt("2025-01-13 12:00"))
    # a stepped star still counts as unrestricted, as in cron
    s = cron.parse("0 12 */2 * 5")
    assert s.matches(dt("2025-01-03 12:00")) and not s.matches(dt("2025-01-10 12:00"))


def test_next_run_crosses_month_and_year_ends():
    s = cron.parse("59 23 31 * *")
    assert s.next_after(dt("2025-01-31 23:59")) == dt("2025-03-31 23:59")  # February has no 31st
    assert cron.parse("0 0 1 1 *").next_after(dt("2025-01-01 00:00")) == dt("2026-01-01 00:00")


def test_leap_day_and_impossible_dates():
    assert cron.parse("0 0 29 2 *").next_after(dt("2025-01-01 00:00")) == dt("2028-02-29 00:00")
    assert cron.parse("0 0 30 2 *").next_after(dt("2025-01-01 00:00")) is None


@pytest.mark.parametrize(
    ("alias", "same"),
    [
        ("@hourly", "0 * * * *"),
        ("@daily", "0 0 * * *"),
        ("@midnight", "0 0 * * *"),
        ("@weekdays", "0 9 * * 1-5"),
        ("@weekly", "0 0 * * 0"),
        ("@monthly", "0 0 1 * *"),
        ("@DAILY", "0 0 * * *"),
    ],
)
def test_aliases(alias, same):
    a, b = cron.parse(alias), cron.parse(same)
    assert (a.minutes, a.hours, a.days, a.months, a.weekdays) == (
        b.minutes,
        b.hours,
        b.days,
        b.months,
        b.weekdays,
    )
    assert a.text == alias


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("", "empty"),
        ("   ", "empty"),
        ("* * * *", "expected 5"),
        ("* * * * * *", "expected 5"),
        ("60 * * * *", "minute: 60 is outside 0-59"),
        ("* 24 * * *", "hour: 24 is outside 0-23"),
        ("* * 0 * *", "day of month: 0 is outside 1-31"),
        ("* * * 13 *", "month: 13 is outside 1-12"),
        ("* * * * 8", "day of week: 8 is outside 0-7"),
        ("*/0 * * * *", "step"),
        ("*/x * * * *", "step"),
        ("5-1 * * * *", "backwards"),
        ("1,,2 * * * *", "empty entry"),
        ("a * * * *", "not a number"),
        ("-1 * * * *", "not a number"),
        ("1.5 * * * *", "not a number"),
        ("* * * * funday", "not a number"),
        ("@yearly-ish", "unknown alias"),
        ("every day at nine", "expected 5"),
    ],
)
def test_invalid_text_is_rejected_with_a_clear_message(text, says):
    with pytest.raises(cron.CronError) as e:
        cron.parse(text)
    assert says in str(e.value)


def test_parse_rejects_non_text():
    with pytest.raises(cron.CronError):
        cron.parse(None)  # type: ignore[arg-type]


def test_count_between_is_exclusive_and_bounded():
    s = cron.parse("0 * * * *")
    assert s.count_between(dt("2025-01-01 09:00"), dt("2025-01-01 12:00")) == 2  # 10:00 and 11:00
    assert s.count_between(dt("2025-01-01 09:00"), dt("2025-01-01 09:30")) == 0
    assert (
        cron.parse("* * * * *").count_between(dt("2025-01-01 00:00"), dt("2025-02-01 00:00"), limit=50) == 50
    )


def test_short_when_fits_ten_characters():
    now = dt("2025-01-01 08:55")
    assert cron.short_when(None, now) == "-"
    assert cron.short_when(dt("2025-01-01 09:00"), now) == "in 5m"
    assert cron.short_when(now + timedelta(seconds=20), now) == "in 1m"
    assert cron.short_when(dt("2025-01-01 09:54"), now) == "in 59m"
    assert cron.short_when(dt("2025-01-01 17:30"), now) == "17:30"
    assert cron.short_when(dt("2025-01-02 07:00"), now) == "07:00"
    assert cron.short_when(dt("2025-01-06 09:00"), now) == "Mon 09:00"
    assert cron.short_when(dt("2025-11-16 09:00"), now) == "16 Nov"
    assert cron.short_when(dt("2024-12-31 09:00"), now) == "-"
    for when in (dt("2025-01-01 09:00"), dt("2025-01-07 23:59"), dt("2025-12-31 23:59")):
        assert len(cron.short_when(when, now)) <= 10


@pytest.mark.parametrize("text", ["² * * * *", "*/² * * * *", "1-³ * * * *", "٣ * * * *"])
def test_non_ascii_digits_are_a_cron_error(text):
    # "²".isdigit() is true and int("²") raises a plain ValueError; Arabic-Indic "٣" was taken as 3
    with pytest.raises(cron.CronError, match="not a number|step"):
        cron.parse(text)
