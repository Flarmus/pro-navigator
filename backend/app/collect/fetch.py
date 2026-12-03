"""Вежливая загрузка страниц: robots.txt, пауза между запросами к одному сайту, лимит размера."""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

log = logging.getLogger(__name__)

USER_AGENT = "ProNavigatorBot/1.0 (+https://github.com/Flarmus/pro-navigator)"
MAX_BYTES = 3_000_000


@dataclass
class Page:
    url: str  # итоговый адрес после редиректов
    status: int
    html: str


class FetchError(Exception):
    pass


class Fetcher:
    def __init__(
        self,
        delay: float = 2.0,
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.delay = delay
        self._sleep = sleep
        self._last: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser] = {}
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "ru"},
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def _wait(self, host: str) -> None:
        if (last := self._last.get(host)) is not None:
            pause = self.delay - (time.monotonic() - last)
            if pause > 0:
                self._sleep(pause)
        self._last[host] = time.monotonic()

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self._robots:
            parser = RobotFileParser()
            try:
                self._wait(parts.netloc)
                resp = self._client.get(f"{root}/robots.txt")
                parser.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except httpx.HTTPError:
                parser.parse([])  # robots.txt недоступен — ограничений не объявлено
            self._robots[root] = parser
        return self._robots[root].can_fetch(USER_AGENT, url)

    def get(self, url: str, *, check_robots: bool = True) -> Page:
        if check_robots and not self.allowed(url):
            raise FetchError(f"robots.txt запрещает {url}")
        self._wait(urlsplit(url).netloc)
        try:
            resp = self._client.get(url)
        except httpx.HTTPError as exc:
            raise FetchError(f"{url}: {exc}") from exc
        ctype = resp.headers.get("content-type", "")
        if resp.status_code < 400 and "html" not in ctype:
            raise FetchError(f"{url}: не HTML ({ctype})")
        if len(resp.content) > MAX_BYTES:
            raise FetchError(f"{url}: страница больше {MAX_BYTES} байт")
        return Page(str(resp.url), resp.status_code, resp.text)
