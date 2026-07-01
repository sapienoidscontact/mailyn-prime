"""
Fact-checker structural validation tests — verifies the _validate() function
and the JSON schema contract without calling a live LLM.
"""
import pytest
from backend.modules.content.fact_checker import _validate


def _good_result(**overrides):
    base = {
        "verdict": "VERIFIED",
        "gates_passed": [1, 2, 3, 4, 5],
        "gates_failed": [],
        "issues_found": [],
        "verified_script": "Magandang umaga! Ito ang balita ngayon sa Palawan.",
        "revision_count": 0,
    }
    base.update(overrides)
    return base


def test_valid_verified_passes():
    assert _validate(_good_result()) is True


def test_valid_needs_revision_passes():
    result = _good_result(
        verdict="NEEDS_REVISION",
        gates_failed=[2],
        issues_found=[{"gate": 2, "original_text": "x", "reason": "y", "revised_text": "z"}],
    )
    assert _validate(result) is True


def test_missing_verdict_fails():
    r = _good_result()
    del r["verdict"]
    assert _validate(r) is False


def test_invalid_verdict_fails():
    assert _validate(_good_result(verdict="ACCEPTED")) is False


def test_empty_verified_script_fails():
    assert _validate(_good_result(verified_script="")) is False
    assert _validate(_good_result(verified_script="   ")) is False


def test_wrong_type_gates_fails():
    assert _validate(_good_result(gates_passed="1,2,3")) is False
    assert _validate(_good_result(issues_found=None)) is False


def test_missing_issues_found_fails():
    r = _good_result()
    del r["issues_found"]
    assert _validate(r) is False
