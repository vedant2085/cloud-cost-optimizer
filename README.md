# AI-Powered Cloud Cost Optimizer (LLM-Driven)

A menu-driven Python tool that takes a plain-English description of a project,
works out what it would cost to run in the cloud, and writes a set of
multi-cloud cost optimization recommendations.

Everything that needs judgement is done by a large language model: turning the
description into a structured profile, inventing a realistic bill, and writing
the recommendations. Everything that is arithmetic is done in Python, so the
numbers in the report always add up.

```
description (free text)
        |
        v
project_profile.json      <- LLM: extract name, budget, tech stack
        |
        v
mock_billing.json         <- LLM: 12-20 synthetic billing records
        |
        v
cost_optimization_report.json   <- LLM writes recommendations,
                                   Python calculates totals and variance
        |
        v
cost_optimization_report.html   <- export for reading or printing
```

---

## Quick start

Five commands, from nothing to a finished report.

```bash
git clone https://github.com/vedant2085/cloud-cost-optimizer.git
cd cloud-cost-optimizer
pip install -r requirements.txt
cp .env.example .env          # Windows: copy .env.example .env
# open .env and paste your API key (section 3)
python cost_optimizer.py
```

No clone needed if you only want to see the output: both example runs are
committed under [`samples/`](samples), all four files each.

## How to use it

Start the tool:

```bash
python cost_optimizer.py
```

It shows a menu and stays in it until you pick 5:

```
1. Enter a new project description
2. Run Complete Cost Analysis
3. View Recommendations
4. Export Report
5. Exit
```

**Step 1 - describe the project.** Choose `1`, then type or paste a plain
description. Mention what the app does, the stack, and the monthly budget in
INR. Type `END` on a line by itself when you are done. The tool saves the text
as `project_description.txt`, sends it to the model, and prints the extracted
profile so you can check the budget and stack before going further.

```
We are building a food delivery app for about 10,000 users a month.
Budget is 50000 INR per month. Tech stack: Node.js backend, PostgreSQL
database, object storage for images, monitoring, and basic analytics.
Non-functional requirements: scalability, cost efficiency, uptime monitoring.
END
```

**Step 2 - run the analysis.** Choose `2`. It generates the synthetic bill,
compares it to the budget, and prints a cost summary: total, budget, variance,
cost per service with share percentages, and the savings available.

**Step 3 - read the recommendations.** Choose `3` for the numbered list: what
to change, what it costs now, what it would save, the effort and the risk.

**Step 4 - export.** Choose `4`. It writes `cost_optimization_report.html`
next to the JSON files and prints the path. Open it in any browser to read or
print to PDF; it is one self-contained file with no external CSS or scripts.

**Step 5 - exit.** Choose `5`.

Everything lands in `output/`:

| File | What it is |
| --- | --- |
| `project_description.txt` | What you typed, saved verbatim |
| `project_profile.json` | The structured profile the model extracted |
| `mock_billing.json` | The 12-20 synthetic billing records |
| `cost_optimization_report.json` | Totals, per-service costs, recommendations |
| `cost_optimization_report.html` | The same report as a page you can print |

Run it again and each step overwrites its own file. Nothing else is touched,
so you can re-run step 2 alone after editing the profile by hand.

---

## 1. What is in the box

