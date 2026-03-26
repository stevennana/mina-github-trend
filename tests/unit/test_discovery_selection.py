from __future__ import annotations

from mghtrend.application.discovery import DiscoverySelectionService
from mghtrend.domain.discovery import TrendingCandidate


class MemorySelectionStore:
    def __init__(self, introduced: set[str] | None = None) -> None:
        self.introduced = introduced or set()
        self.observed: list[tuple[TrendingCandidate, str]] = []

    def upsert_repository_observation(
        self,
        candidate: TrendingCandidate,
        *,
        seen_at: str,
    ) -> None:
        self.observed.append((candidate, seen_at))

    def list_introduced_repositories(self) -> set[str]:
        return set(self.introduced)


def test_select_candidate_skips_introduced_repositories() -> None:
    store = MemorySelectionStore(introduced={"owner/alpha"})
    service = DiscoverySelectionService(store)
    candidates = [
        TrendingCandidate(
            full_name="owner/alpha",
            repo_url="https://github.com/owner/alpha",
            rank=1,
        ),
        TrendingCandidate(
            full_name="owner/bravo",
            repo_url="https://github.com/owner/bravo",
            rank=2,
        ),
    ]

    decision = service.select_candidate(candidates)

    assert decision.reason == "selected"
    assert decision.selected == candidates[1]
    assert decision.skipped_full_names == ("owner/alpha",)


def test_select_candidate_returns_no_candidate_when_everything_is_introduced() -> None:
    candidates = [
        TrendingCandidate(
            full_name="owner/alpha",
            repo_url="https://github.com/owner/alpha",
            rank=1,
        ),
    ]
    store = MemorySelectionStore(introduced={"owner/alpha"})
    service = DiscoverySelectionService(store)

    decision = service.select_candidate(candidates)

    assert decision.reason == "no-eligible-candidates"
    assert decision.selected is None
    assert decision.skipped_full_names == ("owner/alpha",)


def test_remember_candidates_persists_every_observation() -> None:
    store = MemorySelectionStore()
    service = DiscoverySelectionService(store)
    candidates = [
        TrendingCandidate(
            full_name="owner/alpha",
            repo_url="https://github.com/owner/alpha",
            rank=1,
        ),
        TrendingCandidate(
            full_name="owner/bravo",
            repo_url="https://github.com/owner/bravo",
            rank=2,
        ),
    ]

    service.remember_candidates(candidates, seen_at="2026-03-27T00:00:00+00:00")

    assert store.observed == [
        (candidates[0], "2026-03-27T00:00:00+00:00"),
        (candidates[1], "2026-03-27T00:00:00+00:00"),
    ]
