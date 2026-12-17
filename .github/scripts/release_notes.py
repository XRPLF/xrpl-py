"""Write the GitHub release notes for an xrpl-py release.

Usage: release_notes.py <version> <tag> [<previous tag>] [--rev <commit>]

<tag> is the name the release gets. --rev is the commit to describe, for when
the tag doesn't exist yet; it defaults to <tag>.

The notes have a "Changes" section, the version's CHANGELOG.md section at the
tag, and a "Pull Requests" section listing the PRs merged since the previous
stable release. Release PRs are left out. This matches the notes the xrpl.js
release workflow writes. A beta with no CHANGELOG section of its own uses
Unreleased, unless that only repeats the previous release's section.

The previous release is the highest stable vX.Y.Z tag below the version's
X.Y.Z, so a beta such as 5.3.0b0 is compared with the last stable release, not
with an earlier beta. GitHub's own generated notes pick the latest tag in the
new tag's history instead, and release tags sit on release-branch commits that
are squash-merged into main, so that tag is usually much older.

Run it in a checkout with every tag fetched. GH_TOKEN
and GITHUB_REPOSITORY must be set for the PR titles; if an API call fails, the
PR is listed by number only.
"""

import argparse
import json
import os
import re
import subprocess
import sys

STABLE_TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
RELEASE_PR = re.compile(
    r"^(release: )?Release[- ]\S+(: .+)? → main\b|^release: Release "
)
PR_SUFFIX = re.compile(r"\(#(\d+)\)$")


def run(*args: str) -> str:
    """Run a command and return its standard output."""
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def core(version: str) -> tuple[int, int, int]:
    """Return X.Y.Z of a version such as 5.3.0b0."""
    match = re.match(r"(\d+)\.(\d+)\.(\d+)", version)
    if not match:
        sys.exit(f"Cannot read a version number from {version!r}.")
    major, minor, patch = (int(part) for part in match.groups())
    return major, minor, patch


def previous_tag(version: str) -> str | None:
    """Return the highest stable vX.Y.Z tag below the version's X.Y.Z."""
    current = core(version)
    tags = []
    for tag in run("git", "tag", "--list", "v*").split():
        match = STABLE_TAG.fullmatch(tag)
        if match:
            parts = (int(match[1]), int(match[2]), int(match[3]))
            if parts < current:
                tags.append((parts, tag))
    return max(tags)[1] if tags else None


def changelog_section(heading: str, rev: str) -> str:
    """Return the body of the `## [[<heading>]]` section of CHANGELOG.md at `rev`."""
    try:
        lines = run("git", "show", f"{rev}:CHANGELOG.md").splitlines()
    except subprocess.CalledProcessError:
        return ""
    body: list[str] = []
    found = False
    for line in lines:
        if line.startswith("## "):
            if found:
                break
            found = re.match(rf"## \[\[{re.escape(heading)}\]\]", line) is not None
            continue
        if found:
            body.append(line)
    return "\n".join(body).strip()


def pr_line(number: str, repo: str) -> str | None:
    """Return the notes line for one PR, or None for a release PR."""
    try:
        pr = json.loads(
            run(
                "gh",
                "api",
                f"repos/{repo}/pulls/{number}",
                "--jq",
                "{title, login: .user.login, url: .html_url}",
            )
        )
    except (subprocess.CalledProcessError, json.JSONDecodeError):
        print(
            f"::warning::Could not fetch PR #{number}; listing it without a title.",
            file=sys.stderr,
        )
        return f"* [#{number}](https://github.com/{repo}/pull/{number})"
    if RELEASE_PR.search(pr["title"]):
        # The version-bump commit has no "(#N)", so it is looked up by commit and
        # resolves to the release PR once that PR is merged.
        return None
    return f"* {pr['title']} by @{pr['login']} in [#{number}]({pr['url']})"


def pr_numbers(previous: str, rev: str, repo: str) -> list[str]:
    """Return the PRs merged after `previous` and included in `rev`, oldest first."""
    numbers: list[str] = []
    log = run("git", "log", "--reverse", "--format=%H%x09%s", f"{previous}..{rev}")
    for entry in log.splitlines():
        sha, _, subject = entry.partition("\t")
        if RELEASE_PR.search(subject):
            continue
        match = PR_SUFFIX.search(subject)
        number = match[1] if match else None
        if number is None:
            # A merge commit or a commit pushed straight to a branch: ask GitHub.
            try:
                number = run(
                    "gh",
                    "api",
                    f"repos/{repo}/commits/{sha}/pulls",
                    "--jq",
                    "[.[] | select(.merged_at != null)][0].number // empty",
                ).strip()
            except subprocess.CalledProcessError:
                number = ""
        if number and number not in numbers:
            numbers.append(number)
    return numbers


def main() -> None:
    """Print the release notes for the version and tag given on the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version", help="the release's version, e.g. 5.2.2")
    parser.add_argument("tag", help="the release's tag name, e.g. v5.2.2")
    parser.add_argument("previous", nargs="?", help="the tag to compare with")
    parser.add_argument("--rev", help="the commit to describe; defaults to the tag")
    args = parser.parse_args()
    version: str = args.version
    tag: str = args.tag
    rev: str = args.rev or tag
    previous: str | None = args.previous or previous_tag(version)
    repo = os.environ.get("GITHUB_REPOSITORY", "XRPLF/xrpl-py")

    changes = changelog_section(version, rev)
    if not changes and not STABLE_TAG.fullmatch(f"v{version}"):
        # A beta is usually cut before its CHANGELOG heading is added. A beta
        # branch that never updated Unreleased can still hold entries that the
        # previous release already shipped under its own heading.
        changes = changelog_section("Unreleased", rev)
        if previous and changes == changelog_section(
            previous.removeprefix("v"), previous
        ):
            changes = ""

    out: list[str] = []
    if changes:
        out += ["## Changes", "", changes, ""]
    out += ["## Pull Requests", ""]
    if previous is None:
        print(
            f"::warning::{tag}: no earlier stable tag; the notes list no PRs.",
            file=sys.stderr,
        )
        out += ["_No earlier stable release to compare with._", ""]
    else:
        print(f"Release notes for {tag} against {previous}", file=sys.stderr)
        lines = [
            line
            for line in (pr_line(n, repo) for n in pr_numbers(previous, rev, repo))
            if line is not None
        ]
        out += lines or ["_No pull requests in this release._"]
        out += [
            "",
            f"**Full Changelog**: https://github.com/{repo}/compare/{previous}...{tag}",
        ]
    print("\n".join(out))


if __name__ == "__main__":
    main()
