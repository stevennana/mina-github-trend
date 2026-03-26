from __future__ import annotations

from pathlib import Path

from mghtrend.application.discovery import DiscoverySelectionService
from mghtrend.domain.discovery import (
    RepositoryRecord,
    TrendingCandidate,
    calculate_retry_after,
)
from mghtrend.infrastructure.github_trending import parse_trending_repositories


class MemorySelectionStore:
    def __init__(
        self,
        introduced: set[str] | None = None,
        suppressed: set[str] | None = None,
    ) -> None:
        self.introduced = introduced or set()
        self.suppressed = suppressed or set()
        self.observed: list[tuple[TrendingCandidate, str]] = []

    def upsert_repository_observation(
        self,
        candidate: TrendingCandidate,
        *,
        seen_at: str,
    ) -> RepositoryRecord:
        self.observed.append((candidate, seen_at))
        return RepositoryRecord(
            full_name=candidate.full_name,
            repo_url=candidate.repo_url,
            first_seen_at=seen_at,
            last_seen_at=seen_at,
            last_seen_rank=candidate.rank,
        )

    def list_introduced_repositories(self) -> set[str]:
        return set(self.introduced)

    def list_retry_suppressed_repositories(self, *, as_of: str) -> set[str]:
        assert as_of
        return set(self.suppressed)


FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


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

    decision = service.select_candidate(candidates, seen_at="2026-03-27T00:00:00+00:00")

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

    decision = service.select_candidate(candidates, seen_at="2026-03-27T00:00:00+00:00")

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


def test_select_candidate_skips_retry_suppressed_repositories() -> None:
    store = MemorySelectionStore(suppressed={"owner/alpha"})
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

    decision = service.select_candidate(candidates, seen_at="2026-03-27T00:00:00+00:00")

    assert decision.reason == "selected"
    assert decision.selected == candidates[1]
    assert decision.skipped_full_names == ("owner/alpha",)


def test_calculate_retry_after_defaults_to_24_hours() -> None:
    assert calculate_retry_after("2026-03-27T00:00:00+00:00") == "2026-03-28T00:00:00+00:00"


def test_parse_trending_repositories_from_standard_fixture() -> None:
    html = (FIXTURES / "trending-standard.html").read_text(encoding="utf-8")

    candidates = parse_trending_repositories(html, page_url="https://github.com/trending")

    assert candidates == (
        TrendingCandidate(
            full_name="owner-one/project-alpha",
            repo_url="https://github.com/owner-one/project-alpha",
            rank=1,
        ),
        TrendingCandidate(
            full_name="owner-two/project-bravo",
            repo_url="https://github.com/owner-two/project-bravo",
            rank=2,
        ),
    )


def test_parse_trending_repositories_handles_expected_markup_variations() -> None:
    html = (FIXTURES / "trending-variant.html").read_text(encoding="utf-8")

    candidates = parse_trending_repositories(html, page_url="https://github.com/trending")

    assert candidates == (
        TrendingCandidate(
            full_name="acme/rocket",
            repo_url="https://github.com/acme/rocket",
            rank=1,
        ),
        TrendingCandidate(
            full_name="space/telemetry",
            repo_url="https://github.com/space/telemetry",
            rank=2,
        ),
    )


def test_parse_trending_repositories_accepts_local_file_links_for_mock_pages(
    tmp_path: Path,
) -> None:
    repo_path = tmp_path / "owner-one" / "project-alpha"
    repo_path.mkdir(parents=True)
    html = (
        "<html><body><article><h2>"
        f'<a href="{repo_path.as_uri()}">owner-one / project-alpha</a>'
        "</h2></article></body></html>"
    )

    candidates = parse_trending_repositories(
        html,
        page_url=(tmp_path / "trending.html").as_uri(),
    )

    assert candidates == (
        TrendingCandidate(
            full_name="owner-one/project-alpha",
            repo_url=repo_path.as_uri(),
            rank=1,
        ),
    )
