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
| [adr/](adr/) | Architecture Decision Records: how we change decisions | `ADR-NNNN` |

## How each area doc is laid out

1. **Summary**: what the area covers, in a few lines.
2. **Decisions**: numbered `D-<PREFIX>-NN`, each with a short rationale. Once a decision is accepted, change it only through an ADR (see below).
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

- **ID**: `<PREFIX>-<NNN>`, unique and never reused. If a task is dropped, strike it through (`~~…~~`) and say why; don't delete it.
- **At most 3 hand-written files per task.** These don't count: the task's own test files, lockfiles, generated files (registry JSON, snapshots), and the checkbox tick in these docs. If a task needs more, split it into tasks that build on each other.
- **Status**: `[ ]` todo, `[x]` done. While a task is in progress, add `🚧 @who` after the title. Tick the box in the PR that finishes the task.
- **Depends**: task IDs from any area. Nobody starts a task until everything it depends on is ticked.
- **Done when**: a check anyone can verify (a test, a command, a visible behaviour).
- **Linear**: fill in the Linear issue ID (for example `SCN-42`) once the task is imported. From then on Linear tracks the task's status; this file holds its definition.
- **Spike** tasks are time-boxed experiments. They produce a written finding in the area doc, not production code.

## Changing a decision

Plans change. To change a decision:

1. Copy [adr/0000-template.md](adr/0000-template.md) to `adr/NNNN-short-title.md` and describe the context, the options, the decision and its consequences.
2. In the area doc, mark the old decision `Superseded by ADR-NNNN` and add the new one.
3. Update the affected tasks: add new ones, strike obsolete ones, and fix `Depends` lines.
4. All of this goes in one PR, which the other person approves.

You don't need an ADR for small clarifications that don't change a decision.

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
