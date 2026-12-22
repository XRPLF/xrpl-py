# xrpl-py Release Playbook

This guide document describes how to cut and ship a new `xrpl-py` version using the
`Publish xrpl-py 🐍 distribution 📦 to PyPI` GitHub Actions workflow (see
`.github/workflows/release.yml`).

## 0. Configurations required for this pipeline

- Protected environments `first-review` `beta-release` and `official-release`.
- Access to the shared Slack workspace (notifications go to `#xrpl-py` and `#ripplex-security`).
- Reviewers from dev team and infosec team to approve GitHub environment gates and review pull requests.
- PyPI Trusted Publisher to trust the workflow and the protected environment.

### Beta vs. Stable Releases

The workflow automatically differentiates between beta/pre-release versions
and standard releases by reading version under the [project] section from `pyproject.toml`:

- **Beta release**:
  - The GitHub Release is created with the `--prerelease` flag.
  - The `latest` tag on GitHub remains unchanged (beta/prerelease builds do not become the
    default download).

- **Stable release**:
  - A PR from the release branch to `main` will be raised automatically by the pipeline.
  - The GitHub Release is created with `--latest`, updating the repository’s
    default published release.

## 1. Prepare the Release Branch

- **Stable release**:
1. Create release branch using name with prefix `release-` or `release/`.
2. Bump `project.version` inside `pyproject.toml` and add a `## [[x.y.z]]`
   heading under `## [[Unreleased]]` in `CHANGELOG.md`. The GitHub release
   notes are built from that section.
3. Commit and push the release branch.

- **Beta release**:
  - There is no restriction for branch name.
  - A PR to main is not mandotary.

The workflow will fail immediately if the version already exists, or if the branch
name does not match the required prefix.

## 2. Run the Release Workflow

1. Navigate to **Actions → Publish xrpl-py 🐍 distribution 📦 to PyPI**.
2. Fill in the release branch name and click **Run workflow**.
3. Provide name of release branch.

### What the workflow does

The high-level pipeline is:

| Stage | Purpose (key steps) |
| --- | --- |
| `input-validate` | Checks branch naming, ensures the version in `pyproject.toml` does not already exist as a tag, Detects whether the release is a beta (`a`, `b`, or `rc`). |
| `faucet-tests`, `integration-tests` | Re-usable workflows that run faucet, unit, and integration test matrices against supported Python versions. Faucet-tests will be skipped for beta releases |
| `pre-release` | Builds the wheel and sdist with Poetry 2.5.1, uploads build artifacts, generates a CycloneDX SBOM, scans it with Trivy, uploads results to OWASP Dependency-Track, and stores both SBOM and vulnerability reports as Actions artifacts. If any CRITICAL/HIGH findings exist, the job opens a GitHub issue linking to the report. |
| `ask_for_dev_team_review` | Creates or reuses a PR from the release branch to `main` (skipped for beta releases), gathers required reviewers from environment protection rules, prints a summary, and posts a Slack message requesting review/approval. |
| `first_review` | Waits for the Dev environment (`first-review`) approval. |
| `ask_for_sec_team_review` | For stable release, Notifies security reviewers from infosec on Slack and waits for the `official-release` environment approval. For beta release, Notifies security reviewers(Security Champions from dev team) on Slack and waits for the `beta-release` environment approval. |
| `publish-to-pypi` | Downloads the built artifacts from previous step, enforces single-run (no retries), and publishes to PyPI via trusted publishing once approvals are in place. |
| `github-release` | Signs artifacts with the Sigstore action, writes the release notes (the version's `CHANGELOG.md` section, or `Unreleased` for a beta without one, and the PRs since the previous stable release; see `.github/scripts/release_notes.py`), creates or updates the GitHub Release (`--prerelease` for beta versions, `--latest` for stable releases), uploads signatures/provenance, and posts a Slack success message. |

## 3. Approvals & Reviews

- **Dev review**: When `ask_for_dev_team_review` finishes, reviewers receive a
  Slack ping. Approvers must visit the workflow run and approve the
  `first-review` environment gate.
- **Security review**: After the Dev gate is cleared, the `ask_for_sec_team_review`
  job pings security reviewers with links to the SBOM/vulnerability artifacts.
  They must review those reports and then approve the `official-release`
  environment gate that blocks the subsequent `publish-to-pypi` job (or the
  `beta-release` gate for prereleases).

## 4. Verify Publication & Finish Up

1. Wait for `publish-to-pypi` and `github-release` to complete successfully.
   Trusted publishing relies on the approved environment gates—reruns are
   blocked, so restart the workflow from scratch if it fails after publishing.
2. Confirm the new version is visible on PyPI:
   `https://pypi.org/project/xrpl-py/<version>/`
3. Confirm the GitHub Release looks correct (artifacts, provenance, and the
   pre-release flag if applicable).
4. Merge the automated release PR into `main` (stable releases only). Do this
   after you verify PyPI.
5. Create any follow-up housekeeping PRs (e.g., bumping `dev` version or
   updating docs) if needed.
6. Send an email to [xrpl-announce](https://groups.google.com/g/xrpl-announce).
7. Post an announcement in the [XRPL Discord #python channel](https://discord.com/channels/886050993802985492/886053080913821717) with a link to the changes and highlighting key changes.

## 5. Troubleshooting

- **Workflow fails during validation**: Check the branch name, version bump,
  existing tags (`git ls-remote --tags origin`), and Artifactory references.
- **GitHub release creation fails**: Look at the step output; the workflow will
  show the exact `gh release create` command and any API error returned.

This document should cover the normal release cadence for `xrpl-py`. If the
automation needs adjustments, update both `.github/workflows/release.yml` and
this guide so they stay in sync.


## Manual Release process(Just in case Github action is not available for unforseeable reason)

### Editing the Code

- Your changes should have passed unit and/or integration tests.
- Your changes should have passed the linter.
- Your code should pass all the unit and integration tests on Github (which check all versions of Python).
- Open a PR against `main` and ensure that all CI passes.
- Get a full code review from one of the maintainers.
- Merge your changes.

### Release

1. Create a branch off main that properly increments the version in `pyproject.toml` and updates the `CHANGELOG` appropriately. We follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
2. Locally build and install the package.
   1. Run `poetry build` to build the package locally.
   2. Locally download the package by running `pip install path/to/local/xrpl-py/dist/.whl`.
   3. Make sure that this local installation works as intended, and that the changes are reflected properly.
3. Run `poetry publish --dry-run` and make sure everything looks good.
4. Reach out to platform team to for a pypi publishing token.
5. Publish the update by running `poetry publish` with pypi publishing token.
6. Create a new Github release/tag off of this branch.
7. Send an email to [xrpl-announce](https://groups.google.com/g/xrpl-announce).
8. Post an announcement in the [XRPL Discord #python channel](https://discord.com/channels/886050993802985492/886053080913821717) with a link to the changes and highlighting key changes.
