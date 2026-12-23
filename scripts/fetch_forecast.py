#!/usr/bin/env python3
"""Fetch a seven-day snowfall forecast for each resort from Open-Meteo.

Usage: fetch_forecast.py <out forecast.json>

One request to the free Open-Meteo forecast API (no key) covers every resort, each at a
point on the upper mountain. Daily values are forecast new snowfall in inches, starting today
in the resort's local time. If any resort fails, the previous file is left untouched;
the page ignores a forecast that is more than two days old.
"""
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

# resort id -> (latitude, longitude, elevation in feet used for the forecast)
POINTS = {
    "winter-park": (39.874, -105.762, 10700),
    "aspen-snowmass": (39.190, -106.955, 10500),
    "snowbird-alta": (40.578, -111.645, 9500),
    "taos": (36.575, -105.445, 10500),
    "jackson-hole": (43.593, -110.865, 8900),
    "big-sky": (45.278, -111.425, 8900),
    "wolf-creek": (37.472, -106.793, 10800),
    "steamboat": (40.455, -106.760, 9350),
    "telluride": (37.915, -107.835, 10500),
}
DAYS = 7


def fetch_all():
    """One request for every resort; returns {resort id: [ {date, snow}, ... ]}."""
    ids = list(POINTS)
    q = urllib.parse.urlencode({
        "latitude": ",".join(str(POINTS[i][0]) for i in ids),
        "longitude": ",".join(str(POINTS[i][1]) for i in ids),
        "elevation": ",".join(str(round(POINTS[i][2] * 0.3048)) for i in ids),
        "daily": "snowfall_sum", "precipitation_unit": "inch", "timezone": "auto", "forecast_days": DAYS,
    }, safe=",")
    req = urllib.request.Request("https://api.open-meteo.com/v1/forecast?" + q,
                                 headers={"User-Agent": "Mozilla/5.0 (compatible; snow-report-reader/1.0)"})
    last = None
    for attempt in range(4):                              # the free service rate-limits shared addresses
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                results = json.loads(r.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(20 * (attempt + 1))
    else:
        raise last
    if isinstance(results, dict):
        results = [results]
    if len(results) != len(ids):
        raise ValueError(f"expected {len(ids)} locations, got {len(results)}")
    out = {}
    for rid, j in zip(ids, results):
        unit = (j.get("daily_units") or {}).get("snowfall_sum")
        if unit != "inch":
            raise ValueError(f"unexpected snowfall unit {unit!r}")
        if abs(j["latitude"] - POINTS[rid][0]) > 0.2 or abs(j["longitude"] - POINTS[rid][1]) > 0.2:
            raise ValueError(f"{rid}: forecast came back for a different place")
        days = []
        for date, snow in zip(j["daily"]["time"], j["daily"]["snowfall_sum"]):
            dt.date.fromisoformat(date)                  # must be a real date
            v = float(snow or 0)
            if not 0 <= v <= 120:
                raise ValueError(f"implausible daily snowfall {v}")
            days.append({"date": date, "snow": round(v, 1)})
        if len(days) != DAYS:
            raise ValueError(f"expected {DAYS} days, got {len(days)}")
        out[rid] = days
    return out


def main(out_path):
    resorts = {}
    for rid, days in fetch_all().items():
        resorts[rid] = {"elevFt": POINTS[rid][2], "days": days, "total": round(sum(d["snow"] for d in days), 1)}
        print(f'{rid:16s} {resorts[rid]["total"]:5.1f} in  ' + " ".join(f'{d["snow"]:4.1f}' for d in days))
    out = {"fetched": dt.datetime.now(dt.timezone.utc).date().isoformat(), "source": "Open-Meteo", "days": DAYS, "resorts": resorts}
    json.dump(out, open(out_path, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
