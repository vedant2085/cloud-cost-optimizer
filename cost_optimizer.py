"""AI-Powered Cloud Cost Optimizer - menu-driven command line tool.

Run it with:

    python cost_optimizer.py

The menu walks through the four steps of the assignment: enter a description,
run the analysis, read the recommendations, export the report.

For scripted runs (and for the tests) you can skip the menu:

    python cost_optimizer.py --description-file samples/food-delivery/project_description.txt
"""

from __future__ import annotations

import argparse
import sys

import requests
from pathlib import Path

# Windows consoles default to a legacy encoding when output is redirected.
# Forcing UTF-8 here keeps the "INR" formatting and any non-ASCII text safe.
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

from optimizer import analysis, billing, json_utils, profile as profile_step, reporting
from optimizer.config import PROJECT_ROOT, Settings
from optimizer.html_export import HTML_FILENAME, export_html
from optimizer.llm_client import LLMClient, LLMError, MockClient, OpenAICompatClient

MENU = """
1. Enter a new project description
2. Run Complete Cost Analysis
3. View Recommendations
4. Export Report
5. Exit
"""


def list_models(settings: Settings) -> None:
    """Print the model ids this API key can use, instead of guessing names."""
    if not settings.api_key:
        print("No API key set, so the model list cannot be read.")
        print("Put LLM_API_KEY=... in your .env file and try again.")
        return
    base = settings.api_url.rsplit("/chat/completions", 1)[0]
    url = base + "/models"
    try:
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {settings.api_key}"},
            timeout=settings.request_timeout,
        )
    except requests.RequestException as error:
        print(f"Could not reach {url}: {error}")
        return
    if response.status_code != 200:
        print(f"{url} returned HTTP {response.status_code}.")
        print(response.text[:400])
        return
    try:
        data = response.json()
    except ValueError:
        print("The model list was not JSON. First 400 characters:")
        print(response.text[:400])
        return
    items = data.get("data", data) if isinstance(data, dict) else data
    ids = [item.get("id") for item in items if isinstance(item, dict) and item.get("id")]
    if not ids:
        print("No models were listed for this key.")
        return
    print(f"{len(ids)} models available at {base}:")
    for model_id in sorted(ids):
        print(f"  {model_id}")
    print()
    print("Put the one you want in .env as LLM_MODEL=<id>.")


def build_client(settings: Settings, provider: str, mock_scenario: str) -> LLMClient:
    """Create the LLM client the user asked for."""
    if provider == "mock":
        return MockClient(settings, scenario=mock_scenario)
    return OpenAICompatClient(settings)


def read_multiline_description() -> str:
    """Read a free-form description until the user types END on its own line."""
    print()
    print("Type or paste your project description.")
    print("Mention the stack, what the app does, and the monthly budget in INR.")
    print("When you are done, type END on a line by itself.")
    print()
    lines: list[str] = []
    while True:
        try:
            line = input("> " if not lines else "  ")
        except EOFError:
            break
        if line.strip().upper() == "END":
            break
        lines.append(line)
    return "\n".join(lines).strip()


def step_new_description(settings: Settings, client: LLMClient) -> None:
    """Menu option 1: save the description and extract the project profile."""
    description = read_multiline_description()
    if not description:
        print("Nothing entered, so nothing was saved.")
        return

    description_path = profile_step.save_description(
        description, settings.output_path(profile_step.DESCRIPTION_FILENAME)
    )
    print()
    print(f"Saved description to {description_path}")

    print(f"Asking {describe_model(client, settings)} to extract the project profile...")
    extracted = profile_step.extract_profile(description, client)

    profile_path = settings.output_path(profile_step.PROFILE_FILENAME)
    json_utils.save_json(extracted, profile_path)
    print(f"Saved profile to {profile_path}")

    reporting.print_profile(extracted)
    print()
    print("Next: option 2 runs the cost analysis for this profile.")


def step_run_analysis(settings: Settings, client: LLMClient) -> None:
    """Menu option 2: generate billing, then the cost optimization report."""
    project_profile = profile_step.load_profile(settings.output_path(profile_step.PROFILE_FILENAME))

    print()
    print(f"Generating synthetic billing data with {describe_model(client, settings)}...")
    records = billing.generate_billing(project_profile, client)
    billing_path = billing.save_billing(records, settings.output_path(billing.BILLING_FILENAME))
    total = sum(float(record["cost_inr"]) for record in records)
    print(f"Saved {len(records)} billing records to {billing_path} (total {reporting.format_inr(total)})")

    print()
    print("Analysing costs and writing recommendations...")
    report = analysis.build_report(project_profile, records, client)
    report_path = analysis.save_report(report, settings.output_path(analysis.REPORT_FILENAME))
    print(f"Saved report to {report_path}")

    reporting.print_cost_summary(report)
    reporting.print_summary(report)
    print()
    print("Next: option 3 shows the recommendations, option 4 exports the report.")


