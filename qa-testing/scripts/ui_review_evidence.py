"""Shared helpers for UI review sign-off evidence.

Evidence is one JSON file per reviewed commit, kept outside the product repository:
``$UI_REVIEW_STATE_DIR/<owner>__<repo>/<sha>.json`` (default
``~/.local/state/ui-review``). The gate allows a production deploy or PR merge when the
commit being shipped, or an ancestor with no UI changes after it, has a sign-off.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

UI_SUFFIXES = (
    ".tsx",
    ".jsx",
    ".vue",
    ".svelte",
    ".astro",
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".html",
    ".mdx",
)
NOT_UI = re.compile(
    r"(\.test\.|\.spec\.|\.stories\.|(^|/)(tests?|__tests__|e2e|stories)/)"
)


def state_dir() -> Path:
    return Path(
        os.environ.get("UI_REVIEW_STATE_DIR")
        or Path.home() / ".local" / "state" / "ui-review"
    )


def is_ui_file(path: str) -> bool:
    return path.endswith(UI_SUFFIXES) and not NOT_UI.search(path)


def git(repo: Path, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if check and result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()


def repo_root(path: Path) -> Path | None:
    try:
        return Path(git(path, "rev-parse", "--show-toplevel"))
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return None


def repo_slug(repo: Path) -> str:
    """owner/name from the origin remote, or the folder name when there is none."""
    url = git(repo, "remote", "get-url", "origin", check=False)
    match = re.search(r"[:/]([^/:]+)/([^/]+?)(?:\.git)?$", url)
    return f"{match.group(1)}/{match.group(2)}" if match else repo.name


def evidence_dir(slug: str) -> Path:
    return state_dir() / slug.replace("/", "__")


def baseline_dir(slug: str) -> Path:
    """Approved full-page slices per capture key, next to the sign-off evidence."""
    return evidence_dir(slug) / "baselines"


def promote_baseline(
    folder: Path,
    report: dict[str, Any],
    sha: str,
    signed_at: str,
    report_dir: Path | None = None,
) -> list[str]:
    """Copy every capture's slices in report.json to <folder>/<key>/NN.png.

    Replaces the previous baseline of each key and records where it came from in
    <folder>/manifest.json. Screenshot paths that do not exist as written (ui_review.mjs
    ran from another directory) are looked up next to the report. Returns the promoted
    keys.
    """

    def locate(path: str) -> Path:
        shot = Path(path)
        if not shot.is_file() and report_dir is not None:
            shot = report_dir / shot.name
        return shot

    folder.mkdir(parents=True, exist_ok=True)
    manifest_path = folder / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = {}
    promoted = []
    for page in report.get("pages", []):
        key = page.get("key")
        shots = [locate(s) for s in page.get("screenshots", [])]
        if not key or not shots or not all(s.is_file() for s in shots):
            continue
        target = folder / key
        if target.is_dir():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        for index, shot in enumerate(shots):
            shutil.copyfile(shot, target / f"{index:02d}.png")
        manifest[key] = {
            "url": page.get("url"),
            "browser": page.get("browser", "chromium"),
            "width": page.get("width"),
            "device": page.get("device"),
            "slices": len(shots),
            "sha": sha,
            "promoted_at": signed_at,
        }
        promoted.append(key)
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return promoted


def _shots_keep() -> int:
    try:  # a bad setting must never stop the UI gate or a sign-off
        return max(1, int(os.environ.get("UI_REVIEW_SHOTS_KEEP", "30")))
    except ValueError:
        return 30


def archive_shots(
    slug: str,
    sha: str,
    report: dict[str, Any],
    report_dir: Path | None = None,
    keep: int | None = None,
) -> list[str]:
    """Keep the top slice of every capture of a signed-off commit: <state>/<repo>/shots/<sha>/<key>.png.

    This is the history behind "what did the page look like before and after this change": the report folder
    of ui_review.mjs is temporary, so without a copy the screenshots are gone after the review. Only the first
    slice (the top of the page at that width) is kept to bound disk use, and only the newest ``keep`` commits
    per repository stay. Returns the archived capture keys.
    """
    keep = keep or _shots_keep()
    target = evidence_dir(slug) / "shots" / sha
    archived = []
    for page in report.get("pages", []):
        key = page.get("key")
        shots = page.get("screenshots") or []
        if not key or not shots or not re.fullmatch(r"[A-Za-z0-9._-]+", key):
            continue
        shot = Path(shots[0])
        # The report's own folder first: a relative path would otherwise resolve against whatever cwd runs this.
        # An absolute path in the report wins; a relative one is looked up next to the report, never in cwd.
        if not (shot.is_absolute() and shot.is_file()) and report_dir is not None:
            shot = report_dir / shot.name
        if not shot.is_file():
            continue
        target.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(target, 0o700)  # screenshots can show private data: owner-only
        shutil.copyfile(shot, target / f"{key}.png")
        os.chmod(target / f"{key}.png", 0o600)
        archived.append(key)
    if archived:
        os.utime(
            target
        )  # a re-sign-off of the same commit counts as new for the pruning below
    root = evidence_dir(slug) / "shots"
    if root.is_dir():
        olds = sorted(
            (d for d in root.iterdir() if d.is_dir()),
            key=lambda d: d.stat().st_mtime,
            reverse=True,
        )
        for old in olds[max(keep, 1) :]:
            shutil.rmtree(old, ignore_errors=True)
    return archived


def write_evidence(slug: str, sha: str, record: dict[str, Any]) -> Path:
    folder = evidence_dir(slug)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{sha}.json"
    path.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return path


def signed_shas(slug: str) -> list[str]:
    folder = evidence_dir(slug)
    if not folder.is_dir():
        return []
    shas = []
    for file in folder.glob("*.json"):
        try:
            if json.loads(file.read_text(encoding="utf-8")).get("verdict") in {
                "pass",
                "pass-with-notes",
            }:
                shas.append(file.stem)
        except (OSError, ValueError):
            continue
    return shas


def ui_changes_between(repo: Path, base: str, head: str) -> list[str]:
    names = git(repo, "diff", "--name-only", f"{base}..{head}").splitlines()
    return [name for name in names if is_ui_file(name)]


def covering_signoff(repo: Path, slug: str, head: str) -> str | None:
    """A signed sha that is head itself, or an ancestor of head with no UI change after it."""
    for sha in signed_shas(slug):
        if sha == head:
            return sha
        ancestor = subprocess.run(
            ["git", "-C", str(repo), "merge-base", "--is-ancestor", sha, head],
            check=False,
            capture_output=True,
            timeout=30,
        )
        if ancestor.returncode == 0:
            try:
                if not ui_changes_between(repo, sha, head):
                    return sha
            except RuntimeError:
                continue
    return None


def repo_has_ui(repo: Path) -> bool:
    return any(is_ui_file(name) for name in git(repo, "ls-files").splitlines())


# --------------------------------------------------------------------------- GitHub status
# The sign-off is also posted as a commit status (context "ui-review"), so it shows on the
# pull request, a branch rule can require it, and a sign-off made on another machine still
# counts for the release gate. Set UI_REVIEW_GITHUB_STATUS=off to skip all GitHub calls.

STATUS_CONTEXT = "ui-review"


def github_enabled(slug: str) -> bool:
    return (
        "/" in slug and os.environ.get("UI_REVIEW_GITHUB_STATUS", "").lower() != "off"
    )


def post_status(slug: str, sha: str, state: str, description: str) -> bool:
    """Post the ui-review commit status; returns False (and never raises) when it cannot."""
    if not github_enabled(slug):
        return False
    result = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{slug}/statuses/{sha}",
            "--method",
            "POST",
            "-f",
            f"state={state}",
            "-f",
            f"context={STATUS_CONTEXT}",
            "-f",
            f"description={description[:139]}",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return result.returncode == 0


def github_status(slug: str, sha: str) -> str | None:
    """Latest ui-review status state for a commit, or None when there is none or no access."""
    if not github_enabled(slug):
        return None
    result = subprocess.run(
        [
            "gh",
            "api",
            f"repos/{slug}/commits/{sha}/statuses",
            "--jq",
            f'[.[] | select(.context == "{STATUS_CONTEXT}")][0].state',
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    state = result.stdout.strip()
    return state if result.returncode == 0 and state and state != "null" else None
