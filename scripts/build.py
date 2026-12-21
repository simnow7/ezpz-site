#!/usr/bin/env python3
"""site.yaml + data/posts.json → dist/ 정적 사이트 생성.

Phase 1: 홈(/) + 학원 소식(/news/) + 카테고리별 페이지만 생성.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
SITE_YAML = ROOT / "site.yaml"
POSTS_JSON = ROOT / "data" / "posts.json"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
DIST = ROOT / "dist"

CATEGORY_COLORS = ["#2f7d6d", "#3b6ea5", "#8a5a9e", "#b0702f", "#4a7c59", "#8a4a4a", "#5a5a8a"]


def load_site() -> dict:
    with open(SITE_YAML, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_posts() -> list[dict]:
    if POSTS_JSON.exists():
        return json.loads(POSTS_JSON.read_text(encoding="utf-8"))
    return []


def slugify(s: str) -> str:
    s = re.sub(r"[^\w가-힣-]", "-", (s or "").strip())
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "default"


def category_color(category: str) -> str:
    if not category:
        return CATEGORY_COLORS[0]
    idx = int(hashlib.md5(category.encode("utf-8")).hexdigest(), 16) % len(CATEGORY_COLORS)
    return CATEGORY_COLORS[idx]


def category_image(category: str, color: str) -> str:
    name = category or "학원 소식"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" '
        f'viewBox="0 0 640 360" role="img" aria-label="{name}">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{color}"/><stop offset="1" stop-color="#1f2a3a"/>'
        f'</linearGradient></defs>'
        f'<rect width="640" height="360" fill="url(#g)"/>'
        f'<text x="32" y="200" font-family="\'Noto Sans KR\', sans-serif" '
        f'font-size="42" font-weight="700" fill="#ffffff">{name}</text>'
        f"</svg>"
    )


def format_date(iso: str) -> str:
    return (iso or "")[:10]


def main() -> int:
    site = load_site()
    posts = load_posts()
    site_url = (site.get("site_url") or "").rstrip("/")

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=select_autoescape(["html"]),
    )
    env.filters["datefmt"] = format_date
    env.globals["cat_img"] = lambda c: f"/static/categories/{slugify(c)}.svg"
    env.globals["cat_slug"] = slugify

    addr = site.get("address", {})
    full_address = " ".join(
        p for p in (addr.get("city"), addr.get("district"), addr.get("street")) if p
    )

    # 카테고리 집합 (게시글에서 추출)
    cats: dict[str, str] = {}
    for p in posts:
        c = (p.get("category") or "").strip()
        cats.setdefault(c, category_color(c))
    categories = sorted(cats.keys())

    ctx = {
        "site": site,
        "site_url": site_url,
        "full_address": full_address,
        "posts": posts,
        "categories": categories,
        "nav": [{"title": "홈", "href": "/"}, {"title": "학원 소식", "href": "/news/"}],
    }

    # dist 초기화 + static 복사
    if DIST.exists():
        shutil.rmtree(DIST)
    (DIST / "static").mkdir(parents=True, exist_ok=True)
    if STATIC.exists():
        shutil.copytree(STATIC, DIST / "static", dirs_exist_ok=True)

    # 카테고리 기본 이미지 생성 (SVG)
    imgdir = DIST / "static" / "categories"
    imgdir.mkdir(parents=True, exist_ok=True)
    (imgdir / "default.svg").write_text(
        category_image("", CATEGORY_COLORS[0]), encoding="utf-8"
    )
    for c, color in cats.items():
        (imgdir / f"{slugify(c)}.svg").write_text(
            category_image(c, color), encoding="utf-8"
        )

    def render(template: str, out_path: str, extra: dict | None = None):
        c = dict(ctx)
        if extra:
            c.update(extra)
        html = env.get_template(template).render(**c)
        out = DIST / out_path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")

    # 홈
    render("home.html", "index.html", {"canonical_url": f"{site_url}/"})

    # 학원 소식 (전체)
    render(
        "news.html",
        "news/index.html",
        {"page_title": "학원 소식", "filter_category": None,
         "canonical_url": f"{site_url}/news/"},
    )

    # 카테고리별
    for c in categories:
        slug = slugify(c)
        filtered = [p for p in posts if (p.get("category") or "").strip() == c]
        render(
            "news.html",
            f"news/category/{slug}/index.html",
            {"page_title": f"{c} 소식", "filter_category": c,
             "filtered_posts": filtered, "active_category": c,
             "canonical_url": f"{site_url}/news/category/{slug}/"},
        )

    print(f"OK: dist/ 생성 완료 — 글 {len(posts)} 개, 카테고리 {len(categories)} 개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
