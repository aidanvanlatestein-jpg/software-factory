#!/usr/bin/env python3
"""Bewaker van het agent-team: een PreToolUse-hook voor Claude Code.

Leest de aanroep van een tool als JSON op stdin. Bij een overtreding schrijft hij
de reden naar stderr en stopt met exitcode 2; Claude Code weigert de aanroep dan
en toont Claude de reden. Anders stopt hij met 0.

Dit is een vangrail, geen sandbox. Hij vangt de vergissingen die er toe doen,
niet een agent die zijn best doet om eromheen te werken.

Alleen de standaardbibliotheek, zodat de hook overal draait.
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

# --- Instellingen ----------------------------------------------------------

ALTIJD_BESCHERMD = (
    ".claude/team/project.md",
    ".claude/settings.json",
    ".claude/settings.local.json",
)

# Agents die alleen in de map van de run (.team/) mogen schrijven.
ALLEEN_RUNMAP = ("planner", "tester")
# Agents die niets mogen veranderen.
ALLEEN_LEZEN = ("reviewer", "security")

LEZENDE_COMMANDOS = {
    "ls", "cat", "head", "tail", "wc", "grep", "rg", "find", "file", "stat",
    "diff", "pwd", "echo", "sort", "uniq", "cut", "tr", "jq", "tree",
    "semgrep", "gitleaks", "trufflehog", "pip-audit", "true",
}
LEZENDE_GIT = {
    "diff", "log", "show", "status", "blame", "grep", "ls-files", "rev-parse",
    "merge-base", "branch", "describe", "shortlog", "cat-file", "ls-tree",
}

GEHEIMEN = [
    ("AWS-toegangssleutel", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("privésleutel", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("sleutel van Mollie", re.compile(r"\b(live|test)_[A-Za-z0-9]{25,}\b")),
    ("GitHub-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("API-sleutel van Anthropic", re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}")),
    (
        "geheim in een toewijzing",
        re.compile(
            r"(?i)\b(secret|password|passwd|wachtwoord|api[_-]?key|token)\w*\s*[:=]\s*"
            r"['\"][^'\"\s]{12,}['\"]"
        ),
    ),
    ("Nederlands mobiel nummer", re.compile(r"(\+31[\s-]?6|\b06)[\s-]?\d{2}[\s-]?\d{2}[\s-]?\d{2}[\s-]?\d{2}\b")),
]
EMAIL = re.compile(r"\b[A-Za-z0-9._%+\-]+@([A-Za-z0-9\-]+\.)+[A-Za-z]{2,}\b")
TOEGESTANE_EMAIL = re.compile(
    r"@((\w+\.)*(example|voorbeeld)\.\w+|(\w+\.)*noreply\.github\.com|test\.\w+)$|^noreply@",
    re.IGNORECASE,
)
OVERSLAAN_BIJ_SCAN = ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "poetry.lock", "uv.lock")

# --- Hulpjes ---------------------------------------------------------------


def weiger(reden: str) -> None:
    print(f"Geweigerd door de bewaker van het agent-team: {reden}", file=sys.stderr)
    sys.exit(2)


def projectmap(invoer: dict) -> Path:
    return Path(os.environ.get("CLAUDE_PROJECT_DIR") or invoer.get("cwd") or os.getcwd()).resolve()


def agentsoort(invoer: dict) -> str:
    soort = str(invoer.get("agent_type") or invoer.get("subagent_type") or "")
    return soort.split(":")[-1].lower()


def binnen(pad: Path, map_: Path) -> bool:
    try:
        pad.relative_to(map_)
        return True
    except ValueError:
        return False


def beschermde_paden(project: Path) -> list[str]:
    """Leest de patronen onder '## Beschermde paden' in .claude/team/project.md."""
    bestand = project / ".claude" / "team" / "project.md"
    try:
        tekst = bestand.read_text(encoding="utf-8")
    except OSError:
        return []
    patronen: list[str] = []
    in_kop = False
    for regel in tekst.splitlines():
        if regel.startswith("## "):
            in_kop = regel.strip().lower() == "## beschermde paden"
            continue
        if in_kop:
            m = re.match(r"\s*[-*]\s*`([^`]+)`", regel)
            if m:
                patronen.append(m.group(1).strip())
    return patronen


def segmenten(commando: str) -> list[list[str]]:
    """Splitst een shell-commando in losse commando's, elk als lijst woorden."""
    delen = re.split(r"&&|\|\||;|\||\n", commando)
    uit = []
    for deel in delen:
        deel = deel.strip()
        if not deel:
            continue
        try:
            woorden = shlex.split(deel)
        except ValueError:
            woorden = deel.split()
        # Sla omgevingsvariabelen vooraan over, zoals FOO=1 git push.
        while woorden and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", woorden[0]):
            woorden = woorden[1:]
        if woorden:
            uit.append(woorden)
    return uit


