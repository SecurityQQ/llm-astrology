"""Cast each model's birth chart from its release time with a JPL ephemeris, and write charts.json.

Tropical zodiac, geocentric apparent ecliptic longitude of date. No rising sign and no houses: those need a birthplace.
Birth time = listed_at_utc in ../openrouter/releases.tsv. Where only the date is known, the whole UTC day is checked:
degrees are for noon, and a body that changes sign during that day is marked uncertain.
Needs skyfield (pip install skyfield) and de440s.bsp from https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/
Usage: python3 -I charts.py path/to/de440s.bsp
"""
import datetime as D
import json
import sys
from pathlib import Path

from skyfield.api import load, load_file

HERE = Path(__file__).resolve().parent
SIGNS = "Aries Taurus Gemini Cancer Leo Virgo Libra Scorpio Sagittarius Capricorn Aquarius Pisces".split()
BODIES = {"Sun": "sun", "Moon": "moon", "Mercury": "mercury", "Venus": "venus", "Mars": "mars barycenter",
          "Jupiter": "jupiter barycenter", "Saturn": "saturn barycenter", "Uranus": "uranus barycenter",
          "Neptune": "neptune barycenter", "Pluto": "pluto barycenter"}
ts = load.timescale(builtin=True)
eph = load_file(sys.argv[1])
HOUR = D.timedelta(hours=1)


def longitude(body, t):
    pos = eph["earth"].at(ts.from_datetime(t)).observe(eph[BODIES[body]]).apparent()
    return pos.ecliptic_latlon(epoch="date")[1].degrees % 360


sign_at = lambda body, t: SIGNS[int(longitude(body, t) // 30)]


def sun_ingress(t):
    """The Sun sign change nearest to t, to the second."""
    found = []
    for step in (-1, 1):
        a = t
        while sign_at("Sun", a + step * 24 * HOUR) == sign_at("Sun", t):
            a += step * 24 * HOUR
        b, here = a + step * 24 * HOUR, sign_at("Sun", t)  # a is in the birth sign, b is past the change
        while abs(b - a) > D.timedelta(seconds=1):
            mid = a + (b - a) / 2
            a, b = (mid, b) if sign_at("Sun", mid) == here else (a, mid)
        found.append(b)
    return min(found, key=lambda x: abs(x - t))


def main():
    out = {}
    for line in (HERE / "../openrouter/releases.tsv").read_text().splitlines()[1:]:
        mid, day, _, listed = (line.split("\t") + [""])[:4]
        exact = bool(listed.strip())
        t = D.datetime.fromisoformat(listed.strip().replace("Z", "+00:00") if exact else day + "T12:00:00+00:00")
        start = D.datetime.fromisoformat(day + "T00:00:00+00:00")
        bodies = {}
        for b in BODIES:
            lon = longitude(b, t)
            day_signs = [] if exact else sorted({sign_at(b, start + k * HOUR) for k in range(25)}, key=SIGNS.index)
            bodies[b] = {"sign": SIGNS[int(lon // 30)], "deg": round(lon % 30, 2), "uncertain": len(day_signs) > 1}
            if len(day_signs) > 1:
                bodies[b]["possible"] = day_signs
        ing = sun_ingress(t)
        out[mid] = {"born": t.strftime("%Y-%m-%dT%H:%M:%SZ") if exact else day, "precision": "time" if exact else "date", "bodies": bodies,
                    "sun_change": {"at": ing.strftime("%Y-%m-%dT%H:%M:%SZ"), "hours_from_birth": round((ing - t).total_seconds() / 3600, 2)}}
    (HERE / "charts.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"charts.json: {len(out)} charts, {sum(c['precision'] == 'date' for c in out.values())} from a date only")


if __name__ == "__main__":
    main()
