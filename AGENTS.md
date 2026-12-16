# Agent guide

Scenima is a Rust/GPUI desktop app for building Manim presentations.

- Read `docs/design.md` before changing behaviour. It holds the current design only.
- The plan is Foreman's: `.milestone/` holds the capability map, the roadmap and the active milestone plan. Change your task's `owns` paths only.
- Before you finish, run `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings` and `cargo test --workspace`.
- Commits follow Conventional Commits. Don't add attribution lines.
- Never commit secrets. Keys live in the OS keychain or in CI secrets.
