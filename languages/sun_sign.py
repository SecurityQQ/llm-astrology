"""Sun sign (tropical zodiac) for a moment in time, from the Sun's apparent longitude.

Low-precision solar formula from Meeus, "Astronomical Algorithms", ch. 25: good to about 0.01 degrees,
which is about 15 minutes of time. No model in the lineup was listed that close to a sign change.
"""
import datetime as D
import math

SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]


def sun_longitude(t):
    T = (t - D.datetime(2000, 1, 1, 12, tzinfo=D.timezone.utc)).total_seconds() / 86400 / 36525
    L = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    M = math.radians(357.52911 + 35999.05029 * T)
    c = (1.914602 - 0.004817 * T) * math.sin(M) + 0.019993 * math.sin(2 * M) + 0.000289 * math.sin(3 * M)
    return (L + c - 0.00569 - 0.00478 * math.sin(math.radians(125.04 - 1934.136 * T))) % 360


sign_at = lambda t: SIGNS[int(sun_longitude(t) // 30)]


def sun_sign(date, at=""):
    """`at` is the exact UTC time if known. With only a date, the sign must hold for that whole UTC day."""
    if at:
        return sign_at(D.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=D.timezone.utc))
    day = D.datetime.fromisoformat(date).replace(tzinfo=D.timezone.utc)
    a, b = sign_at(day), sign_at(day + D.timedelta(days=1))
    assert a == b, f"{date}: the Sun changes sign that day, so the exact time is needed"
    return a
