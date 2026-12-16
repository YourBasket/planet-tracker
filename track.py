#!/usr/bin/env python3
"""
track.py - the planet math. physical_display.py (OLED) and web_display.py both use this file.

Run it by itself to print where every planet is right now:
    python3 track.py
"""
import os
from datetime import datetime

from skyfield import almanac
from skyfield.api import Loader, wgs84

# ---------------- settings you can change ----------------
LOCATION_NAME = "Indianapolis, IN"      # shown on the displays
LAT, LON, ELEV_M = 39.77, -86.16, 220   # your location (degrees, degrees, meters)
# ----------------------------------------------------------

#          name       short  Skyfield key            color (used by the web app)
PLANETS = [
    ("Moon",    "Mo", "moon",               "#e8e8e8"),
    ("Mercury", "Me", "mercury",            "#b5a58f"),
    ("Venus",   "Ve", "venus",              "#f5e0a0"),
    ("Mars",    "Ma", "mars",               "#ff6b4a"),
    ("Jupiter", "Ju", "jupiter barycenter", "#e9b77c"),
    ("Saturn",  "Sa", "saturn barycenter",  "#f0d58a"),
    ("Uranus",  "Ur", "uranus barycenter",  "#8fe3e8"),
    ("Neptune", "Ne", "neptune barycenter", "#6f8cff"),
]

DIRS_SHORT = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
DIRS_LONG = ["North", "Northeast", "East", "Southeast",
             "South", "Southwest", "West", "Northwest"]

# Load the planet data once (downloads de421.bsp next to this file the first time)
_here = os.path.dirname(os.path.abspath(__file__))
_load = Loader(_here)
_ts = _load.timescale()
_eph = _load("de421.bsp")
_home = _eph["earth"] + wgs84.latlon(LAT, LON, elevation_m=ELEV_M)


def _height(alt):
    """Returns (short word, longer phrase) for how high something is."""
    if alt < 15:
        return "low", "low, near the horizon"
    if alt < 45:
        return "mid", "partway up the sky"
    if alt < 75:
        return "high", "high up"
    return "top", "almost straight overhead"


def _altaz(key, t):
    alt, az, dist = _home.at(t).observe(_eph[key]).apparent().altaz()
    # float() turns Skyfield's NumPy numbers into plain Python numbers,
    # so the results can be sent to the web page as JSON
    return float(alt.degrees), float(az.degrees), float(dist.au)


def sky_now():
    """
    Everything the displays need, as a plain dict:
    {
      "location": {"name": "Indianapolis, IN", "lat": .., "lon": ..},
      "time": "4:19 PM",
      "sky": "daytime" | "twilight" | "dark",
      "sun": {"alt": .., "az": ..},
      "moon_phase": 0-360 (0 new, 90 first quarter, 180 full, 270 last quarter),
      "planets": [ {name, short, color, alt, az, up, dir_short, dir_long,
                    height_short, height_long, hint, dist (AU)}, ... ]
    }
    """
    t = _ts.now()

    sun_alt, sun_az, sun_dist = _altaz("sun", t)
    moon_phase = float(almanac.moon_phase(_eph, t).degrees)   # angle between Moon and Sun
    if sun_alt > 0:
        sky = "daytime"
    elif sun_alt > -12:
        sky = "twilight"
    else:
        sky = "dark"

    planets = []
    for name, short, key, color in PLANETS:
        alt, az, dist = _altaz(key, t)
        up = alt > 0
        d = round(az / 45) % 8
        h_short, h_long = _height(alt)
        planets.append({
            "name": name,
            "short": short,
            "color": color,
            "alt": round(alt, 1),
            "az": round(az, 1),
            "dist": round(dist, 6),          # distance from you, in AU (1 AU = Earth to Sun)
            "up": up,
            "dir_short": DIRS_SHORT[d],
            "dir_long": DIRS_LONG[d],
            "height_short": h_short,
            "height_long": h_long,
            "hint": f"look {DIRS_LONG[d]}, {h_long}" if up else "below the horizon",
        })

    return {
        "location": {"name": LOCATION_NAME, "lat": LAT, "lon": LON},
        "time": datetime.now().strftime("%-I:%M %p"),
        "sky": sky,
        "sun": {"alt": round(sun_alt, 1), "az": round(sun_az, 1), "dist": round(sun_dist, 6)},
        "moon_phase": round(moon_phase, 1),
        "planets": planets,
    }


if __name__ == "__main__":
    data = sky_now()
    print(f"{data['location']['name']}  {data['time']} - it's {data['sky']}\n")
    names = ["New moon", "Waxing crescent", "First quarter", "Waxing gibbous",
             "Full moon", "Waning gibbous", "Last quarter", "Waning crescent"]
    print(f"Moon phase: {names[round(data['moon_phase'] / 45) % 8]}\n")
    for p in data["planets"]:
        if p["up"]:
            print(f"{p['name']}: {p['hint']}")
        else:
            print(f"{p['name']}: not visible right now (below the horizon)")
