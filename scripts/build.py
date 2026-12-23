#!/usr/bin/env python3
"""site.yaml + data/posts.json → dist/ 정적 사이트 생성.

Phase 1: 홈(/) + 학원 소식(/news/) + 카테고리별 페이지.
Phase 2 (GEO): 404, robots.txt, sitemap.xml, llms.txt, JSON-LD, 프로그램별 페이지, OG 태그.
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

# 운영 요일(한글) → schema.org dayOfWeek(영문)
DAY_MAP = {"월": "Monday", "화": "Tuesday", "수": "Wednesday", "목": "Thursday", "금": "Friday", "토": "Saturday", "일": "Sunday"}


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


# ───────────────────────── Phase 2 (GEO) ─────────────────────────

def _norm_cat(c) -> str:
    """카테고리 문자열 정규화(nbsp→공백, 공백 트림)."""
    return (c or "").replace("\xa0", " ").strip()


def _ok(v) -> bool:
    """JSON-LD 등에서 출력해도 되는 값인지(빈 값/TODO 제외)."""
    if v is None:
        return False
    if isinstance(v, str):
        s = v.strip()
        return bool(s) and "TODO" not in s.upper()
    return True


def intl_phone(phone: str) -> str:
    """02-2648-0555 → +82-2-2648-0555 (국내 0 대신 +82)."""
    p = (phone or "").strip()
    if p.startswith("0"):
        return "+82-" + p[1:]
    return p


def latest_date(posts: list[dict]) -> str:
    ds = [((p.get("published") or "")[:10]) for p in posts]
    ds = [d for d in ds if d]
    return max(ds) if ds else ""


def program_href(prog: dict) -> str:
    slug = (prog.get("slug") or slugify(prog.get("name") or "")).strip("/")
    return f"/programs/{slug}/"


def posts_for_program(posts: list[dict], prog: dict) -> list[dict]:
    cats = {_norm_cat(c) for c in (prog.get("categories") or [])}
    return [p for p in posts if _norm_cat(p.get("category")) in cats]


def build_robots(site_url: str) -> str:
    lines = [
        "User-agent: *",
        "Allow: /",
        "",
        "# AI 검색·답변 크롤러 명시 허용",
    ]
    for bot in ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot",
                "Claude-SearchBot", "PerplexityBot", "Google-Extended", "Yeti"):
        lines += [f"User-agent: {bot}", "Allow: /"]
    lines += ["", f"Sitemap: {site_url}/sitemap.xml", ""]
    return "\n".join(lines)


def build_sitemap(site_url: str, posts: list[dict], categories: list[str], programs: list[dict]) -> str:
    urls: list[tuple[str, str]] = []

    def lastmod_for(pred) -> str:
        ds = [((p.get("published") or "")[:10]) for p in posts if pred(p)]
        ds = [d for d in ds if d]
        return max(ds) if ds else ""

    urls.append((f"{site_url}/", latest_date(posts)))
    urls.append((f"{site_url}/news/", latest_date(posts)))
    for c in categories:
        urls.append((f"{site_url}/news/category/{slugify(c)}/",
                     lastmod_for(lambda p: _norm_cat(p.get("category")) == _norm_cat(c))))
    for prog in programs:
        slug = (prog.get("slug") or slugify(prog.get("name") or "")).strip("/")
        cats = {_norm_cat(c) for c in (prog.get("categories") or [])}
        urls.append((f"{site_url}/programs/{slug}/",
                     lastmod_for(lambda p: _norm_cat(p.get("category")) in cats)))

    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lm in urls:
        parts.append("  <url>")
        parts.append(f"    <loc>{html.escape(loc)}</loc>")
        if lm:
            parts.append(f"    <lastmod>{lm}</lastmod>")
        parts.append("  </url>")
    parts.append("</urlset>")
    return "\n".join(parts) + "\n"


def build_llms(site: dict, home: dict, full_address: str) -> str:
    L: list[str] = []
    L.append(f"# {site.get('name_ko', '')} ({site.get('name_en', '')})")
    L.append(f"> {site.get('tagline', '')} — {site.get('description', '')}")
    L.append("")

    L.append("## 학원 정보")
    if full_address:
        L.append(f"- 주소: {full_address}")
    if _ok(site.get("phone")):
        L.append(f"- 전화: {site.get('phone')}")
    if _ok(site.get("hours")):
        L.append(f"- 운영 시간: {site.get('hours')}")
    if _ok(site.get("class_size")):
        L.append(f"- 한 반 정원: {site.get('class_size')}")
    if _ok(site.get("director")):
        L.append(f"- 원장: {site.get('director')}")
    L.append("")

    method = home.get("method") or {}
    L.append("## 수업 방식")
    if _ok(method.get("title")):
        L.append(method["title"])
    if _ok(method.get("lead")):
        L.append(method["lead"])
    for s in (method.get("steps") or []):
        L.append(f"- {s.get('title')}: {s.get('body')}")
    L.append("")

    L.append("## 프로그램")
    for p in (home.get("programs") or []):
        L.append(f"- {p.get('name')}: {p.get('body')}")
    L.append("")

    faq = home.get("faq") or []
    if faq:
        L.append("## 자주 묻는 질문")
        for f in faq:
            if _ok(f.get("q")):
                L.append(f"- Q: {f.get('q')}")
            if _ok(f.get("a")):
                L.append(f"  A: {f.get('a')}")
        L.append("")

    L.append("## 링크")
    if _ok(site.get("site_url")):
        L.append(f"- 홈: {site.get('site_url')}/")
        L.append(f"- 학원 소식: {site.get('site_url')}/news/")
    links = site.get("links") or {}
    if _ok(links.get("naver_blog")):
        L.append(f"- 네이버 블로그: {links['naver_blog']}")
    if _ok(links.get("instagram")):
        L.append(f"- 인스타그램: {links['instagram']}")
    if _ok(links.get("naver_place")):
        L.append(f"- 네이버 플레이스: {links['naver_place']}")
    if _ok(links.get("google_business")):
        L.append(f"- 구글 지도: {links['google_business']}")
    return "\n".join(L) + "\n"


def opening_hours_jsonld(site: dict) -> dict | None:
    """site.yaml의 opening_days + hours → schema.org OpeningHoursSpecification."""
    days = site.get("opening_days") or []
    hours = site.get("hours") or ""
    m = re.match(r"(\d{1,2}:\d{2})\s*~\s*(\d{1,2}:\d{2})", hours)
    if not days or not m:
        return None
    day_of_week = [DAY_MAP[d] for d in days if d in DAY_MAP]
    if not day_of_week:
        return None
    return {
        "@type": "OpeningHoursSpecification",
        "dayOfWeek": day_of_week,
        "opens": m.group(1),
        "closes": m.group(2),
    }


def _org_jsonld(site: dict, home: dict, site_url: str) -> dict:
    addr = site.get("address") or {}
    obj: dict = {
        "@type": ["EducationalOrganization", "LocalBusiness"],
        "@id": f"{site_url}/#academy",
    }
    if _ok(site.get("name_ko")):
        obj["name"] = site["name_ko"]
    if _ok(site.get("name_en")):
        obj["alternateName"] = site["name_en"]
    if _ok(site.get("description")):
        obj["description"] = site["description"]
    obj["url"] = f"{site_url}/"
    obj["logo"] = f"{site_url}/static/img/logo.png"
    obj["image"] = f"{site_url}/static/img/logo.png"

    if _ok(site.get("phone")):
        obj["telephone"] = intl_phone(site["phone"])

    pa: dict = {"@type": "PostalAddress"}
    if _ok(addr.get("street")):
        pa["streetAddress"] = addr["street"]
    if _ok(addr.get("district")):
        pa["addressLocality"] = addr["district"]
    region = addr.get("region") or addr.get("city")
    if _ok(region):
        pa["addressRegion"] = region
    if _ok(addr.get("postal_code")):
        pa["postalCode"] = addr["postal_code"]
    if _ok(addr.get("country")):
        pa["addressCountry"] = addr["country"]
    if len(pa) > 1:
        obj["address"] = pa

    geo = site.get("geo") or {}
    try:
        lat, lng = float(geo["lat"]), float(geo["lng"])
        obj["geo"] = {"@type": "GeoCoordinates", "latitude": lat, "longitude": lng}
    except (KeyError, TypeError, ValueError):
        pass

    ohs = opening_hours_jsonld(site)
    if ohs:
        obj["openingHoursSpecification"] = ohs

    if _ok(site.get("area_served")):
        obj["areaServed"] = site["area_served"]

    same_as = [v for v in (site.get("links") or {}).values() if _ok(v)]
    if same_as:
        obj["sameAs"] = same_as

    if _ok(site.get("director")):
        obj["employee"] = {"@type": "Person", "name": site["director"], "jobTitle": "원장"}

    programs = home.get("programs") or []
    if programs:
        courses = []
        for p in programs:
            if not _ok(p.get("name")):
                continue
            c: dict = {"@type": "Course", "name": p["name"],
                       "provider": {"@id": f"{site_url}/#academy"}}
            if _ok(p.get("body")):
                c["description"] = p["body"]
            courses.append(c)
        if courses:
            obj["hasOfferCatalog"] = {"@type": "OfferCatalog", "itemListElement": courses}

    return obj


def build_jsonld_home(site: dict, home: dict, site_url: str) -> str:
    graph = [_org_jsonld(site, home, site_url)]
    if _ok(site.get("name_ko")):
        graph.append({"@type": "WebSite", "name": site["name_ko"],
                      "url": f"{site_url}/", "inLanguage": "ko-KR"})
    faqs = home.get("faq") or []
    main_entity = [
        {"@type": "Question", "name": f["q"],
         "acceptedAnswer": {"@type": "Answer", "text": f["a"]}}
        for f in faqs if _ok(f.get("q")) and _ok(f.get("a"))
    ]
    if main_entity:
        graph.append({"@type": "FAQPage", "mainEntity": main_entity})
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)


def build_jsonld_program(site: dict, home: dict, site_url: str, prog: dict) -> str:
    graph = [_org_jsonld(site, home, site_url)]
    href = program_href(prog)
    course: dict = {"@type": "Course", "provider": {"@id": f"{site_url}/#academy"}}
    if _ok(prog.get("name")):
        course["name"] = prog["name"]
    if _ok(prog.get("body")):
        course["description"] = prog["body"]
    course["url"] = f"{site_url}{href}"
    graph.append(course)
    graph.append({
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{site_url}/"},
            {"@type": "ListItem", "position": 2, "name": "프로그램", "item": f"{site_url}/#programs"},
            {"@type": "ListItem", "position": 3, "name": prog.get("name"), "item": f"{site_url}{href}"},
        ],
    })
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)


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
        c = _norm_cat(p.get("category"))
        if c:
            cats.setdefault(c, category_color(c))
    categories = sorted(cats.keys())

    # 홈 문구: FAQ 자리표시자 채우기, 프로그램별 블로그 카테고리 링크 + 상세 페이지 링크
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
        prog["href"] = program_href(prog)

    og_image = f"{site_url}/static/img/og.png"
    base_ctx = {
        "site": site,
        "site_url": site_url,
        "full_address": full_address,
        "tel": (site.get("phone") or "").replace(" ", "").replace("-", ""),
        "posts": posts,
        "categories": categories,
        "home": home,
        "og_type": "website",
        "og_site_name": site.get("name_ko"),
        "og_image": og_image,
        "og_locale": "ko_KR",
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

    # 루트 레벨 정적 파일(사이트 소유 확인 HTML 등) → dist 루트 복사
    public_dir = ROOT / "public"
    if public_dir.exists():
        shutil.copytree(public_dir, DIST, dirs_exist_ok=True)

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
        c = dict(base_ctx)
        if extra:
            c.update(extra)
        html = env.get_template(template).render(**c)
        out = DIST / out_path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")

    home_title = f"{site.get('name_ko')} — {site.get('tagline')}"

    # 홈
    render("home.html", "index.html", {
        "canonical_url": f"{site_url}/",
        "og_title": home_title,
        "og_description": site.get("description"),
        "jsonld": build_jsonld_home(site, home, site_url),
    })

    # 학원 소식 (전체)
    render(
        "news.html",
        "news/index.html",
        {"page_title": "학원 소식", "filter_category": None,
         "canonical_url": f"{site_url}/news/",
         "og_title": f"학원 소식 — {site.get('name_ko')}",
         "og_description": f"{site.get('name_ko')} 학원 소식 — {site.get('tagline')}",
         "jsonld": build_jsonld_home(site, home, site_url)},
    )

    # 카테고리별
    for c in categories:
        slug = slugify(c)
        filtered = [p for p in posts if _norm_cat(p.get("category")) == _norm_cat(c)]
        render(
            "news.html",
            f"news/category/{slug}/index.html",
            {"page_title": f"{c} 소식", "filter_category": c,
             "filtered_posts": filtered, "active_category": c,
             "canonical_url": f"{site_url}/news/category/{slug}/",
             "og_title": f"{c} 소식 — {site.get('name_ko')}",
             "og_description": f"{site.get('name_ko')} {c} 블로그 글 모음 — {site.get('tagline')}",
             "jsonld": build_jsonld_home(site, home, site_url)},
        )

    # 프로그램별 페이지
    for prog in home.get("programs") or []:
        slug = (prog.get("slug") or slugify(prog.get("name") or "")).strip("/")
        prog_posts = posts_for_program(posts, prog)[:6]
        render(
            "program.html",
            f"programs/{slug}/index.html",
            {"prog": prog, "program_posts": prog_posts,
             "canonical_url": f"{site_url}/programs/{slug}/",
             "og_title": f"목동 {prog.get('name')} — {site.get('name_ko')}",
             "og_description": prog.get("body"),
             "jsonld": build_jsonld_program(site, home, site_url, prog)},
        )

    # 404
    render("404.html", "404.html", {
        "canonical_url": None,
        "og_title": f"페이지를 찾을 수 없습니다 — {site.get('name_ko')}",
        "og_description": site.get("description"),
        "jsonld": None,
    })

    # robots / sitemap / llms
    (DIST / "robots.txt").write_text(build_robots(site_url), encoding="utf-8")
    (DIST / "sitemap.xml").write_text(
        build_sitemap(site_url, posts, categories, home.get("programs") or []), encoding="utf-8"
    )
    (DIST / "llms.txt").write_text(build_llms(site, home, full_address), encoding="utf-8")

    print(f"OK: dist/ 생성 완료 — 글 {len(posts)} 개, 카테고리 {len(categories)} 개, 프로그램 {len(home.get('programs') or [])} 개")
    return 0


if __name__ == "__main__":
    sys.exit(main())
