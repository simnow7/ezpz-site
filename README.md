# 이지피지잉글리시 (EZPZ English) — 정적 사이트

목동 초·중 영어학원 소개용 단일 페이지 정적 사이트.

## 정보

- **주소**: 서울특별시 양천구 목동동로12길 26, 3층
- **좌표**: 37.5224, 126.8740 (위도, 경도)
- **운영시간**: 14:00 ~ 21:00
- **반 정원**: 6명 (소수정예)
- **네이버 블로그**: https://blog.naver.com/ezpzenglish105

## 배포 (Cloudflare Pages)

1. 이 저장소를 GitHub에 push
2. Cloudflare Dashboard → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**
3. 저장소 `simnow7/ezpz-site` 선택
4. 빌드 설정 (정적 사이트):
   - Build command: *(비움)*
   - Build output directory: `/`
5. Deploy → 커스텀 도메인 연결 시 `ezpz-english.com` 사용 가능
