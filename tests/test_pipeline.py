"""Tests for the Cloud Cost Optimizer.

Run them with:

    python -m unittest discover -s tests -v

They use the offline mock provider, so no API key and no network are needed.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from optimizer import analysis, billing, costs, json_utils, schemas  # noqa: E402
from optimizer.config import Settings  # noqa: E402
from optimizer.html_export import export_html  # noqa: E402
from optimizer.llm_client import LLMClient, LLMResponseError, MockClient  # noqa: E402
from optimizer.profile import extract_profile  # noqa: E402
from optimizer.reporting import format_inr  # noqa: E402

FIXTURES = PROJECT_ROOT / "optimizer" / "fixtures"
SCENARIOS = ["food_delivery", "ecommerce"]


def make_settings(output_dir: Path) -> Settings:
    """Settings for a test run: no token, mock provider, temp output folder."""
    settings = Settings.from_env()
    settings.hf_token = ""
    settings.output_dir = output_dir
    return settings


class ScriptedClient(LLMClient):
    """Client that returns a fixed list of replies, in order."""

    def __init__(self, settings: Settings, replies: list[str]):
        super().__init__(settings)
        self.replies = list(replies)
        self.calls = 0

    def _call_model(self, system_prompt: str, user_prompt: str, task: str) -> str:
        self.calls += 1
        return self.replies.pop(0)


class TestJsonParsing(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(json_utils.parse_json_response('{"a": 1}'), {"a": 1})

    def test_fenced_json(self):
        raw = '```json\n{"a": 1}\n```'
        self.assertEqual(json_utils.parse_json_response(raw), {"a": 1})

    def test_json_with_chatter_around_it(self):
        raw = 'Here is the profile:\n{"a": 1}\nHope that helps.'
        self.assertEqual(json_utils.parse_json_response(raw), {"a": 1})

    def test_json_array(self):
        self.assertEqual(json_utils.parse_json_response('[{"a": 1}]'), [{"a": 1}])

    def test_garbage_raises(self):
        with self.assertRaises(json_utils.InvalidJSONError):
            json_utils.parse_json_response("I cannot help with that.")

    def test_empty_raises(self):
        with self.assertRaises(json_utils.InvalidJSONError):
            json_utils.parse_json_response("   ")


class TestSchemas(unittest.TestCase):
    def test_fixtures_match_their_schemas(self):
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario):
                profile = json.loads((FIXTURES / f"{scenario}__profile.json").read_text("utf-8"))
                records = json.loads((FIXTURES / f"{scenario}__billing.json").read_text("utf-8"))
                report = json.loads((FIXTURES / f"{scenario}__analysis.json").read_text("utf-8"))
                json_utils.validate_json(profile, schemas.PROFILE_SCHEMA, "profile")
                json_utils.validate_json(records, schemas.BILLING_SCHEMA, "billing")
                json_utils.validate_json(report, schemas.ANALYSIS_SCHEMA, "analysis")

    def test_billing_needs_twelve_records(self):
        with self.assertRaises(Exception):
            json_utils.validate_json(
                [{"month": "2026-01"}], schemas.BILLING_SCHEMA, "billing"
            )

    def test_recommendations_need_six_to_ten(self):
        report = json.loads((FIXTURES / "food_delivery__analysis.json").read_text("utf-8"))
        report["recommendations"] = report["recommendations"][:5]
        with self.assertRaises(Exception):
            json_utils.validate_json(report, schemas.ANALYSIS_SCHEMA, "analysis")


class TestBillingData(unittest.TestCase):
    def test_record_count_and_categories(self):
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario):
                records = json.loads((FIXTURES / f"{scenario}__billing.json").read_text("utf-8"))
                self.assertGreaterEqual(len(records), 12)
                self.assertLessEqual(len(records), 20)
                self.assertEqual(schemas.missing_billing_categories(records), [])

    def test_resource_ids_are_unique(self):
        for scenario in SCENARIOS:
            records = json.loads((FIXTURES / f"{scenario}__billing.json").read_text("utf-8"))
            ids = [record["resource_id"] for record in records]
            self.assertEqual(len(ids), len(set(ids)))


class TestArithmetic(unittest.TestCase):
    def test_service_costs_add_up_to_total(self):
        for scenario in SCENARIOS:
            with self.subTest(scenario=scenario):
                profile = json.loads((FIXTURES / f"{scenario}__profile.json").read_text("utf-8"))
                records = json.loads((FIXTURES / f"{scenario}__billing.json").read_text("utf-8"))
                block = costs.build_analysis_block(profile, records)
                self.assertAlmostEqual(
                    sum(block["service_costs"].values()), block["total_monthly_cost"], places=2
                )
                self.assertAlmostEqual(
                    block["budget_variance"], block["total_monthly_cost"] - block["budget"], places=2
                )
                self.assertEqual(block["is_over_budget"], block["budget_variance"] > 0)

    def test_summary_matches_recommendations(self):
        report = json.loads((FIXTURES / "ecommerce__analysis.json").read_text("utf-8"))
        summary = costs.build_summary_block(
            report["recommendations"], report["analysis"]["total_monthly_cost"]
        )
        self.assertEqual(summary["recommendations_count"], len(report["recommendations"]))
        self.assertAlmostEqual(
            summary["total_potential_savings"],
            sum(item["potential_savings"] for item in report["recommendations"]),
            places=2,
        )

    def test_format_inr_uses_indian_grouping(self):
        self.assertEqual(format_inr(900), "INR 900")
        self.assertEqual(format_inr(39000), "INR 39,000")
        self.assertEqual(format_inr(1234567), "INR 12,34,567")
        self.assertEqual(format_inr(-11000), "-INR 11,000")


class TestRetry(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.settings = make_settings(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_retry_recovers_from_bad_json(self):
        profile = (FIXTURES / "food_delivery__profile.json").read_text("utf-8")
        client = ScriptedClient(self.settings, ["Sorry, I cannot do that.", profile])
        result = extract_profile("a food delivery app", client)
        self.assertEqual(client.calls, 2)
        self.assertEqual(result["name"], "Food Delivery App")

    def test_retry_recovers_from_schema_mismatch(self):
        profile = json.loads((FIXTURES / "food_delivery__profile.json").read_text("utf-8"))
        broken = dict(profile)
        broken["budget_inr_per_month"] = "fifty thousand"
        client = ScriptedClient(
            self.settings, [json.dumps(broken), json.dumps(profile)]
        )
        result = extract_profile("a food delivery app", client)
        self.assertEqual(client.calls, 2)
        self.assertEqual(result["budget_inr_per_month"], 50000)

    def test_fails_loudly_when_the_model_never_complies(self):
        client = ScriptedClient(self.settings, ["nope", "still nope"])
        with self.assertRaises(LLMResponseError):
            extract_profile("a food delivery app", client)


class TestEndToEnd(unittest.TestCase):
    def test_full_pipeline_with_the_mock_provider(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            settings = make_settings(output)
            client = MockClient(settings, scenario="food_delivery")

            description = (PROJECT_ROOT / "samples" / "food-delivery" / "project_description.txt").read_text("utf-8")
            profile = extract_profile(description, client)
            json_utils.save_json(profile, output / "project_profile.json")

            records = billing.generate_billing(profile, client)
            billing.save_billing(records, output / "mock_billing.json")

            report = analysis.build_report(profile, records, client)
            analysis.save_report(report, output / "cost_optimization_report.json")

            for name in (
                "project_profile.json",
                "mock_billing.json",
                "cost_optimization_report.json",
            ):
                self.assertTrue((output / name).exists(), name)

            saved = json.loads((output / "cost_optimization_report.json").read_text("utf-8"))
            self.assertGreaterEqual(len(saved["recommendations"]), 6)
            self.assertLessEqual(len(saved["recommendations"]), 10)
            self.assertAlmostEqual(
                sum(saved["analysis"]["service_costs"].values()),
                saved["analysis"]["total_monthly_cost"],
                places=2,
            )
            for item in saved["recommendations"]:
                self.assertTrue(item["cloud_providers"])
                self.assertGreaterEqual(len(item["steps"]), 2)

            html_path = export_html(saved, output / "report.html")
            page = html_path.read_text("utf-8")
            self.assertIn(saved["project_name"], page)
            self.assertIn("Cost by service", page)


if __name__ == "__main__":
    unittest.main()
