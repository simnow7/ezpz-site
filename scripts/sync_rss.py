#!/usr/bin/env python3
"""RSS → data/posts.json (누적 저장).

규칙:
- 블로그 본문·이미지는 저장하지 않는다. 제목/링크/날짜/카테고리/요약(최대 120자)만.
- 링크는 PC 주소(blog.naver.com/<블로그>/<글번호>)로 정규화, 중복 제거, 최신순 정렬.
- 네트워크/형식 오류 시 기존 posts.json 을 지우지 않고 0 이 아닌 코드로 종료.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import yaml
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
SITE_YAML = ROOT / "site.yaml"
POSTS_JSON = ROOT / "data" / "posts.json"
SUMMARY_MAX = 120
KST = timezone(timedelta(hours=9))


def load_site(path: Path = SITE_YAML) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def clean_summary(raw: str | None) -> str:
    """HTML 태그 제거, 공백 정리, 최대 120자 이내 + 말줄임표."""
    if not raw:
        return ""
    text = BeautifulSoup(raw, "html.parser").get_text(" ")
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > SUMMARY_MAX:
        text = text[: SUMMARY_MAX - 1].rstrip() + "…"
    return text


def normalize_link(guid: str, link: str) -> str:
    """PC 주소(https://blog.naver.com/<블로그>/<글번호>)로 정규화."""
    url = (guid or link or "").split("?")[0].strip()
    url = re.sub(r"https?://m\.blog\.naver\.com/", "https://blog.naver.com/", url)
    return url


def format_published(parsed) -> str:
    """feedparser struct_time → KST ISO 8601 문자열."""
    if not parsed:
        return ""
    dt = datetime(*parsed[:6], tzinfo=timezone.utc).astimezone(KST)
    return dt.isoformat(timespec="seconds")


def entry_to_post(entry) -> dict:
    """RSS entry → 게시글 메타데이터 5개 필드."""
    summary = getattr(entry, "summary", None) or getattr(entry, "description", None)
    return {
        "title": (getattr(entry, "title", "") or "").strip(),
        "link": normalize_link(
            getattr(entry, "guid", "") or "", getattr(entry, "link", "") or ""
        ),
        "published": format_published(getattr(entry, "published_parsed", None)),
        "category": (getattr(entry, "category", "") or "").strip(),
        "summary": clean_summary(summary),
    }


def parse_entries(feed) -> list[dict]:
    return [entry_to_post(e) for e in getattr(feed, "entries", [])]


def merge_posts(existing: list[dict], new: list[dict]) -> list[dict]:
    """링크 기준 중복 제거 + 최신순 정렬. 기존 항목은 유지."""
    merged: dict[str, dict] = {p["link"]: p for p in existing if p.get("link")}
    for p in new:
        if p.get("link"):
            merged[p["link"]] = p
    posts = [p for p in merged.values()]
    posts.sort(key=lambda p: p.get("published") or "", reverse=True)
    return posts


def main() -> int:
    site = load_site()
    rss_url = site.get("rss_url")
    if not rss_url:
        print("ERROR: site.yaml 에 rss_url 이 없습니다.", file=sys.stderr)
        return 2

    try:
        feed = feedparser.parse(rss_url)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: RSS 조회 실패: {exc}", file=sys.stderr)
        return 1

    if feed.bozo and not feed.entries:
        print(f"ERROR: RSS 파싱 실패: {feed.bozo_exception}", file=sys.stderr)
        return 1

    new_posts = parse_entries(feed)
    if not new_posts:
        print("ERROR: RSS 에 글이 없습니다.", file=sys.stderr)
        return 1

    existing: list[dict] = []
    if POSTS_JSON.exists():
        try:
            existing = json.loads(POSTS_JSON.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            existing = []

    merged = merge_posts(existing, new_posts)
    POSTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    POSTS_JSON.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"OK: {len(merged)} 개 글 저장 (이번에 새로 읽은 글 {len(new_posts)} 개)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
