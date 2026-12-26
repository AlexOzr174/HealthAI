"""Проверка опубликованных обновлений HealthAI через GitHub."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Optional

from config.settings import APP_VERSION

GITHUB_REPO = "AlexOzr174/HealthAI"
RELEASES_PAGE = f"https://github.com/{GITHUB_REPO}/releases"
API_LATEST = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
API_RELEASES = f"https://api.github.com/repos/{GITHUB_REPO}/releases"
API_TAGS = f"https://api.github.com/repos/{GITHUB_REPO}/tags"
USER_AGENT = f"HealthAI/{APP_VERSION}"


@dataclass
class UpdateCheckResult:
    current_version: str
    latest_version: Optional[str]
    update_available: bool
    published: bool
    release_url: str
    notes: str
    message: str


def normalize_version(value: str) -> tuple[int, int, int]:
    text = (value or "").strip()
    if text.lower().startswith("v"):
        text = text[1:]
    parts: list[int] = []
    for chunk in text.split("."):
        digits = "".join(ch for ch in chunk if ch.isdigit())
        parts.append(int(digits) if digits else 0)
        if len(parts) == 3:
            break
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)  # type: ignore[return-value]


def is_newer(latest: str, current: str) -> bool:
    return normalize_version(latest) > normalize_version(current)


def _get_json(url: str, timeout: float = 8.0):
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def _from_release(data: dict, current: str) -> UpdateCheckResult:
    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    latest = tag[1:] if tag.lower().startswith("v") else tag
    url = str(data.get("html_url") or RELEASES_PAGE)
    notes = str(data.get("body") or "").strip()
    available = bool(latest) and is_newer(latest, current)
    if available:
        message = f"Доступна версия {latest}. Сейчас установлена {current}."
    else:
        message = f"Установлена актуальная версия {current}."
    return UpdateCheckResult(
        current_version=current,
        latest_version=latest or None,
        update_available=available,
        published=True,
        release_url=url,
        notes=notes,
        message=message,
    )


def check_for_updates(current_version: Optional[str] = None, timeout: float = 8.0) -> UpdateCheckResult:
    """Сверить локальную версию с релизами и тегами GitHub."""
    current = current_version or APP_VERSION
    try:
        latest = _get_json(API_LATEST, timeout=timeout)
        if isinstance(latest, dict) and (latest.get("tag_name") or latest.get("name")):
            return _from_release(latest, current)
    except urllib.error.HTTPError as exc:
        if exc.code not in {404, 403}:
            raise
    except urllib.error.URLError:
        raise

    try:
        releases = _get_json(API_RELEASES, timeout=timeout)
        if isinstance(releases, list):
            published = [item for item in releases if isinstance(item, dict) and not item.get("draft")]
            if published:
                return _from_release(published[0], current)
    except urllib.error.HTTPError as exc:
        if exc.code not in {404, 403}:
            raise

    try:
        tags = _get_json(API_TAGS, timeout=timeout)
        if isinstance(tags, list) and tags:
            name = str(tags[0].get("name") or "").strip()
            latest = name[1:] if name.lower().startswith("v") else name
            available = bool(latest) and is_newer(latest, current)
            message = (
                f"Доступна версия {latest}. Сейчас установлена {current}."
                if available
                else f"Установлена актуальная версия {current}."
            )
            return UpdateCheckResult(
                current_version=current,
                latest_version=latest or None,
                update_available=available,
                published=True,
                release_url=RELEASES_PAGE,
                notes="",
                message=message,
            )
    except urllib.error.HTTPError as exc:
        if exc.code not in {404, 403}:
            raise

    return UpdateCheckResult(
        current_version=current,
        latest_version=None,
        update_available=False,
        published=False,
        release_url=RELEASES_PAGE,
        notes="",
        message=(
            f"Опубликованных обновлений пока нет. Установлена версия {current}."
        ),
    )
