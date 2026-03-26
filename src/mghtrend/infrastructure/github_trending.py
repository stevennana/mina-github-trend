from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlparse
from urllib.request import Request, urlopen

from mghtrend.domain.discovery import (
    TrendingCandidate,
    TrendingFetchMetadata,
    TrendingPage,
    TrendingParseError,
)
from mghtrend.domain.runtime import utc_now


class GitHubTrendingFetcher:
    def fetch(
        self,
        *,
        url: str,
        timeout_sec: int,
    ) -> TrendingPage:
        request = Request(
            url,
            headers={
                "Accept": "text/html,application/xhtml+xml",
                "User-Agent": "mina-github-trend/0.1",
            },
        )
        fetched_at = utc_now()
        with urlopen(request, timeout=timeout_sec) as response:
            body = response.read()
            headers = response.headers
            charset = headers.get_content_charset() or "utf-8"
            metadata = TrendingFetchMetadata(
                requested_url=url,
                final_url=response.geturl(),
                fetched_at=fetched_at,
                status_code=response.getcode() or 200,
                content_type=headers.get_content_type(),
                content_length=len(body),
            )
        return TrendingPage(metadata=metadata, html=body.decode(charset, errors="replace"))


class _TrendingRepoLinkParser(HTMLParser):
    def __init__(self, *, page_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.heading_depth = 0
        self.candidates: list[TrendingCandidate] = []
        self._seen_full_names: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3"}:
            self.heading_depth += 1
            return
        if tag != "a" or self.heading_depth == 0:
            return

        href = dict(attrs).get("href")
        candidate = _candidate_from_href(href, page_url=self.page_url)
        if candidate is None or candidate.full_name in self._seen_full_names:
            return
        self._seen_full_names.add(candidate.full_name)
        self.candidates.append(candidate)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"h1", "h2", "h3"} and self.heading_depth > 0:
            self.heading_depth -= 1


def _candidate_from_href(href: str | None, *, page_url: str) -> TrendingCandidate | None:
    if not href:
        return None
    absolute_url = urljoin(page_url, href)
    parsed = urlparse(absolute_url)
    page = urlparse(page_url)
    if parsed.scheme in {"http", "https"}:
        if page.scheme in {"http", "https"} and parsed.netloc != page.netloc:
            return None

        parts = [unquote(part) for part in parsed.path.split("/") if part]
        if len(parts) != 2:
            return None

        full_name = f"{parts[0]}/{parts[1]}"
        repo_url = f"{parsed.scheme}://{parsed.netloc}/{full_name}"
    elif parsed.scheme == "file" and page.scheme == "file":
        parts = [unquote(part) for part in parsed.path.split("/") if part]
        if len(parts) < 2:
            return None

        full_name = f"{parts[-2]}/{parts[-1]}"
        repo_url = absolute_url
    else:
        return None
    return TrendingCandidate(
        full_name=full_name,
        repo_url=repo_url,
        rank=0,
    )


def parse_trending_repositories(
    html: str,
    *,
    page_url: str,
) -> tuple[TrendingCandidate, ...]:
    parser = _TrendingRepoLinkParser(page_url=page_url)
    parser.feed(html)
    parser.close()
    if not parser.candidates:
        raise TrendingParseError(
            "No repository candidates were found in the GitHub Trending markup."
        )

    ranked: list[TrendingCandidate] = []
    for index, candidate in enumerate(parser.candidates, start=1):
        ranked.append(
            TrendingCandidate(
                full_name=candidate.full_name,
                repo_url=candidate.repo_url,
                rank=index,
            )
        )
    return tuple(ranked)
