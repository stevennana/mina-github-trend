from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from mghtrend.domain.discovery import RepositoryRecord, SelectionDecision, TrendingCandidate


class SelectionStore(Protocol):
    def upsert_repository_observation(
        self,
        candidate: TrendingCandidate,
        *,
        seen_at: str,
    ) -> RepositoryRecord: ...

    def list_introduced_repositories(self) -> set[str]: ...

    def list_retry_suppressed_repositories(self, *, as_of: str) -> set[str]: ...


class DiscoverySelectionService:
    def __init__(self, store: SelectionStore) -> None:
        self.store = store

    def observe_and_select(
        self,
        candidates: Iterable[TrendingCandidate],
        *,
        seen_at: str,
    ) -> SelectionDecision:
        materialized_candidates = tuple(candidates)
        self.remember_candidates(materialized_candidates, seen_at=seen_at)
        return self.select_candidate(materialized_candidates, seen_at=seen_at)

    def remember_candidates(
        self,
        candidates: Iterable[TrendingCandidate],
        *,
        seen_at: str,
    ) -> None:
        for candidate in candidates:
            self.store.upsert_repository_observation(candidate, seen_at=seen_at)

    def select_candidate(
        self,
        candidates: Iterable[TrendingCandidate],
        *,
        seen_at: str,
    ) -> SelectionDecision:
        introduced = self.store.list_introduced_repositories()
        suppressed = self.store.list_retry_suppressed_repositories(as_of=seen_at)
        skipped: list[str] = []
        for candidate in candidates:
            if candidate.full_name in introduced or candidate.full_name in suppressed:
                skipped.append(candidate.full_name)
                continue
            return SelectionDecision(
                selected=candidate,
                skipped_full_names=tuple(skipped),
                reason="selected",
            )
        return SelectionDecision(
            selected=None,
            skipped_full_names=tuple(skipped),
            reason="no-eligible-candidates",
        )
