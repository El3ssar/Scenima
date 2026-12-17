# Contributing to Scenima

## Pick a task

Foreman keeps the capability map, roadmap and milestone plans in `.milestone/`.
Each milestone starts with a Q&A in Foreman. Once the plan is ready, its tasks
go to Linear. Linear holds only the current milestone's tasks. When a milestone
ends, Linear is emptied and repopulated with the next milestone's tasks after
its Q&A and planning.

Choose a Linear issue and create a short-lived branch from trunk. Use the
branch name suggested by the Linear issue. Keep changes within the paths
listed in the task's `owns` field.

## Linear from an agent session

`.mcp.json` registers one project MCP server, `linear-scenima`, which points at
Linear's hosted MCP endpoint (`https://mcp.linear.app/mcp`). It is meant for
interactive agent sessions such as Claude Code:

- Nothing connects until you approve the server in your client and sign in to
  Linear with OAuth. Use the Scenima workspace, not another one.
- Once authorised, the server can read and write issues with your Linear
  permissions.
- Agents must not create, edit or delete Linear issues without your explicit
  confirmation in the session.
- Foreman workers don't get Linear access. They run without your interactive
  sign-in.

If you don't want it, decline the server when your client asks, or remove it
from your local client settings.

## Make the change

Read [docs/design.md](docs/design.md) before changing behaviour. It holds the
current design only. If a decision changes, rewrite the affected section and
explain the reason in the pull request.

Use Conventional Commits, for example `fix: preserve slide order on export`.
Leave out attribution lines.

## Check locally

Run these checks from the repository root before opening a PR.

```sh
cargo fmt --all --check
cargo clippy --workspace --all-targets -- -D warnings
cargo test --workspace
```

If formatting fails, run `cargo fmt --all` and review the changes.

## Open a pull request

Link the Linear issue in the PR, summarise the change and report which checks
you ran and how they went. After review, squash merge into trunk using a
Conventional Commits message.

Foreman milestone PRs are the exception: merge them with "Create a merge commit". Foreman
counts a milestone as landed only when its audited commit is in `main`'s history, and a
squash merge removes it.
