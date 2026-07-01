"""
Security-critical config tests:
- NICHE_LOCK_PASSWORD must never be the old published default "7222"
- NICHE_LOCK_PASSWORD must be generated (non-trivial length) when env var absent
- strip_fences utility correctness (used on all LLM outputs)
"""
import os
import pytest


def _reset_config():
    import importlib
    import backend.config as cfg
    importlib.reload(cfg)
    return cfg


def test_password_is_not_hardcoded_default():
    os.environ.pop("NICHE_LOCK_PASSWORD", None)
    cfg = _reset_config()
    assert cfg.NICHE_LOCK_PASSWORD != "7222", (
        "CRITICAL: NICHE_LOCK_PASSWORD must not use the old '7222' default"
    )


def test_password_is_sufficiently_long():
    os.environ.pop("NICHE_LOCK_PASSWORD", None)
    cfg = _reset_config()
    assert len(cfg.NICHE_LOCK_PASSWORD) >= 16, (
        "Auto-generated NICHE_LOCK_PASSWORD must be at least 16 characters"
    )


def test_env_var_override_respected():
    os.environ["NICHE_LOCK_PASSWORD"] = "custom-test-password-xyz"
    cfg = _reset_config()
    assert cfg.NICHE_LOCK_PASSWORD == "custom-test-password-xyz"
    os.environ.pop("NICHE_LOCK_PASSWORD")


def test_strip_fences_json():
    from backend.utils import strip_fences
    assert strip_fences("```json\n{\"key\": 1}\n```") == '{"key": 1}'


def test_strip_fences_plain():
    from backend.utils import strip_fences
    assert strip_fences("```\nhello\n```") == "hello"


def test_strip_fences_no_fence():
    from backend.utils import strip_fences
    assert strip_fences('{"a":1}') == '{"a":1}'


def test_strip_fences_truncated_llm():
    from backend.utils import strip_fences
    # LLM truncated before closing fence
    assert strip_fences("```json\n{\"x\": 2}") == '{"x": 2}'
