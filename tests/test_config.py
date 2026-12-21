import pytest

from sec_qa.config import load_config, require_env


def test_baseline_config_loads():
    llm = load_config().llm
    assert llm.answer_model and llm.dev_model and llm.judge_model
    assert llm.temperature == 0.0


def test_missing_env_var_is_a_clear_error(monkeypatch):
    monkeypatch.delenv("SEC_QA_NOT_SET", raising=False)
    with pytest.raises(RuntimeError, match="SEC_QA_NOT_SET"):
        require_env("SEC_QA_NOT_SET")
