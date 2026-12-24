# Video Field Notes · AI 영상 제작 레퍼런스

GitHub Pages 전용 정적 사이트. 루트 `index.html`은 날짜별 목록이고, `daily/YYYY-MM-DD.html`은 날짜별 고정 상세입니다. 기존 영상 JSON의 내용은 유지되며 `daily/2026-12-24-original.html`에 첫 발행본을 보존합니다. 디자인·UI 리포트와 저장소는 변경하지 않습니다.

## 매일 새 리포트 생성

1. `reports/YYYY-MM-DD.json`에 오늘 한국 날짜의 자료를 저장합니다(아래 스키마). 동일 날짜 파일이 이미 있으면 정기 실행에서 덮어쓰지 않음.
2. 검증된 공개 영상 썸네일만 `/usr/bin/python3 prepare_covers.py --date YYYY-MM-DD`로 WebP 변환합니다. Requests/Pillow 필요. 해당 노드가 이미지 미확보라면 정직하게 텍스트 표지를 사용합니다. 영상 및 음원 파일은 수집하지 않습니다.
3. `python3 render.py --date YYYY-MM-DD`로 날짜별 HTML과 목록을 갱신합니다. 기본 명령 `python3 render.py`는 최신 날짜 및 목록만 생성하고 이전 날짜의 상세 파일을 건드리지 않습니다. `--all`은 명시적으로 승인된 과거 시안 마이그레이션용입니다.
4. 오늘 JSON, HTML, index, 정확히 해당 날짜의 `assets/video-covers/YYYY-MM-DD/*.webp`를 단일 fast-forward 커밋으로 발행합니다. HTML·이미지 공개 응답을 확인 후 링크를 전달합니다.

## 스키마

```json
{
  "date": "YYYY-MM-DD",
  "status": "published",
  "summary": "한국어 요약",
  "period": "조사 기준 기간",
  "collected_at": "실제 확인 시각 KST",
  "coverage_note": "표본 범위, 부족한 항목 사유",
  "monid": "not_connected",
  "exercise": "실무 적용 포인트",
  "tracks": [
    {
      "track": "trend",
      "title": "검증된 작품명",
      "creator": "제작자",
      "region": "지역 또는 미확인",
      "date": "공개일",
      "length": "러닝타임 또는 미확인",
      "tag": "주간 + N 또는 관측 지표",
      "feature": true,
      "yt": "공식 YouTube 영상 ID (있는 경우에만)",
      "signal": "기간·수치·구분·선정 근거",
      "source": "https://example.com/evidence",
      "notes": "작품 소개",
      "study": "제작 연구 포인트와 검증 범위",
      "links": [["YouTube", "https://www.youtube.com/watch?v=exampleID12"], ["X", "https://x.com/example/status/123"]],
      "access": "무료 공개 범위·화질·재생 검증·감점"
    }
  ]
}
```

`track`은 trend / quality. 둘 다 실제로 검증 가능한 최대 10개씩, 근거 부족 시 억지로 채우지 않고 coverage_note에 사유. 이전 발행본과 사용자 선호 제작자·새 작품을 비교하고 실제 원문과 최신 데이터 확보. 공식 SNS 링크를 가능한 한 모두 나란히 표시합니다. 다른 플랫폼의 수치 또는 누적·증가량을 하나의 랭킹으로 혼동하지 않습니다. 유료/탄막/저화질 패널티는 편집 추천에만 반영합니다. 실제 전편 평가 전에는 수치 점수를 작성하지 않습니다.

영상 ID가 없는 경우 정확한 프로젝트의 공개 래스터 이미지 URL을 별도 검증한 후 `image`, `image_verified: true`, `cover`(출처 설명)를 기록할 수 있습니다. 기본 이미지 출처 목록에 없는 호스트나 미확인 이미지, 유료·차단·속도제한은 우회하지 않습니다. `cover_manifest`는 변환기가 실제 성공한 WebP 파일 또는 실패 이유를 기록합니다. 설치·연동되지 않은 Monid API나 유료 호출을 사용하지 않습니다.

## 검증

`python3 -m unittest discover -s tests`로 스키마, 날짜 목록, 상세 카드 및 링크, 이전 일자 보존을 확인합니다.
