# DESIGN.md

## Purpose
Capture the top-level design direction for mina-github-trend and point to the deeper design docs that define the real constraints.

## Current Design Themes
- stable operator control over a background service without depending on a host-specific init system
- evidence-first repository summarization with conservative prompts and validation
- narrow adapters for each external boundary so tests stay local and deterministic by default
- one container equals one daemon process, with mounted state and log volumes

## Source of Truth
Detailed rules belong in:
- `ARCHITECTURE.md`
- `docs/design-docs/`
- `docs/product-specs/`
- `docs/exec-plans/`
