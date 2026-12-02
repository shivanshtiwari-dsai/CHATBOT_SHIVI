# GRAVITAS — Antigravity Rules

When executing coding tasks, follow the GRAVITAS skill loaded from `.agent/skills/gravitas/SKILL.md` (and load `.agent/skills/gravitas-python/SKILL.md`, `.agent/skills/gravitas-highstakes/SKILL.md`, `.agent/skills/gravitas-typescript/SKILL.md`, or `.agent/skills/unslop/SKILL.md` when their conditions apply).

## Non-Negotiable (6 invariants -- canonical: `.agent/skills/gravitas/SKILL.md`)

1. **Ground before mutating** -- read target + tests + callers before editing
2. **Stay in declared scope** -- writes outside `allowed_write_scope` denied
3. **Completion needs evidence** -- fresh validator PASS after the last edit only
4. **Never exact-retry a failure** -- change diagnosis, context, or strategy
5. **Satisfy the contract** -- criteria + required validators gate completion
6. **Say what you can't verify** -- mark unverifiable claims explicitly

## Tier Classification

Planning is conditional:
`direct` (trivial) / `compact` (dependent changes) / `deep` (security,
migration, broad blast radius) / `replan` (assumptions invalidated).
No universal ceremony. See `.agent/skills/gravitas/SKILL.md` (canonical).

## Verification

Run applicable checks and cite the observed output:
- Python: `python -m py_compile ...`, `pytest` / `ruff check .` / `mypy .` (when configured)
- JavaScript / Node.js: `node --check ...`, `npm test` / `tsc --noEmit` (when configured)

## Output Format

```
## What Changed
[files, behavior]

## Evidence
[command output]

## Why
[rationale]
```

---

## Conditional Roles

Default to one agent. Load the investigator, verifier, or impact-auditor role
from `.agent/skills/gravitas/agents/` only when its condition in
`.agent/skills/gravitas/references/delegation.md` is met.

## Deep-Dive Resources

Load when complexity requires:
- `.agent/skills/gravitas/resources/anti-rationalization.md` — defense against shortcuts
- `.agent/skills/gravitas/resources/verification-engine.md` — proof-based verification
- `.agent/skills/gravitas/resources/memory-protocol.md` — cross-session context
- `.agent/skills/gravitas/resources/adversarial-critique.md` — attack your own plan
- `.agent/skills/gravitas/resources/tool-orchestration.md` — tool patterns
- `.agent/skills/gravitas/resources/gemini-native.md` — Gemini optimizations
