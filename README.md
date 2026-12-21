# EZPZ English 웹사이트

이지피지잉글리시(EZPZ English) 학원 공식 정적 웹사이트. GEO(생성형 엔진 최적화)를 위해
AI 검색이 인용하기 쉬운 구조로 만든다.

## 구조

```
site.yaml          # 학원 공식 정보 (단일 출처, NAP 포함)
content/           # 페이지 본문 (Markdown) — Phase 2+
data/posts.json    # RSS에서 누적한 블로그 글 메타데이터
templates/         # Jinja2 템플릿
static/            # CSS, favicon, 기본 이미지
scripts/
  sync_rss.py      # RSS → data/posts.json (누적)
  build.py         # site.yaml + posts.json → dist/
tests/             # pytest
dist/              # 빌드 결과 (커밋하지 않음)
```

## 실행 방법

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python scripts/sync_rss.py   # 블로그 RSS → data/posts.json
python scripts/build.py      # → dist/
python -m pytest             # 테스트
```

`dist/` 를 정적 호스팅(Cloudflare Pages)에 배포한다.

## 콘텐츠 규칙

- 네이버 블로그 본문·이미지는 가져오거나 저장하지 않는다.
  RSS의 제목·링크·날짜·카테고리·요약(최대 120자)만 사용한다.
- `pstatic.net` 이미지는 사용하지 않는다. 카드 썸네일은 카테고리별 기본 SVG 이미지.
- 수강료·운영시간 등 확인되지 않은 값은 `TODO(원장님 확인)` 로 남긴다.

## 운영 방법 (Phase 4 예정)

매일 GitHub Actions 가 `sync_rss.py` 를 실행해 `posts.json` 을 갱신하고,
변경이 있을 때만 커밋 → Cloudflare Pages 자동 배포한다.
