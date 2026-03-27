# QUALITY_SCORE.md

## Purpose
Track the current quality level of product domains and architectural layers so agent work can target the weakest areas first.
Quality scores should reflect both implemented behavior and how convincingly the test strategy proves it.

## Rubric
- **0** nonexistent
- **1** sketched only
- **2** scaffoldable and specified
- **3** functional and reasonably verified
- **4** strong, legible, and difficult to accidentally regress

## Product Domain Scores
| Area | Grade | Notes |
|---|---|---|
| Discovery and selection | 4 | Deterministic parsing/ranking, duplicate prevention, persisted retry cooldown, and daemon-backed CLI proof |
| Editorial generation | 3 | Two-step structured analysis plus validated Markdown retention with mocked end-to-end coverage; live quality still depends on the configured LLM endpoint |
| Publication | 3 | Private-by-default Minakeep publication, exact request shape, retry exhaustion handling, and persisted run/repository history |
| Docker operations | 3 | Docker/Compose operator contract is documented, repo-tested, and previously live-validated; promotion gates still rely on host-side `worker-smoke` plus CLI E2E rather than a live container boot every run |

## Architecture Layer Scores
| Area | Grade | Notes |
|---|---|---|
| Repo structure | 4 | Clean boundaries, docs-first task queue, and Ralph promotion harness are in active use |
| CLI contract | 4 | Lifecycle, ops, and inspection commands are implemented with Rich output and CLI E2E coverage |
| Runtime model | 3 | Single daemon, local control-plane fallbacks, startup repair, and required smoke proof are in place; the smoke path is still bootstrap-oriented |
| External boundaries | 4 | GitHub, LLM, and Minakeep stay behind adapters with deterministic fixture coverage and exact request/response shaping |

## Immediate Quality Priorities
- keep hardening docs and doc-backed tests aligned with the current runtime and security contract
- preserve `make worker-smoke` as the narrow runtime boot proof while keeping full mocked operator flows inside `make verify`
- record bounded debt explicitly instead of letting it hide in evaluator history or stale docs
- keep Rich output stable enough for CLI E2E assertions
