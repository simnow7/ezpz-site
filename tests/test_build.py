"""build.py Phase 2(GEO) 순수 함수 테스트."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build as b  # noqa: E402

SITE_URL = "https://ezpz-english.com"


def _filled_home():
    site = b.load_site()
    home = b.load_home()
    addr = site.get("address", {})
    full_address = " ".join(
        p for p in (addr.get("city"), addr.get("district"), addr.get("street")) if p
    )
    values = {
        "class_size": site.get("class_size", ""),
        "hours": site.get("hours", ""),
        "address": full_address,
        "landmarks": ", ".join(site.get("landmarks") or []),
    }
    for f in home.get("faq") or []:
        f["a"] = b.fill(f.get("a"), values)
    return site, home


def test_intl_phone():
    assert b.intl_phone("02-2648-0555") == "+82-2-2648-0555"
    assert b.intl_phone("+82-2-2648-0555") == "+82-2-2648-0555"


def test_robots_has_agents_and_sitemap():
    s = b.build_robots(SITE_URL)
    assert "User-agent: *" in s
    assert "Sitemap: https://ezpz-english.com/sitemap.xml" in s
    for bot in ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot",
                "Claude-SearchBot", "PerplexityBot", "Google-Extended", "Yeti"):
        assert bot in s


def test_sitemap_contains_core_urls():
    site = b.load_site()
    posts = b.load_posts()
    cats = sorted({b._norm_cat(p.get("category")) for p in posts if b._norm_cat(p.get("category"))})
    programs = b.load_home().get("programs") or []
    s = b.build_sitemap(SITE_URL, posts, cats, programs)
    assert s.strip().startswith("<?xml")
    assert f"{SITE_URL}/" in s
    assert f"{SITE_URL}/news/" in s
    for slug in ("kids", "elementary", "middle"):
        assert f"{SITE_URL}/programs/{slug}/" in s


def test_sitemap_omits_naver_blog_urls():
    site = b.load_site()
    posts = b.load_posts()
    cats = sorted({b._norm_cat(p.get("category")) for p in posts if b._norm_cat(p.get("category"))})
    programs = b.load_home().get("programs") or []
    s = b.build_sitemap(SITE_URL, posts, cats, programs)
    assert "blog.naver.com" not in s


def test_llms_has_sections_and_under_300_lines():
    site, home = _filled_home()
    s = b.build_llms(site, home, "서울 양천구 목동동로12길 26 3층")
    assert "이지피지잉글리시" in s
    assert "## 학원 정보" in s
    assert "## 수업 방식" in s
    assert "## 프로그램" in s
    assert "## 자주 묻는 질문" in s
    assert "## 링크" in s
    assert len(s.splitlines()) <= 300


def test_jsonld_home_valid_no_todo_no_placeholder():
    site, home = _filled_home()
    raw = b.build_jsonld_home(site, home, SITE_URL)
    data = json.loads(raw)  # 유효한 JSON이어야 함
    assert "TODO" not in raw
    for ph in ("{class_size}", "{hours}", "{address}", "{landmarks}"):
        assert ph not in raw  # 자리표시자가 채워지지 않고 남으면 안 됨
    types = [n.get("@type") for n in data["@graph"]]
    assert ["EducationalOrganization", "LocalBusiness"] in types
    assert "WebSite" in types
    assert "FAQPage" in types


def test_jsonld_org_has_nap_fields():
    site, home = _filled_home()
    org = b._org_jsonld(site, home, SITE_URL)
    assert org["telephone"] == "+82-2-2648-0555"
    assert org["address"]["streetAddress"] == "목동동로12길 26 3층"
    assert org["address"]["addressRegion"] == "서울특별시"
    assert org["address"]["postalCode"] == "08010"
    ohs = org["openingHoursSpecification"]
    assert ohs["opens"] == "13:00"
    assert ohs["closes"] == "19:00"
    assert ohs["dayOfWeek"] == ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    assert org["geo"]["latitude"] == 37.5225794


def test_jsonld_program_valid():
    site, home = _filled_home()
    prog = home["programs"][0]
    raw = b.build_jsonld_program(site, home, SITE_URL, prog)
    data = json.loads(raw)
    assert "TODO" not in raw
    types = [n.get("@type") for n in data["@graph"]]
    assert "Course" in types
    assert "BreadcrumbList" in types


def test_program_href_maps_slugs():
    home = b.load_home()
    slugs = [p.get("slug") for p in home["programs"]]
    assert slugs == ["kids", "elementary", "middle"]
    for p in home["programs"]:
        assert b.program_href(p) == f"/programs/{p['slug']}/"
