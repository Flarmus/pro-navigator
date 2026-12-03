"""Разбор HTML: ссылки со страницы-списка и основной текст страницы события."""

import re
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup

NOISE = ["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg"]


@dataclass
class Document:
    title: str
    text: str
    published: str | None  # дата публикации из метаданных, если есть


def links(html: str, base: str) -> list[str]:
    """Ссылки на страницы того же сайта, без якорей и повторов, в порядке появления."""
    host = urlsplit(base).netloc
    soup = BeautifulSoup(html, "html.parser")
    found: list[str] = []
    for a in soup.find_all("a", href=True):
        url = urldefrag(urljoin(base, str(a["href"])))[0]
        if urlsplit(url).netloc == host and url.rstrip("/") != base.rstrip("/"):
            found.append(url)
    return list(dict.fromkeys(found))


def _clean(text: str) -> str:
    text = re.sub(r"[ \t ]+", " ", text)
    return re.sub(r"\s*\n\s*", "\n", text).strip()


def document(html: str) -> Document:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(NOISE):
        tag.decompose()
    h1 = soup.find("h1")
    og = soup.find("meta", property="og:title")
    title = (
        h1.get_text(" ", strip=True)
        if h1
        else str(og["content"])
        if og and og.get("content")
        else (soup.title.get_text(strip=True) if soup.title else "")
    )
    body = soup.find("article") or soup.find("main") or soup.body or soup
    published = None
    for key, value in (("property", "article:published_time"), ("itemprop", "datePublished")):
        meta = soup.find("meta", attrs={key: value})
        if meta and meta.get("content"):
            published = str(meta["content"])[:10]
            break
    if published is None and (t := soup.find("time", datetime=True)):
        published = str(t["datetime"])[:10]
    return Document(_clean(title), _clean(body.get_text("\n")), published)
