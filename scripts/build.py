#!/usr/bin/env python3
"""site.yaml + data/posts.json → dist/ 정적 사이트 생성.

Phase 1: 홈(/) + 학원 소식(/news/) + 카테고리별 페이지만 생성.
"""
from __future__ import annotations

import hashlib
import html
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
HOME_YAML = ROOT / "content" / "home.yaml"
TEMPLATES = ROOT / "templates"
STATIC = ROOT / "static"
DIST = ROOT / "dist"

# 로고 팔레트(EZ 그린·PZ 블루·네이비·책 테두리 회색)에서 뽑은 카테고리 색
CATEGORY_COLORS = ["#84b690", "#75abd9", "#1b3050", "#3c7550", "#2c6496", "#5d6878", "#a2a3a8"]


def load_site() -> dict:
    with open(SITE_YAML, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_home() -> dict:
    """홈 화면 문구 (content/home.yaml). 없으면 빈 dict."""
    if HOME_YAML.exists():
        with open(HOME_YAML, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def fill(text: str, values: dict) -> str:
    """{class_size} 같은 자리표시자를 site.yaml 값으로 채운다. 모르는 키는 그대로 둔다."""
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), text or "")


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
    """카테고리 기본 썸네일: 종이색 바탕 + 왼쪽 책등 띠 + 카테고리명."""
    raw = category or "학원 소식"
    # 긴 카테고리명은 썸네일에서 잘리지 않도록 짧게 표시
    display = raw if len(raw) <= 10 else raw[:9] + "…"
    name = html.escape(display)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" '
        f'viewBox="0 0 640 360" role="img" aria-label="{html.escape(raw)}">'
        f'<rect width="640" height="360" fill="#f5f7fa"/>'
        f'<rect x="0" y="0" width="56" height="360" fill="{color}"/>'
        f'<rect x="56" y="0" width="6" height="360" fill="#000" fill-opacity=".08"/>'
        f'<rect x="96" y="300" width="504" height="2" fill="{color}" fill-opacity=".35"/>'
        f'<text x="96" y="270" font-family="Pretendard, \'Apple SD Gothic Neo\', \'Noto Sans KR\', sans-serif" '
        f'font-size="36" font-weight="700" fill="{color}">{name}</text>'
        f"</svg>"
    )


def format_date(iso: str) -> str:
    return (iso or "")[:10]


def clean_title(title: str) -> str:
    """표시용 제목: 해시태그 기호(#)만 떼고 공백 정리. 원문 데이터는 바꾸지 않는다."""
    t = re.sub(r"#(?=\S)", " ", title or "")
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"\(\s+", "(", t)
    return t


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
    env.globals["cat_color"] = lambda c: category_color((c or "").strip())
    env.filters["cleantitle"] = clean_title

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

    # 홈 문구: FAQ 자리표시자 채우기, 프로그램별 블로그 카테고리 링크 (실제 있는 카테고리만)
    home = load_home()
    values = {
        "class_size": site.get("class_size", ""),
        "hours": site.get("hours", ""),
        "address": full_address,
        "landmarks": ", ".join(site.get("landmarks") or []),
    }
    for item in home.get("faq") or []:
        item["a"] = fill(item.get("a"), values)
    norm = {c.replace("\xa0", " "): c for c in categories}
    for prog in home.get("programs") or []:
        prog["links"] = [
            {"name": c, "href": f"/news/category/{slugify(norm[c])}/"}
            for c in prog.get("categories") or [] if c in norm
        ]

    ctx = {
        "site": site,
        "site_url": site_url,
        "full_address": full_address,
        "tel": (site.get("phone") or "").replace(" ", "").replace("-", ""),
        "posts": posts,
        "categories": categories,
        "home": home,
        "nav": [
            {"title": "학원 소개", "href": "/#about"},
            {"title": "수업 방식", "href": "/#method"},
            {"title": "프로그램", "href": "/#programs"},
            {"title": "학원 소식", "href": "/news/"},
            {"title": "오시는 길", "href": "/#visit"},
        ],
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
