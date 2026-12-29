from flask import Flask, render_template, request, jsonify, send_from_directory, Response, redirect, url_for
import functools
import hmac
import threading
import tempfile
import time
from urllib.parse import urlparse
import ephem
import math
from datetime import datetime, timedelta
import requests
from timezonefinder import TimezoneFinder
import pytz
import os
import re
import glob
import json
import random
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from dotenv import load_dotenv
import moon_video

load_dotenv(override=True)

app = Flask(__name__)

GA_MEASUREMENT_ID_RE = re.compile(r"^G-[A-Z0-9]+$")


@app.context_processor
def inject_google_analytics():
    """Every page loads Google Analytics when GA_MEASUREMENT_ID holds a valid GA4 ID."""
    ga_id = os.environ.get("GA_MEASUREMENT_ID", "").strip()
    return {"ga_measurement_id": ga_id if GA_MEASUREMENT_ID_RE.match(ga_id) else None}

ZODIAC_SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]

# Glyph symbols for display
ZODIAC_SYMBOLS = {
    "Aries": "♈", "Taurus": "♉", "Gemini": "♊", "Cancer": "♋",
    "Leo": "♌", "Virgo": "♍", "Libra": "♎", "Scorpio": "♏",
    "Sagittarius": "♐", "Capricorn": "♑", "Aquarius": "♒", "Pisces": "♓",
}

PLANET_SYMBOLS = {
    "Moon": "☽",
}

PLANETS = {
    "Moon": ephem.Moon,
}

# Tertiary progression: one day after birth = one sidereal month of life
SIDEREAL_MONTH_DAYS = 27.321661   # Tertiary I
# Minor progression: one sidereal month after birth = one year of life (converse of Tertiary I)
TROPICAL_YEAR_DAYS  = 365.242190  # Tertiary II


def ecliptic_longitude(planet_class, ephem_date):
    body = planet_class()
    body.compute(ephem_date)
    ecl = ephem.Ecliptic(body, epoch=ephem_date)
    return math.degrees(ecl.lon) % 360


def longitude_to_zodiac(lon_deg):
    sign_index = int(lon_deg / 30) % 12
    degree_in_sign = lon_deg % 30
    degrees = int(degree_in_sign)
    minutes = int((degree_in_sign - degrees) * 60)
    seconds = int(((degree_in_sign - degrees) * 60 - minutes) * 60)
    sign = ZODIAC_SIGNS[sign_index]
    return sign, degrees, minutes, seconds


def to_ephem_date(dt_utc):
    return ephem.Date(dt_utc.strftime("%Y/%m/%d %H:%M:%S"))


def localize(local_tz, naive_dt):
    """Attach local_tz to a naive datetime, resolving DST gaps/overlaps the same way /calculate does."""
    try:
        return local_tz.localize(naive_dt, is_dst=None)
    except pytz.exceptions.AmbiguousTimeError:
        return local_tz.localize(naive_dt, is_dst=False)
    except pytz.exceptions.NonExistentTimeError:
        return local_tz.localize(naive_dt + timedelta(hours=1), is_dst=True)


# ── Moon of Transit ──────────────────────────────────────────────────────────
# The Moon moves at most ~15.4°/day, so a 3-hour step (< 2°) can never skip a 30° sign.
MOON_SEARCH_STEP = timedelta(hours=3)
HOUSE_ORDINALS = ["1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th", "11th", "12th"]


def moon_sign_index(dt_utc):
    return int(ecliptic_longitude(ephem.Moon, to_ephem_date(dt_utc)) // 30) % 12


def moon_sign_boundary(dt_utc, sign_idx, forward=True):
    """Find when the Moon leaves (forward) or entered (backward) sign_idx, to within one second."""
    step = MOON_SEARCH_STEP if forward else -MOON_SEARCH_STEP
    inside, outside = dt_utc, dt_utc + step
    while moon_sign_index(outside) == sign_idx:
        inside, outside = outside, outside + step
    while abs((outside - inside).total_seconds()) > 1:
        mid = inside + (outside - inside) / 2
        if moon_sign_index(mid) == sign_idx:
            inside = mid
        else:
            outside = mid
    # Forward: first moment in the next sign. Backward: first moment in this sign.
    return outside if forward else inside


def resolve_timezone(lat, lon):
    tz_name = TimezoneFinder().timezone_at(lat=lat, lng=lon)
    if not tz_name:
        raise ValueError("Could not determine timezone for this location")
    return pytz.timezone(tz_name)


def moon_period_at(dt_utc):
    """The sign the Moon occupies at dt_utc, with the UTC moments it entered and will leave that sign."""
    sign_idx = moon_sign_index(dt_utc)
    return {
        "sign": ZODIAC_SIGNS[sign_idx],
        "start": moon_sign_boundary(dt_utc, sign_idx, forward=False),
        "end": moon_sign_boundary(dt_utc, sign_idx, forward=True),
    }


def moon_forecast_group(dt, start, end):
    """1 = dt falls before the midpoint of the start..end time frame, 2 = at or after it."""
    return 1 if dt < start + (end - start) / 2 else 2


def moon_of_transit(lat, lon, local_naive):
    """
    Moon of Transit: the tropical sign the Moon occupies at the given location and local date/time.
    Returns {"sign", "start", "end"}, with start/end as timezone-aware datetimes in the location's timezone.
    """
    local_tz = resolve_timezone(lat, lon)
    period = moon_period_at(localize(local_tz, local_naive).astimezone(pytz.utc))
    return {
        "sign": period["sign"],
        "start": period["start"].astimezone(local_tz),
        "end": period["end"].astimezone(local_tz),
    }


def moon_transit_table(lat, lon, local_naive, count=12):
    """The current Moon of Transit followed by the next count-1 signs, each with local start/end times."""
    current = moon_of_transit(lat, lon, local_naive)
    local_tz = pytz.timezone(current["start"].tzinfo.zone)
    periods = [current]
    while len(periods) < count:
        start = periods[-1]["end"]
        sign_idx = (ZODIAC_SIGNS.index(periods[-1]["sign"]) + 1) % 12
        end = moon_sign_boundary(start.astimezone(pytz.utc), sign_idx, forward=True)
        periods.append({"sign": ZODIAC_SIGNS[sign_idx], "start": start, "end": end.astimezone(local_tz)})
    return periods


def sun_sign_on(date_obj):
    """Natal Sun sign for a date of birth; noon UTC is used since no birth time is given."""
    noon_utc = pytz.utc.localize(datetime(date_obj.year, date_obj.month, date_obj.day, 12))
    sign, _, _, _ = longitude_to_zodiac(ecliptic_longitude(ephem.Sun, to_ephem_date(noon_utc)))
    return sign


# ── Secondary Progression ────────────────────────────────────────────────────
def secondary_progression(lat, lon, birth_naive, target_naive, body=ephem.Moon):
    """
    Secondary progression (day-for-a-year): each tropical year of life after birth equals one day
    of ephemeris time after birth. Returns the progressed body's (Moon by default, or ephem.Sun for the
    Progressed Sun page) sign and degree for target_naive.
    birth_naive and target_naive are local times at the birth location.
    """
    local_tz = resolve_timezone(lat, lon)
    birth_local = localize(local_tz, birth_naive)
    birth_utc = birth_local.astimezone(pytz.utc)
    target_utc = localize(local_tz, target_naive).astimezone(pytz.utc)

    elapsed_days = (target_utc - birth_utc).total_seconds() / 86400.0
    if elapsed_days < 0:
        raise ValueError("Progression date must be after birth date")

    age_years = elapsed_days / TROPICAL_YEAR_DAYS
    progressed_utc = birth_utc + timedelta(days=age_years)
    lon_deg = ecliptic_longitude(body, to_ephem_date(progressed_utc))
    sign, deg, mins, secs = longitude_to_zodiac(lon_deg)
    return {
        "local_tz": local_tz,
        "timezone": local_tz.zone,
        "birth_local": birth_local,
        "birth_utc": birth_utc,
        "age_years": age_years,
        "progressed_utc": progressed_utc,
        "longitude": lon_deg,
        "sign": sign,
        "degrees": deg,
        "minutes": mins,
        "seconds": secs,
    }


def progressed_sun_degree_period(p):
    """
    When (in the person's life, UTC) the progressed Sun of p (from secondary_progression with body=ephem.Sun)
    entered its current whole degree, and when it reaches the next one. The Sun never goes retrograde and moves
    about 1° per ephemeris day, so each degree lasts about one year of life. Returns (start_utc, end_utc).
    """
    birth_utc = p["birth_utc"]
    base_lon = p["longitude"]
    floor_lon = math.floor(base_lon)

    def ahead(t_utc):  # degrees the Sun has moved since the progressed moment (unwrapped around 0° Aries)
        return (ecliptic_longitude(ephem.Sun, to_ephem_date(t_utc)) - base_lon + 180) % 360 - 180

    def crossing(target):  # progressed (ephemeris) moment when ahead() == target, to within one second
        lo, hi = p["progressed_utc"], p["progressed_utc"]
        step = timedelta(days=1.1 if target > 0 else -1.1)  # > 1° of Sun motion
        while (ahead(hi) < target) if target > 0 else (ahead(hi) > target):
            lo, hi = hi, hi + step
        while abs((hi - lo).total_seconds()) > 1:
            mid = lo + (hi - lo) / 2
            if (ahead(mid) < target) == (target > 0):
                lo = mid
            else:
                hi = mid
        return hi

    def life_moment(progressed_utc):  # one ephemeris day after birth = one tropical year of life
        return birth_utc + timedelta(days=(progressed_utc - birth_utc).total_seconds() / 86400.0 * TROPICAL_YEAR_DAYS)

    start = life_moment(crossing(floor_lon - base_lon)) if base_lon > floor_lon else life_moment(p["progressed_utc"])
    end = life_moment(crossing(floor_lon + 1 - base_lon))
    return start, end


VERSION_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "version.json")


def read_version():
    """Version and release date-time from version.json (bumped by bump_version.py before each push)."""
    try:
        with open(VERSION_FILE, encoding="utf-8") as f:
            data = json.load(f)
        released = datetime.fromisoformat(data["datetime"]).strftime("%d/%m/%Y %H:%M")
        return {"version": data["version"], "datetime": released}
    except (OSError, ValueError, KeyError):
        return None


_engine = None


def get_engine():
    global _engine
    if _engine is not None:
        return _engine
    db_url = os.environ.get("ASTRO_DB_URL")
    if not db_url:
        return None
    if db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)
    elif db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+psycopg://", 1)
    _engine = create_engine(
        db_url,
        pool_size=2,          # connections kept open
        max_overflow=3,       # extra connections during a burst
        pool_timeout=10,      # seconds to wait for a free connection
        pool_recycle=300,     # replace connections after 5 minutes
        pool_pre_ping=True,   # replace dropped connections before use
    )
    return _engine


@app.route("/")
def index():
    return render_template("index.html", app_version=read_version())


@app.route("/favicon.ico")
def favicon():
    return send_from_directory(app.static_folder, "favicon.ico", mimetype="image/vnd.microsoft.icon")


# ── Place search ─────────────────────────────────────────────────────────────
# Photon (photon.komoot.io, OpenStreetMap data) is built for search-as-you-type. Nominatim's free service forbids
# autocomplete and blocks shared hosting IPs such as Render's (it then answers with an HTML page, not JSON), so it is
# only a fallback.
GEOCODE_HEADERS = {"User-Agent": "AstroOutlook/1.0 (+https://astrooutlook.com)", "Accept-Language": "en"}
PHOTON_URL = "https://photon.komoot.io"
PHOTON_PLACE_LAYERS = ["city", "locality", "district", "county", "state", "country"]
HEBREW_RE = re.compile(r"[\u0590-\u05FF]")


class GeocodeError(Exception):
    pass


def geocode_get_json(url, params):
    """GET a geocoder and return its JSON; GeocodeError (logged with the status) when it answers with anything else."""
    try:
        resp = requests.get(url, params=params, headers=GEOCODE_HEADERS, timeout=5)
    except requests.RequestException as exc:
        app.logger.warning("Geocoder %s unreachable: %s", url, type(exc).__name__)
        raise GeocodeError("unreachable") from exc
    if resp.status_code != 200 or "json" not in resp.headers.get("Content-Type", ""):
        app.logger.warning("Geocoder %s answered HTTP %s (%s): %r", url, resp.status_code,
                           resp.headers.get("Content-Type"), resp.text[:200])
        raise GeocodeError(f"HTTP {resp.status_code}")
    try:
        return resp.json()
    except ValueError as exc:
        raise GeocodeError("invalid JSON") from exc


def photon_place(feature):
    """{name, lat, lon} from a Photon feature: 'Herzliya, Tel-Aviv District, Israel'."""
    p = feature.get("properties", {})
    lon, lat = feature["geometry"]["coordinates"][:2]
    parts = []
    for part in (p.get("name"), p.get("city"), p.get("state"), p.get("country")):
        if part and part not in parts:
            parts.append(part)
    return {"name": ", ".join(parts), "lat": float(lat), "lon": float(lon)}


LOCATIONIQ_AUTOCOMPLETE_URL = "https://api.locationiq.com/v1/autocomplete"
LOCATIONIQ_PLACE_CLASSES = {"place", "boundary"}  # towns, cities, regions, countries; not shops, streets, etc.


def locationiq_places(query):
    """Hebrew search for places anywhere ("לונדון" finds London), from LocationIQ's autocomplete (OpenStreetMap data,
    which keeps Hebrew names of places abroad). [] when LOCATIONIQ_API_KEY is not set, or on any failure (logged).
    The key stays on the server: the free plan cannot restrict it to the site's address."""
    key = os.environ.get("LOCATIONIQ_API_KEY", "").strip()
    if not key:
        return []
    try:
        data = geocode_get_json(LOCATIONIQ_AUTOCOMPLETE_URL,
                                {"key": key, "q": query[:200], "limit": 10, "accept-language": "he",
                                 "dedupe": 1, "normalizecity": 1})
    except GeocodeError:
        return []
    places = []
    for item in data if isinstance(data, list) else []:
        try:
            if item.get("class") not in LOCATIONIQ_PLACE_CLASSES:
                continue
            addr = item.get("address") or {}
            parts = []
            for part in (item.get("display_place") or addr.get("name"), addr.get("city"), addr.get("state"),
                         addr.get("country")):
                if part and part not in parts:
                    parts.append(part)
            places.append({"name": ", ".join(parts) or item.get("display_name", ""),
                           "lat": float(item["lat"]), "lon": float(item["lon"]), "source": "locationiq"})
        except (KeyError, TypeError, ValueError):
            continue
    return places


def search_places(query):
    """Up to 6 places for a typed query. A query in Hebrew gets Hebrew names: first LocationIQ (places anywhere, when
    LOCATIONIQ_API_KEY is set; results carry source = 'locationiq', and the page then shows "Search by LocationIQ.com",
    which its free plan requires), else Photon with lang=default, which returns each place's local name: Hebrew in
    Israel, but places abroad are not found by their Hebrew names."""
    hebrew = bool(HEBREW_RE.search(query))
    places = locationiq_places(query) if hebrew else []
    if places:
        return dedupe_places(places)
    try:
        data = geocode_get_json(f"{PHOTON_URL}/api/",
                                [("q", query), ("limit", 10), ("lang", "default" if hebrew else "en")]
                                + [("layer", layer) for layer in PHOTON_PLACE_LAYERS])
        places = [photon_place(f) for f in data.get("features", []) if f.get("geometry")]
    except (GeocodeError, KeyError, TypeError, ValueError, IndexError):
        data = geocode_get_json("https://nominatim.openstreetmap.org/search",
                                {"q": query, "format": "json", "limit": 6, "addressdetails": 1,
                                 "accept-language": "he" if hebrew else "en"})
        places = [{"name": item["display_name"], "lat": float(item["lat"]), "lon": float(item["lon"])} for item in data]
    return dedupe_places(places)


