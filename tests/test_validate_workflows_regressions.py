"""Regression tests for scripts/validate_workflows.py (PR #398 review findings)."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("yaml")

_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "validate_workflows.py"
_spec = importlib.util.spec_from_file_location("validate_workflows", _SCRIPT)
validate_workflows = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validate_workflows)


def _repo_with_workflow(tmp_path: Path, body: str) -> Path:
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "wf.yml").write_text(body)
    return tmp_path


def test_non_dict_jobs_does_not_crash(tmp_path):
    repo = _repo_with_workflow(tmp_path, "name: t\non: push\njobs: []\n")
    validator = validate_workflows.WorkflowValidator(repo)

    assert validator.validate_all() is False
    assert any("jobs" in error for error in validator.errors)


def test_security_only_skips_structure_checks(tmp_path):
    repo = _repo_with_workflow(
        tmp_path, "name: t\non: push\njobs:\n  build:\n    steps: []\n"
    )
    validator = validate_workflows.WorkflowValidator(repo, security_only=True)
    validator.validate_all()

    assert not any("runs-on" in error for error in validator.errors)


def test_full_run_still_reports_structure_errors(tmp_path):
    repo = _repo_with_workflow(
        tmp_path, "name: t\non: push\njobs:\n  build:\n    steps: []\n"
    )
    validator = validate_workflows.WorkflowValidator(repo)
    validator.validate_all()

    assert any("runs-on" in error for error in validator.errors)
