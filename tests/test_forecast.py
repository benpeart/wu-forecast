"""Tests for the Home Assistant independent forecast logic. Run: python -m unittest discover -s tests"""

import copy
import importlib.util
import json
import pathlib
import sys
import unittest

_ROOT = pathlib.Path(__file__).parent
_spec = importlib.util.spec_from_file_location(
    "forecast", _ROOT.parent / "custom_components" / "wu_forecast" / "forecast.py"
)
fc = importlib.util.module_from_spec(_spec)
sys.modules["forecast"] = fc  # dataclass-style lookups need the module registered
_spec.loader.exec_module(fc)

SNAPSHOT = json.loads((_ROOT / "data" / "forecast_snapshot.json").read_text(encoding="utf-8"))
TODAY = "2026-12-18"


def payload(days=1, **dp):
    """A minimal synthetic payload with ``days`` days; ``dp`` overrides daypart arrays."""
    n = 2 * days
    base = {
        "iconCode": [32] * n, "precipChance": [0] * n, "snowRange": [""] * n,
        "wxPhraseLong": ["Sunny"] * n, "windSpeed": [5] * n, "windDirection": [180] * n,
        "relativeHumidity": [50] * n,
    }
    base.update(dp)
    return {
        "dayOfWeek": ["Friday", "Saturday", "Sunday", "Monday", "Tuesday", "Wednesday"][:days],
        "validTimeLocal": [f"2026-12-{18 + i}T07:00:00-0500" for i in range(days)],
        "calendarDayTemperatureMax": [40] * days, "calendarDayTemperatureMin": [30] * days,
        "temperatureMax": [41] * days, "temperatureMin": [29] * days,
        "qpf": [0.0] * days, "qpfRain": [0.0] * days, "qpfSnow": [0.0] * days, "qpfIce": [0.0] * days,
        "sunriseTimeLocal": [f"2026-12-{18 + i}T07:28:00-0500" for i in range(days)],
        "sunsetTimeLocal": [f"2026-12-{18 + i}T17:00:00-0500" for i in range(days)],
        "daypart": [base],
    }


class SnapshotTests(unittest.TestCase):
    """The recorded response from 2026-12-18; expected values follow the website conventions
    (daytime high, overnight low, day-half icon)."""

    def setUp(self):
        self.days = fc.parse_daily(SNAPSHOT, TODAY)

    def test_six_days_with_labels(self):
        self.assertEqual(len(self.days), 6)
        self.assertEqual(self.days[0]["day"], "Today")
        self.assertEqual(self.days[1]["day"], "Saturday")
        self.assertEqual([d["date"] for d in self.days][:3], ["2026-12-18", "2026-12-19", "2026-12-20"])

    def test_values(self):
        today = self.days[0]
        self.assertEqual((today["hi"], today["lo"]), (41, 23))
        self.assertEqual(today["icon"], "mdi:weather-night-partly-cloudy")
        self.assertEqual(today["condition"], "partlycloudy")
        self.assertEqual(today["phrase"], "Partly Cloudy")
        self.assertEqual(today["datetime"], "2026-12-18T07:00:00-05:00")
        self.assertEqual(today["sunrise"], "2026-12-18T07:28:39-05:00")

    def test_every_day_has_the_same_keys(self):
        keys = set(self.days[0])
        self.assertTrue(all(set(d) == keys for d in self.days))
        for needed in ("icon", "hi", "lo", "chance", "rain_in", "snow_in", "ice_in", "phrase", "sunrise", "sunset"):
            self.assertIn(needed, keys)


class DetailTests(unittest.TestCase):
    def test_every_api_field_is_passed_on(self):
        days = fc.parse_daily(SNAPSHOT, TODAY)
        sent = set(SNAPSHOT["daypart"][0])
        # dayOrNight is what tells the two halves apart, so it is not repeated.
        self.assertEqual(sent - set(fc._HALF_FIELDS.values()) - {"dayOrNight"}, set())
        self.assertEqual(days[0]["moon_phase"], "Waxing Gibbous")
        self.assertEqual(days[0]["moonrise"], "2026-12-18T12:47:12-05:00")
        self.assertIn("Partly cloudy", days[0]["narrative"])

    def test_halves(self):
        days = fc.parse_daily(SNAPSHOT, TODAY)
        self.assertIsNone(days[0]["daytime"])  # already over when this was recorded
        self.assertEqual(days[0]["overnight"]["temp"], 23)
        tomorrow = days[1]["daytime"]
        self.assertEqual((tomorrow["name"], tomorrow["temp"], tomorrow["uv_index"]), ("Tomorrow", 35, 2))
        self.assertEqual(tomorrow["wind_cardinal"], "WNW")
        self.assertEqual(tomorrow["condition"], "partlycloudy")


