from pathlib import Path
import importlib.util
import pytest

if importlib.util.find_spec("yaml") is None:
    pytest.skip("PyYAML not installed", allow_module_level=True)

from app.normalizer.rules_loader import RulesLoader


def test_sync_fail_keeps_local_rules(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "rules").mkdir(parents=True)
    rule_path = repo / "rules" / "rulebook.yaml"
    rule_path.write_text("version: 'v-local'\nfields: []\n", encoding="utf-8")

    loader = RulesLoader("https://invalid/repo.git", str(repo))

    def raise_error(*args, **kwargs):
        raise Exception("pull failed")

    monkeypatch.setattr("subprocess.run", raise_error)
    ok, _ = loader.sync()
    assert not ok
    loaded = loader.load_rulebook()
    assert loaded["version"] == "v-local"
