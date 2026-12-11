"""Regression tests for nested boolean workflow condition trees."""

from __future__ import annotations

from app.modules.workflow.service_router import evaluate_condition


def test_evaluate_condition_nested_all_any() -> None:
    rule = {
        "all": [
            {"field": "amount", "op": "gte", "value": 1000},
            {
                "any": [
                    {"field": "department", "op": "eq", "value": "OPS"},
                    {"field": "department", "op": "eq", "value": "FIN"},
                ]
            },
        ]
    }
    assert evaluate_condition(rule, {"amount": 1500, "department": "FIN"}) is True
    assert evaluate_condition(rule, {"amount": 900, "department": "FIN"}) is False
    assert evaluate_condition(rule, {"amount": 1500, "department": "HR"}) is False
