# ABLE Codex

Evidence-driven AI-assisted software engineering and quality gates.

ABLE Codex helps independent developers and engineering teams turn AI-assisted coding into a verifiable workflow. The initial release candidate is a portable Python CLI with trusted local checks, small-context advisory agents and machine-readable evidence. The project is independently maintained; it is not affiliated with the makers of Claude or Codex.

## Status

**Early-stage v0.1.0 implementation.** This is not an autonomous production agent or a proven ecosystem dependency. See the [architecture](docs/ARCHITECTURE.md), [security guidance](SECURITY.md), [contributing guide](CONTRIBUTING.md) and [roadmap](docs/ROADMAP.md).

## Installation

Python 3.11 or later is required. No third-party runtime dependencies are needed.

```sh
git clone https://github.com/jmunuswa82/able_codex.git
cd able_codex
python -m pip install .
able --version
```

Without installation, from this directory use `python -m able_codex` instead of `able`.

## Quick start

```sh
able inspect
able scan
able verify --allow-exec --report .able/verification.json
able advise --role architect --role tester --task "Review this project's release risks" --file AGENTS.md --report .able/advice-plan.json
```

The last command is a dry run: it plans bounded prompts without calling a provider. For another trusted workspace, use `able --root PATH init` to create a starter configuration. Review and adapt its command arrays to that project's actual checks before running verify.

| Command | Behavior |
| --- | --- |
| inspect | Bounded file inventory without file contents |
| scan | Heuristic credential-pattern scan; reports filenames and rule IDs |
| init | Creates an example TOML quality-gate configuration without overwriting |
| verify | Runs explicitly authorized argv-based checks, with timeouts and JSON status |
| advise | Builds one prompt per selected role, optionally routes to an expressly authorized provider |

Check exit codes: 0 = success or completed dry run; 1 = required gate/provider failure or scan findings; 2 = invalid input or setup error. Dry-run status is NOT_RUN, never a model-execution pass. Optional failures remain visible in the report. Configuration must include at least one required check.

### Advisory AI integrations

Install and authenticate the official Claude Code or Codex CLI separately using your own authorized account. Use only non-confidential, approved inputs.

```sh
able advise --provider claude --allow-provider --include-output --role reviewer --task "Review these standards" --file AGENTS.md
able advise --provider codex --allow-provider --include-output --role tester --task "Propose regression tests" --file AGENTS.md
```

Claude uses print mode with plan permissions and an empty built-in tool list; Codex uses noninteractive execution with the read-only sandbox. Each provider runs in a new temporary working directory, not the target repository. This is not an OS-level confidentiality boundary: local provider settings, hooks, credentials and capabilities remain relevant. No automatic execution of suggested changes takes place.

Context contains the task, role instructions, explicitly chosen UTF-8 file contents and a bounded workspace filename inventory. The byte budget is a deterministic **prompt-byte limit**, not a tokenizer estimate or billable-token guarantee. Provider authorization is required, and response inclusion is opt-in because it may expose sensitive information. Provider output is not independently verified. The adapters' local orchestration is tested with mocks; authenticated end-to-end provider sessions have not been verified.

See [Claude Code CLI documentation](https://code.claude.com/docs/en/cli-reference) and [Codex CLI documentation](https://developers.openai.com/codex/cli/reference) for current provider behavior.

## Development and checks

```sh
python -m unittest discover -s tests -v
python -m compileall -q able_codex tests
python -m able_codex verify --allow-exec
```

GitHub Actions is configured to test Linux, macOS and Windows on Python 3.11–3.13 and build distribution artifacts after tests pass. Matrix configuration is not proof of successful execution; see [Actions](https://github.com/jmunuswa82/able_codex/actions) for actual results.

## Community and impact

The goal is to make structured AI-assisted development, quality engineering and reusable verification practices accessible to developers. Reliable test evidence, safe permissions and honest status reporting take priority over automated change volume. No verified download, dependent repository, external contributor or production adoption metrics are claimed.

See [open-source stewardship and Claude for Open Source](docs/OPEN_SOURCE_STEWARDSHIP.md) for official program links, responsible contribution guidelines and eligibility context. See [validation evidence](docs/VALIDATION.md) for implementation checks. ABLE Codex does not claim program approval or eligibility.

## Maintainer and license

Jayakumar M — quality engineering and software architecture professional with 17+ years of experience across Android/AOSP, embedded systems, IoT, GNSS, test automation and AI quality evaluation.

Released under the [Apache License 2.0](LICENSE).
