# Trending discovery and candidate selection

## Goal
Fetch GitHub Trending repositories, parse ranked candidates, and deterministically select the highest-ranked eligible repository that has not already been published successfully.

## Trigger / Entry
A daemon run reaches the discovery phase or an operator triggers a manual run.

## User-Visible Behavior
- fetch the GitHub Trending repositories page and capture raw fetch metadata
- parse repository full names and URLs while preserving page order as rank
- fail gracefully and log enough metadata when parsing breaks
- compare candidates against persistent publication history and retry cooldown state
- select exactly one highest-ranked eligible repository or record a no-candidate result

## Validation
- parser behavior is fixture-driven and resilient to expected markup variations
- published repositories are never selected again
- failed repositories stay suppressed for the configured 24-hour cooldown before retry
