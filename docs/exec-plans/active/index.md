# Ralph Loop Task Queue

This queue is the task-level promotion source of truth for mina-github-trend.

Only task files in this directory that contain a `taskmeta` JSON block are eligible for automatic selection, evaluation, and promotion.

## Current recommended sequence
1. `011-daemon-lifecycle-control-plane-foundation.md` -> Prepare the minimum foundation needed to deliver the first daemon lifecycle and control plane slice without broadening into the full feature.
2. `012-daemon-lifecycle-control-plane-first-vertical-slice.md` -> Implement the first promotion-ready daemon lifecycle and control plane slice.
3. `013-daemon-lifecycle-control-plane-acceptance-and-edge-coverage.md` -> Close the remaining daemon lifecycle and control plane acceptance, edge-case, and coverage gaps.
4. `014-trending-discovery-selection-foundation.md` -> Prepare the minimum foundation needed to deliver the first trending discovery and candidate selection slice without broadening into the full feature.
5. `015-trending-discovery-selection-first-vertical-slice.md` -> Implement the first promotion-ready trending discovery and candidate selection slice.
6. `016-trending-discovery-selection-acceptance-and-edge-coverage.md` -> Close the remaining trending discovery and candidate selection acceptance, edge-case, and coverage gaps.
7. `017-workspace-management-static-inspection-foundation.md` -> Prepare the minimum foundation needed to deliver the first workspace management and static repository inspection slice without broadening into the full feature.
8. `018-workspace-management-static-inspection-first-vertical-slice.md` -> Implement the first promotion-ready workspace management and static repository inspection slice.
9. `019-workspace-management-static-inspection-acceptance-and-edge-coverage.md` -> Close the remaining workspace management and static repository inspection acceptance, edge-case, and coverage gaps.
10. `020-editorial-generation-retained-artifacts-foundation.md` -> Prepare the minimum foundation needed to deliver the first editorial generation and retained artifacts slice without broadening into the full feature.
11. `021-editorial-generation-retained-artifacts-first-vertical-slice.md` -> Implement the first promotion-ready editorial generation and retained artifacts slice.
12. `022-editorial-generation-retained-artifacts-acceptance-and-edge-coverage.md` -> Close the remaining editorial generation and retained artifacts acceptance, edge-case, and coverage gaps.
13. `023-minakeep-publishing-run-history-foundation.md` -> Prepare the minimum foundation needed to deliver the first minakeep publishing and run history slice without broadening into the full feature.
14. `024-minakeep-publishing-run-history-first-vertical-slice.md` -> Implement the first promotion-ready minakeep publishing and run history slice.
15. `025-minakeep-publishing-run-history-acceptance-and-edge-coverage.md` -> Close the remaining minakeep publishing and run history acceptance, edge-case, and coverage gaps.
16. `026-docker-operator-operations-foundation.md` -> Prepare the minimum foundation needed to deliver the first docker and operator operations slice without broadening into the full feature.
17. `027-docker-operator-operations-first-vertical-slice.md` -> Implement the first promotion-ready docker and operator operations slice.
18. `028-docker-operator-operations-acceptance-and-edge-coverage.md` -> Close the remaining docker and operator operations acceptance, edge-case, and coverage gaps.
19. `029-hardening-and-maintenance.md` -> Close the reliability, security, and automation gaps after the mina-github-trend feature slices land.

## Operating rule

A task may be promoted only when all of the following are true:

- deterministic checks pass
- the evaluator marks the task as `done`
- the evaluator recommends promotion
- the task metadata declares a `next_task_on_success`, or explicitly declares that the queue ends here

## When this queue ends

When the active sequence is exhausted, do not continue with ad hoc prompts alone.
Update the relevant product specs and design docs first, then seed the next active queue for the next feature wave.
