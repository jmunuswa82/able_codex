# Architecture

## Design

```mermaid
flowchart TD
    A[CLI request] --> V[Validate inputs]
    V --> I[Workspace inventory and bounded context]
    V --> G[Authorized local gate runner]
    I --> D[Dry-run or advisory role plan]
    D --> P[Explicitly authorized provider adapter]
    G --> E[JSON evidence]
    P --> E
    D --> E
```

- CLI: argument validation, exit status, explicit consent and reports.
- Core: configuration, bounded inventory, limited heuristic scan, subprocess adapter, and evidence serialization.
- Agent layer: fixed specialist roles, explicit file selection, deterministic byte budgets, and provider-specific command adapters.
- Validation: standard-library unit tests cover key boundaries, and CI exercises the platform matrix.

## Decisions and tradeoffs

- Python 3.11+, stdlib TOML and unittest: minimizes runtime setup. The initial CLI does not implement a daemon, hosted backend or proprietary API.
- Local quality gates are explicitly authorized command arrays, never shell pipelines or model-generated commands. A trusted project can still execute arbitrary code through tests.
- Advisory agents are independent single calls, not an autonomous implementation loop. Outputs require human review.
- No model fallback between vendors, automatic spending, credential collection or account sharing.
- Context byte budgets provide predictable input construction but not hard model-token or cost limits.
- Report status measures observed subprocess exit codes, not correctness of generated recommendations.

## Remaining risks

Provider integrations depend on local installed versions and account configuration. Cross-platform execution awaits CI evidence. File inventory is capped and does not implement a full ignore language; sensitive filename heuristics cannot catch all confidential content. The scan does not follow symlinks under ordinary stable filesystem conditions; hostile concurrent filesystem changes are out of scope. Output capture is bounded but temporary files can grow until a subprocess exits or times out.