| File | What it does |
| --- | --- |
| `cost_optimizer.py` | The command line tool. Shows the menu and calls the pipeline steps. |
| `optimizer/config.py` | Reads settings from `.env` (token, model, output folder). |
| `optimizer/llm_client.py` | Talks to the Hugging Face API. Handles retries, errors, and the offline mock provider. |
| `optimizer/prompts.py` | The three prompts, one per pipeline step. |
| `optimizer/schemas.py` | JSON Schemas for the profile, the billing records and the report. |
| `optimizer/json_utils.py` | Pulls JSON out of a model reply, validates it, reads and writes files. |
| `optimizer/profile.py` | Step 1: description -> `project_profile.json`. |
| `optimizer/billing.py` | Step 2: profile -> `mock_billing.json`. |
| `optimizer/costs.py` | All the cost arithmetic: totals, per-service costs, variance, savings. |
| `optimizer/analysis.py` | Step 3: profile + billing -> `cost_optimization_report.json`. |
| `optimizer/reporting.py` | Prints profiles, cost tables and recommendations in the console. |
| `optimizer/html_export.py` | Step 4: writes the standalone HTML report. |
| `optimizer/fixtures/` | Canned model replies used by the offline mock provider. |
| `samples/` | Two complete runs (input and all four output files). |
| `tests/test_pipeline.py` | 18 tests: parsing, schemas, arithmetic, retries, full pipeline. |

---

## 2. Requirements

- Python 3.10 or newer
- A free Hugging Face account and an access token
- Internet access for the LLM calls (the tool itself needs nothing else)

---

## 3. Setup

### 3.1 Get an API key (Hugging Face or Gemini)

The brief asks for the Hugging Face Inference API **or equivalent**, so either
provider works. Both speak the same OpenAI-compatible protocol, so switching is
two lines in `.env` - no code changes.

**Hugging Face** (the default):

1. Create a free account at <https://huggingface.co/join>.
2. Go to <https://huggingface.co/settings/tokens> and create a **fine-grained**
   token.
3. Tick the permission **"Make calls to Inference Providers"**.
4. Copy the token (it starts with `hf_`). You will not see it again.

The Inference Providers API has a free monthly credit allowance, which is more
than enough for this project.

**Google Gemini** (free tier): create a key at
<https://aistudio.google.com/apikey>. Then in `.env` swap the endpoint and the
model id:

```
LLM_API_KEY=your_gemini_key
LLM_API_URL=https://generativelanguage.googleapis.com/v1beta/openai/chat/completions
LLM_MODEL=<a Gemini model id from the list below>
```

Do not guess the model id. Run `python cost_optimizer.py --list-models` and it
prints every id your key can use; copy one into `LLM_MODEL`.

### 3.2 Install

Windows (PowerShell or cmd):

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 3.3 Add your key

Open `.env` and paste your key:

```
LLM_API_KEY=hf_your_real_token_here
LLM_API_URL=https://router.huggingface.co/v1/chat/completions
LLM_MODEL=meta-llama/Llama-3.1-8B-Instruct
```

`.env` is listed in `.gitignore`, so the key is never committed. The older
`HF_TOKEN`, `HF_API_URL` and `HF_MODEL` names still work if you already have a
`.env` using them.

`LLM_MODEL` can be any chat model served by your provider. If a model has
no provider, the API returns 404 - open the model page on huggingface.co and
check its **Inference Providers** tab. Other models that work well for JSON:
`meta-llama/Llama-3.3-70B-Instruct`, `Qwen/Qwen3-32B`.

---

## 4. Running it

```bat
python cost_optimizer.py
```

```
==============================================================================
  AI-Powered Cloud Cost Optimizer
  Model: meta-llama/Llama-3.1-8B-Instruct
  Output folder: ...\output
==============================================================================

1. Enter a new project description
2. Run Complete Cost Analysis
3. View Recommendations
4. Export Report
5. Exit

Choose an option (1-5):
```

**Option 1** asks for the description. Type or paste it, then type `END` on a
line by itself. It is saved as `project_description.txt` and the LLM extracts
`project_profile.json`.

**Option 2** generates `mock_billing.json`, then analyses it and writes
`cost_optimization_report.json`. It always regenerates both files, so running it
again after a new description never mixes old data with new.

**Option 3** prints the recommendations from the saved report.

**Option 4** writes `cost_optimization_report.html` and prints the paths of all
the files.

### 4.1 Running without the menu

Useful for trying it out quickly, and for generating the sample files:

```bash
python cost_optimizer.py --description-file samples/food-delivery/project_description.txt --output-dir samples/food-delivery
```

### 4.2 Running without an API key