def git_subcommando(woorden: list[str]) -> tuple[str, list[str]]:
    """Geeft het subcommando van git en de rest, en slaat opties als -C <map> over."""
    i = 1
    while i < len(woorden) and woorden[i].startswith("-"):
        i += 2 if woorden[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
    if i >= len(woorden):
        return "", []
    return woorden[i], woorden[i + 1 :]


def huidige_branch(project: Path) -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=project, capture_output=True, text=True, timeout=5, check=False,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


# --- Controles op Bash -----------------------------------------------------


def controleer_bash(commando: str, project: Path, agent: str) -> None:
    if re.search(r"\bcdk\b[^\n;&|]*\b(deploy|bootstrap|destroy)\b", commando):
        weiger("uitrollen, bootstrappen en verwijderen met CDK doet Aidan zelf.")

    for woorden in segmenten(commando):
        prog = os.path.basename(woorden[0])

        if prog == "git":
            sub, rest = git_subcommando(woorden)
            if sub == "push":
                controleer_push(rest, project)
            if sub == "tag" and any(re.match(r"^v\d", w) for w in rest) and not {"-l", "--list", "-d"} & set(rest):
                weiger("een tag v* maakt alleen Aidan; die zet productie in gang.")
            if sub == "reset" and "--hard" in rest:
                weiger("git reset --hard gooit werk weg. Vraag het Aidan.")
            if sub == "clean":
                weiger("git clean gooit werk weg. Vraag het Aidan.")

        if prog == "gh" and len(woorden) >= 3:
            if woorden[1:3] == ["pr", "merge"]:
                weiger("een PR mergen doet Aidan.")
            if woorden[1:3] == ["release", "create"]:
                weiger("een release maakt alleen Aidan.")

        if agent in ALLEEN_LEZEN:
            controleer_alleen_lezen(woorden, commando)

    controleer_wine(commando, project)

    if re.search(r"\bgit\b[^\n;&|]*\bcommit\b", commando):
        controleer_commit(project)


def controleer_push(rest: list[str], project: Path) -> None:
    for w in rest:
        if w in ("-f", "--force", "--force-with-lease", "--mirror", "--delete", "-d") or w.startswith("--force"):
            weiger("pushen met --force, --mirror of --delete mag niet.")
        if w == "--tags" or "refs/tags/" in w:
            weiger("tags pushen doet alleen Aidan.")
    refspecs = [w for w in rest if not w.startswith("-")][1:]  # het eerste is de remote
    for spec in refspecs:
        if spec.startswith("+"):
            weiger("een refspec met + is een force-push.")
        doel = spec.split(":")[-1]
        if doel in ("main", "master", "refs/heads/main", "refs/heads/master"):
            weiger("nooit rechtstreeks naar main pushen. Push een eigen branch en open een PR.")
        if re.match(r"^v\d", doel):
            weiger("tags pushen doet alleen Aidan.")
    if not refspecs and huidige_branch(project) in ("main", "master"):
        weiger("je staat op main. Maak eerst een eigen branch.")


def controleer_alleen_lezen(woorden: list[str], commando: str) -> None:
    prog = os.path.basename(woorden[0])
    zonder_null = re.sub(r"[0-9&]?>{1,2}\s*(/dev/null|&[0-9])", "", commando)
    if re.search(r">", zonder_null):
        weiger("deze agent mag alleen lezen; schrijven naar een bestand mag niet.")
    if prog == "git":
        sub, _ = git_subcommando(woorden)
        if sub in LEZENDE_GIT:
            return
        weiger(f"deze agent mag alleen lezen; git {sub} mag niet.")
    if prog == "find" and {"-delete", "-exec", "-execdir", "-ok"} & set(woorden):
        weiger("deze agent mag alleen lezen; find met -delete of -exec mag niet.")
    if prog in ("npm", "npx") and len(woorden) > 1 and woorden[1] in ("audit", "cdk", "aws-cdk"):
        if "fix" in woorden or "deploy" in woorden:
            weiger("deze agent mag alleen lezen.")
        return
    if prog in LEZENDE_COMMANDOS:
        return
    weiger(f"deze agent mag alleen lezen; '{prog}' staat niet in de lijst met lezende commando's.")


def controleer_wine(commando: str, project: Path) -> None:
    """In ../wine mag alleen gelezen worden."""
    wine = (project.parent / "wine").resolve()
    if "wine" not in commando:
        return
    reden = "in ../wine mag je alleen lezen. Daar staat de specificatie, en wine draait de pilot."

    def in_wine(woord: str, basis: Path) -> bool:
        if not woord or woord.startswith("-"):
            return False
        pad = Path(os.path.expanduser(woord))
        if not pad.is_absolute():
            pad = basis / pad
        return binnen(Path(os.path.normpath(pad)), wine)

    basis = project
    for woorden in segmenten(commando):
        prog = os.path.basename(woorden[0])
        args = woorden[1:]
        if prog == "cd" and args:
            nieuw = Path(os.path.expanduser(args[0]))
            basis = Path(os.path.normpath(nieuw if nieuw.is_absolute() else basis / nieuw))
            continue
        staat_in_wine = binnen(basis, wine)
        for i, a in enumerate(args):
            doel = args[i + 1] if a in (">", ">>") and i + 1 < len(args) else (a.lstrip(">") if re.match(r"^>{1,2}[^>&]", a) else "")
            if doel and doel != "/dev/null" and (in_wine(doel, basis) or staat_in_wine):
                weiger(reden)
        if prog in ("rm", "rmdir", "mv", "touch", "mkdir", "chmod", "chown", "ln", "tee", "truncate"):
            if staat_in_wine or any(in_wine(a, basis) for a in args):
                weiger(reden)
        if prog in ("cp", "rsync", "install") and args and (in_wine(args[-1], basis) or (staat_in_wine and not args[-1].startswith("/"))):
            weiger(reden)
        if prog == "sed" and any(a.startswith("-i") for a in args) and (staat_in_wine or any(in_wine(a, basis) for a in args)):
            weiger(reden)
        if prog == "git":
            map_c = woorden[woorden.index("-C") + 1] if "-C" in woorden[:-1] else None
            if staat_in_wine or (map_c and in_wine(map_c, basis)):
                sub, _ = git_subcommando(woorden)
                if sub not in LEZENDE_GIT:
                    weiger(reden)
        if staat_in_wine and prog in ("npm", "npx", "pip", "pip3", "uv", "poetry", "make", "pytest", "python", "python3"):
            weiger(reden)

    for doel in re.findall(r"(?<![0-9&])>{1,2}\s*([^\s;&|]+)", commando):
        if in_wine(doel, project):
            weiger(reden)


# --- Controle bij een commit -----------------------------------------------


def git_uitvoer(project: Path, *args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args], cwd=project, capture_output=True, text=True, timeout=20, check=False,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def nieuwe_regels(project: Path) -> list[tuple[str, str]]:
    """Alle toegevoegde regels die in een commit kunnen komen, als (bestand, regel)."""
    regels: list[tuple[str, str]] = []
    for diff in (git_uitvoer(project, "diff", "--cached", "-U0"), git_uitvoer(project, "diff", "-U0")):
        bestand = ""
        for r in diff.splitlines():
            if r.startswith("+++ "):
                bestand = r[6:] if r.startswith("+++ b/") else r[4:]
            elif r.startswith("+") and not r.startswith("+++"):
                regels.append((bestand, r[1:]))
    for naam in git_uitvoer(project, "ls-files", "--others", "--exclude-standard").splitlines():
        pad = project / naam
        try:
            if pad.stat().st_size > 1_000_000:
                continue
            for r in pad.read_text(encoding="utf-8").splitlines():
                regels.append((naam, r))
        except (OSError, UnicodeDecodeError):
            continue
    return regels


def controleer_commit(project: Path) -> None:
    vondsten: list[str] = []
    for bestand, regel in nieuwe_regels(project):
        if os.path.basename(bestand) in OVERSLAAN_BIJ_SCAN:
            continue
        for naam, patroon in GEHEIMEN:
            if patroon.search(regel):
                vondsten.append(f"{bestand}: {naam}")
        for m in EMAIL.finditer(regel):
            if not TOEGESTANE_EMAIL.search(m.group(0)):
                vondsten.append(f"{bestand}: e-mailadres ({m.group(0).split('@')[1]})")
    if vondsten:
        uniek = sorted(set(vondsten))[:20]
        weiger(
            "de commit lijkt een geheim of persoonsgegevens te bevatten:\n  - "
            + "\n  - ".join(uniek)
            + "\nGebruik verzonnen leden (lid-1) en adressen op voorbeeld.nl, en zet sleutels in Secrets Manager."
            " Is het een vals alarm, leg het dan voor aan Aidan."
        )


# --- Controles op bestanden ------------------------------------------------


def controleer_bestand(pad_tekst: str, project: Path, agent: str) -> None:
    pad = Path(pad_tekst)
    if not pad.is_absolute():
        pad = project / pad
    pad = pad.resolve()

    if agent in ALLEEN_LEZEN:
        weiger("deze agent mag alleen lezen.")

    toegestaan_buiten = [Path.home() / ".claude", Path(tempfile.gettempdir()).resolve()]
    if not binnen(pad, project):
        if binnen(pad, (project.parent / "wine").resolve()):
            weiger("in ../wine mag je alleen lezen.")
        if any(binnen(pad, m) for m in toegestaan_buiten):
            return
        weiger(f"schrijven buiten het project mag niet ({pad}).")

    relatief = pad.relative_to(project).as_posix()

    if agent in ALLEEN_RUNMAP and not relatief.startswith(".team/"):
        weiger(f"de {agent} schrijft alleen in de map van de run onder .team/.")

    if relatief in ALTIJD_BESCHERMD:
        weiger(f"{relatief} past alleen Aidan aan. Zet een voorstel in build.md onder 'Voorstel voor project.md'.")

    for patroon in beschermde_paden(project):
        if fnmatch.fnmatch(relatief, patroon) or relatief == patroon.rstrip("/"):
            weiger(f"{relatief} staat onder 'Beschermde paden' in project.md.")


# --- Start -----------------------------------------------------------------


def main() -> None:
    try:
        invoer = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        sys.exit(0)

    tool = invoer.get("tool_name", "")
    args = invoer.get("tool_input") or {}
    project = projectmap(invoer)
    agent = agentsoort(invoer)

    if tool == "Bash":
        controleer_bash(str(args.get("command", "")), project, agent)
    elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        pad = args.get("file_path") or args.get("notebook_path")
        if pad:
            controleer_bestand(str(pad), project, agent)

    sys.exit(0)


if __name__ == "__main__":
    main()
