# Editorial generation and retained artifacts

## Goal
Turn repository evidence into conservative, semi-structured Markdown notes in English and retain local artifacts for both dry-runs and real runs.

## Trigger / Entry
A repository inspection result is ready for analysis and note generation.

## User-Visible Behavior
- call the OpenAI-compatible endpoint using env-provided `LLM_BASE`, `TOKEN`, and `MODEL`
- perform structured repository analysis before final note generation
- generate a title and a 600-1200 word Markdown body with source link and AI disclaimer
- validate note length and required fields before publication
- persist retained note artifacts locally for dry-runs and real runs

## Validation
- LLM requests are driven by structured evidence rather than raw repo dumps
- generated Markdown stays semi-structured, evidence-based, and non-empty
- artifact retention supports operator audit and troubleshooting flows
