"""Regression tests for workflow declarative scalar condition evaluation."""

from __future__ import annotations

from app.modules.workflow.service_router import evaluate_condition


def test_evaluate_condition_scalar_operators() -> None:
    assert evaluate_condition({}, {"amount": 100}) is True
    assert evaluate_condition({"field": "amount", "op": "gt", "value": 500}, {"amount": 750}) is True
    assert evaluate_condition({"field": "amount", "op": "gte", "value": 500}, {"amount": 500}) is True
    assert evaluate_condition({"field": "amount", "op": "lt", "value": 500}, {"amount": 499}) is True
    assert evaluate_condition({"field": "amount", "op": "lte", "value": 500}, {"amount": 500}) is True
    assert evaluate_condition({"field": "status", "op": "eq", "value": "OPEN"}, {"status": "OPEN"}) is True
    assert evaluate_condition({"field": "tier", "op": "in", "value": ["GOLD", "PLATINUM"]}, {"tier": "GOLD"}) is True
    assert evaluate_condition({"field": "missing", "op": "eq", "value": "X"}, {}) is False