`--provider mock` replays saved model replies from `optimizer/fixtures`, so the
whole pipeline can be run and tested offline:

```bash
python cost_optimizer.py --provider mock --mock-scenario ecommerce --description-file samples/ecommerce/project_description.txt --output-dir /tmp/demo
```

This is a test double, not a feature: it ignores your description and returns a
fixed answer. The real pipeline always calls the LLM.

---

## 5. Example output

From `samples/food-delivery`, a 10,000-user food delivery app with a
50,000 INR monthly budget:

```
Cost summary
------------------------------------------------------------------------------
Project    : Food Delivery App
Total cost : INR 39,000 per month
Budget     : INR 50,000 per month
Variance   : INR 11,000 under budget

Service                                 Cost     Share
------------------------------------------------------------------------------
Compute                           INR 23,000     59.0%
Managed Database                   INR 8,500     21.8%
Object Storage                     INR 1,200      3.1%
Cache                              INR 1,200      3.1%
CDN                                  INR 900      2.3%
...

Savings potential
------------------------------------------------------------------------------
Recommendations        : 8
Total potential savings: INR 10,450 per month
Share of current bill  : 26.8%
High impact items      : 1
```

and a recommendation from `cost_optimization_report.json`:

```json
{
  "title": "Right-size the two application servers",
  "service": "Compute",
  "current_cost": 20000,
  "potential_savings": 4000,
  "recommendation_type": "right_sizing",
  "description": "Both app servers run at 4 vCPU for 10,000 monthly users...",
  "implementation_effort": "medium",
  "risk_level": "medium",
  "steps": [
    "Collect 30 days of CPU, memory and request-per-second metrics for vm-app-01 and vm-app-02",
    "..."
  ],
  "cloud_providers": ["AWS", "Azure", "GCP"]
}
```

`cost_optimization_report.html` renders the same data as a page you can open in
a browser, print, or email.

### 5.1 The sample files

| Folder | Project | Records | Total | Budget | Recommendations |
| --- | --- | --- | --- | --- | --- |
| `samples/food-delivery/` | Food Delivery App | 16 | INR 39,000 | INR 50,000 (under) | 8 |
| `samples/ecommerce/` | Ecommerce Market Analysis Tool | 14 | INR 4,000 | INR 3,000 (over) | 8 |

Each folder holds `project_description.txt`, `project_profile.json`,
`mock_billing.json`, `cost_optimization_report.json` and
`cost_optimization_report.html`.

**These were generated with `--provider mock`**, because no API key ships with
the repository. The files are real output of the code (the totals, per-service
costs, variance and summary are all calculated by `optimizer/costs.py` from the
records), but the wording of the profile, the bill and the recommendations came
from the saved fixtures rather than a live model. Run the tool with your own
`HF_TOKEN` to regenerate them from `meta-llama/Llama-3.1-8B-Instruct` and see
what a live model produces.

---

## 6. How each step works

### 6.1 Profile extraction (`optimizer/profile.py`)

The description is pasted into a prompt that also contains the JSON Schema the
answer must follow. The reply is parsed and validated. There is **no keyword
matching or regex fallback** - if the model does not return a valid profile
after the retry, the tool stops with an error instead of guessing.

Result: `project_profile.json` with `name`, `budget_inr_per_month`,
`description`, `tech_stack` and `non_functional_requirements`.

### 6.2 Billing generation (`optimizer/billing.py`)

The profile is sent to the model with instructions to produce 12-20 records for
one month, spread across compute, database, storage, networking and monitoring,
and to land near the stated budget. Each record has `month`, `service`,
`category`, `resource_id`, `region`, `usage_type`, `usage_quantity`, `unit`,
`cost_inr` and `desc`.

Service names are deliberately cloud-agnostic ("Compute", "Managed Database",
"Object Storage") so the same bill can be compared against AWS, Azure and GCP.
After validation, the tool checks that all five categories appear; if one is
missing it asks once more, naming the missing categories.

