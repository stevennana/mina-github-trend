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
| Discovery and selection | Planned | Deterministic ranking, duplicate prevention, and cooldown retry |
| Editorial generation | Planned | Semi-structured 600-1200 word Markdown with disclaimer |
| Publication | Planned | Private-by-default Minakeep note creation with retained artifacts |
| Docker operations | Planned | Dockerfile plus Compose path in v1 |

## Architecture Layer Scores
| Area | Grade | Notes |
|---|---|---|
| Repo structure | Planned | Clean-architecture scaffold plus docs-first task queue |
| CLI contract | Planned | Rich Typer surface with lifecycle, ops, and inspection groups |
| Runtime model | Planned | Single daemon plus Unix socket control plane |
| External boundaries | Planned | GitHub, LLM, and Minakeep stay behind adapters |

## Immediate Quality Priorities
- keep docs, Make targets, and Ralph contracts aligned
- prove runtime startup and cleanup early because the app owns durable state
- keep parser and selection logic highly fixture-driven
- keep Rich output stable enough for CLI E2E assertions
