# Scenima developer docs

These are **living documents**. They hold every product and engineering decision we have made, and the task lists we work through. Update them in the same PR as the work they describe.

## Map

| File | Area | Task prefix |
|---|---|---|
| [roadmap.md](roadmap.md) | Milestones, exit criteria, progress roll-up | — |
| [00-vision.md](00-vision.md) | Product vision, persona, scope, non-goals | `VIS` |
| [01-architecture.md](01-architecture.md) | Crate layout, process model, data flow, cross-cutting rules | `ARC` |
| [02-document-model.md](02-document-model.md) | Scene model, Manim registry, op log, `.scn` format, assets | `DOC` |
| [03-code-sync.md](03-code-sync.md) | Codegen, tree-sitter lifting, minimal patches, raw code regions, eject | `SYN` |
| [04-runtime-rendering.md](04-runtime-rendering.md) | uv runtime, Python worker pool, render jobs, cache, media playback | `RUN` |
| [05-ui-design.md](05-ui-design.md) | Design system, layout, canvas, inspector, timeline, deck themes | `UI` |
| [06-presenting.md](06-presenting.md) | Present mode, speaker view, viewer, trust / Restricted mode | `PRE` |
| [07-ai.md](07-ai.md) | Provider lanes, MCP tool server, agent UX, ACP, secrets | `AI` |
| [08-export.md](08-export.md) | HTML, PPTX, Keynote | `EXP` |
| [09-dev-process.md](09-dev-process.md) | Git, Linear, PRs, pairing, testing, CI, releases | `DEV` |

## How each area doc is laid out

1. **Summary**: what the area covers, in a few lines.
2. **Decisions**: numbered `D-<PREFIX>-NN`. Each states the current choice and its current rationale (*Why:*). To change one, see [below](#the-docs-describe-the-current-plan-only).
3. **Design**: the details needed to implement it (types, protocols, diagrams, edge cases).
4. **Open questions**: things we know we haven't decided yet. Each one must name the milestone where it blocks progress.
5. **Tasks**: grouped by milestone (`M0`…`M9`).

## Task format

```markdown
- [ ] **RUN-004** · M1 · Spawn a worker and complete a JSON-RPC `ping`
  - Files: `crates/scn-runtime/src/worker.rs`, `python/scenima/worker.py`
  - Depends: RUN-002, RUN-003
  - Done when: an integration test spawns the worker, gets `pong`, and shuts it down cleanly.
  - Linear: —
```

Rules:

- **ID**: `<PREFIX>-<NNN>`, unique and never reused, even after the task is deleted.
- **At most 3 hand-written files per task.** These don't count: the task's own test files, lockfiles, generated files (registry JSON, snapshots), and the checkbox tick in these docs. If a task needs more, split it into tasks that build on each other.
- **Status**: `[ ]` todo, `[x]` done. While a task is in progress, add `🚧 @who` after the title. Tick the box in the PR that finishes the task.
- **Depends**: task IDs from any area. Nobody starts a task until everything it depends on is ticked or in review (then stack on it, D-DEV-11). Once a dependency is pruned at milestone close, its ID is removed from `Depends`.
- **Done when**: a check anyone can verify (a test, a command, a visible behaviour).
- **Linear**: fill in the Linear issue ID (for example `SCN-42`) once the task is imported. From then on Linear tracks the task's status; this file holds its definition.
- **Spike** tasks are time-boxed experiments. Their finding is folded into the area doc's decisions or Design section; they produce no production code.

## The docs describe the current plan only

People and AI agents read these docs at the start of every task, so they hold only what is true **now**. History lives in git and in PRs, never as appendices here.

- **Change a decision by rewriting it in place.** Keep its ID (`D-RUN-13`) so references still work, and replace its text and *Why:* with the new version. Don't leave the old wording, a "superseded" note or a changelog behind.
- **Record the reason in the PR, not the doc.** A PR that changes a decision gets the `decision` label and fills in the template's *Decision change* section: what changed, why, the options considered, and which tasks were added, rewritten or deleted. `gh pr list --label decision --state merged` is the decision history, and `git log -S "D-RUN-13" -- docs/dev` shows a decision's earlier wording.
- **Fix the plan in the same PR.** Update the Design text, add tasks, rewrite or delete obsolete ones, and fix `Depends` lines. Delete dropped tasks outright; don't strike them through.
- **Fold results in instead of appending them.** A spike's finding rewrites the decision or Design section it informs. An answered open question is deleted, and its answer becomes part of a decision.
- **Prune when a milestone closes.** One `docs:` PR deletes the milestone's ticked tasks from every area doc (Linear and git keep them), removes their IDs from `Depends` lines, moves or deletes its unfinished tasks, and marks the milestone done in the roll-up. See *Closing a milestone* in [09-dev-process.md](09-dev-process.md).
- **Keep each area doc under ~600 lines.** If one grows past that, replace Design detail that the code now documents with a link to the code, or split the area.

A small clarification that doesn't change a decision needs no label.

## Shared vocabulary

- **Deck**: a whole presentation, stored as a `.scn` file.
- **Slide**: one Manim scene inside a deck.
- **Step**: one click inside a slide. It plays one or more animations.
- **Object**: anything on a slide: a Manim object (`Mobject`), an image, a video, a plot, a code block, or a raw code region.
- **Raw code region**: Python the lifter can't map to the model. It is kept exactly as written and shown on the canvas as one opaque object.
- **Eject**: turn a whole slide into plain code that the user edits by hand.
- **Lifting**: parsing Python back into the scene model.
- **Op**: a typed edit in the operation log. Every change goes through ops, whether it comes from the GUI, the code editor or an AI.
- **Present-ready**: a `.scn` file that has its rendered clips embedded, so it plays without the Python runtime.
- **Registry**: the machine-generated catalogue of Manim classes and their parameters.