def step_view_recommendations(settings: Settings) -> None:
    """Menu option 3: print the recommendations from the saved report."""
    report = analysis.load_report(settings.output_path(analysis.REPORT_FILENAME))
    reporting.print_recommendations(report)
    reporting.print_summary(report)


def step_export(settings: Settings) -> None:
    """Menu option 4: write the HTML report next to the JSON files."""
    report = analysis.load_report(settings.output_path(analysis.REPORT_FILENAME))
    html_path = export_html(report, settings.output_path(HTML_FILENAME))

    reporting.rule("Exported")
    print(f"HTML report : {html_path}")
    print(f"JSON report : {settings.output_path(analysis.REPORT_FILENAME)}")
    print(f"Billing data: {settings.output_path(billing.BILLING_FILENAME)}")
    print(f"Profile     : {settings.output_path(profile_step.PROFILE_FILENAME)}")
    print()
    print("Open the HTML file in any browser to read or print the report.")


def describe_model(client: LLMClient, settings: Settings) -> str:
    """Human-readable name for whichever client is in use."""
    if isinstance(client, MockClient):
        return f"the offline mock provider (scenario: {client.scenario})"
    return settings.model


def run_menu(settings: Settings, client: LLMClient) -> None:
    """The interactive loop."""
    print("=" * 78)
    print("  AI-Powered Cloud Cost Optimizer")
    print(f"  Model: {describe_model(client, settings)}")
    print(f"  Output folder: {settings.output_dir}")
    print("=" * 78)

    while True:
        print(MENU)
        try:
            choice = input("Choose an option (1-5): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        try:
            if choice == "1":
                step_new_description(settings, client)
            elif choice == "2":
                step_run_analysis(settings, client)
            elif choice == "3":
                step_view_recommendations(settings)
            elif choice == "4":
                step_export(settings)
            elif choice == "5":
                print("Bye.")
                return
            else:
                print("Please enter a number from 1 to 5.")
        except FileNotFoundError as error:
            print(f"Missing file: {error}")
        except LLMError as error:
            print(f"LLM error: {error}")
        except KeyboardInterrupt:
            print()
            return


def run_batch(settings: Settings, client: LLMClient, description_file: Path) -> None:
    """Run all four steps without the menu, for a description already in a file."""
    description = description_file.read_text(encoding="utf-8").strip()
    if not description:
        raise SystemExit(f"{description_file} is empty.")

    description_path = profile_step.save_description(
        description, settings.output_path(profile_step.DESCRIPTION_FILENAME)
    )
    print(f"1/4 Saved description to {description_path}")

    extracted = profile_step.extract_profile(description, client)
    json_utils.save_json(extracted, settings.output_path(profile_step.PROFILE_FILENAME))
    print(f"2/4 Extracted profile: {extracted['name']}")

    records = billing.generate_billing(extracted, client)
    billing.save_billing(records, settings.output_path(billing.BILLING_FILENAME))
    print(f"3/4 Generated {len(records)} billing records")

    report = analysis.build_report(extracted, records, client)
    analysis.save_report(report, settings.output_path(analysis.REPORT_FILENAME))
    print(f"4/4 Wrote report with {len(report['recommendations'])} recommendations")

    reporting.print_profile(extracted)
    reporting.print_cost_summary(report)
    reporting.print_summary(report)
    reporting.print_recommendations(report, detailed=False)

    html_path = export_html(report, settings.output_path(HTML_FILENAME))
    print(f"HTML report: {html_path}")


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Command line options. All of them are optional."""
    parser = argparse.ArgumentParser(
        description="Turn a project description into a cloud cost optimization report."
    )
    parser.add_argument(
        "--list-models",
        action="store_true",
        help="Print the model ids this API key can use, then exit.",
    )
    parser.add_argument(
        "--provider",
        choices=["huggingface", "mock"],
        default="huggingface",
        help="Where to send LLM requests. 'mock' replays saved responses offline.",
    )
    parser.add_argument(
        "--mock-scenario",
        choices=["food_delivery", "ecommerce"],
        default="food_delivery",
        help="Which saved response set the mock provider uses.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Folder for the generated files (default: output/ or OUTPUT_DIR from .env).",
    )
    parser.add_argument(
        "--description-file",
        type=Path,
        default=None,
        help="Run the whole pipeline on this file instead of showing the menu.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = parse_args(argv if argv is not None else sys.argv[1:])

    settings = Settings.from_env()
    if args.output_dir is not None:
        settings.output_dir = args.output_dir.expanduser().resolve()

    if args.list_models:
        list_models(settings)
        return 0

    client = build_client(settings, args.provider, args.mock_scenario)

    try:
        if args.description_file is not None:
            description_file = args.description_file
            if not description_file.is_absolute() and not description_file.exists():
                description_file = PROJECT_ROOT / description_file
            run_batch(settings, client, description_file)
            return 0
        run_menu(settings, client)
        return 0
    except LLMError as error:
        print()
        print(f"Stopped: {error}")
        return 1
    except FileNotFoundError as error:
        print()
        print(f"Stopped: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
