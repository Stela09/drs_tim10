"""Test stvarnih Python procesa bez pokretanja baze, Redis-a ili mreže."""
import os
import unittest

from weather.scoring import score_days
from workers.score_pool import calculate_days, create_pool


class ScorePoolTests(unittest.TestCase):
    def test_processes_and_order(self):
        day = dict(temp_avg_c=18, wind_max_kmh=5, pressure_hpa=1015,
                   pressure_trend_hpa=0, precip_mm=0, precip_probability=0)
        days = [day, dict(day, wind_max_kmh=40), dict(day, temp_avg_c=29)]
        with create_pool() as pool:
            for batch in (days, days[::-1], [day]):
                scores, pids = calculate_days(pool, batch)
                self.assertEqual(scores, score_days(batch))
                self.assertTrue(pids)
                self.assertNotIn(os.getpid(), pids)
            self.assertEqual(calculate_days(pool, []), ([], []))

    def test_invalid_day_then_valid_job(self):
        with create_pool() as pool:
            with self.assertRaises(KeyError):
                calculate_days(pool, [{}])
            day = dict(temp_avg_c=18, wind_max_kmh=5, pressure_hpa=1015,
                       pressure_trend_hpa=0, precip_mm=0, precip_probability=0)
            scores, _ = calculate_days(pool, [day])
            self.assertEqual(scores[0]["score"], 100)


if __name__ == "__main__":
    unittest.main()