### 6.3 Analysis and recommendations (`optimizer/analysis.py`)

The model receives the profile, the full bill, and the totals Python has
already calculated. It writes 6-10 recommendations plus the narrative parts of
the report. Then `optimizer/costs.py` overwrites the `analysis` and `summary`
blocks with values computed from the billing records.

That split is on purpose: an LLM will happily produce a total that does not
equal the sum of its own service costs. A report that does not add up is worse
than no report, so the arithmetic is never left to the model.

### 6.4 CLI (`cost_optimizer.py`)

Each menu option is one function (`step_new_description`,
`step_run_analysis`, `step_view_recommendations`, `step_export`). Steps read
their inputs from the files on disk, so you can stop and start without losing
work, and you can inspect each artefact before moving on. Errors are caught per
menu action: a failed LLM call prints a readable message and returns you to the
menu instead of crashing.

---

## 7. Design decisions worth knowing

**Strict JSON, validated every time.** Every reply is parsed and then checked
against a JSON Schema (`jsonschema`). The schemas live in `optimizer/schemas.py`
and are also pasted into the prompt, so the model knows the exact field names.

**One retry with stricter instructions.** If the reply is not JSON, or does not
match the schema, the same request is sent again with the error appended and a
numbered list of formatting rules. A second failure raises
`LLMResponseError` with the reason and the first 300 characters of the bad
reply, so you can see what went wrong.

**JSON mode, with a fallback.** Requests ask for
`response_format: {"type": "json_object"}`. Some providers reject that field;
when the API answers 400 and mentions `response_format`, the request is retried
once without it. Set `LLM_JSON_MODE=off` in `.env` to skip the first attempt
entirely.

**Money is rounded, not reformatted.** `optimizer/costs.py` rounds to paise and
drops a trailing `.0`, so the JSON shows `39000` rather than `39000.0`. The
values stay numeric so they can still be summed.

**Windows-friendly.** No ANSI colours, no box-drawing characters, no
`curses`. `sys.stdout` is forced to UTF-8 at startup so redirected output does
not fail on a legacy code page, and all file reads and writes specify
`encoding="utf-8"`.

---

## 8. The JSON artefacts

### `project_profile.json`

| Field | Type | Meaning |
| --- | --- | --- |
| `name` | string | Project name |
| `budget_inr_per_month` | number | Monthly budget in INR |
| `description` | string | The description the model worked from |
| `tech_stack` | object | Layer -> technology, e.g. `{"backend": "Node.js"}` |
| `non_functional_requirements` | array of strings | Short phrases, may be empty |

### `mock_billing.json`

An array of 12-20 records: `month` (`YYYY-MM`), `service`, `category`
(`compute`, `database`, `storage`, `networking`, `monitoring`, `other`),
`resource_id`, `region`, `usage_type`, `usage_quantity`, `unit`, `cost_inr`,
`desc`.

### `cost_optimization_report.json`

| Field | Meaning |
| --- | --- |
| `project_name` | Copied from the profile |
| `analysis.total_monthly_cost` | Sum of every `cost_inr` |
| `analysis.budget` / `analysis.budget_variance` | Budget, and total minus budget (positive = over) |
| `analysis.service_costs` | Cost per service, largest first |
| `analysis.high_cost_services` | Services taking 15% or more of the bill |
| `analysis.is_over_budget` | True when the variance is positive |
| `recommendations[]` | 6-10 items: `title`, `service`, `current_cost`, `potential_savings`, `recommendation_type`, `description`, `implementation_effort`, `risk_level`, `steps`, `cloud_providers` |
| `summary.total_potential_savings` | Sum of the recommendations' savings |
| `summary.savings_percentage` | Savings as a share of the current bill |
| `summary.high_impact_recommendations` | Items saving 10% or more of the bill |

---

## 9. Bonus features (from section 2.3.2 of the brief)

