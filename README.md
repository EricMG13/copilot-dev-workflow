# copilot-dev-workflow

A multi-agent development workflow, packaged so GitHub Copilot can rebuild it for itself.

The workflow splits software work between a coordinator that plans and never writes code, Sonnet implementers, Opus reviewers and a cross-vendor pre-merge reviewer. It was built on other AI coding clients. This repository holds a sanitised copy of that setup, a set of vendored skills, and one prompt that tells Copilot how to turn them into native Copilot instructions, custom agents, skills, hooks and workflows.

## Status

The repository currently holds the inputs and the prompt. The Copilot files listed under "Built by Copilot" below do not exist until Copilot has run `PROMPT.md` and its pull request has been merged.

## How to run it

Pick one:

1. **Copilot coding agent.** Open a new issue in this repository, paste the full contents of [`PROMPT.md`](PROMPT.md) as the body, and assign the issue to Copilot. It opens a pull request.
2. **Copilot agent mode (VS Code or CLI).** Open the repository and send: `Use PROMPT.md`.

Then review the pull request against the "Acceptance criteria" checklist at the end of `PROMPT.md`. Copilot does not merge; you do.

## Reuse in another repository

Once the pull request is merged, copy two things into the target repository:

- the `.github/` folder
- `AGENTS.md`

The result is written to stand alone: nothing in those files reads from `source/`. Start a task there by asking the `coordinator` agent, or the `dev` skill, for an outcome.

## Model routing

| Agent | Job | Model | Effort |
| :--- | :--- | :--- | :--- |
| `coordinator` | Plans, briefs, dispatches; writes no code | GPT-6 Astra | medium |
| `mx-scaffold` | Mechanical work from a complete spec | Claude Sonnet 5.5 (fallback GPT-6 Luna) | low |
| `mx-feature` | All other implementation and fixes | Claude Sonnet 5.5 (fallback GPT-6 Luna) | medium |
| `mx-precise` | Review of each task | Claude Opus 5.5 | high |
| `mx-invariants` | Ordering and state-transition review | Claude Opus 5.5 | high |
| `mx-autonomous` | Root-cause plan for the second fix round | Claude Opus 5.5 | high |
| `mx-adversary` | Audit of money, concurrency, security and auth code | Claude Opus 5.5 | xhigh |
| `mx-advisor` | Read-only critique of a plan before dispatch | Claude Opus 5.5 | high |
| `mx-architect` | Pre-merge review and development documents | GPT-6 Sol (fallback Claude Opus 5.5, xhigh) | high |
| `explore` | Read-only file and symbol search (the source project's Haiku agent; Copilot has none, so the cheapest listed model, unverified) | GPT-6 Luna | low |

Implementers are the only agents that edit code. Reviewers are read-only. The exact Copilot model strings and effort level names are resolved by Copilot when it runs the prompt, and its pull request states which were confirmed.

## Vendored skills

| Group | Skills | Licence |
| :--- | :--- | :--- |
| Process | `subagent-driven-development`, `writing-plans`, `executing-plans`, `test-driven-development`, `systematic-debugging`, `verification-before-completion`, `requesting-code-review`, `receiving-code-review`, `dispatching-parallel-agents`, `finishing-a-development-branch`, `using-git-worktrees`, `brainstorming` | MIT |
| Minimal solutions | `ponytail`, `ponytail-review`, `ponytail-audit`, `ponytail-debt`, `ponytail-help` | MIT |
| Review | `adversarial-reviewer`, `confidence-review`, `rewrite-tournament`, `security-review`, `sweep` | MIT |
| Planning and structure | `prior-art`, `project-gates`, `grilling`, `codebase-design`, `domain-modeling`, `resolving-merge-conflicts` | MIT |
| Design | `impeccable` (design, critique and polish), `unslop` (removes AI-looking interface tells) | Apache-2.0, CC-BY-4.0 |

Implementers apply `ponytail`, and `ponytail-review` runs on the diff before merge. UI work uses the two design skills together with the owner's design rules.

One skill is written for this repository rather than vendored: `design-grill` (MIT, as the repository), which interviews the owner about screenshots one question at a time and proposes findings and taste rules. It writes no tracked file. `impeccable`'s live-browser and hook scripts need Node and may not run on the Copilot cloud agent; Copilot's pull request states whether they did.

## Layout

```text
.
├── PROMPT.md                  the instruction given to Copilot
├── README.md
├── LICENSE                    MIT
├── THIRD-PARTY-NOTICES.md     upstream licences for vendored skills
├── .github/
│   ├── scripts/               check_skills.py, extended by Copilot
│   ├── workflows/             validate.yml (exists), extended by Copilot;
│   │                          copilot-setup-steps.yml is built by Copilot
│   └── skills/                vendored skills, adapted in place by Copilot
└── source/                    reference input only, never loaded as instructions
    ├── rules/                 the workflow rules as written for other clients
    ├── agents/                the role prompts (eight `mx-*` in two dialects, plus the Claude `Explore` agent)
    ├── commands/              advisor, dev and pr-manager commands
    ├── skills-project/        dev and pr-manager skills
    ├── workflow/              coordinator specification, PR manager ruling
    ├── hooks/                 dependency guard and its tests
    ├── model-matrix.md
    ├── settings-review.md     settings per client, mapped to Copilot
    └── xloop.json             round limits for the cross-vendor loop
```

### Built by Copilot

| Path | Purpose |
| :--- | :--- |
| `.github/copilot-instructions.md`, `AGENTS.md` | Always-on rules |
| `.github/agents/*.agent.md` | The ten agents in the table above |
| `.github/skills/dev`, `advisor`, `pr-manager` | Entry points for the coordinator, plan critique and PR management |
| `.github/hooks/` | Dependency guard and secret scan |
| `.github/workflows/copilot-setup-steps.yml` | Cloud-agent environment (built by Copilot) |
| `.github/workflows/validate.yml`, `.github/scripts/` | Existing repository checks; Copilot extends them with the agent validator, private-content check and hook tests |
| `.github/instructions/code-review.instructions.md` | Scope and severity for Copilot code review |
| `VERIFICATION.md` | One ledger line per task |

## Licence

This repository is MIT; see [`LICENSE`](LICENSE). Skills under `.github/skills/` that come from other projects keep their own licences and copyright lines: MIT for most, Apache-2.0 for `impeccable` and CC-BY-4.0 for `unslop`. All are listed in [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md).
