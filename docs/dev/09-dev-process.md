# 09 · Development process

## Summary

Two people pair on everything, using trunk-based development on a protected `main`. Linear holds the plan (milestones, cycles, tasks); GitHub holds the code, CI and external bug reports. Tasks are small (≤3 hand-written files), PRs are squash-merged with Conventional Commit titles, and the docs always describe the current plan: decisions are rewritten in place and the reason for a change lives in its PR. Releases are tagged, signed, and published to GitHub Releases, Homebrew and Flathub.

## Decisions

- **D-DEV-01 · Linear is the source of truth for planning; GitHub mirrors it**. Linear projects map to milestones M0–M9, with 2-week cycles. Linear issue IDs are written into `docs/dev` tasks. GitHub Issues stay open for outside bug reports and are synced into Linear Triage.
- **D-DEV-02 · Trunk-based development with squash merges**. `main` is always green. Branches are named `<linear-id>-slug` (Linear's "copy git branch name", for example `scn-42-lift-circle`). PR titles follow Conventional Commits and include the Linear ID. Each PR needs at least one approval from the other person, and CI must pass.
- **D-DEV-03 · Pair on everything, rotating the driver**. The driver opens the PR with a `Co-authored-by:` trailer. The navigator re-reads the diff on GitHub and approves. Solo work is allowed for docs and chores, and still needs the other person's approval.
- **D-DEV-04 · The 3-file rule**. At most 3 hand-written source or doc files per task. A task's own tests, lockfiles, generated files (registry, snapshots) and the checkbox tick in `docs/dev` don't count. Larger work is split into stacked tasks.
- **D-DEV-05 · The docs hold the current plan only.** See [README.md](README.md#the-docs-describe-the-current-plan-only). A decision is changed by rewriting it in place, in the same PR that fixes the affected tasks. That PR carries the `decision` label and explains the change; the docs keep no history, superseded entries or appendices. Done tasks are pruned when their milestone closes.
  *Why:* people and AI agents read these docs at the start of every task. A doc that grows with every past decision wastes their context and invites them to follow outdated text.
- **D-DEV-06 · Testing pyramid**. Unit tests in each crate; `insta` snapshots for codegen, lifting, `.scn`, OOXML and HTML; `proptest` round trips (model → code → model); golden Manim render image diffs; headless GPUI tests for the key flows. TDD is encouraged in the core crates.
- **D-DEV-07 · CI on macOS and Linux**. Checks: `cargo fmt --check`, `cargo clippy --all-targets -D warnings`, `cargo test`, `cargo deny check`, `ruff` and `pytest` for `python/`, and the docs task linter. Every check is required for merge.
- **D-DEV-08 · Releases**. Semver, `0.x` until v1. release-please builds the changelog from the squash commits. A tag produces a signed and notarized macOS DMG, an AppImage and a Flatpak. Nightly builds come from `main`. A Homebrew cask and in-app auto-update arrive before v1. The Python package is versioned in lockstep with the app.
- **D-DEV-09 · Licence and contributions**. Dual `MIT OR Apache-2.0`. Contributions are inbound = outbound under Apache-2.0 §5. **No CLA and no DCO sign-off**, to keep friction low. Contributor Covenant 2.1 is the code of conduct. Vulnerabilities are reported privately (SECURITY.md).
- **D-DEV-10 · Tooling.** `just` is the task runner, so the same commands work locally and in CI. `pre-commit` runs fmt, ruff and the docs linter. Dependabot opens grouped weekly updates; gpui-kit is excluded because it's upgraded on purpose (D-ARC-07).
- **D-DEV-11 · Stacked PRs for dependent tasks.** If a task depends on a task whose PR hasn't merged yet, branch from that task's branch and set the PR **base to the parent branch**, not `main`. The PR then shows only its own changes, so it can be reviewed straight away and the 3-file check counts correctly. PRs merge in dependency order. When the parent squash-merges and its branch is deleted, GitHub retargets the child PR to `main`. The child is then rebased once (see *Stacked PRs* below) and merged.
- **D-DEV-12 · Linear holds a rolling window of two milestones.** All ten milestone projects exist in Linear from the start, with their goals and exit criteria. Issues are imported only for the current milestone and the next one. A milestone's issues are imported when the milestone two before it closes (M2 when M0 closes, M3 when M1 closes, and so on). The docs keep the task definitions; Linear keeps their status.
  *Why:* the plan will change. Issues created far ahead go stale, and every pivot would mean editing them in two places. Two milestones give enough look-ahead for stacking and planning cycles.

## Design

### Daily workflow (pairing protocol)

1. **Pick:** take the top unblocked task in the current Linear cycle. Every task in its `Depends` must be ticked, or in review if you stack on it (D-DEV-11).
2. **Claim:** move it to *In Progress* in Linear and add `🚧 @driver @navigator` after its title in the `docs/dev` file (this edit lands with the PR).
3. **Branch:** `git switch -c <linear-branch-name>` from an up-to-date `main`. If a dependency is still in review, branch from its branch instead (D-DEV-11).
4. **Work:** the driver types and the navigator reviews live. On tasks longer than an hour, swap roles every ~25 minutes. Write the test first where it makes sense.
5. **Commit:** small commits are fine because they get squashed. The final squash message must include `Co-authored-by: <Name> <email>` for the navigator.
6. **PR:** the title follows `type(scope): summary [SCN-42]`. Fill in the template: task ID, "Done when" evidence, file count, and screenshots for UI changes. Tick the task checkbox and update the roll-up in `roadmap.md`.
7. **Review:** the navigator reads the diff fresh on GitHub, not from memory of the session, then approves or requests changes.
8. **Merge:** the driver squash-merges once CI is green. The branch is deleted automatically and Linear moves the issue to *Done*.
9. **Rotate:** the other person drives the next task.

### Stacked PRs

Example: B depends on A, and A's PR is still open.

```bash
git switch scn-12-worker-ping            # A's branch
git switch -c scn-13-worker-pool         # B branches from A
gh pr create --base scn-12-worker-ping   # B's PR targets A's branch
```

When A squash-merges, GitHub deletes A's branch and retargets B's PR to `main`. B still carries A's original commits, so rebase them away:

```bash
git fetch origin
git rebase --onto origin/main scn-12-worker-ping scn-13-worker-pool
git push --force-with-lease
```

Rules:
- Merge only bottom-up. A child never merges before its parent.
- Keep stacks shallow, ideally 3 PRs or fewer. If review falls behind, stop stacking and review first.
- If a parent changes during review, rebase its children onto the new tip (`git rebase --update-refs` keeps the whole stack in step).
- Mention the stack in the PR description: `Stacked on #12`.

### Conventional Commits

- Types: `feat`, `fix`, `perf`, `refactor`, `test`, `docs`, `build`, `ci`, `chore`, `spike`.
- The scope is a crate without its `scn-` prefix (`model`, `sync`, `ui`…), or an area (`docs`, `ci`, `python`).
- Breaking changes to the `.scn` format or the CLI use `!` (`feat(format)!: …`) and need a migration note.

### Linear setup

| Item | Setup |
|---|---|
| Team | `Scenima`, key `SCN` |
| Workflow states | Triage → Backlog → Todo → In Progress → In Review → Done; Canceled |
| Projects | One per milestone, `M0 Foundations` … `M9 Release v1.0`, each with the exit criteria from [roadmap.md](roadmap.md). Only the current and next milestone have issues (D-DEV-12) |
| Cycles | 2 weeks, starting Monday, with automatic rollover of unfinished issues |
| Labels | `area/vis` `area/arc` `area/doc` `area/syn` `area/run` `area/ui` `area/pre` `area/ai` `area/exp` `area/dev`; `type/feature` `type/bug` `type/chore` `type/spike` `type/docs` |
| Estimates | None: tasks are already small and uniform |
| GitHub integration | PR ↔ issue linking by branch name or ID; *In Review* when a PR opens, *Done* when it merges |
| GitHub Issues sync | `El3ssar/Scenima` issues sync into Linear *Triage* (outside bug reports). We triage them weekly: accept (becomes a task in an area doc) or close with a comment |

### Closing a milestone

When every exit criterion in [roadmap.md](roadmap.md) holds on `main`:

1. **Prune:** one `docs: close M<N>` PR deletes the milestone's ticked tasks from every area doc, removes their IDs from `Depends` lines, moves unfinished tasks to a later milestone (or deletes them), and marks the milestone column done in the roll-up.
2. **Import:** run `just linear-sync M<N+2>`. It creates the issues for the milestone two ahead and writes their IDs into the docs in a PR.
3. **Close:** mark the Linear project *Completed*.

### Keeping Linear in step with the docs

The docs are the definition and Linear is the status, so a change always starts in the docs. After a PR that adds, rewrites or deletes tasks in an imported milestone merges, run `just linear-sync` (no argument: every imported milestone). It creates issues for new tasks, updates the title, description and relations of issues still in *Backlog* or *Todo*, and cancels issues whose task was deleted. Issues already started are never overwritten; it lists them so we can update them by hand.

### The 3-file rule in practice

- Counted: hand-written `.rs`, `.py`, `.toml`, `.yml`, `.md`, templates and assets authored by us.
- Not counted: the task's own tests (`tests/`, `#[cfg(test)]` modules in a separate file, `python/tests/`), `Cargo.lock`, `uv.lock`, generated registry JSON, `insta` snapshots, and the `docs/dev` tick plus roll-up row.
- A PR may close a chain of stacked tasks only if each task is a separate commit. Prefer one PR per task.
- The `pr-file-budget` check (DEV-018) warns, but doesn't block, when a PR touches more than 3 counted files. The reviewer decides.

### Testing pyramid

| Layer | Tool | Where | Runs |
|---|---|---|---|
| Unit | `cargo test`, `pytest` | every crate, `python/tests` | every PR |
| Snapshot | `insta` | codegen, lifter, `.scn` manifest, OOXML, HTML | every PR |
| Property | `proptest` | model → code → model round trip; op log undo/redo | every PR (CI uses more cases nightly) |
| Golden render | worker renders reference slides; `image-compare` diff with a threshold | `crates/scn-render/tests/golden/` | PRs touching render/sync/python, plus nightly |
| UI | GPUI headless test context | `crates/scn-ui/tests/` | every PR |
| Manual | release checklist | below | every release |

Snapshot updates are reviewed like code (`cargo insta review`). Golden images are regenerated only on purpose, through `just golden-update`, and the PR must say why.

### CI matrix

| Job | Runners | Steps |
|---|---|---|
| `rust` | `ubuntu-24.04`, `macos-14` (arm64) | fmt, clippy `-D warnings`, test (with `rust-cache`) |
| `python` | `ubuntu-24.04` | `uv sync`, `ruff check`, `ruff format --check`, `pytest` |
| `deny` | `ubuntu-24.04` | `cargo deny check` |
| `docs-lint` | `ubuntu-24.04` | `scripts/check_tasks.py`: unique IDs, ≤3 listed files, valid `Depends`, no leftover `?PREFIX(…)` placeholders |
| `pr` | `ubuntu-24.04` | Conventional Commit title, Linear ID present, file-budget warning |
| `golden` | `ubuntu-24.04` | cached uv runtime + TinyTeX, golden render tests |
| `nightly` | both OSes | unsigned `.app` zip and AppImage artifacts from `main` |
| `release` | both OSes | signed and notarized DMG, AppImage, Flatpak bundle, `latest.json` for the updater |

Linux runners install GPUI's build dependencies (`libxkbcommon-dev`, `libwayland-dev`, `libvulkan-dev`, `libfontconfig-dev`, …) and the ffmpeg build dependencies through one `just ci-deps-linux` recipe.

### Release process

1. release-please keeps a release PR open that bumps the version in `Cargo.toml`, `python/pyproject.toml` and `CHANGELOG.md`.
2. Merging it creates the `vX.Y.Z` tag, which triggers `release.yml`. That workflow builds and signs macOS (Developer ID, `notarytool`, stapled) and Linux (AppImage, Flatpak), then uploads the artifacts and the signed `latest.json` updater manifest.
3. A cask bump PR is opened in `El3ssar/homebrew-scenima`, and a Flathub update in the Flathub repo.
4. Run the **release checklist**: fresh install on macOS and Linux; first-run runtime setup; open a sample deck; present; export HTML, PPTX and Keynote; auto-update from the previous version; open an untrusted deck in Restricted mode.

Secrets (stored in GitHub Actions secrets, never in the repo): `APPLE_CERTIFICATE_P12`, `APPLE_CERTIFICATE_PASSWORD`, `APPLE_ID`, `APPLE_TEAM_ID`, `APPLE_APP_PASSWORD`, `UPDATER_SIGNING_KEY`, `SENTRY_DSN`, `LINEAR_API_KEY` (only for the import script, never in CI).

### Packaging choices

- `cargo-packager` builds the `.app`/DMG and the AppImage and provides the signed updater. A spike in DEV-021 confirms it works with GPUI apps; if not, we fall back to `cargo-bundle` + `create-dmg` + `linuxdeploy`, and the spike rewrites this section.
- The app ID is `io.github.el3ssar.Scenima` until we own a domain (see Open questions).

## Open questions

- **Branch protection on a private personal repo.** GitHub Free doesn't offer protected branches or rulesets for private repos. Options: upgrade the owner to GitHub Pro, make the repo public, or move it to an organisation on the Team plan (the org move was deferred earlier). Until then, "required review + CI" is a team convention enforced by us, not by GitHub. Blocks M0 (DEV-008).
- **Apple Developer Program** membership ($99/yr) is needed for signing and notarization. Blocks M9 (DEV-023); nightlies stay unsigned until then.
- **App ID and domain:** `io.github.el3ssar.Scenima` vs. a registered domain such as `app.scenima`. Changing it after the Flathub release is painful. Blocks M9 (DEV-026).
- **Sentry hosting:** sentry.io free tier vs. self-hosted (GlitchTip). Blocks M9 (with ARC-031).

## Tasks

### M0

- [x] **DEV-001** · M0 · Initialise the local git repo, add the repo hygiene files, and push the initial commit with `docs/dev`
  - Files: `.gitignore`, `.gitattributes`, `.editorconfig`
  - Depends: —
  - Done when: `main` on GitHub contains `docs/dev/**` and the three files; `.gitignore` covers `target/`, `.venv/`, `__pycache__/`, `.DS_Store` and `*.scn.autosave`; LFS rules (`*.png` under `tests/golden/`) are in `.gitattributes`.
  - Linear: —
- [ ] **DEV-002** · M0 · Add the dual licence files
  - Files: `LICENSE-APACHE`, `LICENSE-MIT`
  - Depends: DEV-001
  - Done when: both licence texts are present, and the README badge and every crate's `license` field say `MIT OR Apache-2.0`.
  - Linear: —
- [ ] **DEV-003** · M0 · Write CONTRIBUTING.md (setup, workflow, 3-file rule, commits, tests, decision changes)
  - Files: `CONTRIBUTING.md`
  - Depends: DEV-001
  - Done when: a newcomer can go from clone to `just test` passing and understands the PR rules; the doc links to this file and to `docs/dev/README.md`.
  - Linear: —
- [ ] **DEV-004** · M0 · Add the code of conduct and security policy
  - Files: `CODE_OF_CONDUCT.md`, `SECURITY.md`
  - Depends: DEV-001
  - Done when: Contributor Covenant 2.1 is present with a contact address; SECURITY.md describes private reporting, supported versions and response times.
  - Linear: —
- [ ] **DEV-005** · M0 · Add GitHub issue forms (bug report, feature request, config)
  - Files: `.github/ISSUE_TEMPLATE/bug_report.yml`, `.github/ISSUE_TEMPLATE/feature_request.yml`, `.github/ISSUE_TEMPLATE/config.yml`
  - Depends: DEV-001
  - Done when: a new issue on GitHub offers both forms; the bug form asks for OS, version, a log excerpt and steps to reproduce; blank issues are disabled.
  - Linear: —
- [ ] **DEV-006** · M0 · Add the PR template and CODEOWNERS
  - Files: `.github/pull_request_template.md`, `.github/CODEOWNERS`
  - Depends: DEV-001
  - Done when: new PRs show the checklist (task ID, Done-when evidence, counted file list, tests, screenshots, docs tick) and an optional *Decision change* section (what changed, why, options considered, tasks affected); CODEOWNERS assigns both of us to `*`.
  - Linear: —
- [ ] **DEV-007** · M0 · Define labels as code and add a sync workflow
  - Files: `.github/labels.yml`, `.github/workflows/labels.yml`
  - Depends: DEV-001
  - Done when: running the workflow creates the `area/*`, `type/*`, `triage`, `good first issue`, `breaking` and `decision` labels and removes GitHub's defaults.
  - Linear: —
- [ ] **DEV-008** · M0 · Configure repo settings (squash only, auto-delete branches, branch protection or its stand-in)
  - Files: `docs/dev/09-dev-process.md`
  - Depends: DEV-009
  - Done when: merge commits and rebase merges are disabled, head branches are deleted automatically, and either branch protection is on (1 review, required checks) or the open question above is resolved by rewriting the decision; the exact `gh api` commands are recorded in this doc.
  - Linear: —
- [ ] **DEV-009** · M0 · Add the Rust CI workflow (fmt, clippy, test on macOS and Linux)
  - Files: `.github/workflows/ci.yml`, `justfile`
  - Depends: ARC-014
  - Done when: a PR runs `just fmt-check lint test` on `ubuntu-24.04` and `macos-14` with rust-cache, and both pass on `main`.
  - Linear: —
- [ ] **DEV-010** · M0 · Add the Python CI workflow (ruff and pytest via uv)
  - Files: `.github/workflows/python.yml`, `python/ruff.toml`
  - Depends: ARC-015
  - Done when: the workflow runs `uv sync --locked`, `ruff check`, `ruff format --check` and `pytest` on PRs touching `python/**`, and passes.
  - Linear: —
- [ ] **DEV-011** · M0 · Add the cargo-deny workflow
  - Files: `.github/workflows/deny.yml`
  - Depends: ARC-002, DEV-009
  - Done when: licence, advisory, ban and source checks run on PRs and on a weekly schedule, and pass.
  - Linear: —
- [ ] **DEV-012** · M0 · Add `just` recipes and pre-commit hooks
  - Files: `justfile`, `.pre-commit-config.yaml`
  - Depends: DEV-009
  - Done when: `just` lists `fmt`, `fmt-check`, `lint`, `test`, `py-test`, `run`, `docs-lint`, `ci-deps-linux` and `golden-update`; `pre-commit install` runs fmt, ruff and the docs lint on commit.
  - Linear: —
- [ ] **DEV-013** · M0 · Configure Dependabot (cargo, GitHub Actions, uv; weekly, grouped)
  - Files: `.github/dependabot.yml`
  - Depends: DEV-001
  - Done when: Dependabot opens grouped weekly PRs; `gpui-kit`, `gpui*` and `manim` are ignored (upgraded on purpose).
  - Linear: —
- [ ] **DEV-014** · M0 · Set up the Linear workspace (team, states, labels, projects M0–M9, cycles)
  - Files: `docs/dev/09-dev-process.md`
  - Depends: —
  - Done when: everything in the "Linear setup" table exists, both of us are members, and any differences are recorded in this doc.
  - Linear: —
- [ ] **DEV-015** · M0 · Connect Linear to GitHub (PR linking and Issues sync into Triage)
  - Files: `docs/dev/09-dev-process.md`
  - Depends: DEV-014, DEV-001
  - Done when: a test PR on a `scn-N-…` branch moves its issue to In Review and then Done on merge; a test GitHub issue appears in Linear Triage.
  - Linear: —
- [ ] **DEV-016** · M0 · Write the docs task linter and add it to CI
  - Files: `scripts/check_tasks.py`, `.github/workflows/docs-lint.yml`
  - Depends: DEV-001
  - Done when: the script fails on duplicate IDs, more than 3 listed files, unknown `Depends` IDs, unresolved `?PREFIX(…)` placeholders and malformed task blocks; it passes on the current docs; CI runs it on PRs touching `docs/dev/**`.
  - Linear: —
- [ ] **DEV-017** · M0 · Write the Linear sync script, import M0 and M1, and backfill Linear IDs into the docs
  - Files: `scripts/linear_import.py`
  - Depends: DEV-014, DEV-016
  - Done when: `just linear-sync M<N>` (using `LINEAR_API_KEY` from the environment) creates one issue per task in that milestone, with title, milestone project, area label, Done-when and dependencies as "blocked by" relations (dependencies outside the window become links to the docs), and writes the IDs back into the `Linear:` lines; `just linear-sync` with no argument behaves as described in *Keeping Linear in step with the docs*; running it twice changes nothing; M0 and M1 are imported.
  - Linear: —
- [ ] **DEV-018** · M0 · Add PR checks: Conventional Commit title, Linear ID, and a file-budget warning
  - Files: `.github/workflows/pr.yml`, `scripts/pr_file_budget.py`
  - Depends: DEV-009
  - Done when: a PR with a bad title fails; a PR touching more than 3 counted files gets a warning comment (exemptions as in "The 3-file rule in practice").
  - Linear: —

### M2

- [ ] **DEV-019** · M2 · Add the golden render CI job (cached uv runtime and TinyTeX)
  - Files: `.github/workflows/golden.yml`, `justfile`
  - Depends: RUN-040, DEV-012
  - Done when: the job runs on PRs touching `crates/scn-render|scn-sync|python/**` and nightly; the runtime cache makes repeat runs under 5 minutes; a failing diff uploads the expected, actual and diff images as artifacts.
  - Linear: —
- [ ] **DEV-020** · M2 · Run headless GPUI tests in CI on both OSes
  - Files: `.github/workflows/ci.yml`
  - Depends: UI-016
  - Done when: `cargo test -p scn-ui` runs on Linux (no display needed) and macOS in CI and passes.
  - Linear: —
- [ ] **DEV-021** · M2 · Spike, then set up nightly unsigned builds with cargo-packager
  - Files: `.github/workflows/nightly.yml`, `crates/scenima/Cargo.toml`, `docs/dev/09-dev-process.md`
  - Depends: DEV-009
  - Done when: each night `main` produces a macOS `.app` zip and a Linux AppImage as workflow artifacts (and a rolling `nightly` pre-release); the findings about cargo-packager with GPUI are recorded here.
  - Linear: —

### M9

- [ ] **DEV-022** · M9 · Set up release-please (changelog, version bumps for Cargo and Python)
  - Files: `release-please-config.json`, `.release-please-manifest.json`, `.github/workflows/release-please.yml`
  - Depends: DEV-018
  - Done when: merging feat/fix PRs updates a release PR that bumps `Cargo.toml`, `python/pyproject.toml` and `CHANGELOG.md` together.
  - Linear: —
- [ ] **DEV-023** · M9 · Add the release workflow: signed and notarized macOS DMG
  - Files: `.github/workflows/release.yml`, `crates/scenima/Cargo.toml`, `packaging/macos/entitlements.plist`
  - Depends: DEV-021, DEV-022
  - Done when: a tag builds a DMG that passes `spctl --assess` and `stapler validate` on a clean Mac and is uploaded to the GitHub Release.
  - Linear: —
- [ ] **DEV-024** · M9 · Add the Linux AppImage and desktop integration to the release workflow
  - Files: `.github/workflows/release.yml`, `packaging/linux/scenima.desktop`, `packaging/linux/io.github.el3ssar.Scenima.metainfo.xml`
  - Depends: DEV-023
  - Done when: the AppImage launches on Ubuntu 24.04 and Fedora 41, has an icon and file association for `.scn`, and is uploaded to the release.
  - Linear: —
- [ ] **DEV-025** · M9 · Write the Flatpak manifest and submit to Flathub
  - Files: `packaging/flatpak/io.github.el3ssar.Scenima.yml`
  - Depends: DEV-024
  - Done when: `flatpak-builder` builds and runs the app locally (runtime downloads allowed into the sandbox's data dir) and the Flathub submission PR is opened.
  - Linear: —
- [ ] **DEV-026** · M9 · Create the Homebrew tap and cask, with automatic bumps
  - Files: `packaging/homebrew/scenima.rb`, `.github/workflows/release.yml`
  - Depends: DEV-023
  - Done when: `brew install --cask el3ssar/scenima/scenima` installs the latest release; a release opens the bump PR in the tap repo automatically.
  - Linear: —
- [ ] **DEV-027** · M9 · Implement in-app auto-update (signed `latest.json`, user prompt)
  - Files: `crates/scenima/src/update.rs`, `crates/scenima/src/settings.rs`
  - Depends: DEV-023, ARC-021
  - Done when: an installed `vX` sees `vX+1`, shows release notes, updates after the user confirms and relaunches; a tampered manifest is rejected; updates can be turned off in settings; Flatpak builds defer to Flathub.
  - Linear: —
- [ ] **DEV-028** · M9 · Generate a third-party licence bundle (cargo-about) and include it in the app
  - Files: `about.toml`, `about.hbs`
  - Depends: DEV-022
  - Done when: the release builds `THIRD_PARTY_LICENSES.html` covering Rust crates, Python packages and ffmpeg, and "About → Licences" opens it.
  - Linear: —
- [ ] **DEV-029** · M9 · Write the release checklist and do a v1.0.0-rc.1 dry run
  - Files: `docs/dev/09-dev-process.md`
  - Depends: DEV-023, DEV-024, DEV-025, DEV-026, DEV-027
  - Done when: every checklist step passes on macOS and Linux for `v1.0.0-rc.1`, and any issues are filed as tasks.
  - Linear: —
- [ ] **DEV-030** · M9 · Deploy the user docs site to GitHub Pages
  - Files: `.github/workflows/docs-site.yml`
  - Depends: VIS-004
  - Done when: a push to `main` that changes `docs/user/**` publishes the mdBook site, and the README links to it.
  - Linear: —