- **Prompt retry with stricter instructions** - `LLMClient.generate_json`.
- **JSON Schema validation** - `optimizer/schemas.py`, enforced on every reply.
- **HTML report export** - `optimizer/html_export.py`, a single file with
  inline CSS and no external dependencies.
- **Multi-cloud billing** - billing records use cloud-agnostic service names,
  and every recommendation lists the providers it applies to (AWS, Azure, GCP,
  or an open-source option).

Not implemented: provider-specific billing formats (Azure/GCP price sheets).
The tool is deliberately cloud-agnostic instead.

---

## 10. Tests

```bash
python -m unittest discover -s tests -v
```

18 tests, no network needed. They cover:

- parsing JSON out of fenced replies, replies with chatter around the JSON, and
  replies that are not JSON at all
- every fixture against its schema, plus negative cases (too few records, too
  few recommendations)
- the arithmetic: service costs sum to the total, variance equals total minus
  budget, summary matches the recommendations
- the retry path: bad JSON, then a schema mismatch, then a model that never
  complies
- a full pipeline run with the mock provider, checking all four output files
  and the HTML

---

## 11. Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `No Hugging Face token found` | `.env` is missing or `HF_TOKEN` is empty. Copy `.env.example` to `.env`. |
| `Hugging Face rejected the token (HTTP 401/403)` | The token is wrong, expired, or lacks the **Make calls to Inference Providers** permission. Create a new fine-grained token. |
| `HTTP 404` | The model in `HF_MODEL` has no active inference provider. Pick another model. |
| `HTTP 429` | Free monthly credits used up, or too many requests. Wait, or switch to a smaller model. |
| `the model did not return valid ... JSON after 2 attempts` | Some small models struggle with long schemas. Try `meta-llama/Llama-3.3-70B-Instruct`, or raise `LLM_MAX_ATTEMPTS` in `.env`. |
| `This model/provider rejected JSON mode` | Harmless - the request is retried without `response_format`. Set `LLM_JSON_MODE=off` to silence it. |
| Request times out | Raise `LLM_TIMEOUT_SECONDS` in `.env`, or use a smaller model. |
| `ModuleNotFoundError: dotenv` | The virtual environment is not active, or `pip install -r requirements.txt` was not run. |

---

## 12. Limitations, stated honestly

- **The billing data is invented.** It is a plausible bill for the described
  project, not a quote from any provider. Recommendations are therefore
  illustrative: the percentages are sound, the rupee figures are not real prices.
- **Savings can overlap.** Right-sizing and a committed-use plan on the same
  servers both claim savings against the same cost. `total_potential_savings`
  is an upper bound, not a promise.
- **One month of data.** The brief asks for one bill, so there is no trend
  analysis. Comparing months would be the natural next step.
- **The model is the bottleneck for quality.** A small 8B model sometimes
  produces generic steps. A larger model gives noticeably better
  recommendations; the schema validation catches structure problems, not
  shallow thinking.

---

## 13. Tools Used

The brief asks that AI tools be cited here, so this section is deliberately
plain.

| Tool | What it was used for |
| --- | --- |
| _your AI coding assistant(s) - fill this in_ | _e.g. scaffolding modules, reviewing the JSON schemas, drafting this README_ |
| Hugging Face Inference Providers, `meta-llama/Llama-3.1-8B-Instruct` | The LLM this tool calls at runtime: profile extraction, synthetic billing, recommendations |

Replace the first row with the tools you actually used. Be specific and honest -
the brief requires the citation, and the reviewer may ask about any file in the
repository.

---

## 14. Submission checklist (brief section 2.7)

- [x] Modular, documented source code with docstrings on every module and function
- [ ] GitHub repository, public access enabled - **push it and paste the URL here**
- [x] Sample artefacts: `project_description.txt`, `project_profile.json`,
      `mock_billing.json`, `cost_optimization_report.json`
- [x] README with setup, examples and run steps
- [ ] Optional demo video (5 minutes or less)

---

## 15. Licence

Written for the OpenText pre-joining assignment. Use it however you like.
