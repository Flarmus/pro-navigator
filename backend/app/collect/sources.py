import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

SOURCES_FILE = Path(__file__).resolve().parents[2] / "data" / "sources.yaml"
SKIP = re.compile(
    r"/(page|tag|category|author|feed|wp-json|wp-content|search)/|\?replytocom=|"
    r"\.(pdf|docx?|xlsx?|jpe?g|png|gif|zip|rar)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SourceConfig:
    id: str
    name: str
    start_urls: tuple[str, ...]
    organization: str | None = None
    municipality: str | None = None
    link_pattern: str | None = None
    max_pages: int = 30

    def listing_urls(self, today: date) -> list[str]:
        """Подставляет {year}/{month} для текущего и следующего месяца."""
        nxt = date(today.year + today.month // 12, today.month % 12 + 1, 1)
        urls: list[str] = []
        for url in self.start_urls:
            if "{month}" in url or "{year}" in url:
                urls += [url.format(year=d.year, month=d.month) for d in (today, nxt)]
            else:
                urls.append(url)
        return list(dict.fromkeys(urls))

    def wants(self, url: str) -> bool:
        if SKIP.search(url):
            return False
        return re.search(self.link_pattern, url) is not None if self.link_pattern else True


def load_sources(path: Path = SOURCES_FILE) -> list[SourceConfig]:
    raw = yaml.safe_load(path.read_text("utf-8")) or []
    return [SourceConfig(**{**s, "start_urls": tuple(s["start_urls"])}) for s in raw]