def dedupe_places(places):
    unique, seen = [], set()
    for place in places:  # Photon often lists a town twice (boundary + place node)
        if place["name"] and place["name"] not in seen:
            seen.add(place["name"])
            unique.append(place)
    return unique[:6]


def reverse_place(lat, lon):
    try:
        data = geocode_get_json(f"{PHOTON_URL}/reverse", {"lat": lat, "lon": lon, "lang": "en"})
        feature = data["features"][0]
        p = feature["properties"]
        city = p.get("city") or (p.get("name") if p.get("type") in ("city", "locality", "district") else None)
        parts = [x for x in (city, p.get("state"), p.get("country")) if x]
        lon_f, lat_f = feature["geometry"]["coordinates"][:2]
        return {"name": ", ".join(parts) or p.get("name") or "", "lat": float(lat_f), "lon": float(lon_f)}
    except (GeocodeError, KeyError, TypeError, ValueError, IndexError):
        item = geocode_get_json("https://nominatim.openstreetmap.org/reverse",
                                {"lat": lat, "lon": lon, "format": "json", "zoom": 10, "addressdetails": 1,
                                 "accept-language": "en"})
        if "error" in item:
            return None
        addr = item.get("address", {})
        city = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("municipality") or addr.get("county")
        parts = [p for p in (city, addr.get("state"), addr.get("country")) if p]
        return {"name": ", ".join(parts) if parts else item["display_name"],
                "lat": float(item["lat"]), "lon": float(item["lon"])}


@app.route("/geocode")
def geocode():
    query = request.args.get("q", "").strip()
    if len(query) < 2:
        return jsonify([])
    if request.args.get("source") == "locationiq":
        # The browser's Hebrew search (static/places.js): LocationIQ only, [] when it is not set up or finds nothing
        return jsonify(dedupe_places(locationiq_places(query)))
    try:
        return jsonify(search_places(query))
    except (GeocodeError, KeyError, TypeError, ValueError):
        return jsonify({"error": "Place search is unavailable right now; please try again in a moment."}), 503


@app.route("/reverse-geocode")
def reverse_geocode():
    try:
        lat = float(request.args.get("lat"))
        lon = float(request.args.get("lon"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid coordinates"}), 400
    try:
        place = reverse_place(lat, lon)
    except (GeocodeError, KeyError, TypeError, ValueError):
        return jsonify({"error": "Place lookup is unavailable right now."}), 503
    if place is None:
        return jsonify({"error": "No place found here"}), 404
    return jsonify(place)


@app.route("/sun-sign")
def sun_sign_lookup():
    try:
        date_obj = datetime.strptime(request.args.get("date", ""), "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Invalid date"}), 400
    sign = sun_sign_on(date_obj)
    return jsonify({"sign": sign, "symbol": ZODIAC_SYMBOLS[sign]})


@app.route("/timezone")
def get_timezone():
    try:
        lat = float(request.args.get("lat"))
        lon = float(request.args.get("lon"))
        tf = TimezoneFinder()
        tz_name = tf.timezone_at(lat=lat, lng=lon)
        return jsonify({"timezone": tz_name or "UTC"})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400


@app.route("/moon-transit")
def moon_transit_page():
    return render_template("moon_transit.html")


@app.route("/moon-transit/calculate", methods=["POST"])
def moon_transit_calculate():
    data = request.get_json() or {}

    required = ["lat", "lon", "date", "time"]
    missing = [f for f in required if f not in data or str(data[f]).strip() == ""]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    try:
        lat = float(data["lat"])
        lon = float(data["lon"])
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid coordinates"}), 400

    try:
        local_naive = datetime.strptime(f"{data['date']} {data['time']}", "%Y-%m-%d %H:%M")
    except ValueError:
        return jsonify({"error": "Invalid date or time"}), 400

    sun_sign = None
    if str(data.get("dob") or "").strip():
        try:
            sun_sign = sun_sign_on(datetime.strptime(data["dob"], "%Y-%m-%d").date())
        except ValueError:
            return jsonify({"error": "Invalid date of birth"}), 400

    try:
        periods = moon_transit_table(lat, lon, local_naive)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    def fmt(dt):
        return dt.strftime("%a %d/%m/%Y %H:%M")

    selected = localize(pytz.timezone(periods[0]["start"].tzinfo.zone), local_naive)

    rows = []
    for p in periods:
        midpoint = p["start"] + (p["end"] - p["start"]) / 2
        row = {
            "sign": p["sign"],
            "sign_symbol": ZODIAC_SYMBOLS[p["sign"]],
            "start": fmt(p["start"]),
            "end": fmt(p["end"]),
            "midpoint": fmt(midpoint.astimezone(p["start"].tzinfo)),
            "duration_hours": round((p["end"] - p["start"]).total_seconds() / 3600, 1),
            # 1 = selected date/time falls in the first half of this sign's time frame, 2 = second half
            "forecast_group": moon_forecast_group(selected, p["start"], p["end"]),
        }
        if sun_sign:
            house = (ZODIAC_SIGNS.index(p["sign"]) - ZODIAC_SIGNS.index(sun_sign)) % 12
            row["house"] = HOUSE_ORDINALS[house]
            row["house_number"] = house + 1
        rows.append(row)

    current = periods[0]
    return jsonify(
        {
            "timezone": str(current["start"].tzinfo.zone),
            "selected_local": local_naive.strftime("%a %d/%m/%Y %H:%M"),
            "current": rows[0],
            "sun_sign": sun_sign,
            "sun_sign_symbol": ZODIAC_SYMBOLS.get(sun_sign, ""),
            "periods": rows,
        }
    )


@app.route("/secondary-progression")
def secondary_progression_page():
    return render_template("secondary_progression.html")


def day_for_a_year_request(data, body):
    """Validate a Secondary Progression / Progressed Sun form and calculate it: (p, None) or (None, error response)."""
    required = ["lat", "lon", "birth_date", "birth_time", "progression_date"]
    missing = [f for f in required if f not in data or str(data[f]).strip() == ""]
    if missing:
        return None, (jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400)

    try:
        lat = float(data["lat"])
        lon = float(data["lon"])
    except (ValueError, TypeError):
        return None, (jsonify({"error": "Invalid coordinates"}), 400)

    prog_time_str = data.get("progression_time", "12:00") or "12:00"
    try:
        birth_naive = datetime.strptime(f"{data['birth_date']} {data['birth_time']}", "%Y-%m-%d %H:%M")
        target_naive = datetime.strptime(f"{data['progression_date']} {prog_time_str}", "%Y-%m-%d %H:%M")
    except ValueError:
        return None, (jsonify({"error": "Invalid date or time"}), 400)

    try:
        return secondary_progression(lat, lon, birth_naive, target_naive, body), None
    except ValueError as exc:
        return None, (jsonify({"error": str(exc)}), 400)


@app.route("/secondary-progression/calculate", methods=["POST"])
def secondary_progression_calculate():
    data = request.get_json() or {}
    p, error = day_for_a_year_request(data, ephem.Moon)
    if error:
        return error

    return jsonify(
        {
            "timezone": p["timezone"],
            "birth_local": p["birth_local"].strftime("%Y-%m-%d %H:%M %Z"),
            "birth_utc": p["birth_utc"].strftime("%Y-%m-%d %H:%M UTC"),
            "progression_date": data["progression_date"],
            "age_years": round(p["age_years"], 4),
            "progressed_chart_date_utc": p["progressed_utc"].strftime("%Y-%m-%d %H:%M:%S UTC"),
            "moon": {
                "planet": "Moon",
                "symbol": PLANET_SYMBOLS["Moon"],
                "longitude": round(p["longitude"], 4),
                "sign": p["sign"],
                "sign_symbol": ZODIAC_SYMBOLS[p["sign"]],
                "degrees": p["degrees"],
                "minutes": p["minutes"],
                "seconds": p["seconds"],
            },
        }
    )


@app.route("/progressed-sun")
def progressed_sun_page():
    return render_template("progressed_sun.html")


@app.route("/progressed-sun/calculate", methods=["POST"])
def progressed_sun_calculate():
    data = request.get_json() or {}
    p, error = day_for_a_year_request(data, ephem.Sun)
    if error:
        return error

    start_utc, end_utc = progressed_sun_degree_period(p)

    def local_date(dt_utc):
        return dt_utc.astimezone(p["local_tz"]).strftime("%d/%m/%Y")

    return jsonify(
        {
            "timezone": p["timezone"],
            "birth_local": p["birth_local"].strftime("%Y-%m-%d %H:%M %Z"),
            "birth_utc": p["birth_utc"].strftime("%Y-%m-%d %H:%M UTC"),
            "progression_date": data["progression_date"],
            "age_years": round(p["age_years"], 4),
            "progressed_chart_date_utc": p["progressed_utc"].strftime("%Y-%m-%d %H:%M:%S UTC"),
            "sun": {
                "planet": "Sun",
                "symbol": "☉",
                "longitude": round(p["longitude"], 4),
                "sign": p["sign"],
                "sign_symbol": ZODIAC_SYMBOLS[p["sign"]],
                "degrees": p["degrees"],
                "minutes": p["minutes"],
                "seconds": p["seconds"],
            },
            # The life dates (local, dd/mm/yyyy) of the current whole degree: its forecast holds for about a year
            "degree_period": {
                "start": local_date(start_utc),
                "end": local_date(end_utc),
                "start_before_birth": start_utc < p["birth_utc"],
            },
        }
    )


@app.route("/calculate", methods=["POST"])
def calculate():
    data = request.get_json()

    required = ["lat", "lon", "birth_date", "birth_time", "progression_date"]
    missing = [f for f in required if f not in data or str(data[f]).strip() == ""]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    try:
        lat = float(data["lat"])
        lon = float(data["lon"])
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid coordinates"}), 400

    tf = TimezoneFinder()
    tz_name = tf.timezone_at(lat=lat, lng=lon)
    if not tz_name:
        return jsonify({"error": "Could not determine timezone for this location"}), 400

    local_tz = pytz.timezone(tz_name)

    try:
        birth_naive = datetime.strptime(
            f"{data['birth_date']} {data['birth_time']}", "%Y-%m-%d %H:%M"
        )
        birth_local = local_tz.localize(birth_naive, is_dst=None)
    except pytz.exceptions.AmbiguousTimeError:
        # Ambiguous due to DST — ask client to specify; default to DST=False (standard time)
        birth_naive = datetime.strptime(
            f"{data['birth_date']} {data['birth_time']}", "%Y-%m-%d %H:%M"
        )
        birth_local = local_tz.localize(birth_naive, is_dst=False)
    except pytz.exceptions.NonExistentTimeError:
        # Clocks skipped this hour (spring forward) — shift forward
        birth_naive = datetime.strptime(
            f"{data['birth_date']} {data['birth_time']}", "%Y-%m-%d %H:%M"
        )
        birth_local = local_tz.localize(birth_naive + timedelta(hours=1), is_dst=True)

    birth_utc = birth_local.astimezone(pytz.utc)

    prog_time_str = data.get("progression_time", "12:00") or "12:00"
    try:
        prog_naive = datetime.strptime(
            f"{data['progression_date']} {prog_time_str}", "%Y-%m-%d %H:%M"
        )
        prog_local = local_tz.localize(prog_naive, is_dst=None)
    except pytz.exceptions.AmbiguousTimeError:
        prog_naive = datetime.strptime(
            f"{data['progression_date']} {prog_time_str}", "%Y-%m-%d %H:%M"
        )
        prog_local = local_tz.localize(prog_naive, is_dst=False)
    except pytz.exceptions.NonExistentTimeError:
        prog_naive = datetime.strptime(
            f"{data['progression_date']} {prog_time_str}", "%Y-%m-%d %H:%M"
        )
        prog_local = local_tz.localize(prog_naive + timedelta(hours=1), is_dst=True)

    prog_utc = prog_local.astimezone(pytz.utc)

    elapsed_days = (prog_utc - birth_utc).total_seconds() / 86400.0
    if elapsed_days < 0:
        return jsonify({"error": "Progression date must be after birth date"}), 400

    def compute_planets(progressed_utc):
        ephem_date = to_ephem_date(progressed_utc)
        planets_out = []
        for name, planet_class in PLANETS.items():
            try:
                lon = ecliptic_longitude(planet_class, ephem_date)
                sign, deg, mins, secs = longitude_to_zodiac(lon)
                planets_out.append(
                    {
                        "planet": name,
                        "symbol": PLANET_SYMBOLS.get(name, ""),
                        "longitude": round(lon, 4),
                        "sign": sign,
                        "sign_symbol": ZODIAC_SYMBOLS.get(sign, ""),
                        "degrees": deg,
                        "minutes": mins,
                        "seconds": secs,
                        "position": f"{deg}° {mins:02d}' {secs:02d}\" {sign}",
                    }
                )
            except Exception as exc:
                planets_out.append({"planet": name, "error": str(exc)})
        return planets_out

    # Tertiary I: 1 sidereal month of life = 1 day after birth
    t1_offset = elapsed_days / SIDEREAL_MONTH_DAYS
    t1_utc = birth_utc + timedelta(days=t1_offset)

    # Tertiary II (Minor progression): 1 year of life = 1 sidereal month after birth
    age_years = elapsed_days / TROPICAL_YEAR_DAYS
    t2_offset = age_years * SIDEREAL_MONTH_DAYS
    t2_utc = birth_utc + timedelta(days=t2_offset)

    # UTC offset at birth time for display
    utc_offset = birth_local.utcoffset()
    offset_hours = int(utc_offset.total_seconds() // 3600)
    offset_mins = int((utc_offset.total_seconds() % 3600) // 60)
    offset_str = f"UTC{offset_hours:+03d}:{offset_mins:02d}"

    return jsonify(
        {
            "timezone": tz_name,
            "utc_offset_at_birth": offset_str,
            "birth_local": birth_local.strftime("%Y-%m-%d %H:%M %Z"),
            "birth_utc": birth_utc.strftime("%Y-%m-%d %H:%M UTC"),
            "progression_date": data["progression_date"],
            "elapsed_days": round(elapsed_days, 4),
            "tertiary1": {
                "label": "Tertiary I (Sidereal Month)",
                "offset_days": round(t1_offset, 6),
                "progressed_chart_date_utc": t1_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "planets": compute_planets(t1_utc),
            },
            "tertiary2": {
                "label": "Tertiary II (Minor Progression)",
                "offset_days": round(t2_offset, 6),
                "progressed_chart_date_utc": t2_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "planets": compute_planets(t2_utc),
            },
        }
    )


def parse_sign_degree(args):
    sign_name = args.get("sign", "").strip()
    degree_raw = args.get("degree")

    if sign_name not in ZODIAC_SIGNS:
        return None, None, (jsonify({"error": "Unknown sign"}), 400)
    try:
        degree = int(degree_raw)
    except (TypeError, ValueError):
        return None, None, (jsonify({"error": "Invalid degree"}), 400)
    if not 0 <= degree <= 29:
        return None, None, (jsonify({"error": "Degree must be between 0 and 29"}), 400)

    sign_id = ZODIAC_SIGNS.index(sign_name) + 1
    return sign_name, sign_id, degree


@app.route("/forecast/tertiary1")
def tertiary1_forecast():
    sign_name, sign_id, degree = parse_sign_degree(request.args)
    if sign_name is None:
        return degree  # (response, status) error tuple

    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500

    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT f.forecast_id, t.forecast_text
                    FROM tbl_tertiary1_forecasts f
                    JOIN tbl_tertiary1_forecasts_texts t ON t.forecast_id = f.forecast_id
                    WHERE f.sign_id = :sign_id AND f.degree = :degree
                    """
                ),
                {"sign_id": sign_id, "degree": degree},
            ).fetchone()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    if row is None:
        return jsonify({"error": "No forecast found for this sign and degree."}), 404

    return jsonify(
        {
            "sign": sign_name,
            "degree": degree,
            "forecast_text": row.forecast_text,
            # The text's video from /admin/tertiary1-forecasts, or None
            "video": text_public_video("tertiary1", row.forecast_id),
        }
    )


@app.route("/forecast/tertiary2")
def tertiary2_forecast():
    sign_name, sign_id, degree = parse_sign_degree(request.args)
    if sign_name is None:
        return degree  # (response, status) error tuple

    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500

    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT f.tertiary, f.forecast_id, t.forecast_text
                    FROM tbl_tertiary2_forecasts f
                    JOIN tbl_tertiary2_forecasts_texts t ON t.forecast_id = f.forecast_id
                    WHERE f.sign_id = :sign_id AND f.degree = :degree
                    """
                ),
                {"sign_id": sign_id, "degree": degree},
            ).fetchone()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    if row is None:
        return jsonify({"error": "No forecast found for this sign and degree."}), 404

    return jsonify(
        {
            "sign": sign_name,
            "degree": degree,
            "tertiary": row.tertiary,
            "forecast_text": row.forecast_text,
            # The text's video from /admin/tertiary2-forecasts, or None
            "video": text_public_video("tertiary2", row.forecast_id),
        }
    )


@app.route("/forecast/secondary")
def secondary_forecast():
    sign_name, sign_id, degree = parse_sign_degree(request.args)
    if sign_name is None:
        return degree  # (response, status) error tuple

    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500

    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT f.forecast_id, t.forecast_text
                    FROM tbl_secondary_progression_forecasts f
                    JOIN tbl_secondary_progression_forecasts_texts t ON t.forecast_id = f.forecast_id
                    WHERE f.sign_id = :sign_id AND f.degree = :degree
                    """
                ),
                {"sign_id": sign_id, "degree": degree},
            ).fetchone()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    if row is None or not row.forecast_text:
        return jsonify({"error": "No forecast found for this sign and degree."}), 404

    return jsonify(
        {
            "sign": sign_name,
            "degree": degree,
            "forecast_text": row.forecast_text,
            # The text's video from /admin/secondary-forecasts, or None
            "video": text_public_video("secondary", row.forecast_id),
        }
    )


@app.route("/forecast/progressed-sun")
def progressed_sun_forecast():
    sign_name, sign_id, degree = parse_sign_degree(request.args)
    if sign_name is None:
        return degree  # (response, status) error tuple

    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500

    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT f.forecast_id, t.forecast_text
                    FROM tbl_progressed_sun_forecasts f
                    JOIN tbl_progressed_sun_forecasts_texts t ON t.forecast_id = f.forecast_id
                    WHERE f.sign_id = :sign_id AND f.degree = :degree
                    """
                ),
                {"sign_id": sign_id, "degree": degree},
            ).fetchone()
    except Exception as exc:
        app.logger.error("Progressed Sun forecast lookup failed: %s", exc)
        return jsonify({"error": "Progressed Sun forecasts are not available yet."}), 503

    if row is None or not row.forecast_text:
        return jsonify({"error": "No forecast found for this sign and degree."}), 404

    return jsonify(
        {
            "sign": sign_name,
            "degree": degree,
            "forecast_text": row.forecast_text,
            # The text's video from /admin/progressed-sun-forecasts, or None
            "video": text_public_video("progressed_sun", row.forecast_id),
        }
    )


