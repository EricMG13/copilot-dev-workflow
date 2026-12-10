<!-- Source copy for adaptation; sanitised. Not loaded by Copilot. -->
# Claude Reasoning & Model Matrix (Sonnet 5.5, Opus 5.5, Fable 5.2)

Reference table; the rules that use it live in the global rules file. Updated 2026-11-25 (mx-advisor; Fable 5.2 price; earlier: 2026-10-28 third fix round without Fable) against Anthropic's Sonnet 5.5 / Opus 5.5 guidance. Each row is an agent.

| Agent | Model (ID) | Effort | Role | Best for |
| :--- | :--- | :--- | :--- | :--- |
| `mx-scaffold` | Sonnet 5.5 (`claude-sonnet-5-5`) | `low` | Scaffolding & scripts | Configs, pre-commit rules, docstrings, regex, test fixtures, gate scaffolding |
| `mx-feature` | Sonnet 5.5 | `medium` | Rapid feature coding | Standard endpoints, UI wiring, routine bug fixes, PR drafts, scoped re-reviews |
| `mx-precise` | Opus 5.5 (`claude-opus-5-5`) | `medium` | Task review (read-only) | Default task reviewer: spec compliance, then quality; critical paths, deterministic calculations, strict diff limits |
| `mx-invariants` | Opus 5.5 | `high` | Invariant review (read-only) | Race conditions, state transitions, spend reconciliation, row locking |
| `mx-autonomous` | Opus 5.5 | `high` | Long-horizon investigation (read-only) | Cross-cutting root-cause debugging, phased-plan review across callers, third-fix-round root cause and fix plan |
| `mx-adversary` | Opus 5.5 | `xhigh` (cap) | Adversarial audit | Pre-merge security review, two-connection race verification (read-only) |
| `mx-architect` | Fable 5.2 (`claude-fable-5-2`) | `high` (cap) | Pre-merge review; docs, plans, specs | The only Fable agent (owner, 2026-12-01): whole-branch pre-merge review, and writing every document that leads to app development (specs, plans, decision records, design rulings, session/stage briefs). Small-task docs go to the controller or `mx-feature`. No session or controller runs on Fable |
| `mx-advisor` | Opus 5.5 | `high` | Plan critique (read-only) | `/advisor`: conflicts, gaps and wrong splits in a plan before dispatch; no Write tool. Moved off Fable 2026-12-01 |
| `mx-escalate` | Fable 5.1 | `high` | Escalated fixer (retired) | Not dispatched since 2026-10-28 (owner); its agent file was moved to a disabled folder on 2026-11-15 so no session can dispatch it |

Fable fallback (owner, 2026-11-26): when Fable usage is exhausted (a dispatch refused for a usage limit), re-dispatch the same `mx-architect` with the Agent tool override `model: opus`, `effort: xhigh` (Opus 5.5). Note the substitution in the report. Return to Fable when usage resets.

Price per MTok in/out: Sonnet 5.5 $2/$10 · Opus 5.5 $4/$20 · Fable 5.2 $8/$40 · Fable 5.1 $10/$50. Judge cost per completed task, not per token.

Owner rule, 2026-10-14: all implementation and fixes run on Sonnet (`mx-scaffold`, `mx-feature`); after two failed Sonnet fix rounds, `mx-autonomous` writes a root-cause fix plan and a fresh `mx-feature` executes it; there is no fourth round (owner, 2026-10-28, replacing `mx-escalate`). The Opus rows above review or investigate only and have read-only tools; `mx-precise`, `mx-invariants` and `mx-autonomous` are no longer implementation targets.

Why this shape (Anthropic guidance): Opus 5.5 at `medium` matches Opus 5 at `high` on multistep coding with about half the tokens, so long multi-file investigation and review go to Opus 5.5 rather than Fable; Sonnet `xhigh`/`max` are for measured gains only and hard work goes to Opus; Fable is kept for architecture and the final review, where it is the most capable model available.

```text
1. ARCHITECTURE & GOVERNANCE   mx-architect   (Fable 5.2 @ high): contracts, plans, whole-branch review
        │
2. FEATURE DIFFS & SCAFFOLDING  mx-scaffold / mx-feature  (Sonnet 5.5 @ low / medium)
        │
3. TASK REVIEW                 mx-precise  (Opus 5.5 @ medium, review only)
        │
   FIX ROUND 3 (last)           mx-autonomous plan → fresh mx-feature  (Opus 5.5 @ high → Sonnet 5.5 @ medium)
        │
4. ADVERSARIAL AUDIT            mx-adversary  (Opus 5.5 @ xhigh, read-only)
```

Tested 2026-11-25: `CLAUDE_CODE_SUBAGENT_MODEL=sonnet` in `settings.json` does not override these models; `mx-precise` ran as Opus 5.5 and `mx-advisor` as Fable 5.2 (self-reported).
