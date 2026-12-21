"""sync_rss.py 순수 함수 테스트."""
import sys
from pathlib import Path

import feedparser

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sync_rss as sr  # noqa: E402

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "rss_sample.xml"


def load_feed():
    return feedparser.parse(str(FIXTURE))


def test_clean_summary_strips_html():
    assert sr.clean_summary("<p>Hello <b>world</b></p>") == "Hello world"


def test_clean_summary_collapses_whitespace():
    assert sr.clean_summary("<p>a\n   b</p>") == "a b"


def test_clean_summary_truncates_to_120():
    out = sr.clean_summary("가" * 300)
    assert len(out) <= 120
    assert out.endswith("…")


def test_normalize_link_strips_query_and_mobile():
    link = "https://m.blog.naver.com/ezpzenglish105/111?fromRss=true&trackingCode=rss"
    guid = "https://blog.naver.com/ezpzenglish105/111"
    assert sr.normalize_link("", link) == "https://blog.naver.com/ezpzenglish105/111"
    assert sr.normalize_link(guid, link) == "https://blog.naver.com/ezpzenglish105/111"


def test_entry_to_post_has_five_fields():
    feed = load_feed()
    post = sr.entry_to_post(feed.entries[0])
    for key in ("title", "link", "published", "category", "summary"):
        assert key in post, f"{key} 누락"
    assert post["link"] == "https://blog.naver.com/ezpzenglish105/111"
    assert post["category"] == "초등영어"
    assert post["published"] == "2026-12-21T10:03:37+09:00"


def test_parse_entries_extracts_all():
    feed = load_feed()
    posts = sr.parse_entries(feed)
    assert len(posts) == 3


def test_merge_posts_dedupes_and_sorts():
    a = {"link": "https://blog.naver.com/ezpzenglish105/111",
         "published": "2026-12-21T10:03:37+09:00", "title": "a"}
    b = {"link": "https://blog.naver.com/ezpzenglish105/222",
         "published": "2026-12-20T09:00:00+09:00", "title": "b"}
    new_a = {"link": "https://blog.naver.com/ezpzenglish105/111",
             "published": "2026-12-22T00:00:00+09:00", "title": "a-updated"}
    merged = sr.merge_posts([a, b], [new_a])
    assert len(merged) == 2
    assert merged[0]["link"].endswith("111")
    assert merged[0]["title"] == "a-updated"
    assert merged[1]["link"].endswith("222")
