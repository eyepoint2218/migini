from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import yaml


DEFAULT_RULE_PATH = "rules/rulebook.yaml"
DEFAULT_ALIAS_PATH = "rules/column_aliases.yaml"


class RulesLoader:
    def __init__(self, repo_url: str, clone_path: str):
        self.repo_url = repo_url.strip()
        self.clone_path = Path(clone_path)

    @property
    def rulebook_file(self) -> Path:
        return self.clone_path / DEFAULT_RULE_PATH

    @property
    def alias_file(self) -> Path:
        return self.clone_path / DEFAULT_ALIAS_PATH

    def sync(self) -> tuple[bool, str]:
        try:
            if not self.clone_path.exists() or not (self.clone_path / ".git").exists():
                if not self.repo_url:
                    return False, "repo URL이 비어 있습니다."
                subprocess.run(["git", "clone", self.repo_url, str(self.clone_path)], check=True, capture_output=True, text=True)
                return True, "clone 성공"
            subprocess.run(["git", "-C", str(self.clone_path), "pull", "--ff-only"], check=True, capture_output=True, text=True)
            return True, "pull 성공"
        except FileNotFoundError:
            return False, "git CLI를 찾을 수 없습니다. 기존 로컬 룰을 유지합니다."
        except subprocess.CalledProcessError as exc:
            return False, f"git 동기화 실패: {exc.stderr.strip() or exc.stdout.strip()} (기존 로컬 룰 유지)"
        except Exception as exc:
            return False, f"git 동기화 실패: {exc} (기존 로컬 룰 유지)"

    def load_rulebook(self) -> dict[str, Any]:
        if not self.rulebook_file.exists():
            raise FileNotFoundError(f"rulebook 파일이 없습니다: {self.rulebook_file}")
        return yaml.safe_load(self.rulebook_file.read_text(encoding="utf-8")) or {}

    def load_aliases(self) -> dict[str, list[str]]:
        if not self.alias_file.exists():
            return {}
        return yaml.safe_load(self.alias_file.read_text(encoding="utf-8")) or {}