class IconChoiceTests(unittest.TestCase):
    def day(self, **kw):
        return fc.parse_daily(payload(**kw), TODAY)[0]

    def test_day_half_describes_the_day(self):
        # like the website: a sunny day with a rainy night is shown as sunny
        d = self.day(iconCode=[32, 39], precipChance=[10, 80], wxPhraseLong=["Sunny", "Rain"])
        self.assertEqual((d["icon"], d["phrase"], d["chance"]), ("mdi:weather-sunny", "Sunny", 10))

    def test_rain_amount_does_not_change_the_icon(self):
        p = payload(); p["qpfRain"] = [0.2]; p["qpfSnow"] = [2.0]
        self.assertEqual(fc.parse_daily(p, TODAY)[0]["icon"], "mdi:weather-sunny")

    def test_unknown_code_and_missing_halves(self):
        self.assertEqual(self.day(iconCode=[999, 999])["icon"], "mdi:help-circle-outline")
        # the day half is already over, so it is null; only the night half remains
        d = self.day(iconCode=[None, 31], wxPhraseLong=[None, "Clear"])
        self.assertEqual(d["icon"], "mdi:weather-night")
        self.assertEqual(d["condition"], "clear-night")
        self.assertEqual(d["phrase"], "Clear")
        none = self.day(iconCode=[None, None])
        self.assertEqual((none["icon"], none["phrase"], none["chance"], none["wind_mph"]), ("mdi:help-circle-outline", "", 0, None))

    def test_condition_for_every_known_icon(self):
        for code, icon in fc.ICONS.items():
            if icon == "help-circle-outline":
                continue
            self.assertIn(icon, fc.CONDITIONS, code)


class FieldTests(unittest.TestCase):
    def test_uses_daytime_high_and_overnight_low(self):
        d = fc.parse_daily(payload(), TODAY)[0]
        self.assertEqual((d["hi"], d["lo"]), (41, 29))

    def test_calendar_temperatures_are_the_fallback(self):
        p = payload(); p["temperatureMax"] = [None]; p["temperatureMin"] = [None]
        d = fc.parse_daily(p, TODAY)[0]
        self.assertEqual((d["hi"], d["lo"]), (40, 30))

    def test_today_label_follows_the_given_date(self):
        self.assertEqual(fc.parse_daily(payload(2), "2026-12-19")[1]["day"], "Today")

    def test_snow_range_and_ice(self):
        p = payload(snowRange=["", "2-4"]); p["qpfIce"] = [0.1]
        d = fc.parse_daily(p, TODAY)[0]
        self.assertEqual(d["snow_range"], "2-4")
        self.assertEqual(d["ice_in"], 0.1)

    def test_timestamp_normalisation(self):
        self.assertEqual(fc.iso("2026-12-18T07:28:39-0500"), "2026-12-18T07:28:39-05:00")
        self.assertEqual(fc.iso("2026-07-01T05:00:00+0530"), "2026-07-01T05:00:00+05:30")
        self.assertEqual(fc.iso(""), "")
        self.assertEqual(fc.iso(None), "")

    def test_short_arrays_do_not_crash(self):
        p = payload(3); p["qpfRain"] = [0.5]  # shorter than the number of days
        days = fc.parse_daily(p, TODAY)
        self.assertEqual(len(days), 3)
        self.assertEqual(days[2]["rain_in"], 0.0)


class ResponseTests(unittest.TestCase):
    def test_ok(self):
        days = fc.parse_response(200, json.dumps(SNAPSHOT), TODAY)
        self.assertEqual(len(days), 6)

    def test_auth_errors(self):
        for status in (401, 403):
            with self.assertRaises(fc.AuthError):
                fc.parse_response(status, "apikey is not authorized for this product", TODAY)

    def test_other_errors(self):
        for status, body in ((204, ""), (400, "bad geocode"), (500, ""), (200, "not json"), (200, "[]"), (200, "{}")):
            with self.assertRaises(fc.ForecastError, msg=(status, body)):
                fc.parse_response(status, body, TODAY)
        with self.assertRaises(fc.ForecastError) as ctx:
            fc.parse_response(400, "bad geocode", TODAY)
        self.assertNotIsInstance(ctx.exception, fc.AuthError)

    def test_empty_forecast(self):
        broken = copy.deepcopy(SNAPSHOT); broken["dayOfWeek"] = []
        with self.assertRaises(fc.ForecastError):
            fc.parse_response(200, json.dumps(broken), TODAY)


class RequestTests(unittest.TestCase):
    def test_params(self):
        p = fc.build_params(37.123456, -78.987654, "KEY", "de-DE")
        self.assertEqual(p["geocode"], "37.1235,-78.9877")
        self.assertEqual((p["units"], p["format"], p["language"], p["apiKey"]), ("e", "json", "de-DE", "KEY"))

    def test_redact(self):
        self.assertNotIn("SECRET", fc.redact("GET ...apiKey=SECRET failed", "SECRET"))
        self.assertEqual(fc.redact("plain", ""), "plain")


class StationLookup(unittest.TestCase):
    OK = json.dumps({"observations": [{"stationID": "KXX1", "lat": 38.04, "lon": -79.48}]})

    def test_parses_location(self):
        self.assertEqual(fc.parse_station(200, self.OK), (38.04, -79.48))

    def test_auth(self):
        for status in (401, 403):
            with self.assertRaises(fc.AuthError):
                fc.parse_station(status, "")

    def test_unknown_or_offline_station(self):
        for status in (204, 404):
            with self.assertRaises(fc.ForecastError):
                fc.parse_station(status, "")

    def test_bad_replies(self):
        for body in ("", "not json", "{}", '{"observations": []}', '{"observations": [{"lat": 1}]}',
                     '{"observations": [{"lat": 95, "lon": 0}]}', '{"observations": [{"lat": "x", "lon": 0}]}'):
            with self.assertRaises(fc.ForecastError, msg=body):
                fc.parse_station(200, body)
        with self.assertRaises(fc.ForecastError):
            fc.parse_station(500, "boom")

    def test_params(self):
        self.assertEqual(fc.build_station_params("KXX1", "k")["stationId"], "KXX1")


if __name__ == "__main__":
    unittest.main()
