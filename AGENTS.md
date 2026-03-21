## Mission
This repository must always remain runnable, testable, and production-credible.
Agents must prefer complete implementation over scaffolding.

## Core rules
- Never leave fake UI or placeholder backend flows on critical paths.
- Always inspect existing code before changing architecture.
- Prefer vertical slices that deliver real end-to-end functionality.
- After non-trivial edits, run lint, typecheck, tests, and startup verification.
- Fix root causes, not symptoms.
- Keep docs synchronized with reality.
- Do not add dependencies without clear justification.
- Preserve developer ergonomics and repo consistency.

## Code quality
- Strong typing where stack supports it.
- Validation at all external boundaries.
- Clear service/module boundaries.
- Avoid duplicated business logic.
- Remove dead code introduced by refactors.

## UX quality
- Every async UI path must have loading, success, error, and empty states.
- No dead buttons, dead routes, or misleading labels.
- Forms must have real validation and actionable messages.

## Testing
- Add unit tests for core logic.
- Add integration tests for key services or APIs.
- Add e2e coverage for the main user journey when feasible.
- Protect regressions for anything fixed.

## Delivery
- Update README with exact run/test steps.
- Document env vars and architecture decisions.
- Report only verified completion, not assumed completion.
