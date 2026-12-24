"""JSON Schemas for the three artefacts the LLM produces.

Every LLM reply is validated against one of these before the tool uses it, so
a bad answer fails loudly instead of quietly corrupting the report.
"""

from __future__ import annotations

PROFILE_SCHEMA = {
    "type": "object",
    "required": [
        "name",
        "budget_inr_per_month",
        "description",
        "tech_stack",
        "non_functional_requirements",
    ],
    "properties": {
        "name": {"type": "string", "minLength": 1},
        "budget_inr_per_month": {"type": "number", "exclusiveMinimum": 0},
        "description": {"type": "string", "minLength": 1},
        "tech_stack": {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": {"type": "string"},
        },
        "non_functional_requirements": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
}

BILLING_CATEGORIES = ["compute", "database", "storage", "networking", "monitoring", "other"]

BILLING_SCHEMA = {
    "type": "array",
    "minItems": 12,
    "maxItems": 20,
    "items": {
        "type": "object",
        "required": [
            "month",
            "service",
            "category",
            "resource_id",
            "region",
            "usage_type",
            "usage_quantity",
            "unit",
            "cost_inr",
            "desc",
        ],
        "properties": {
            "month": {"type": "string", "pattern": r"^\d{4}-\d{2}$"},
            "service": {"type": "string", "minLength": 1},
            "category": {"type": "string", "enum": BILLING_CATEGORIES},
            "resource_id": {"type": "string", "minLength": 1},
            "region": {"type": "string", "minLength": 1},
            "usage_type": {"type": "string", "minLength": 1},
            "usage_quantity": {"type": "number", "exclusiveMinimum": 0},
            "unit": {"type": "string", "minLength": 1},
            "cost_inr": {"type": "number", "exclusiveMinimum": 0},
            "desc": {"type": "string", "minLength": 1},
        },
    },
}

RECOMMENDATION_TYPES = [
    "right_sizing",
    "reserved_instances",
    "savings_plan",
    "free_tier",
    "open_source",
    "alternative_provider",
    "optimization",
    "storage_tiering",
    "architecture_change",
    "license_optimization",
]

ANALYSIS_SCHEMA = {
    "type": "object",
    "required": ["project_name", "analysis", "recommendations", "summary"],
    "properties": {
        "project_name": {"type": "string", "minLength": 1},
        "analysis": {
            "type": "object",
            "required": [
                "total_monthly_cost",
                "budget",
                "budget_variance",
                "service_costs",
                "high_cost_services",
                "is_over_budget",
            ],
            "properties": {
                "total_monthly_cost": {"type": "number", "minimum": 0},
                "budget": {"type": "number", "exclusiveMinimum": 0},
                "budget_variance": {"type": "number"},
                "service_costs": {
                    "type": "object",
                    "minProperties": 1,
                    "additionalProperties": {"type": "number", "minimum": 0},
                },
                "high_cost_services": {
                    "type": "object",
                    "additionalProperties": {"type": "number", "minimum": 0},
                },
                "is_over_budget": {"type": "boolean"},
            },
        },
        "recommendations": {
            "type": "array",
            "minItems": 6,
            "maxItems": 10,
            "items": {
                "type": "object",
                "required": [
                    "title",
                    "service",
                    "current_cost",
                    "potential_savings",
                    "recommendation_type",
                    "description",
                    "implementation_effort",
                    "risk_level",
                    "steps",
                    "cloud_providers",
                ],
                "properties": {
                    "title": {"type": "string", "minLength": 1},
                    "service": {"type": "string", "minLength": 1},
                    "current_cost": {"type": "number", "minimum": 0},
                    "potential_savings": {"type": "number", "minimum": 0},
                    "recommendation_type": {"type": "string", "enum": RECOMMENDATION_TYPES},
                    "description": {"type": "string", "minLength": 1},
                    "implementation_effort": {"type": "string", "enum": ["low", "medium", "high"]},
                    "risk_level": {"type": "string", "enum": ["low", "medium", "high"]},
                    "steps": {
                        "type": "array",
                        "minItems": 2,
                        "items": {"type": "string", "minLength": 1},
                    },
                    "cloud_providers": {
                        "type": "array",
                        "minItems": 1,
                        "items": {"type": "string", "minLength": 1},
                    },
                },
            },
        },
        "summary": {
            "type": "object",
            "required": [
                "total_potential_savings",
                "savings_percentage",
                "recommendations_count",
                "high_impact_recommendations",
            ],
            "properties": {
                "total_potential_savings": {"type": "number", "minimum": 0},
                "savings_percentage": {"type": "number", "minimum": 0},
                "recommendations_count": {"type": "integer", "minimum": 0},
                "high_impact_recommendations": {"type": "integer", "minimum": 0},
            },
        },
    },
}

# The brief asks for the billing data to be spread across these areas.
REQUIRED_BILLING_CATEGORIES = ["compute", "database", "storage", "networking", "monitoring"]


def missing_billing_categories(records: list[dict]) -> list[str]:
    """Return the required categories that no billing record covers."""
    present = {str(record.get("category", "")).lower() for record in records}
    return [category for category in REQUIRED_BILLING_CATEGORIES if category not in present]