@app.route("/forecast/moon-transit")
def moon_transit_forecast():
    try:
        house = int(request.args.get("house"))
        group = int(request.args.get("group"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid house or forecast group"}), 400
    if not 1 <= house <= 12:
        return jsonify({"error": "House must be between 1 and 12"}), 400
    if group not in (1, 2):
        return jsonify({"error": "Forecast group must be 1 or 2"}), 400

    try:
        forecast_text = fetch_moon_transit_forecast(house, group)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 500

    if not forecast_text:
        return jsonify({"error": "No forecast found for this house."}), 404

    return jsonify(
        {
            "house": HOUSE_ORDINALS[house - 1],
            "forecast_group": group,
            "forecast_text": forecast_text,
        }
    )


def moon_transit_for_dob(dob, now_utc):
    """Moon of Transit for a date of birth at now_utc: the Moon's period, the Sun sign, the house of the
    Moon counted from the Sun sign (whole signs) and the forecast group. Location is not needed: the
    Moon's sign at a moment is the same everywhere; a timezone only formats the times."""
    return moon_transit_for_sun_sign(sun_sign_on(dob), now_utc)


def moon_transit_for_sun_sign(sun_sign, now_utc):
    """Same as moon_transit_for_dob, from a Sun sign that is already known (English name)."""
    period = moon_period_at(now_utc)
    return {
        "period": period,
        "sun_sign": sun_sign,
        "house": (ZODIAC_SIGNS.index(period["sign"]) - ZODIAC_SIGNS.index(sun_sign)) % 12 + 1,
        "group": moon_forecast_group(now_utc, period["start"], period["end"]),
    }


def fetch_moon_transit_forecast(house, group):
    """Moon of Transit forecast text for a house (1-12) and forecast group, or None if there is none.
    Raises RuntimeError when the database is not configured or the query fails."""
    engine = get_engine()
    if engine is None:
        raise RuntimeError("ASTRO_DB_URL environment variable is not set.")
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT t.forecast_text
                    FROM tbl_moon_of_transit_daily_forecasts f
                    JOIN tbl_moon_of_transit_daily_forecasts_texts t ON t.forecast_id = f.forecast_id
                    WHERE f.moon_location = :house AND f.forecast_group = :group
                    """
                ),
                {"house": house, "group": group},
            ).fetchone()
    except Exception as exc:
        raise RuntimeError(str(exc)) from exc
    return row.forecast_text if row is not None else None


# ── Landing page (Hebrew, for ad campaigns) ──────────────────────────────────
MEDIA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media")
LANDING_INTRO_VIDEO = "videos/Intro_for_secondary_moon.mp4"
# Forecast videos: one per house + version (version = forecast group), in two shapes. File names:
#   house-01-v1-square.mp4 (1:1, wide screens)   house-01-v1-portrait.mp4 (9:16, phones)
# MOON_VIDEO_BASE_URL = where they live (public URL of the Cloudflare R2 bucket/folder); unset → media/videos/moon.
# With the R2_* settings (moon_video.py) the bucket is listed to see which file each house + group has, and
# videos can be uploaded from /admin/moon-forecasts. Without them, MOON_VIDEO_VERSIONS = versions that exist
# (default "1"); a group whose version is missing gets version 1.
MOON_VIDEO_LOCAL_DIR = os.path.join(MEDIA_DIR, "videos", "moon")
MOON_VIDEO_SHAPES = ("square", "portrait")
# Placeholder forecast videos while no per-house video is available
LANDING_FORECAST_VIDEO_GLOB = os.path.join(MEDIA_DIR, "videos", "video_demo_*.mp4")
LANDING_DEFAULT_TZ = "Asia/Jerusalem"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
DEFAULT_SITE_URL = "https://astrooutlook.com"


def site_url():
    """Public base URL for links in e-mails (the cron job has no request to take it from)."""
    return (os.environ.get("SITE_URL", "").strip() or DEFAULT_SITE_URL).rstrip("/")


def subscriber_token(purpose, landing_email_id):
    """Signed token for a subscriber's link ("unsubscribe", "visit" or "confirm"), or None when UNSUBSCRIBE_SECRET is
    not set. Signing the row id means a link cannot be guessed or changed to another person, and the purpose
    is signed too, so one kind of link can never be used as the other."""
    secret = os.environ.get("UNSUBSCRIBE_SECRET", "").strip()
    if not secret:
        return None
    msg = f"{purpose}:{landing_email_id}".encode()
    return hmac.new(secret.encode(), msg, "sha256").hexdigest()[:32]


def unsubscribe_token(landing_email_id):
    return subscriber_token("unsubscribe", landing_email_id)


def unsubscribe_url(landing_email_id):
    token = unsubscribe_token(landing_email_id)
    return f"{site_url()}/lp/moon/unsubscribe/{landing_email_id}/{token}" if token else None


def confirm_url(landing_email_id):
    """Link in the confirmation e-mail (double opt-in): updates start only after it is used."""
    token = subscriber_token("confirm", landing_email_id)
    return f"{site_url()}/lp/moon/confirm/{landing_email_id}/{token}" if token else None


def visit_url(landing_email_id):
    """Personal link to /lp/moon used in e-mails: the page opens with the subscriber's forecast and
    subscribed state on any device. The code is in the fragment (#), which browsers never send to the
    server, and the page removes it before analytics load."""
    token = subscriber_token("visit", landing_email_id)
    return f"{site_url()}/lp/moon#s={landing_email_id}.{token}" if token else None


# tbl_landing_emails.last_update_key: the start of a Moon sign period, in UTC, to the minute
UPDATE_KEY_FMT = "%Y-%m-%dT%H:%MZ"


def moon_update_key(period):
    return period["start"].astimezone(pytz.utc).strftime(UPDATE_KEY_FMT)


def current_moon_update_key():
    """Key of the Moon sign period now, or None if it cannot be worked out (sign-up must still succeed)."""
    try:
        return moon_update_key(moon_period_at(datetime.now(pytz.utc)))
    except Exception as exc:
        app.logger.error("Could not work out the current Moon period: %s", type(exc).__name__)
        return None


def landing_welcome_mode():
    """LANDING_WELCOME: off (default) | dry_run | on — the confirmation e-mail sent right after sign-up
    (double opt-in; the name is from when it was a welcome e-mail). With off, nobody can confirm."""
    mode = os.environ.get("LANDING_WELCOME", "").strip().lower()
    return mode if mode in ("off", "dry_run", "on") else "off"


# A confirmation e-mail is sent to the same address at most once in this period, so the sign-up form
# cannot be used to flood someone's inbox.
CONFIRM_RESEND_AFTER_MINUTES = 30


def claim_confirmation_send(landing_email_id):
    """Mark that a confirmation e-mail is going out, if the subscriber is still unconfirmed and none was
    sent recently. Returns True if this caller may send it."""
    with get_engine().begin() as conn:
        row = conn.execute(
            text(
                """
                UPDATE tbl_landing_emails SET confirm_sent_at = now()
                WHERE id = :id AND updates_active AND confirmed_at IS NULL
                  AND (confirm_sent_at IS NULL
                       OR confirm_sent_at < now() - make_interval(mins => :minutes))
                RETURNING id
                """
            ),
            {"id": landing_email_id, "minutes": CONFIRM_RESEND_AFTER_MINUTES},
        ).fetchone()
    return row is not None


def start_landing_confirmation(landing_email_id, email, sun_sign):
    """Send the confirmation e-mail in the background so the visitor does not wait for the mail provider."""
    mode = landing_welcome_mode()
    if mode == "off" or not sun_sign:
        return

    def work():
        import send_emails  # imported here: send_emails imports this module
        try:
            if claim_confirmation_send(landing_email_id):
                send_emails.send_confirmation(landing_email_id, email, sun_sign, dry_run=mode == "dry_run")
        except Exception as exc:  # never let a background failure surface anywhere but the log
            app.logger.error("Confirmation e-mail failed: %s", type(exc).__name__)

    threading.Thread(target=work, daemon=True).start()

ZODIAC_SIGNS_HE = {
    "Aries": "טלה", "Taurus": "שור", "Gemini": "תאומים", "Cancer": "סרטן",
    "Leo": "אריה", "Virgo": "בתולה", "Libra": "מאזניים", "Scorpio": "עקרב",
    "Sagittarius": "קשת", "Capricorn": "גדי", "Aquarius": "דלי", "Pisces": "דגים",
}


@app.route("/media/<path:filename>")
def media(filename):
    return send_from_directory(MEDIA_DIR, filename)


@app.route("/lp/moon")
def landing_moon():
    signs = [
        {"sign": s, "sign_he": ZODIAC_SIGNS_HE[s], "symbol": ZODIAC_SYMBOLS[s]}
        for s in ZODIAC_SIGNS
    ]
    pixel_id = os.environ.get("META_PIXEL_ID", "").strip()
    return render_template(
        "landing_moon.html",
        intro_video=LANDING_INTRO_VIDEO,
        # The admin's intro (/admin/general-videos, tag lp-moon-intro) in each shape it exists in; the page picks
        # one for the screen. Empty = the built-in intro_video file.
        intro_videos=list(general_videos(LANDING_INTRO_TAG).values()),
        signs=signs,
        meta_pixel_id=pixel_id if pixel_id.isdigit() else None,
        consent_email=os.environ.get("EMAIL_OF_CONSENT", "").strip() or None,
        site_url=site_url(),
    )


def parse_landing_dob(value):
    try:
        dob = datetime.strptime(str(value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        return None
    return dob if datetime(1900, 1, 1).date() <= dob <= datetime.now().date() else None


def save_landing_email(email, marketing_consent, sun_sign=None):
    """Store a landing page e-mail once, in lower case, with the visitor's Sun sign (English name; the
    date of birth itself is never stored). Updates start only after the address is confirmed (double
    opt-in, confirmed_at). A confirmed, active subscriber is protected from changes by anyone else who
    types the address: their Sun sign and consent are kept. An unconfirmed row takes the latest Sun sign;
    a returning subscriber (after unsubscribing) must confirm again. A new or returning subscriber is
    marked as having seen the current Moon sign. A failure is logged without the address and never
    blocks the visitor.

    Returns (id, kind, stored sun_sign) with kind "new", "reactivated", "pending" (active, not confirmed
    yet) or "existing" (active and confirmed), or None if it could not be saved."""
    engine = get_engine()
    if engine is None:
        app.logger.error("Could not save landing page e-mail: ASTRO_DB_URL is not set")
        return None
    try:
        with engine.begin() as conn:
            row = conn.execute(
                text(
                    """
                    WITH prev AS (SELECT updates_active FROM tbl_landing_emails WHERE email = :email)
                    INSERT INTO tbl_landing_emails (email, marketing_consent, sun_sign, last_update_key)
                    VALUES (:email, :consent, :sun_sign, :key)
                    ON CONFLICT (email) DO UPDATE
                    SET marketing_consent = CASE
                            WHEN tbl_landing_emails.updates_active AND tbl_landing_emails.confirmed_at IS NOT NULL
                            THEN tbl_landing_emails.marketing_consent
                            ELSE tbl_landing_emails.marketing_consent OR EXCLUDED.marketing_consent END,
                        sun_sign = CASE
                            WHEN tbl_landing_emails.updates_active AND tbl_landing_emails.confirmed_at IS NOT NULL
                            THEN COALESCE(tbl_landing_emails.sun_sign, EXCLUDED.sun_sign)
                            ELSE COALESCE(EXCLUDED.sun_sign, tbl_landing_emails.sun_sign) END,
                        last_update_key = CASE WHEN tbl_landing_emails.updates_active
                                               THEN COALESCE(tbl_landing_emails.last_update_key,
                                                             EXCLUDED.last_update_key)
                                               ELSE EXCLUDED.last_update_key END,
                        confirmed_at = CASE WHEN tbl_landing_emails.updates_active
                                            THEN tbl_landing_emails.confirmed_at END,
                        updates_active = true,
                        unsubscribed_at = NULL
                    RETURNING id, sun_sign, (SELECT updates_active FROM prev) AS prev_active,
                              confirmed_at IS NOT NULL AS confirmed
                    """
                ),
                {"email": email.lower(), "consent": marketing_consent, "sun_sign": sun_sign,
                 "key": current_moon_update_key()},
            ).fetchone()
    except Exception as exc:
        app.logger.error("Could not save landing page e-mail: %s", type(exc).__name__)
        return None
    if row.prev_active is None:
        kind = "new"
    elif not row.prev_active:
        kind = "reactivated"
    else:
        kind = "existing" if row.confirmed else "pending"
    return row.id, kind, row.sun_sign


@app.route("/lp/moon/sign", methods=["POST"])
def landing_moon_sign():
    dob = parse_landing_dob((request.get_json() or {}).get("dob"))
    if dob is None:
        return jsonify({"error": "תאריך הלידה אינו תקין."}), 400
    sign = sun_sign_on(dob)
    return jsonify({"sign": sign, "sign_he": ZODIAC_SIGNS_HE[sign], "symbol": ZODIAC_SYMBOLS[sign]})


@app.route("/lp/moon/subscribe", methods=["POST"])
def landing_moon_subscribe():
    data = request.get_json() or {}
    email = str(data.get("email") or "").strip()
    if len(email) > 254 or not EMAIL_RE.match(email):
        return jsonify({"error": "כתובת המייל אינה תקינה."}), 400
    dob = parse_landing_dob(data.get("dob"))  # used only to work out the Sun sign; not stored
    sun_sign = sun_sign_on(dob) if dob else None
    saved = save_landing_email(email, data.get("marketing_consent") is True, sun_sign)
    # A confirmation e-mail for anyone not confirmed yet (at most once per CONFIRM_RESEND_AFTER_MINUTES);
    # an already confirmed address gets nothing. The answer is the same either way, so the form never
    # tells whether an address is subscribed.
    if saved and saved[1] in ("new", "reactivated", "pending"):
        start_landing_confirmation(saved[0], email.lower(), saved[2])
    if saved and saved[1] == "reactivated":
        log_landing_event(saved[0], email.lower(), "resubscribed", "sign-up; awaiting confirmation")
    return jsonify({"ok": True})


VISIT_CODE_RE = re.compile(r"(\d{1,18})\.([0-9a-f]{32})")


@app.route("/lp/moon/visit", methods=["POST"])
def landing_moon_visit():
    """The personal link from an e-mail (#s=<id>.<token>): returns the subscriber's address, their
    status (active = confirmed and receiving updates, pending = not confirmed yet, unsubscribed), their
    Sun sign and the current forecast. Read-only."""
    data = request.get_json() or {}
    m = VISIT_CODE_RE.fullmatch(str(data.get("s") or ""))
    expected = subscriber_token("visit", int(m.group(1))) if m else None
    if expected is None or not hmac.compare_digest(expected, m.group(2)):
        return jsonify({"error": "הקישור אינו תקף."}), 404
    engine = get_engine()
    if engine is None:
        return jsonify({"error": "השירות אינו זמין כרגע."}), 503
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT email, sun_sign, updates_active, confirmed_at FROM tbl_landing_emails WHERE id = :id"),
                {"id": int(m.group(1))},
            ).fetchone()
    except Exception as exc:
        app.logger.error("Could not read landing subscriber: %s", type(exc).__name__)
        return jsonify({"error": "השירות אינו זמין כרגע."}), 503
    if row is None or row.sun_sign not in ZODIAC_SIGNS:
        return jsonify({"error": "הקישור אינו תקף."}), 404
    sign = row.sun_sign
    status = ("active" if row.confirmed_at else "pending") if row.updates_active else "unsubscribed"
    return jsonify(
        {
            "email": row.email,
            "status": status,
            "subscribed": status == "active",
            "sign": {"sign": sign, "sign_he": ZODIAC_SIGNS_HE[sign], "symbol": ZODIAC_SYMBOLS[sign]},
            "forecast": landing_forecast_payload(sign, data.get("tz")),
        }
    )


def log_landing_event(landing_email_id, email, status, note):
    """One row in tbl_landing_email_log for a subscription change (unsubscribed / resubscribed / confirmed /
    admin_edit). Never raises: the change itself has already been saved, the log row is extra."""
    engine = get_engine()
    if engine is None:
        return
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO tbl_landing_email_log (landing_email_id, email, status, note)
                    VALUES (:lid, :email, :status, :note)
                    """
                ),
                {"lid": landing_email_id, "email": email, "status": status, "note": (note or "")[:1000] or None},
            )
    except Exception as exc:
        app.logger.error("Could not log landing e-mail event %s: %s", status, type(exc).__name__)


@app.route("/lp/moon/unsubscribe/<int:landing_email_id>/<token>", methods=["GET", "POST"])
def landing_moon_unsubscribe(landing_email_id, token):
    """GET shows a confirm button (link scanners in mail clients open links, so a GET must change
    nothing); POST unsubscribes. Mail clients' one-click unsubscribe (List-Unsubscribe-Post) also POSTs here."""
    expected = unsubscribe_token(landing_email_id)
    if expected is None or not hmac.compare_digest(expected, token):
        return render_template("landing_unsubscribe.html", state="invalid"), 404
    if request.method == "GET":
        return render_template("landing_unsubscribe.html", state="confirm")
    engine = get_engine()
    if engine is None:
        return render_template("landing_unsubscribe.html", state="error"), 503
    try:
        with engine.begin() as conn:
            row = conn.execute(
                text(
                    """
                    UPDATE tbl_landing_emails
                    SET updates_active = false, unsubscribed_at = now()
                    WHERE id = :id AND updates_active
                    RETURNING email
                    """
                ),
                {"id": landing_email_id},
            ).fetchone()
    except Exception as exc:
        app.logger.error("Could not unsubscribe landing e-mail %s: %s", landing_email_id, type(exc).__name__)
        return render_template("landing_unsubscribe.html", state="error"), 500
    if row is not None:  # only a real change is logged (a second click changes nothing)
        one_click = request.form.get("List-Unsubscribe") == "One-Click"
        log_landing_event(landing_email_id, row.email, "unsubscribed", "one-click" if one_click else "link")
    return render_template("landing_unsubscribe.html", state="done")


@app.route("/lp/moon/confirm/<int:landing_email_id>/<token>", methods=["GET", "POST"])
def landing_moon_confirm(landing_email_id, token):
    """The link in the confirmation e-mail. GET shows a confirm button (mail clients' link scanners open
    links, so opening the link must not confirm by itself); POST confirms. Updates start with the next
    Moon sign: the confirmed page links to the subscriber's forecast for the current one."""
    expected = subscriber_token("confirm", landing_email_id)
    if expected is None or not hmac.compare_digest(expected, token):
        return render_template("landing_confirm.html", state="invalid"), 404
    if request.method == "GET":
        return render_template("landing_confirm.html", state="confirm")
    engine = get_engine()
    if engine is None:
        return render_template("landing_confirm.html", state="error"), 503
    try:
        with engine.begin() as conn:
            row = conn.execute(
                text(
                    """
                    UPDATE tbl_landing_emails
                    SET confirmed_at = now(), last_update_key = COALESCE(:key, last_update_key)
                    WHERE id = :id AND updates_active AND confirmed_at IS NULL
                    RETURNING email
                    """
                ),
                {"id": landing_email_id, "key": current_moon_update_key()},
            ).fetchone()
            current = None if row else conn.execute(
                text("SELECT updates_active, confirmed_at FROM tbl_landing_emails WHERE id = :id"),
                {"id": landing_email_id},
            ).fetchone()
    except Exception as exc:
        app.logger.error("Could not confirm landing e-mail %s: %s", landing_email_id, type(exc).__name__)
        return render_template("landing_confirm.html", state="error"), 500
    if row is not None:
        log_landing_event(landing_email_id, row.email, "confirmed", "link")
        state = "done"
    elif current is not None and current.updates_active and current.confirmed_at:
        state = "already"   # a second click changes nothing
    else:
        state = "inactive"  # unsubscribed or deleted since the e-mail was sent
    return render_template("landing_confirm.html", state=state,
                           forecast_url=visit_url(landing_email_id) if state != "inactive" else None)


@app.route("/lp/moon/forecast", methods=["POST"])
def landing_moon_forecast():
    data = request.get_json() or {}
    dob = parse_landing_dob(data.get("dob"))
    if dob is None:
        return jsonify({"error": "תאריך הלידה אינו תקין."}), 400
    return jsonify(landing_forecast_payload(sun_sign_on(dob), data.get("tz")))


def landing_forecast_payload(sun_sign, tz):
    """The landing page forecast for a Sun sign right now; times are formatted in tz (IANA name)."""
    tz_name = tz if tz in pytz.all_timezones_set else LANDING_DEFAULT_TZ
    local_tz = pytz.timezone(tz_name)

    now = moon_transit_for_sun_sign(sun_sign, datetime.now(pytz.utc))
    period, house, group = now["period"], now["house"], now["group"]

    try:
        forecast_text = fetch_moon_transit_forecast(house, group)
    except RuntimeError:
        forecast_text = None

    videos = moon_forecast_videos(house, group)

    def fmt(dt):
        return dt.astimezone(local_tz).strftime("%d/%m %H:%M")

    return {
        "sun_sign": sun_sign,
        "sun_sign_he": ZODIAC_SIGNS_HE[sun_sign],
        "moon_sign": period["sign"],
        "moon_sign_he": ZODIAC_SIGNS_HE[period["sign"]],
        "moon_sign_symbol": ZODIAC_SYMBOLS[period["sign"]],
        "moon_start": fmt(period["start"]),
        "moon_end": fmt(period["end"]),
        "house_number": house,
        "forecast_group": group,
        "forecast_text": forecast_text,
        "video_version": videos["version"],
        "video_square_url": videos["square"],
        "video_portrait_url": videos["portrait"],
        "video_poster_url": videos["poster"],
    }


def moon_video_versions():
    """Video versions that exist, from MOON_VIDEO_VERSIONS (e.g. "1" or "1,2"); always includes 1."""
    raw = os.environ.get("MOON_VIDEO_VERSIONS", "1")
    return {int(v) for v in re.findall(r"\d+", raw)} | {1}


def moon_forecast_videos(house, group):
    """URLs of the forecast video for a house + group: square, portrait and the .jpg poster (None when that
    file is missing). Version = group when that version exists, else 1. With R2 configured, the bucket listing
    decides per house, and each URL carries ?v=<upload time> so a replaced video is not served from a cache.
    Without a base URL and without the local files, a random demo video is used for both shapes."""
    base = os.environ.get("MOON_VIDEO_BASE_URL", "").strip().rstrip("/")
    listed = moon_video.list_videos() if base else None
    if listed is not None:
        for version in dict.fromkeys((group, 1)):
            stems = {shape: moon_video.video_stem(house, version, shape) for shape in MOON_VIDEO_SHAPES}
            if not any(f"{stem}.mp4" in listed for stem in stems.values()):
                continue

            def url(name):
                return f"{base}/{name}?v={listed[name]}" if name in listed else None

            return {"version": version, **{shape: url(f"{stem}.mp4") for shape, stem in stems.items()},
                    "poster": url(f"{stems['square']}.jpg") or url(f"{stems['portrait']}.jpg"),
                    "updated": listed.get(f"{stems['square']}.mp4") or listed.get(f"{stems['portrait']}.mp4")}
        return moon_demo_video()

    version = group if group in moon_video_versions() else 1
    stems = {shape: moon_video.video_stem(house, version, shape) for shape in MOON_VIDEO_SHAPES}
    if base:
        return {"version": version, **{shape: f"{base}/{stem}.mp4" for shape, stem in stems.items()},
                "poster": f"{base}/{stems['square']}.jpg", "updated": None}
    if all(os.path.isfile(os.path.join(MOON_VIDEO_LOCAL_DIR, f"{stem}.mp4")) for stem in stems.values()):
        return {"version": version, **{shape: f"/media/videos/moon/{stem}.mp4" for shape, stem in stems.items()},
                "poster": f"/media/videos/moon/{stems['square']}.jpg", "updated": None}
    return moon_demo_video()


def moon_demo_video():
    """A random demo video for both shapes, no poster (no per-house video available)."""
    demos = glob.glob(LANDING_FORECAST_VIDEO_GLOB)
    demo = os.path.relpath(random.choice(demos), MEDIA_DIR).replace(os.sep, "/") if demos else None
    url = f"/media/{demo}" if demo else None
    return {"version": None, "square": url, "portrait": url, "poster": None, "updated": None}


@app.route("/signs")
def signs():
    engine = get_engine()
    if engine is None:
        return "<h2>ASTRO_DB_URL environment variable is not set.</h2>", 500
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("SELECT id, sign_id, sign_name FROM tbl_signs ORDER BY id")).fetchall()
    except Exception as exc:
        return f"<h2>Database error:</h2><pre>{exc}</pre>", 500

    rows_html = "".join(
        f"<tr><td>{r.id}</td><td>{r.sign_id}</td><td>{r.sign_name}</td></tr>"
        for r in rows
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <title>Zodiac Signs</title>
  <link rel="icon" href="/static/favicon.svg" type="image/svg+xml"/>
  <style>
    body {{ font-family: 'Segoe UI', system-ui, sans-serif; background:#0d0d1a; color:#e2e0ff; padding:2rem; }}
    h1 {{ color:#a78bfa; margin-bottom:1.5rem; }}
    table {{ border-collapse:collapse; width:100%; max-width:600px; }}
    th {{ background:#1a1a38; color:#8884aa; text-transform:uppercase; font-size:0.75rem;
          letter-spacing:0.08em; padding:0.65rem 1rem; text-align:left;
          border-bottom:2px solid #2e2e5e; }}
    td {{ padding:0.7rem 1rem; border-bottom:1px solid #2e2e5e; font-size:0.92rem; }}
    tr:hover td {{ background:#1a1a38; }}
    a {{ color:#7c6fcd; text-decoration:none; }}
    a:hover {{ color:#a78bfa; }}
  </style>
</head>
<body>
  <h1>&#9890; Zodiac Signs</h1>
  <table>
    <thead><tr><th>ID</th><th>Sign ID</th><th>Sign Name</th></tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
  <p style="margin-top:1.5rem"><a href="/">&#8592; Back to calculator</a></p>
</body>
</html>"""


# ── Admin: test e-mail recipients and send log ───────────────────────────────
# Protected by HTTP Basic auth: user ADMIN_USER (default "admin"), password ADMIN_PASSWORD.
# Without ADMIN_PASSWORD the admin pages are disabled.
ADMIN_LANGUAGES = ("he", "en")
ADMIN_LOG_LIMIT = 200
TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


@app.before_request
def protect_admin():
    if not request.path.startswith("/admin"):
        return None
    # Strip: a value pasted into the hosting dashboard often carries a stray space or line break.
    password = os.environ.get("ADMIN_PASSWORD", "").strip()
    if not password:
        return Response("Admin is disabled: ADMIN_PASSWORD is not set.", 503)
    auth = request.authorization
    admin_user = os.environ.get("ADMIN_USER", "").strip() or "admin"
    user_ok = auth is not None and hmac.compare_digest(auth.username or "", admin_user)
    pass_ok = auth is not None and hmac.compare_digest(auth.password or "", password)
    if not (user_ok and pass_ok):
        return Response("Login required", 401, {"WWW-Authenticate": 'Basic realm="Astro admin"'})
    # Browsers resend Basic credentials automatically, so reject form posts coming from other sites.
    if request.method == "POST":
        origin = request.headers.get("Origin") or request.headers.get("Referer") or ""
        if urlparse(origin).netloc != request.host:
            return Response("Cross-site request rejected", 403)
    return None


def admin_timezone_groups():
    """All common IANA timezones grouped by region, each with its current UTC offset, for the select box."""
    now_utc = datetime.now(pytz.utc)
    groups = {}
    for name in pytz.common_timezones:
        offset = now_utc.astimezone(pytz.timezone(name)).strftime("%z")
        region = name.split("/", 1)[0] if "/" in name else "Other"
        groups.setdefault(region, []).append(
            {"name": name, "label": f"{name.replace('_', ' ')} (UTC{offset[:3]}:{offset[3:]})"}
        )
    return sorted(groups.items())


def admin_redirect(msg):
    return redirect(url_for("admin_recipients", msg=msg))


def parse_recipient_form(form):
    """Validate the recipient form; returns (values, error)."""
    email = form.get("email", "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        return None, "Invalid e-mail"
    try:
        dob = datetime.strptime(form.get("dob", "").strip(), "%d/%m/%Y").date()
    except ValueError:
        return None, "Invalid date of birth (use dd/mm/yyyy)"
    if not datetime(1900, 1, 1).date() <= dob <= datetime.now().date():
        return None, "Date of birth must be between 1900 and today"
    birth_time = TIME_RE.match(form.get("birth_time", "").strip() or "12:00")
    if not birth_time:
        return None, "Invalid birth time (use HH:MM)"
    birth_place = form.get("birth_place", "").strip()[:300] or None
    birth_lat = birth_lon = None
    if birth_place:
        try:
            birth_lat, birth_lon = float(form.get("birth_lat", "")), float(form.get("birth_lon", ""))
        except ValueError:
            return None, "Please select the place of birth from the list"
        if not (-90 <= birth_lat <= 90 and -180 <= birth_lon <= 180):
            return None, "Please select the place of birth from the list"
    tz_name = form.get("timezone", "").strip() or LANDING_DEFAULT_TZ
    if tz_name not in pytz.all_timezones_set:
        return None, f"Unknown timezone: {tz_name}"
    times = []
    for part in re.split(r"[,\s]+", form.get("run_times", "").strip()):
        if not part:
            continue
        m = TIME_RE.match(part)
        if not m:
            return None, f"Invalid run time: {part} (use HH:MM)"
        times.append(f"{int(m.group(1)):02d}:{m.group(2)}")
    if not times:
        return None, "Enter at least one run time"
    days = sorted({int(d) for d in form.getlist("run_days") if d.isdigit() and 1 <= int(d) <= 7})
    if not days:
        return None, "Choose at least one run day"
    language = form.get("language", "he")
    if language not in ADMIN_LANGUAGES:
        return None, "Invalid language"
    return {
        "email": email,
        "first_name": form.get("first_name", "").strip() or None,
        "last_name": form.get("last_name", "").strip() or None,
        "dob": dob,
        "birth_time": f"{int(birth_time.group(1)):02d}:{birth_time.group(2)}",
        "birth_place": birth_place,
        "birth_lat": birth_lat,
        "birth_lon": birth_lon,
        "timezone": tz_name,
        "run_times": sorted(set(times)),
        "run_days": days,
        "language": language,
        "marketing_consent": form.get("marketing_consent") == "on",
        "active": form.get("active") == "on",
    }, None


@app.route("/admin/recipients")
def admin_recipients():
    engine = get_engine()
    if engine is None:
        return "ASTRO_DB_URL environment variable is not set.", 500
    with engine.connect() as conn:
        recipients = []
        for r in conn.execute(text("SELECT * FROM tbl_test_recipients ORDER BY id")):
            sign = sun_sign_on(r.dob)
            recipients.append(dict(
                r._mapping,
                times=[t.strftime("%H:%M") for t in r.run_times],
                birth_time_hm=r.birth_time.strftime("%H:%M"),
                sign=sign,
                sign_symbol=ZODIAC_SYMBOLS[sign],
            ))
        logs = conn.execute(
            text("SELECT * FROM tbl_test_email_log ORDER BY sent_at DESC LIMIT :n"), {"n": ADMIN_LOG_LIMIT}
        ).fetchall()
    return render_template(
        "admin_recipients.html",
        recipients=recipients,
        logs=logs,
        msg=request.args.get("msg"),
        log_limit=ADMIN_LOG_LIMIT,
        default_tz=LANDING_DEFAULT_TZ,
        timezone_groups=admin_timezone_groups(),
        dry_run=os.environ.get("EMAIL_DRY_RUN", "").strip().lower() in ("1", "true", "yes"),
    )


@app.route("/admin/recipients/save", methods=["POST"])
def admin_save_recipient():
    values, error = parse_recipient_form(request.form)
    if error:
        return admin_redirect(error)
    rid = request.form.get("id", "").strip()
    params = dict(values, run_times="{" + ",".join(values["run_times"]) + "}")
    try:
        with get_engine().begin() as conn:
            if rid:
                conn.execute(
                    text(
                        """
                        UPDATE tbl_test_recipients SET email = :email, first_name = :first_name,
                            last_name = :last_name, dob = :dob, birth_time = CAST(:birth_time AS time),
                            birth_place = :birth_place, birth_lat = :birth_lat, birth_lon = :birth_lon,
                            timezone = :timezone,
                            run_times = CAST(:run_times AS time[]), run_days = CAST(:run_days AS smallint[]),
                            language = :language, marketing_consent = :marketing_consent, active = :active
                        WHERE id = :id
                        """
                    ),
                    dict(params, id=int(rid)),
                )
            else:
                conn.execute(
                    text(
                        """
                        INSERT INTO tbl_test_recipients (email, first_name, last_name, dob, birth_time,
                            birth_place, birth_lat, birth_lon, timezone,
                            run_times, run_days, language, marketing_consent, active)
                        VALUES (:email, :first_name, :last_name, :dob, CAST(:birth_time AS time),
                            :birth_place, :birth_lat, :birth_lon, :timezone,
                            CAST(:run_times AS time[]), CAST(:run_days AS smallint[]),
                            :language, :marketing_consent, :active)
                        """
                    ),
                    params,
                )
    except Exception as exc:
        if "unique" in str(exc).lower():
            return admin_redirect("This e-mail already exists")
        app.logger.error("Could not save recipient: %s", type(exc).__name__)
        return admin_redirect("Could not save the recipient")
    return admin_redirect("Recipient updated" if rid else "Recipient added")


@app.route("/admin/recipients/<int:rid>/delete", methods=["POST"])
def admin_delete_recipient(rid):
    with get_engine().begin() as conn:
        conn.execute(text("DELETE FROM tbl_test_recipients WHERE id = :id"), {"id": rid})
    return admin_redirect("Recipient deleted (its log rows are kept)")


@app.route("/admin/recipients/<int:rid>/send", methods=["POST"])
def admin_send_now(rid):
    """Send the current forecast to one recipient right away. Does not change last_run or the schedule."""
    import send_emails  # imported here: send_emails imports this module

    engine = get_engine()
    rows = send_emails.fetch_recipients(engine, rid)
    if not rows:
        return admin_redirect("Recipient not found")
    status = send_emails.deliver(engine, rows[0], "manual", None, send_emails.env_dry_run())
    return admin_redirect(f"Send now: {status}")


# ── Admin: landing page subscribers and their e-mail log ─────────────────────
SUBSCRIBER_FIELDS = ("email", "sun_sign", "marketing_consent", "updates_active", "confirmed", "last_update_key")
# Makes a subscriber due at the cron job's next run (any key that is not the current period works)
DUE_NOW_KEY = "2000-01-01T00:00Z"


def subscribers_redirect(msg, q=None):
    return redirect(url_for("admin_subscribers", msg=msg, q=q or None))


def fetch_subscriber(conn, sid):
    return conn.execute(
        text("SELECT *, confirmed_at IS NOT NULL AS confirmed FROM tbl_landing_emails WHERE id = :id"), {"id": sid}
    ).fetchone()


@app.route("/admin/subscribers")
def admin_subscribers():
    engine = get_engine()
    if engine is None:
        return "ASTRO_DB_URL environment variable is not set.", 500
    q = request.args.get("q", "").strip()
    like = f"%{q.lower()}%"
    with engine.connect() as conn:
        subscribers = conn.execute(
            text(
                """
                SELECT e.*, s.sends, s.last_sent
                FROM tbl_landing_emails e
                LEFT JOIN LATERAL (
                    SELECT count(*) FILTER (WHERE l.status = 'sent') AS sends,
                           max(l.sent_at) FILTER (WHERE l.status = 'sent') AS last_sent
                    FROM tbl_landing_email_log l WHERE l.landing_email_id = e.id
                ) s ON true
                WHERE :q = '' OR e.email LIKE :like
                ORDER BY e.id DESC
                """
            ),
            {"q": q, "like": like},
        ).fetchall()
        logs = conn.execute(
            text(
                """
                SELECT * FROM tbl_landing_email_log
                WHERE :q = '' OR email LIKE :like
                ORDER BY sent_at DESC, id DESC LIMIT :n
                """
            ),
            {"q": q, "like": like, "n": ADMIN_LOG_LIMIT},
        ).fetchall()
    import send_emails  # imported here: send_emails imports this module
    try:
        current_key = moon_update_key(moon_period_at(datetime.now(pytz.utc)))
    except Exception:
        current_key = None
    return render_template(
        "admin_subscribers.html",
        subscribers=subscribers,
        logs=logs,
        q=q,
        msg=request.args.get("msg"),
        log_limit=ADMIN_LOG_LIMIT,
        signs=ZODIAC_SIGNS,
        symbols=ZODIAC_SYMBOLS,
        current_key=current_key,
        due_now_key=DUE_NOW_KEY,
        modes={
            "LANDING_UPDATES": send_emails.updates_mode(),
            "LANDING_WELCOME (confirmation)": landing_welcome_mode(),
            "EMAIL_DRY_RUN": "on" if send_emails.env_dry_run() else "off",
            "UNSUBSCRIBE_SECRET": "set" if unsubscribe_token(0) else "NOT SET",
        },
    )


@app.route("/admin/subscribers/<int:sid>/save", methods=["POST"])
def admin_save_subscriber(sid):
    """Save the edit form. Turning updates off/on is logged as unsubscribed/resubscribed (note "admin"),
    any other change as admin_edit with what changed."""
    f = request.form
    q = f.get("q", "")
    email = f.get("email", "").strip().lower()
    if len(email) > 254 or not EMAIL_RE.match(email):
        return subscribers_redirect("Invalid e-mail", q)
    sun_sign = f.get("sun_sign") or None
    if sun_sign is not None and sun_sign not in ZODIAC_SIGNS:
        return subscribers_redirect("Invalid Sun sign", q)
    key = f.get("last_update_key", "").strip() or None
    if key is not None:
        try:
            datetime.strptime(key, UPDATE_KEY_FMT)
        except ValueError:
            return subscribers_redirect("Last update key must look like 2026-11-17T21:19Z (or be empty)", q)
    new = {
        "email": email, "sun_sign": sun_sign, "marketing_consent": f.get("marketing_consent") == "on",
        "updates_active": f.get("updates_active") == "on", "confirmed": f.get("confirmed") == "on",
        "last_update_key": key,
    }
    engine = get_engine()
    try:
        with engine.begin() as conn:
            old = fetch_subscriber(conn, sid)
            if old is None:
                return subscribers_redirect("Subscriber not found", q)
            conn.execute(
                text(
                    """
                    UPDATE tbl_landing_emails
                    SET email = :email, sun_sign = :sun_sign, marketing_consent = :marketing_consent,
                        last_update_key = :last_update_key, updates_active = :updates_active,
                        unsubscribed_at = CASE WHEN :updates_active THEN NULL
                                               WHEN updates_active THEN now() ELSE unsubscribed_at END,
                        confirmed_at = CASE WHEN :confirmed THEN COALESCE(confirmed_at, now()) END
                    WHERE id = :id
                    """
                ),
                dict(new, id=sid),
            )
    except Exception as exc:
        if "unique" in str(exc).lower():
            return subscribers_redirect("This e-mail already exists", q)
        app.logger.error("Could not save subscriber: %s", type(exc).__name__)
        return subscribers_redirect("Could not save the subscriber", q)

    changes = [f"{k}: {getattr(old, k)} -> {new[k]}" for k in SUBSCRIBER_FIELDS
               if k != "updates_active" and getattr(old, k) != new[k]]
    if old.updates_active != new["updates_active"]:
        log_landing_event(sid, email, "resubscribed" if new["updates_active"] else "unsubscribed",
                          "; ".join(["admin"] + changes))
    elif changes:
        log_landing_event(sid, email, "admin_edit", "admin; " + "; ".join(changes))
    else:
        return subscribers_redirect(f"No changes for #{sid}", q)
    return subscribers_redirect(f"Subscriber #{sid} updated", q)


@app.route("/admin/subscribers/<int:sid>/due", methods=["POST"])
def admin_make_subscriber_due(sid):
    """For testing: the cron job sends this subscriber the current update at its next run (08:00-21:00)."""
    q = request.form.get("q", "")
    with get_engine().begin() as conn:
        row = conn.execute(
            text("UPDATE tbl_landing_emails SET last_update_key = :k WHERE id = :id RETURNING email, last_update_key"),
            {"k": DUE_NOW_KEY, "id": sid},
        ).fetchone()
    if row is None:
        return subscribers_redirect("Subscriber not found", q)
    log_landing_event(sid, row.email, "admin_edit", f"admin; made due (last_update_key -> {DUE_NOW_KEY})")
    return subscribers_redirect(f"#{sid} will get the current update at the next cron run "
                                "(if LANDING_UPDATES is dry_run/on, 08:00-21:00 Israel time)", q)


@app.route("/admin/subscribers/<int:sid>/send", methods=["POST"])
def admin_send_subscriber(sid):
    """Send the current update e-mail to one subscriber right away (EMAIL_DRY_RUN respected).
    Does not change last_update_key, so the regular updates are not affected."""
    import send_emails  # imported here: send_emails imports this module
    q = request.form.get("q", "")
    engine = get_engine()
    with engine.connect() as conn:
        row = fetch_subscriber(conn, sid)
    if row is None:
        return subscribers_redirect("Subscriber not found", q)
    if not row.sun_sign:
        return subscribers_redirect(f"#{sid} has no Sun sign; set one first", q)
    now_utc = datetime.now(pytz.utc)
    status = send_emails.deliver_update(
        engine, send_emails.Subscriber(row.id, row.email, row.sun_sign),
        moon_update_key(moon_period_at(now_utc)), send_emails.env_dry_run(), now_utc,
    )
    return subscribers_redirect(f"Send now to #{sid}: {status}", q)


@app.route("/admin/subscribers/<int:sid>/confirmation", methods=["POST"])
def admin_send_confirmation(sid):
    """Send the confirmation e-mail again to an unconfirmed subscriber right away (no resend limit;
    EMAIL_DRY_RUN respected)."""
    import send_emails  # imported here: send_emails imports this module
    q = request.form.get("q", "")
    engine = get_engine()
    with engine.begin() as conn:
        row = conn.execute(
            text(
                """
                UPDATE tbl_landing_emails SET confirm_sent_at = now()
                WHERE id = :id AND updates_active AND confirmed_at IS NULL
                RETURNING id, email, sun_sign
                """
            ),
            {"id": sid},
        ).fetchone()
    if row is None:
        return subscribers_redirect(f"#{sid} is not waiting for confirmation (not found, unsubscribed or confirmed)", q)
    if not row.sun_sign:
        return subscribers_redirect(f"#{sid} has no Sun sign; set one first", q)
    status = send_emails.send_confirmation(row.id, row.email, row.sun_sign, dry_run=send_emails.env_dry_run())
    return subscribers_redirect(f"Confirmation e-mail to #{sid}: {status}", q)


@app.route("/admin/subscribers/<int:sid>/delete", methods=["POST"])
def admin_delete_subscriber(sid):
    q = request.form.get("q", "")
    with get_engine().begin() as conn:
        row = conn.execute(text("DELETE FROM tbl_landing_emails WHERE id = :id RETURNING email"), {"id": sid}).fetchone()
    if row is None:
        return subscribers_redirect("Subscriber not found", q)
    log_landing_event(None, row.email, "admin_edit", f"admin; deleted subscriber #{sid}")
    return subscribers_redirect(f"Subscriber #{sid} deleted (its log rows are kept)", q)


# ── Admin: Moon of Transit forecasts (video + editable text per house + group) ─
MOON_TEXT_MAX = 20000
ADMIN_TZ = pytz.timezone("Asia/Jerusalem")
_texts_have_updated_at = set()  # texts tables known to have updated_at


def texts_have_updated_at(conn, table):
    """True once the table has its updated_at column (docs/sql/2026-12-22_moon_texts_updated_at.sql,
    docs/sql/2026-12-24_tertiary1_texts_updated_at.sql, docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql);
    checked until it has."""
    if table not in _texts_have_updated_at:
        found = conn.execute(
            text(
                """
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = :table AND column_name = 'updated_at'
                """
            ),
            {"table": table},
        ).first() is not None
        if found:
            _texts_have_updated_at.add(table)
    return table in _texts_have_updated_at


def moon_texts_have_updated_at(conn):
    return texts_have_updated_at(conn, "tbl_moon_of_transit_daily_forecasts_texts")


def admin_time_label(value):
    """'22/12/2026 10:19' in Israel time, from a datetime or unix time; None when unknown."""
    if value is None:
        return None
    if not isinstance(value, datetime):
        value = datetime.fromtimestamp(value, pytz.utc)
    return value.astimezone(ADMIN_TZ).strftime("%d/%m/%Y %H:%M")


def admin_video_info(house, group):
    """What a card on /admin/moon-forecasts shows for its video (also sent back after an upload or delete)."""
    v = moon_forecast_videos(house, group)
    return {**v, "own": v["version"] == group, "updated_label": admin_time_label(v.get("updated")),
            "target": f"{moon_video.video_stem(house, group, 'square')}.mp4"}


def video_info_for(kind, key):
    """The card description after an upload, for any admin video page."""
    if kind == "general":
        return general_admin_card_by_id(key)
    return text_admin_video_info(kind, key) if kind in TEXT_TECHNIQUES else admin_video_info(*key)


@app.route("/admin/moon-forecasts")
def admin_moon_forecasts():
    engine = get_engine()
    if engine is None:
        return "ASTRO_DB_URL environment variable is not set.", 500
    with engine.connect() as conn:
        updated_col = "t.updated_at" if moon_texts_have_updated_at(conn) else "NULL"
        rows = conn.execute(
            text(
                f"""
                SELECT f.moon_location, f.forecast_group, f.forecast_id, t.forecast_text,
                       {updated_col} AS text_updated_at
                FROM tbl_moon_of_transit_daily_forecasts f
                LEFT JOIN tbl_moon_of_transit_daily_forecasts_texts t ON t.forecast_id = f.forecast_id
                ORDER BY f.moon_location, f.forecast_group
                """
            )
        ).fetchall()
    houses = {}
    for r in rows:
        houses.setdefault(r.moon_location, []).append(
            {
                "house": r.moon_location,
                "group": r.forecast_group,
                "forecast_id": r.forecast_id,
                "text": r.forecast_text or "",
                "text_updated": admin_time_label(r.text_updated_at),
                # The same video the landing page shows for this house + group
                "video": admin_video_info(r.moon_location, r.forecast_group),
            }
        )
    return render_template(
        "admin_moon_forecasts.html",
        houses=sorted(houses.items()),
        ordinals=HOUSE_ORDINALS,
        text_max=MOON_TEXT_MAX,
        upload_problems=moon_upload_problems(),
        chunk_size=VIDEO_CHUNK_SIZE,
        max_upload_mb=VIDEO_MAX_UPLOAD // 1_048_576,
    )


@app.route("/admin/moon-forecasts/save", methods=["POST"])
def admin_save_moon_forecast():
    data = request.get_json(silent=True) or {}
    try:
        house, group = int(data.get("house")), int(data.get("group"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid house or group"}), 400
    forecast_text = str(data.get("text") or "").replace("\r\n", "\n").strip()
    if not forecast_text:
        return jsonify({"error": "The text is empty; nothing was saved"}), 400
    if len(forecast_text) > MOON_TEXT_MAX:
        return jsonify({"error": f"The text is longer than {MOON_TEXT_MAX} characters"}), 400
    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500
    # The text row is found through the forecast row of this house + group; created if it is missing
    with engine.begin() as conn:
        if moon_texts_have_updated_at(conn):
            sql = """
                INSERT INTO tbl_moon_of_transit_daily_forecasts_texts (forecast_id, forecast_text, updated_at)
                SELECT f.forecast_id, :t, now()
                FROM tbl_moon_of_transit_daily_forecasts f
                WHERE f.moon_location = :house AND f.forecast_group = :group
                ON CONFLICT (forecast_id) DO UPDATE
                  SET forecast_text = EXCLUDED.forecast_text, updated_at = EXCLUDED.updated_at
                RETURNING forecast_id, updated_at
                """
        else:
            sql = """
                INSERT INTO tbl_moon_of_transit_daily_forecasts_texts (forecast_id, forecast_text)
                SELECT f.forecast_id, :t
                FROM tbl_moon_of_transit_daily_forecasts f
                WHERE f.moon_location = :house AND f.forecast_group = :group
                ON CONFLICT (forecast_id) DO UPDATE SET forecast_text = EXCLUDED.forecast_text
                RETURNING forecast_id, NULL AS updated_at
                """
        row = conn.execute(text(sql), {"t": forecast_text, "house": house, "group": group}).fetchone()
    if row is None:
        return jsonify({"error": f"No forecast row for house {house}, group {group}"}), 404
    return jsonify({"ok": True, "forecast_id": row.forecast_id, "text": forecast_text,
                    "updated_label": admin_time_label(row.updated_at)})


# ── Admin: upload a forecast video (square) → compress → Cloudflare R2 ────────
# The browser sends the raw file in small chunks (each request is short: no proxy size limit, no worker
# timeout), the server joins them in a temp folder shared by all workers on the instance, then one
# background thread compresses it (moon_video.compress, same as prepare_moon_videos.py), makes the poster
# and uploads both to R2 as house-HH-vG-square.mp4/.jpg (version = group). Progress is kept in a status
# file next to the upload, so any worker can answer the page's polling.
VIDEO_JOB_DIR = os.path.join(tempfile.gettempdir(), "astro-moon-video")
VIDEO_CHUNK_SIZE = 4 * 1_048_576
VIDEO_MAX_UPLOAD = 2 * 1024 * 1_048_576
VIDEO_JOB_STALE = 20 * 60  # an active job with no news for this long is reported as stopped
VIDEO_ACTIVE_STATES = ("queued", "compressing", "uploading")
UPLOAD_ID_RE = re.compile(r"^[0-9a-f]{32}$")


def moon_upload_problems():
    """Why uploading is not possible here (missing settings / ffmpeg); empty when it is."""
    problems = [f"{k} is not set" for k in moon_video.r2_missing_settings()]
    if not os.environ.get("MOON_VIDEO_BASE_URL", "").strip():
        problems.append("MOON_VIDEO_BASE_URL is not set")
    if moon_video.find_ffmpeg() is None:
        problems.append("ffmpeg is not available (pip install imageio-ffmpeg)")
    return problems


def video_job_path(upload_id, ext):
    return os.path.join(VIDEO_JOB_DIR, f"{upload_id}.{ext}")


def read_video_job(upload_id):
    try:
        with open(video_job_path(upload_id, "json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_video_job(upload_id, **fields):
    job = read_video_job(upload_id) or {}
    job.update(fields, updated=time.time())
    tmp = video_job_path(upload_id, "json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(job, f)
    os.replace(tmp, video_job_path(upload_id, "json"))  # readers never see a half-written file
    return job


def video_job_is_active(job):
    return job.get("state") in VIDEO_ACTIVE_STATES and time.time() - job.get("updated", 0) < VIDEO_JOB_STALE


def sweep_video_jobs():
    """Delete leftovers (abandoned uploads, old status files) older than a day."""
    cutoff = time.time() - 86400
    for path in glob.glob(os.path.join(VIDEO_JOB_DIR, "*")):
        try:
            if os.path.getmtime(path) < cutoff:
                os.remove(path)
        except OSError:
            pass


def run_video_job(upload_id, kind, key, stem, recorded=False, duration=None, trim_start=None, trim_end=None,
                  clean_audio=False, shape="square"):
    """Compress the uploaded file, make the poster and store both in R2 as <stem>.mp4/.jpg.
    kind + key say which card it is for: ("moon", (house, group)), (technique, forecast_id), e.g. ("tertiary1", 7),
    or ("general", tbl_general_videos.id).
    shape = square / portrait (9:16) / landscape (16:9, general videos only);
    recorded = a camera recording from the admin recorder: centre-cropped to the shape (an uploaded file is padded);
    duration = its length in seconds as the browser measured it, for the progress bar;
    trim_start / trim_end / clean_audio = the recorder's Trim and Sound clean-up (recordings only)."""
    src = video_job_path(upload_id, "part")
    out_mp4, out_jpg = video_job_path(upload_id, "mp4"), video_job_path(upload_id, "jpg")
    listing_prefix = (text_video_prefix(kind) if kind in TEXT_TECHNIQUES
                      else moon_video.GENERAL_PREFIX if kind == "general" else moon_video.MOON_PREFIX)
    try:
        ffmpeg = moon_video.find_ffmpeg()
        last = [0.0]

        def progress(fraction):
            if time.time() - last[0] >= 2:  # a status write every 2 s is enough for the page
                last[0] = time.time()
                write_video_job(upload_id, progress=round(fraction, 3))

        write_video_job(upload_id, state="compressing", progress=0)
        threads = os.environ.get("MOON_VIDEO_FFMPEG_THREADS", "").strip() or "2"
        moon_video.compress(ffmpeg, src, out_mp4, shape, on_progress=progress, threads=threads,
                            fit="crop" if recorded else "pad", duration=duration,
                            trim_start=trim_start, trim_end=trim_end, clean_audio=clean_audio)
        moon_video.make_poster(ffmpeg, out_mp4, out_jpg)
        write_video_job(upload_id, state="uploading", progress=1)
        # Poster first: once the video is listed, its poster is already there
        moon_video.upload(out_jpg, f"{stem}.jpg", "image/jpeg")
        moon_video.upload(out_mp4, f"{stem}.mp4", "video/mp4")
        moon_video.list_videos(force=True, name_prefix=listing_prefix)
        if kind == "general":
            mark_general_video_stored(key)
        write_video_job(upload_id, state="done", file=f"{stem}.mp4",
                        size_mb=round(os.path.getsize(out_mp4) / 1_048_576, 1),
                        video=video_info_for(kind, key))
    except Exception as exc:
        app.logger.exception("Video job %s failed", upload_id)
        write_video_job(upload_id, state="error", error=str(exc)[:500])
    finally:
        for path in (src, out_mp4, out_jpg):
            try:
                os.remove(path)
            except OSError:
                pass


@app.route("/admin/video/chunk", methods=["POST"])
def admin_video_chunk():
    """One chunk of a raw video upload, from either admin forecasts page."""
    upload_id = request.args.get("upload_id", "")
    if not UPLOAD_ID_RE.match(upload_id):
        return jsonify({"error": "Invalid upload id"}), 400
    try:
        offset = int(request.args.get("offset", ""))
    except ValueError:
        return jsonify({"error": "Invalid offset"}), 400
    data = request.get_data(cache=False)
    if not data or len(data) > VIDEO_CHUNK_SIZE:
        return jsonify({"error": "Invalid chunk size"}), 400
    os.makedirs(VIDEO_JOB_DIR, exist_ok=True)
    path = video_job_path(upload_id, "part")
    if offset == 0 and not os.path.exists(path):
        sweep_video_jobs()
        open(path, "wb").close()
    size = os.path.getsize(path) if os.path.exists(path) else -1
    if size == offset + len(data):
        return jsonify({"ok": True, "received": size})  # a retried chunk that already arrived
    if size != offset:
        return jsonify({"error": f"Chunk out of order (have {size} bytes, got offset {offset})"}), 409
    if offset + len(data) > VIDEO_MAX_UPLOAD:
        return jsonify({"error": f"The file is larger than {VIDEO_MAX_UPLOAD // 1_048_576} MB"}), 413
    with open(path, "ab") as f:
        f.write(data)
    return jsonify({"ok": True, "received": offset + len(data)})


@app.route("/admin/moon-forecasts/video/finish", methods=["POST"])
def admin_moon_video_finish():
    data = request.get_json(silent=True) or {}
    upload_id = str(data.get("upload_id") or "")
    if not UPLOAD_ID_RE.match(upload_id):
        return jsonify({"error": "Invalid upload id"}), 400
    try:
        house, group, size = int(data.get("house")), int(data.get("group")), int(data.get("size"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid house, group or size"}), 400
    if not (1 <= house <= 12 and 1 <= group <= 10):
        return jsonify({"error": "Invalid house or group"}), 400
    return start_video_job(upload_id, size, data.get("file_name"), "moon", [house, group],
                           f"House {house} group {group}", moon_video.video_stem(house, group, "square"),
                           **recording_options(data))


def recording_options(data):
    """Options of a finish request from the admin recorder (camera); an uploaded file gets none of them.
    recorded = it came from the recorder; duration = its length in seconds; trim_start / trim_end = the part
    to keep (seconds); clean_audio = run the sound clean-up. Values that are missing or not sensible are dropped."""
    def seconds(name):
        try:
            value = float(data.get(name))
        except (TypeError, ValueError):
            return None
        return value if 0 < value <= 3600 else None

    recorded = data.get("recorded") is True
    duration = seconds("duration")
    trim_start, trim_end = (seconds("trim_start"), seconds("trim_end")) if recorded else (None, None)
    if trim_start and trim_end and trim_end - trim_start < 0.5:
        trim_start = trim_end = None  # nothing left to keep: use the whole take
    return {"recorded": recorded, "duration": duration, "trim_start": trim_start, "trim_end": trim_end,
            "clean_audio": recorded and data.get("clean_audio") is True}


def video_job_card(job):
    """(kind, key) of the card a job is for; jobs from before kinds existed are Moon jobs."""
    if job.get("kind") in TEXT_TECHNIQUES or job.get("kind") == "general":
        return job["kind"], job.get("key")
    return "moon", job.get("key") or [job.get("house"), job.get("group")]


def start_video_job(upload_id, size, file_name, kind, key, label, stem, recorded=False, duration=None, **options):
    """Check the upload is complete and no other video is being processed, then compress it in the background."""
    problems = moon_upload_problems()
    if problems:
        return jsonify({"error": "Upload is not configured: " + "; ".join(problems)}), 503
    path = video_job_path(upload_id, "part")
    if not os.path.exists(path) or os.path.getsize(path) != size:
        return jsonify({"error": "The upload is incomplete; try again"}), 409
    # One video at a time (from any admin page): encoding is heavy for a small instance
    for status_file in glob.glob(os.path.join(VIDEO_JOB_DIR, "*.json")):
        other = os.path.basename(status_file)[:-5]
        job = read_video_job(other)
        if other != upload_id and job and video_job_is_active(job):
            busy = job.get("label") or f"House {job.get('house')} group {job.get('group')}"
            started = int((time.time() - job.get("started", job.get("updated", time.time()))) // 60)
            if video_job_card(job) == (kind, key):
                # Usually the page was reloaded during an upload: that upload goes on in the server
                return jsonify({"error": f"An earlier upload of this video (started {started} min ago) is still being "
                                         "processed on the server; it appears here when it is done. Reload the page "
                                         "to follow it.", "busy_upload_id": other}), 409
            return jsonify({"error": f"{busy} is still being processed (started {started} min ago); "
                                     "try again when it is done"}), 409
    fields = {"house": key[0], "group": key[1]} if kind == "moon" else {}
    write_video_job(upload_id, state="queued", kind=kind, key=key, label=label, started=time.time(),
                    file_name=str(file_name or "")[:200], progress=0, recorded=recorded, **fields)
    threading.Thread(target=run_video_job, args=(upload_id, kind, tuple(key) if kind == "moon" else key, stem),
                     kwargs={"recorded": recorded, "duration": duration, **options}, daemon=True).start()
    return jsonify({"ok": True, "upload_id": upload_id})


def active_video_job(kind, key):
    """{upload_id, state, progress} of the job processing a video for this card now; None if there is none.
    Lets a reloaded admin page follow an upload that is still running on the server."""
    for status_file in glob.glob(os.path.join(VIDEO_JOB_DIR, "*.json")):
        upload_id = os.path.basename(status_file)[:-5]
        job = read_video_job(upload_id)
        if job and video_job_is_active(job) and video_job_card(job) == (kind, key):
            return {"upload_id": upload_id, "state": job.get("state"), "progress": job.get("progress") or 0}
    return None


def video_job_running_for(kind, key):
    """True if a video for this card is being processed now."""
    return active_video_job(kind, key) is not None


@app.route("/admin/moon-forecasts/video/delete", methods=["POST"])
def admin_moon_video_delete():
    """Delete a card's own video version from R2: square + portrait .mp4 and their .jpg posters."""
    data = request.get_json(silent=True) or {}
    try:
        house, group = int(data.get("house")), int(data.get("group"))
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid house or group"}), 400
    if not (1 <= house <= 12 and 1 <= group <= 10):
        return jsonify({"error": "Invalid house or group"}), 400
    problems = [p for p in moon_upload_problems() if not p.startswith("ffmpeg")]
    if problems:
        return jsonify({"error": "R2 is not configured: " + "; ".join(problems)}), 503
    if video_job_running_for("moon", [house, group]):
        return jsonify({"error": "A video for this card is being uploaded; wait until it is done"}), 409
    listed = moon_video.list_videos(force=True) or {}
    names = [f"{moon_video.video_stem(house, group, shape)}.{ext}"
             for shape in MOON_VIDEO_SHAPES for ext in ("mp4", "jpg")]
    present = [n for n in names if n in listed]
    if not present:
        return jsonify({"error": f"House {house} has no version {group} video to delete"}), 404
    try:
        moon_video.delete(present)
    except Exception as exc:
        app.logger.exception("Video delete failed")
        return jsonify({"error": f"Delete failed: {exc}"}), 502
    moon_video.list_videos(force=True)
    return jsonify({"ok": True, "deleted": present, "video": admin_video_info(house, group)})


@app.route("/admin/video/status/<upload_id>")
def admin_video_status(upload_id):
    if not UPLOAD_ID_RE.match(upload_id):
        return jsonify({"error": "Invalid upload id"}), 400
    job = read_video_job(upload_id)
    if job is None:
        return jsonify({"error": "Unknown upload (the server may have restarted)"}), 404
    if job.get("state") in VIDEO_ACTIVE_STATES and not video_job_is_active(job):
        job["state"], job["error"] = "error", "The job stopped (the server may have restarted); upload again"
    return jsonify(job)


# ── Admin: Tertiary I, Tertiary II and Secondary forecasts (video + editable text per text) ──
# In each technique 360 sign + degree rows share fewer texts (section 6 of PROJECT_LOGIC), so a card is one text
# (forecast_id) and lists the signs and degrees that use it; saving a text changes every one of them. Each text
# can have one square video, shown on the public page under that forecast. Uploads use the same chunk / job /
# status code as the Moon page. One page per technique, all drawn by admin_text_forecasts.html.
TEXT_TECHNIQUES = {
    "tertiary1": {
        "label": "Tertiary I", "slug": "tertiary1", "grouping": "modality",
        "map_table": "tbl_tertiary1_forecasts", "texts_table": "tbl_tertiary1_forecasts_texts",
        "video_folder": "tertiary1", "page": "the main page", "shown_on": "the main page, under the Tertiary I forecast",
        "sql_file": "docs/sql/2026-12-24_tertiary1_texts_updated_at.sql",
    },
    "tertiary2": {
        "label": "Tertiary II", "slug": "tertiary2", "grouping": "sign",
        "map_table": "tbl_tertiary2_forecasts", "texts_table": "tbl_tertiary2_forecasts_texts",
        "video_folder": "tertiary2", "page": "the main page", "shown_on": "the main page, under the Tertiary II forecast",
        "sql_file": "docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql",
    },
    "secondary": {
        "label": "Secondary Progression", "slug": "secondary", "grouping": "modality",
        "map_table": "tbl_secondary_progression_forecasts", "texts_table": "tbl_secondary_progression_forecasts_texts",
        "video_folder": "secondary", "page": "the Secondary Progression page",
        "shown_on": "the Secondary Progression page, under its forecast",
        "sql_file": "docs/sql/2026-12-24_tertiary2_secondary_texts_updated_at.sql",
    },
    "progressed_sun": {
        "label": "Progressed Sun", "slug": "progressed-sun", "grouping": "modality",
        "map_table": "tbl_progressed_sun_forecasts", "texts_table": "tbl_progressed_sun_forecasts_texts",
        "video_folder": "progressed_sun", "page": "the Progressed Sun page",
        "shown_on": "the Progressed Sun page, under its forecast",
        "sql_file": "docs/sql/2026-12-29_progressed_sun_forecasts.sql",
    },
}
SIGN_MODALITY = {1: "Cardinal", 2: "Fixed", 3: "Mutable"}
MODALITY_SIGNS = {name: ", ".join(ZODIAC_SIGNS[i - 1::3]) for i, name in SIGN_MODALITY.items()}


def sign_modality(sign_id):
    return SIGN_MODALITY[(sign_id - 1) % 3 + 1]


def text_video_prefix(technique):
    return f"{TEXT_TECHNIQUES[technique]['video_folder']}/"


def text_video_stem(technique, forecast_id, shape="square"):
    return moon_video.text_stem(TEXT_TECHNIQUES[technique]["video_folder"], forecast_id, shape)


def text_video(technique, forecast_id):
    """{square, poster, updated} of a text's video, or None when it has none (or R2 cannot be read)."""
    base = os.environ.get("MOON_VIDEO_BASE_URL", "").strip().rstrip("/")
    listed = moon_video.list_videos(name_prefix=text_video_prefix(technique)) if base else None
    stem = text_video_stem(technique, forecast_id)
    if not listed or f"{stem}.mp4" not in listed:
        return None
    poster = f"{stem}.jpg"
    return {"square": f"{base}/{stem}.mp4?v={listed[stem + '.mp4']}",
            "poster": f"{base}/{poster}?v={listed[poster]}" if poster in listed else None,
            "updated": listed[f"{stem}.mp4"]}


def text_public_video(technique, forecast_id):
    """{square, poster} for a public forecast; None when the text has no video or R2 cannot be read."""
    try:
        v = text_video(technique, forecast_id)
    except Exception as exc:  # the forecast text must still be shown
        app.logger.error("%s video lookup failed: %s", technique, type(exc).__name__)
        return None
    return {"square": v["square"], "poster": v["poster"]} if v else None


def text_admin_video_info(technique, forecast_id):
    """What a card on an admin text page shows for its video (also sent back after an upload or delete)."""
    v = text_video(technique, forecast_id) or {"square": None, "poster": None, "updated": None}
    return {**v, "own": bool(v["square"]), "updated_label": admin_time_label(v.get("updated")),
            "target": f"{text_video_stem(technique, forecast_id)}.mp4"}


def degree_ranges(degrees):
    """'0°–9°' for a run of 3+ consecutive degrees, else each degree: '1°, 10°, 19°, 28°'."""
    degrees, parts, i = sorted(degrees), [], 0
    while i < len(degrees):
        j = i
        while j + 1 < len(degrees) and degrees[j + 1] == degrees[j] + 1:
            j += 1
        if j - i >= 2:
            parts.append(f"{degrees[i]}°–{degrees[j]}°")
        else:
            parts.extend(f"{d}°" for d in degrees[i:j + 1])
        i = j + 1
    return ", ".join(parts)


def describe_degrees(uses):
    """'Aries, Cancer: 1°, 10°; Leo: 0°' from {sign_id: [degrees]}: signs with the same degrees together."""
    by_degrees = {}
    for sign_id in sorted(uses):
        by_degrees.setdefault(tuple(sorted(uses[sign_id])), []).append(ZODIAC_SIGNS[sign_id - 1])
    return "; ".join(f"{', '.join(signs)}: {degree_ranges(degrees)}" for degrees, signs in by_degrees.items())


def text_card_section(technique, uses):
    """(section, mixed) of a card: the modality (or, for Tertiary II, the sign) most of its results have;
    mixed = it is also used by signs of another modality."""
    if not uses:
        return "Unused", False
    if TEXT_TECHNIQUES[technique]["grouping"] == "sign":
        return ZODIAC_SIGNS[max(uses, key=lambda s: (len(uses[s]), -s)) - 1], len(uses) > 1
    counts = {}
    for sign_id, degrees in uses.items():
        counts[sign_modality(sign_id)] = counts.get(sign_modality(sign_id), 0) + len(degrees)
    order = list(SIGN_MODALITY.values())
    return max(counts, key=lambda m: (counts[m], -order.index(m))), len(counts) > 1


def admin_text_forecasts(technique):
    t = TEXT_TECHNIQUES[technique]
    engine = get_engine()
    if engine is None:
        return "ASTRO_DB_URL environment variable is not set.", 500
    with engine.connect() as conn:  # table names come from TEXT_TECHNIQUES, never from the request
        has_updated_at = texts_have_updated_at(conn, t["texts_table"])
        updated_col = "updated_at" if has_updated_at else "NULL"
        mapping = conn.execute(
            text(f"SELECT sign_id, degree, forecast_id FROM {t['map_table']} "
                 "WHERE sign_id IS NOT NULL AND degree IS NOT NULL AND forecast_id IS NOT NULL "
                 "ORDER BY sign_id, degree")
        ).fetchall()
        texts = conn.execute(
            text(f"SELECT forecast_id, forecast_text, {updated_col} AS text_updated_at "
                 f"FROM {t['texts_table']} ORDER BY forecast_id")
        ).fetchall()
    uses = {}  # forecast_id -> {sign_id: [degrees]}
    lookup = {}  # sign_id -> {degree: forecast_id}, for the page's sign + degree finder
    for m in mapping:
        uses.setdefault(m.forecast_id, {}).setdefault(m.sign_id, []).append(m.degree)
        lookup.setdefault(m.sign_id, {})[m.degree] = m.forecast_id
    text_rows = {r.forecast_id: r for r in texts}
    if t["grouping"] == "sign":
        names = list(ZODIAC_SIGNS)
    else:
        names = list(SIGN_MODALITY.values())
    sections = {name: [] for name in names}
    for fid in sorted(set(text_rows) | set(uses)):
        row = text_rows.get(fid)
        signs = uses.get(fid, {})
        section, mixed = text_card_section(technique, signs)
        sections.setdefault(section, []).append(
            {
                "forecast_id": fid,
                "text": (row.forecast_text if row else "") or "",
                "has_text_row": row is not None,
                "text_updated": admin_time_label(row.text_updated_at) if row else None,
                "used_by": describe_degrees(signs),
                "use_count": sum(len(d) for d in signs.values()),
                "mixed": mixed,
                "video": text_admin_video_info(technique, fid),
            }
        )
    return render_template(
        "admin_text_forecasts.html",
        tech=t,
        has_updated_at=has_updated_at,
        sections=[(name, cards) for name, cards in sections.items() if cards],
        section_notes=MODALITY_SIGNS if t["grouping"] == "modality" else {},
        text_count=len(text_rows),
        signs=ZODIAC_SIGNS,
        lookup={sid: [degrees.get(d) for d in range(30)] for sid, degrees in lookup.items()},
        text_max=MOON_TEXT_MAX,
        upload_problems=moon_upload_problems(),
        chunk_size=VIDEO_CHUNK_SIZE,
        max_upload_mb=VIDEO_MAX_UPLOAD // 1_048_576,
        urls={
            "save": url_for(f"admin_save_{technique}_forecast"),
            "finish": url_for(f"admin_{technique}_video_finish"),
            "delete": url_for(f"admin_{technique}_video_delete"),
        },
    )


def parse_forecast_id(data):
    try:
        fid = int(data.get("forecast_id"))
    except (TypeError, ValueError):
        return None
    return fid if 1 <= fid <= 100_000 else None


def admin_save_text_forecast(technique):
    t = TEXT_TECHNIQUES[technique]
    data = request.get_json(silent=True) or {}
    fid = parse_forecast_id(data)
    if fid is None:
        return jsonify({"error": "Invalid forecast_id"}), 400
    forecast_text = str(data.get("text") or "").replace("\r\n", "\n").strip()
    if not forecast_text:
        return jsonify({"error": "The text is empty; nothing was saved"}), 400
    if len(forecast_text) > MOON_TEXT_MAX:
        return jsonify({"error": f"The text is longer than {MOON_TEXT_MAX} characters"}), 400
    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500
    # Only texts that exist are updated: which sign + degree uses which text is not changed here
    with engine.begin() as conn:
        if texts_have_updated_at(conn, t["texts_table"]):
            sql = f"""
                UPDATE {t['texts_table']} SET forecast_text = :t, updated_at = now()
                WHERE forecast_id = :fid
                RETURNING forecast_id, updated_at
                """
        else:
            sql = f"""
                UPDATE {t['texts_table']} SET forecast_text = :t
                WHERE forecast_id = :fid
                RETURNING forecast_id, NULL AS updated_at
                """
        row = conn.execute(text(sql), {"t": forecast_text, "fid": fid}).fetchone()
    if row is None:
        return jsonify({"error": f"No {t['label']} text with forecast_id {fid}"}), 404
    return jsonify({"ok": True, "forecast_id": row.forecast_id, "text": forecast_text,
                    "updated_label": admin_time_label(row.updated_at)})


def admin_text_video_finish(technique):
    data = request.get_json(silent=True) or {}
    upload_id = str(data.get("upload_id") or "")
    if not UPLOAD_ID_RE.match(upload_id):
        return jsonify({"error": "Invalid upload id"}), 400
    fid = parse_forecast_id(data)
    try:
        size = int(data.get("size"))
    except (TypeError, ValueError):
        size = None
    if fid is None or size is None:
        return jsonify({"error": "Invalid forecast_id or size"}), 400
    return start_video_job(upload_id, size, data.get("file_name"), technique, fid,
                           f"{TEXT_TECHNIQUES[technique]['label']} text {fid}", text_video_stem(technique, fid),
                           **recording_options(data))


def admin_text_video_delete(technique):
    """Delete a text's video from R2: square (and portrait, if one was ever stored) .mp4 and .jpg poster."""
    data = request.get_json(silent=True) or {}
    fid = parse_forecast_id(data)
    if fid is None:
        return jsonify({"error": "Invalid forecast_id"}), 400
    problems = [p for p in moon_upload_problems() if not p.startswith("ffmpeg")]
    if problems:
        return jsonify({"error": "R2 is not configured: " + "; ".join(problems)}), 503
    if video_job_running_for(technique, fid):
        return jsonify({"error": "A video for this card is being uploaded; wait until it is done"}), 409
    listed = moon_video.list_videos(force=True, name_prefix=text_video_prefix(technique)) or {}
    names = [f"{text_video_stem(technique, fid, shape)}.{ext}" for shape in MOON_VIDEO_SHAPES for ext in ("mp4", "jpg")]
    present = [n for n in names if n in listed]
    if not present:
        return jsonify({"error": f"Text {fid} has no video to delete"}), 404
    try:
        moon_video.delete(present)
    except Exception as exc:
        app.logger.exception("Video delete failed")
        return jsonify({"error": f"Delete failed: {exc}"}), 502
    moon_video.list_videos(force=True, name_prefix=text_video_prefix(technique))
    return jsonify({"ok": True, "deleted": present, "video": text_admin_video_info(technique, fid)})


# /admin/<slug>-forecasts (+ /save, /video/finish, /video/delete) for each technique; endpoint names such as
# admin_tertiary1_forecasts are used by the admin menus.
for _tech in TEXT_TECHNIQUES:
    _base = f"/admin/{TEXT_TECHNIQUES[_tech]['slug']}-forecasts"
    app.add_url_rule(_base, f"admin_{_tech}_forecasts",
                     functools.partial(admin_text_forecasts, _tech))
    app.add_url_rule(f"{_base}/save", f"admin_save_{_tech}_forecast",
                     functools.partial(admin_save_text_forecast, _tech), methods=["POST"])
    app.add_url_rule(f"{_base}/video/finish", f"admin_{_tech}_video_finish",
                     functools.partial(admin_text_video_finish, _tech), methods=["POST"])
    app.add_url_rule(f"{_base}/video/delete", f"admin_{_tech}_video_delete",
                     functools.partial(admin_text_video_delete, _tech), methods=["POST"])


# ── General videos: recorded or uploaded on /admin/general-videos, loaded by the code by tag ──
# One tbl_general_videos row per tag + shape (docs/sql/2026-12-29_general_videos.sql); the files are in R2 as
# general/video-<id>-<shape>.mp4 + .jpg, named by id so a tag can be renamed. Uploads and recordings use the same
# chunk / job / status code as the forecast pages. In Python: general_video(tag) / general_videos(tag); the same
# two functions are template globals, e.g. {% set v = general_video('my-tag') %}.
GENERAL_VIDEO_SHAPES = {"square": "Square 1:1", "portrait": "9:16 (phone)", "landscape": "16:9 (wide)"}
GENERAL_TAG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
GENERAL_TAG_MAX = 60
GENERAL_CAPTION_MAX = 2000
GENERAL_SQL_FILE = "docs/sql/2026-12-29_general_videos.sql"
LANDING_INTRO_TAG = "lp-moon-intro"
# Tags the code loads: shown on the admin page and offered when adding a video
GENERAL_VIDEO_TAGS = {
    LANDING_INTRO_TAG: "Intro video at the top of /lp/moon (9:16 on phones, 16:9 or square on computers). "
                       "Without it the built-in intro file is played.",
}
GENERAL_CACHE_TTL = 60  # seconds a tag lookup is kept in each worker; an admin change clears this worker's cache
_general_cache = {}  # tag -> (unix time, {shape: video})
_general_lock = threading.Lock()


def video_base_url():
    return os.environ.get("MOON_VIDEO_BASE_URL", "").strip().rstrip("/")


def general_video_urls(base, video_id, shape, updated_at):
    """(mp4 URL, poster URL) of a stored general video; ?v= = its upload time, so a replaced video is never stale."""
    stem, v = moon_video.general_stem(video_id, shape), int(updated_at.timestamp())
    return f"{base}/{stem}.mp4?v={v}", f"{base}/{stem}.jpg?v={v}"


def general_videos(tag):
    """{shape: {"shape", "url", "poster", "caption"}} of the videos with this tag that have a stored video;
    {} when there are none, or the table or the database cannot be read (the page then uses its own default)."""
    tag = str(tag or "").strip().lower()
    now = time.time()
    with _general_lock:
        hit = _general_cache.get(tag)
        if hit and now - hit[0] < GENERAL_CACHE_TTL:
            return hit[1]
    found = {}
    base, engine = video_base_url(), get_engine()
    if tag and base and engine is not None:
        try:
            with engine.connect() as conn:
                rows = conn.execute(
                    text("SELECT id, shape, caption, video_updated_at FROM tbl_general_videos "
                         "WHERE tag = :tag AND video_updated_at IS NOT NULL"),
                    {"tag": tag},
                ).fetchall()
        except Exception as exc:  # e.g. the SQL file was not run yet: the page must still work
            app.logger.error("General video lookup failed: %s", type(exc).__name__)
            rows = []
        for r in rows:
            url, poster = general_video_urls(base, r.id, r.shape, r.video_updated_at)
            found[r.shape] = {"shape": r.shape, "url": url, "poster": poster, "caption": r.caption or ""}
    with _general_lock:
        _general_cache[tag] = (now, found)  # a failure is kept too, so a broken database is not asked every time
    return found


def general_video(tag, prefer=("portrait", "square", "landscape")):
    """One video of a tag ({"shape", "url", "poster", "caption"}): the first shape of prefer that exists, else any;
    None when the tag has no stored video."""
    videos = general_videos(tag)
    for shape in ((prefer,) if isinstance(prefer, str) else prefer):
        if shape in videos:
            return videos[shape]
    return next(iter(videos.values()), None)


app.jinja_env.globals.update(general_video=general_video, general_videos=general_videos)


def clear_general_cache():
    with _general_lock:
        _general_cache.clear()


def general_table_exists(conn):
    return conn.execute(text("SELECT to_regclass('public.tbl_general_videos') IS NOT NULL")).scalar()


GENERAL_COLUMNS = "id, tag, shape, caption, video_updated_at, created_at, updated_at"


def general_admin_card(row):
    """What a card on /admin/general-videos shows (also sent back after a save, upload or delete)."""
    base = video_base_url()
    url = poster = None
    if row.video_updated_at and base:
        url, poster = general_video_urls(base, row.id, row.shape, row.video_updated_at)
    return {
        "id": row.id, "tag": row.tag, "shape": row.shape, "shape_label": GENERAL_VIDEO_SHAPES.get(row.shape, row.shape),
        "caption": row.caption or "", "url": url, "poster": poster, "has_video": row.video_updated_at is not None,
        "video_label": admin_time_label(row.video_updated_at), "saved_label": admin_time_label(row.updated_at),
        "target": f"{moon_video.general_stem(row.id, row.shape)}.mp4", "used_by": GENERAL_VIDEO_TAGS.get(row.tag),
    }


def general_admin_card_by_id(video_id):
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(text(f"SELECT {GENERAL_COLUMNS} FROM tbl_general_videos WHERE id = :id"),
                           {"id": video_id}).fetchone()
    return general_admin_card(row) if row else None


def mark_general_video_stored(video_id):
    """After an upload to R2: the row's video date (also the ?v= of its URL)."""
    engine = get_engine()
    if engine is None:
        raise RuntimeError("The video is in R2, but ASTRO_DB_URL is not set, so its date was not saved")
    with engine.begin() as conn:
        found = conn.execute(text("UPDATE tbl_general_videos SET video_updated_at = now() WHERE id = :id RETURNING id"),
                             {"id": video_id}).fetchone()
    clear_general_cache()
    if found is None:
        raise RuntimeError(f"The video is in R2, but general video {video_id} no longer exists")


def parse_general_id(data):
    try:
        video_id = int(data.get("id"))
    except (TypeError, ValueError):
        return None
    return video_id if video_id > 0 else None


@app.route("/admin/general-videos")
def admin_general_videos():
    engine = get_engine()
    if engine is None:
        return "ASTRO_DB_URL environment variable is not set.", 500
    with engine.connect() as conn:
        has_table = general_table_exists(conn)
        rows = conn.execute(text(f"SELECT {GENERAL_COLUMNS} FROM tbl_general_videos ORDER BY tag, shape")).fetchall() \
            if has_table else []
    cards = [{**general_admin_card(r), "job": active_video_job("general", r.id)} for r in rows]
    used = {c["tag"] for c in cards if c["has_video"]}
    return render_template(
        "admin_general_videos.html",
        cards=cards,
        has_table=has_table,
        sql_file=GENERAL_SQL_FILE,
        shapes=GENERAL_VIDEO_SHAPES,
        code_tags=[{"tag": t, "use": u, "has_video": t in used} for t, u in GENERAL_VIDEO_TAGS.items()],
        tag_max=GENERAL_TAG_MAX,
        caption_max=GENERAL_CAPTION_MAX,
        upload_problems=moon_upload_problems(),
        chunk_size=VIDEO_CHUNK_SIZE,
        max_upload_mb=VIDEO_MAX_UPLOAD // 1_048_576,
    )


@app.route("/admin/general-videos/save", methods=["POST"])
def admin_save_general_video():
    """Add a video entry (no id) or change one: tag, caption and, while it has no video yet, its shape."""
    data = request.get_json(silent=True) or {}
    video_id = parse_general_id(data) if data.get("id") not in (None, "") else None
    if data.get("id") not in (None, "") and video_id is None:
        return jsonify({"error": "Invalid id"}), 400
    tag = str(data.get("tag") or "").strip().lower()
    if not tag or len(tag) > GENERAL_TAG_MAX or not GENERAL_TAG_RE.match(tag):
        return jsonify({"error": f"The tag must be 1–{GENERAL_TAG_MAX} lower-case English letters, digits and "
                                 "single hyphens, e.g. lp-moon-intro"}), 400
    shape = str(data.get("shape") or "")
    if shape not in GENERAL_VIDEO_SHAPES:
        return jsonify({"error": "Invalid shape"}), 400
    caption = str(data.get("caption") or "").replace("\r\n", "\n").strip()
    if len(caption) > GENERAL_CAPTION_MAX:
        return jsonify({"error": f"The text is longer than {GENERAL_CAPTION_MAX} characters"}), 400
    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500
    params = {"id": video_id, "tag": tag, "shape": shape, "caption": caption or None}
    try:
        with engine.begin() as conn:
            if video_id is None:
                row = conn.execute(text(
                    f"INSERT INTO tbl_general_videos (tag, shape, caption) VALUES (:tag, :shape, :caption) "
                    f"RETURNING {GENERAL_COLUMNS}"), params).fetchone()
            else:
                current = conn.execute(text("SELECT shape, video_updated_at FROM tbl_general_videos "
                                            "WHERE id = :id FOR UPDATE"), params).fetchone()
                if current is None:
                    return jsonify({"error": f"General video {video_id} does not exist (deleted?)"}), 404
                if shape != current.shape and (current.video_updated_at is not None
                                                or video_job_running_for("general", video_id)):
                    return jsonify({"error": "The shape cannot be changed once the entry has a video. Add a new "
                                             "entry with the same tag for the other shape."}), 409
                row = conn.execute(text(
                    f"UPDATE tbl_general_videos SET tag = :tag, shape = :shape, caption = :caption, updated_at = now() "
                    f"WHERE id = :id RETURNING {GENERAL_COLUMNS}"), params).fetchone()
    except IntegrityError:
        return jsonify({"error": f"There is already a {GENERAL_VIDEO_SHAPES[shape]} video with the tag {tag}"}), 409
    clear_general_cache()
    return jsonify({"ok": True, "card": general_admin_card(row)})


@app.route("/admin/general-videos/video/finish", methods=["POST"])
def admin_general_video_finish():
    data = request.get_json(silent=True) or {}
    upload_id = str(data.get("upload_id") or "")
    if not UPLOAD_ID_RE.match(upload_id):
        return jsonify({"error": "Invalid upload id"}), 400
    video_id = parse_general_id(data)
    try:
        size = int(data.get("size"))
    except (TypeError, ValueError):
        size = None
    if video_id is None or size is None:
        return jsonify({"error": "Invalid id or size"}), 400
    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500
    with engine.connect() as conn:
        row = conn.execute(text("SELECT tag, shape FROM tbl_general_videos WHERE id = :id"), {"id": video_id}).fetchone()
    if row is None:
        return jsonify({"error": f"General video {video_id} does not exist (deleted?)"}), 404
    return start_video_job(upload_id, size, data.get("file_name"), "general", video_id,
                           f"General video {row.tag} ({GENERAL_VIDEO_SHAPES[row.shape]})",
                           moon_video.general_stem(video_id, row.shape), shape=row.shape, **recording_options(data))


@app.route("/admin/general-videos/delete", methods=["POST"])
def admin_delete_general_video():
    """Delete an entry: its video and poster from R2, then its row."""
    data = request.get_json(silent=True) or {}
    video_id = parse_general_id(data)
    if video_id is None:
        return jsonify({"error": "Invalid id"}), 400
    if video_job_running_for("general", video_id):
        return jsonify({"error": "A video for this entry is being uploaded; wait until it is done"}), 409
    engine = get_engine()
    if engine is None:
        return jsonify({"error": "ASTRO_DB_URL environment variable is not set."}), 500
    with engine.connect() as conn:
        row = conn.execute(text(f"SELECT {GENERAL_COLUMNS} FROM tbl_general_videos WHERE id = :id"),
                           {"id": video_id}).fetchone()
    if row is None:
        return jsonify({"ok": True, "deleted": []})  # already gone
    deleted = []
    if row.video_updated_at is not None:
        problems = [p for p in moon_upload_problems() if not p.startswith("ffmpeg")]
        if problems:
            return jsonify({"error": "R2 is not configured: " + "; ".join(problems)}), 503
        stem = moon_video.general_stem(video_id, row.shape)
        deleted = [f"{stem}.mp4", f"{stem}.jpg"]
        try:
            moon_video.delete(deleted)  # a file that is already missing is not an error
        except Exception as exc:
            app.logger.exception("General video delete failed")
            return jsonify({"error": f"Delete failed: {exc}"}), 502
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM tbl_general_videos WHERE id = :id"), {"id": video_id})
    clear_general_cache()
    return jsonify({"ok": True, "deleted": deleted})


if __name__ == "__main__":
    app.run(debug=True)
