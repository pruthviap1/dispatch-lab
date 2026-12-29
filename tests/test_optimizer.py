import json
import unittest
from pathlib import Path

from dispatch.evaluate import evaluate
from dispatch.market import VISITS, offers
from dispatch.optimizer import solve, validate


class AssignmentTests(unittest.TestCase):
    def test_nearest_uses_the_only_power_specialist(self):
        exact = solve(VISITS, offers(), 48)
        greedy = solve(VISITS, offers(), 48, greedy=True)
        self.assertEqual((exact["points"], exact["minutes"]), (17, 42))
        self.assertEqual(greedy["unfilled"], ["T2"])
        self.assertEqual(greedy["points"], 9)

    def test_maya_absent_changes_the_tradeoff(self):
        quotes = [q for q in offers() + offers(reserve=True) if q["tech"] != "Maya"]
        impact = solve(VISITS, quotes, 35)
        count = solve(VISITS, quotes, 35, "coverage")
        self.assertEqual((impact["points"], len(impact["picks"])), (12, 2))
        self.assertEqual((count["points"], len(count["picks"])), (9, 3))

    def test_disabled_routes_cannot_be_reintroduced(self):
        plan = solve(VISITS, offers(), 48)
        plan["picks"][0]["minutes"] = 1
        with self.assertRaises(ValueError):
            validate(plan["picks"], VISITS, offers(), 48)

    def test_double_booking_and_over_budget(self):
        picks = solve(VISITS, offers(), 48)["picks"]
        with self.assertRaises(ValueError):
            validate(picks, VISITS, offers(), 41)
        with self.assertRaises(ValueError):
            validate([picks[0], picks[0]], VISITS, offers(), 48)

    def test_eligibility_boundary_and_stable_ties(self):
        self.assertFalse(any(q["tech"] == "Ravi" and q["job"] == "T1" for q in offers()))
        self.assertEqual(solve(VISITS, offers(), 42), solve(VISITS, offers()[::-1], 42))
        self.assertEqual(len(solve(VISITS, offers(), 41)["picks"]), 3)

    def test_reproduce_comparison_and_oracle(self):
        expected = json.loads((Path(__file__).parents[1] / "results.json").read_text())
        report = evaluate()
        self.assertEqual(expected, report)
        for stats in report.values():
            self.assertEqual(stats["cases"], 120)
            self.assertEqual(stats["oracle_matches"], stats["cases"])
