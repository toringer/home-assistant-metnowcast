"""Run with: python -m unittest discover tests"""
import asyncio
import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).parent.parent))

from custom_components.metnowcast import async_migrate_entry
from custom_components.metnowcast.const import DEMO_SCENARIOS
from custom_components.metnowcast.demo import get_demo_data
from custom_components.metnowcast.weather import NowcastWeather

NOW = datetime(2027, 1, 1, 12, 3, 20, tzinfo=timezone.utc)


def entity_for(scenario, name="Oslo"):
    coordinator = SimpleNamespace(
        data=get_demo_data(scenario, NOW), demo_scenario=scenario
    )
    return NowcastWeather(coordinator, name, None, name, 59.91, 10.75)


def rates(entity):
    return [
        item["precipitation"]
        for item in json.loads(entity.extra_state_attributes["forecast_json"])
    ]


class DemoDataTest(unittest.TestCase):
    def test_rain_and_snow_start_in_20_minutes(self):
        for scenario, condition in (("rain_soon", "rainy"), ("snow_soon", "snowy")):
            entity = entity_for(scenario)
            values = rates(entity)
            self.assertEqual(values[:4], [0, 0, 0, 0])
            self.assertTrue(all(value > 0 for value in values[4:10]))
            self.assertEqual(entity.condition, condition)
            self.assertTrue(entity.extra_state_attributes["has_precipitation"])

    def test_rain_stops_in_30_minutes(self):
        values = rates(entity_for("rain_stopping"))
        self.assertTrue(all(value > 0 for value in values[:6]))
        self.assertTrue(all(value == 0 for value in values[6:]))

    def test_dry(self):
        entity = entity_for("dry")
        self.assertEqual(set(rates(entity)), {0})
        self.assertFalse(entity.extra_state_attributes["has_precipitation"])
        self.assertEqual(entity.condition, "cloudy")

    def test_radar_unavailable(self):
        entity = entity_for("radar_unavailable")
        attributes = entity.extra_state_attributes
        self.assertFalse(attributes["radar_online"])
        self.assertFalse(attributes["has_precipitation"])
        self.assertEqual(set(rates(entity)), {None})

    def test_covers_more_than_90_minutes_and_marks_the_entity(self):
        for scenario in DEMO_SCENARIOS:
            entity = entity_for(scenario)
            forecast = json.loads(entity.extra_state_attributes["forecast_json"])
            first, last = (
                datetime.fromisoformat(forecast[i]["datetime"]) for i in (0, -1)
            )
            self.assertEqual(first, NOW)
            self.assertGreaterEqual((last - first).total_seconds(), 95 * 60)
            self.assertEqual(entity.extra_state_attributes["demo_data"], scenario)
            self.assertIsNotNone(entity.native_temperature)
            self.assertIsNotNone(entity.humidity)
            self.assertIsNotNone(entity.native_wind_speed)
            self.assertIsNotNone(entity.wind_bearing)

    def test_name_debug_has_no_special_meaning(self):
        self.assertEqual(set(rates(entity_for("dry", name="debug"))), {0})


class MigrationTest(unittest.TestCase):
    def migrate(self, name, version, minor_version, options=None):
        entry = SimpleNamespace(
            version=version,
            minor_version=minor_version,
            data={"name": name, "latitude": 59.912345, "longitude": 10.75},
            options=options or {},
        )
        hass = MagicMock()
        hass.config_entries.async_update_entry.side_effect = (
            lambda target, **changes: target.__dict__.update(changes)
        )
        self.assertTrue(asyncio.run(async_migrate_entry(hass, entry)))
        self.assertEqual((entry.version, entry.minor_version), (2, 2))
        return entry

    def test_debug_location_gets_demo_data(self):
        for version in ((1, 1), (2, 0), (2, 1)):
            entry = self.migrate("debug", *version)
            self.assertEqual(entry.options, {"demo_data": "rain_soon"})

    def test_other_locations_keep_real_data(self):
        self.assertEqual(self.migrate("Oslo", 2, 1).options, {})
        self.assertEqual(self.migrate("Oslo", 1, 1).data["latitude"], 59.9123)


if __name__ == "__main__":
    unittest.main()
