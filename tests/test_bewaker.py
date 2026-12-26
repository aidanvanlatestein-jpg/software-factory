"""Tests voor de bewaker-hook. Draai met: python3 -m unittest discover -s tests"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "plugins" / "wijn-agent-team" / "hooks" / "bewaker.py"

PROJECT_MD = """# Teaminstellingen

## Controles
```bash
git status --short
```

## Beschermde paden
- `photos/*`
- `.github/workflows/productie.yml`
"""


class Basis(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.project = root / "wine-next"
        self.wine = root / "wine"
        (self.project / ".claude" / "team").mkdir(parents=True)
        self.wine.mkdir()
        (self.project / ".claude" / "team" / "project.md").write_text(PROJECT_MD, encoding="utf-8")
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "noreply@voorbeeld.nl")
        self.git("config", "user.name", "test")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "begin")
        self.git("checkout", "-q", "-b", "team/onderwerp")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def git(self, *args: str) -> None:
        subprocess.run(["git", *args], cwd=self.project, check=True, capture_output=True)

    def hook(self, tool: str, invoer: dict, agent: str | None = None) -> subprocess.CompletedProcess:
        data = {"tool_name": tool, "tool_input": invoer, "cwd": str(self.project)}
        if agent:
            data["agent_type"] = f"wijn-agent-team:{agent}"
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.project))
        return subprocess.run(
            ["python3", str(HOOK)], input=json.dumps(data), text=True, capture_output=True, env=env, cwd=self.project, check=False
        )

    def bash(self, commando: str, agent: str | None = None) -> subprocess.CompletedProcess:
        return self.hook("Bash", {"command": commando}, agent)

    def geweigerd(self, r: subprocess.CompletedProcess) -> None:
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("Geweigerd", r.stderr)

    def toegestaan(self, r: subprocess.CompletedProcess) -> None:
        self.assertEqual(r.returncode, 0, r.stderr)


class TestBash(Basis):
    def test_cdk_uitrollen_geweigerd(self) -> None:
        for c in ("npx cdk deploy --all", "cd infra && npx aws-cdk@2.1 deploy X", "cdk bootstrap", "cdk destroy WijnclubNext-Test"):
            self.geweigerd(self.bash(c))

    def test_cdk_synth_mag(self) -> None:
        self.toegestaan(self.bash("cd infra && npx cdk synth"))

    def test_push_naar_main_geweigerd(self) -> None:
        for c in ("git push origin main", "git push origin HEAD:main", "git push -u origin team/x:refs/heads/main"):
            self.geweigerd(self.bash(c))

    def test_push_eigen_branch_mag(self) -> None:
        self.toegestaan(self.bash("git push -u origin team/main-scherm"))

    def test_kale_push_op_main_geweigerd(self) -> None:
        self.git("checkout", "-q", "main")
        self.geweigerd(self.bash("git push"))

    def test_force_push_geweigerd(self) -> None:
        for c in ("git push --force origin team/x", "git push -f", "git push origin +team/x", "git push --force-with-lease"):
            self.geweigerd(self.bash(c))

    def test_tags_geweigerd(self) -> None:
        for c in ("git tag v1.0.0", "git tag -a v2 -m x", "git push origin v1.0.0", "git push --tags", "gh release create v1"):
            self.geweigerd(self.bash(c))

    def test_tags_lezen_mag(self) -> None:
        self.toegestaan(self.bash("git tag --list 'v*'"))

    def test_merge_geweigerd(self) -> None:
        self.geweigerd(self.bash("gh pr merge 12 --auto --squash"))

    def test_weggooien_geweigerd(self) -> None:
        self.geweigerd(self.bash("git reset --hard origin/main"))
        self.geweigerd(self.bash("git clean -fdx"))


class TestWine(Basis):
    def test_lezen_in_wine_mag(self) -> None:
        for c in (
            "cat ../wine/docs/beveiliging.md",
            "grep -rn bieding ../wine/docs 2>/dev/null",
            "git -C ../wine log --oneline -5",
            "cd ../wine && git status",
            "cp ../wine/tests/gedeeld/regels.json tests/gedeeld/",
            "cat ../wine/contract/x.json > tests/fixtures/x.json",
        ):
            self.toegestaan(self.bash(c))

    def test_schrijven_in_wine_geweigerd(self) -> None:
        for c in (
            "rm -rf ../wine/app",
            "echo x > ../wine/notitie.md",
            "cp plan.md ../wine/docs/",
            "sed -i s/a/b/ ../wine/README.md",
            "cd ../wine && git commit -am x",
            "git -C ../wine checkout -b test",
            "cd ../wine && npm install",
            f"touch {self.wine}/x",
        ):
            self.geweigerd(self.bash(c))

    def test_bestand_in_wine_geweigerd(self) -> None:
        self.geweigerd(self.hook("Write", {"file_path": str(self.wine / "x.md"), "content": "x"}))
        self.geweigerd(self.hook("Edit", {"file_path": "../wine/README.md"}))


class TestBestanden(Basis):
    def test_project_md_en_settings_geweigerd(self) -> None:
        for p in (".claude/team/project.md", ".claude/settings.json", ".claude/settings.local.json"):
            self.geweigerd(self.hook("Edit", {"file_path": str(self.project / p)}))

    def test_beschermde_paden_uit_project_md(self) -> None:
        self.geweigerd(self.hook("Write", {"file_path": str(self.project / "photos" / "a.jpg")}))
        self.geweigerd(self.hook("Write", {"file_path": ".github/workflows/productie.yml"}))
        self.toegestaan(self.hook("Write", {"file_path": ".github/workflows/controles.yml"}))

    def test_memory_en_code_mag(self) -> None:
        self.toegestaan(self.hook("Edit", {"file_path": str(self.project / ".claude" / "team" / "MEMORY.md")}))
        self.toegestaan(self.hook("Write", {"file_path": str(self.project / "src" / "domein" / "bod.ts")}))

    def test_buiten_project_geweigerd(self) -> None:
        self.geweigerd(self.hook("Write", {"file_path": "/etc/hosts"}))

    def test_planner_en_tester_alleen_in_runmap(self) -> None:
        for agent in ("planner", "tester"):
            self.geweigerd(self.hook("Write", {"file_path": "src/x.ts"}, agent))
            self.toegestaan(self.hook("Write", {"file_path": ".team/20261226-bieden/plan.md"}, agent))

    def test_bouwer_mag_code(self) -> None:
        self.toegestaan(self.hook("Write", {"file_path": "src/x.ts"}, "bouwer"))


class TestAlleenLezen(Basis):
    def test_reviewer_en_security_schrijven_niet(self) -> None:
        for agent in ("reviewer", "security"):
            self.geweigerd(self.hook("Write", {"file_path": ".team/x/review.md"}, agent))
            for c in ("git commit -m x", "git checkout main", "npm install", "echo x > a.txt", "rm a.txt", "find . -delete", "npm audit fix"):
                self.geweigerd(self.bash(c, agent))

    def test_reviewer_en_security_lezen_wel(self) -> None:
        for agent in ("reviewer", "security"):
            for c in (
                "git diff main...HEAD",
                "git status --short",
                "git log --oneline -10 | head",
                "grep -rn lidId src 2>/dev/null",
                "npm audit --omit=dev",
                "semgrep --config auto --error src",
                "cat ../wine/docs/beveiliging.md",
            ):
                self.toegestaan(self.bash(c, agent))


class TestCommit(Basis):
    def commit_met(self, inhoud: str) -> subprocess.CompletedProcess:
        (self.project / "src").mkdir(exist_ok=True)
        (self.project / "src" / "x.ts").write_text(inhoud, encoding="utf-8")
        self.git("add", ".")
        return self.bash("git commit -m 'feature'")

    def test_schone_commit_mag(self) -> None:
        self.toegestaan(self.commit_met("export const lid = 'lid-1';\nconst mail = 'lid-1@voorbeeld.nl';\n"))

    def test_geheimen_geweigerd(self) -> None:
        for inhoud in (
            "const k = 'AKIAABCDEFGHIJKLMNOP';",
            "const mollie = 'live_abcdefghijklmnopqrstuvwxyz123456';",
            "-----BEGIN RSA PRIVATE KEY-----",
            "const apiKey = 'zz9-geheime-waarde-1234';",
        ):
            with self.subTest(inhoud=inhoud):
                self.geweigerd(self.commit_met(inhoud))

    def test_persoonsgegevens_geweigerd(self) -> None:
        for inhoud in ("tel: 06-12345678", "tel: +31 6 12 34 56 78", "mail: jan.jansen@gmail.com"):
            with self.subTest(inhoud=inhoud):
                self.geweigerd(self.commit_met(inhoud))

    def test_nieuw_bestand_dat_nog_niet_gestaged_is(self) -> None:
        (self.project / "notitie.md").write_text("bel 0612345678", encoding="utf-8")
        self.geweigerd(self.bash("git add -A && git commit -m x"))


if __name__ == "__main__":
    unittest.main()
