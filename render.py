"""Render Video Field Notes archive and immutable dated reports from public JSON."""
from datetime import date
from html import escape
from pathlib import Path, PurePosixPath
from string import Template
from urllib.parse import urlparse
import argparse
import json
import re

ROOT = Path(__file__).resolve().parent
TRACKS = {'trend': '인기 및 화제성 트랙', 'quality': '영화적 완성도 연구 트랙'}
FORMATS = ('trend', 'quality')
SIZES = '(max-width:720px) calc(100vw - 54px), (max-width:1384px) calc((100vw - 140px) / 2), 612px'


def esc(value):
    return escape(str(value), quote=True)


def valid_url(url):
    if not isinstance(url, str) or re.search(r'[\x00-\x20\\]', url):
        raise ValueError('invalid URL')
    parsed = urlparse(url)
    if parsed.scheme != 'https' or not parsed.netloc or parsed.username or parsed.password:
        raise ValueError('invalid HTTPS public URL')
    return url


def external(label, url, cls=''):
    return f'<a class="{esc(cls)}" href="{esc(valid_url(url))}" target="_blank" rel="noopener noreferrer">{esc(label)} <span aria-hidden="true">↗</span></a>'


def template(name, **kwargs):
    return Template((ROOT/'templates'/name).read_text(encoding='utf-8')).substitute(**kwargs)


def read_reports():
    result = []
    for src in sorted((ROOT/'reports').glob('*.json'), reverse=True):
        if date.fromisoformat(src.stem).isoformat() != src.stem:
            raise ValueError(f'invalid date {src.stem}')
        data = json.loads(src.read_text(encoding='utf-8'))
        if 'tracks' in data:
            validate_current(src.stem, data)
        elif not isinstance(data.get('works'), list):
            raise ValueError(f'invalid report {src.stem}')
        result.append((src.stem, data))
    if not result:
        raise ValueError('no reports')
    return result


def validate_current(day, data):
    if data.get('date') != day or not isinstance(data.get('tracks'), list):
        raise ValueError(f'{day}: date or tracks mismatch')
    rows = data['tracks']
    tally = {track: 0 for track in FORMATS}
    seen = set()
    for row in rows:
        for key in ('title','creator','region','date','length','tag','signal','source','notes','study','links','access'):
            if not row.get(key):
                raise ValueError(f'{day}: missing {key}')
        track = row.get('track')
        if track not in tally:
            raise ValueError(f'{day}: invalid track')
        tally[track] += 1
        if not isinstance(row['links'], list) or not row['links']:
            raise ValueError('missing links')
        for label, url in row['links']:
            if not label:
                raise ValueError('empty link label')
            valid_url(url)
        valid_url(row['source'])
        key = row['links'][0][1]
        if key in seen:
            raise ValueError(f'duplicate primary link: {key}')
        seen.add(key)
    if any(x > 10 for x in tally.values()):
        raise ValueError('each track permits no more than ten distinct cases')
    if any(x < 10 for x in tally.values()) and not data.get('coverage_note'):
        raise ValueError('short track requires coverage_note')
    manifests = data.get('cover_manifest', [])
    if len({m['id'] for m in manifests}) != len(manifests):
        raise ValueError('duplicate manifest id')
    for item in manifests:
        if not isinstance(item['id'], int) or not 1 <= item['id'] <= len(rows):
            raise ValueError('invalid manifest id')
        if item.get('files'):
            valid_url(item['image_source'])
            for f in item['files']:
                asset(day, f['path'])
                if not 1 <= f['width'] <= 1120 or not 1 <= f['height'] <= 1120:
                    raise ValueError('invalid image dimensions')


def asset(day, path):
    # Do not permit external image autoload or arbitrary filesystem paths.
    pattern = rf'(?:assets/video-covers/{re.escape(day)}|preview/{re.escape(day)}/covers)/[0-9]{{2}}-[0-9]{{2,4}}\.webp'
    if not isinstance(path,str) or not re.fullmatch(pattern, path):
        raise ValueError(f'unsafe saved cover: {path}')
    if not (ROOT / PurePosixPath(path)).is_file():
        raise ValueError(f'missing cover: {path}')
    return '../'+path


def links(row, primary=True):
    return f'<div class="review-links reference-links" aria-label="{esc(row["title"])} 공식 링크 및 근거">' + ''.join(
        external(label,url,'review-action'+(' review-visit' if primary and i==0 else '')) for i,(label,url) in enumerate(row['links'])
    ) + '</div>'


def cover_fallback(row, hidden=False):
    return f'<span class="review-cover-fallback"{" hidden" if hidden else ""}><span><b>{esc(row["title"])}</b><small>텍스트 표지 · 실제 이미지 미확보</small></span></span>'


def card(day, row, n, manifest, priority=False):
    files = sorted(manifest.get('files') or [], key=lambda f:f['width'])
    if files:
        small, large = files[0], files[-1]
        sources = ', '.join(f'{asset(day,f["path"])} {f["width"]}w' for f in files)
        responsive = f' srcset="{esc(sources)}" sizes="{SIZES}"' if len(files)>1 else ''
        opts='loading="eager" decoding="auto" fetchpriority="high"' if priority else 'loading="lazy" decoding="async"'
        art=f'<img src="{asset(day,small["path"])}"{responsive} alt="" width="{large["width"]}" height="{large["height"]}" {opts}>{cover_fallback(row,True)}'
    else:
        art=cover_fallback(row)
    feature=bool(row.get('feature'))
    info=row.get('info') or ' · '.join(str(row.get(k,'미확인')) for k in ('creator','region','date','length'))
    return f'''<article class="review-card card" id="item-{n}" data-case="{n}" data-track="{esc(row['track'])}" data-image="{'verified' if files else 'placeholder'}">
<button type="button" class="dfn-cover review-cover" data-detail="case-{n}" aria-haspopup="dialog" aria-label="{esc(row['title'])} 상세 보기"><span class="dfn-cover-art" aria-hidden="true">{art}</span><span class="dfn-cover-tag{' dfn-award-tag' if feature else ''}">{esc(row['tag'])}</span>{'<span class="video-flag">우선 선정</span>' if feature else ''}<span class="dfn-cover-cta">상세 보기</span></button>
<div class="review-body"><h3 class="dfn-card-title"><button class="review-title" type="button" data-detail="case-{n}" aria-haspopup="dialog">{esc(row['title'])}</button></h3><p class="review-meta-line">{esc(info)}</p><div class="review-actions">{links(row)}</div></div></article>'''


def detail(row, n, manifest):
    info=row.get('info') or ' · '.join(str(row.get(k,'미확인')) for k in ('creator','region','date','length'))
    cover=row.get('cover') or ('검증된 공개 작품 썸네일(프레임 캡처 아님)' if manifest.get('files') else '텍스트 표지 · 공식 이미지 미확보')
    observed_reason=manifest.get('reason')
    image_source=external('원본 이미지',manifest['image_source']) if manifest.get('files') else ''
    source=external('근거 원문',row['source'])
    return f'''<template id="case-{n}"><p class="review-dialog-meta" data-title="{esc(row['title'])}">{esc(info)}</p>
<section><h3>사례 소개</h3><p>{esc(row['notes'])}</p></section>
<section><h3>선정 근거 및 관측 지표</h3><p>{esc(row['signal'])}</p><p>{source}</p></section>
<section><h3>제작 연구 포인트</h3><p>{esc(row['study'])}</p></section>
<section><h3>시청 접근성</h3><p>{esc(row['access'])}</p><p class="review-dialog-meta">확인되지 않은 점수·화질·접근 조건은 추정하지 않습니다.</p></section>
<section><h3>영상 및 관련 공식 링크</h3>{links(row,False)}</section>
<section><h3>이미지 출처</h3><p>{esc(cover)} {image_source} {esc(observed_reason or '')}</p></section></template>'''


def legacy_rows(data):
    result=[]
    for i,w in enumerate(data['works']):
        source=w['link']
        row={'track':'legacy','title':w['title'],'tag':('오늘 한 편 · ' if i==0 else '')+w['type'],
             'feature':i==0,'info':w['info'],'source':source,'notes':w['about'],'signal':w['check'],
             'study':'기존 리포트에 실린 작품 설명과 관찰 포인트는 위에 보존했습니다.',
             'access':'원래 발행 시 확인 범위는 선정 근거를 참조. 추가 재생·화질 검증은 하지 않았습니다.',
             'links':[[w['label'],source]]}
        if w.get('extra'):row['links'].append(['제작진 인터뷰',w['extra']])
        valid_url(source)
        result.append(row)
    return result


def method(data, is_legacy, image_count, row_count):
    if is_legacy:
        message='이전 날짜의 선정된 작품과 원래 출처·검증 메모를 보존한 리포트입니다. 당시에는 두 트랙 기준이 없었습니다.'
    else:
        message=data.get('coverage_note','')
    period=data.get('period','최근 7일 공개·관측 자료')
    collected=data.get('collected_at','원래 발행 당시 확인')
    monid='Monid 연동' if data.get('monid')=='connected' else 'Monid API 미연동'
    return f'''<template id="report-method"><p class="review-dialog-meta" data-title="수집 정보 및 선정 기준">{esc(collected)} · {esc(period)}</p>
<section><h3>수집 범위</h3><p>{esc(message)}</p></section>
<section><h3>인기 및 화제성</h3><p>플랫폼별 실제 24시간·7일 증가량, 공개 직후 누적 반응, 공식 및 제3자 집계를 분리합니다. 누적 수치와 증가량, 열도 및 좋아요 수는 서로 다른 지표이며 전 SNS 전수 랭킹이 아닙니다.</p></section>
<section><h3>영화적 완성도</h3><p>FOYEGE·安吉-AnJ·Pinch 등의 영화적 연출·인물 연기를 참고합니다. 연출/영상미 25, 연기/감정 25, 서사/편집 20, 일관성 15, 시리즈 확장성 15. 전체 재생을 확인하지 못한 경우 점수는 보류합니다.</p></section>
<section><h3>시청 접근성 패널티</h3><p>무료 전체 공개 0, 일부 회차만 무료 -20, 전체 유료·예고편만 무료 -30(핵심 추천 제외), 480p 이하만 제공 -15, 제거할 수 없는 화면 가림·탄막 -10. 순위·조회수는 그대로 두고 추천 판단에만 적용합니다. 미확인 값은 추정하지 않습니다.</p></section>
<section><h3>이미지 및 API</h3><p>검증 표지 {image_count}/{row_count}개. 이미지가 없으면 텍스트 표지를 남깁니다. {esc(monid)}. 화면의 가로 링크로 공식 원본과 출처에 접근할 수 있습니다.</p></section></template>'''


def render_detail(day, data):
    legacy='tracks' not in data
    rows=legacy_rows(data) if legacy else data['tracks']
    manifests={m['id']:m for m in data.get('cover_manifest',[])}
    selected=[i for i,m in manifests.items() if m.get('files')]
    eager=set(sorted(selected)[:2])
    specs=[('legacy','기존 선정 레퍼런스','원래 리포트 내용 보존')] if legacy else [
        ('trend',TRACKS['trend'],'주간 증가량 및 누적 지표 구분'),('quality',TRACKS['quality'],'FOYEGE 기준 · 신작 / 아카이브')]
    sections=[]; nav=[]; summary=[]
    for track,title,note in specs:
        subset=[(i+1,r) for i,r in enumerate(rows) if r['track']==track]
        count=len(subset)
        nav.append(f'<a class="dfn-control" href="#{track}">{esc({"trend":"인기","quality":"완성도","legacy":"사례"}[track])} {count}</a>')
        summary.append(f'<a href="#{track}">{esc(title)} <b>{count}</b></a>')
        cards='\n'.join(card(day,r,i,manifests.get(i,{}),i in eager) for i,r in subset)
        sections.append(f'<section class="review-section" id="{track}" aria-labelledby="{track}-heading"><header class="review-heading"><h2 id="{track}-heading">{esc(title)} <b>{count}</b></h2><time>{esc(data.get("period",note) if track=="trend" else note)}</time></header><p class="track-note">{esc(note)}</p><div class="review-grid">{cards}</div></section>')
    summary.append(f'<span>표지 {len(selected)}/{len(rows)}</span>')
    summary.append(f'<span>{"Monid 연동" if data.get("monid")=="connected" else "Monid 미연동"}</span>')
    previous=''
    if data.get('previous_issue')==f'{day}-original.html':
        previous=f'<p><a href="{day}-original.html">기존 초판 리포트 보기</a></p>'
    return template('editorial.html',date=day,display_date=day.replace('-','.'),summary=esc(data.get('summary','')),mode='legacy' if legacy else 'editorial',
                    nav=''.join(nav),summary_strip='<div class="summary-strip">'+''.join(summary)+'</div>',
                    sections='\n'.join(sections),exercise=esc(data.get('exercise','')),previous=previous,
                    details='\n'.join(detail(r,i+1,manifests.get(i+1,{})) for i,r in enumerate(rows)),
                    method=method(data,legacy,len(selected),len(rows)))


def archive_card(day,data):
    yr,mo,dy=day.split('-')
    if 'tracks' in data:
        count=len(data['tracks'])
        trend=sum(r['track']=='trend' for r in data['tracks'])
        quality=count-trend
        meta=f'인기 {trend}개 · 완성도 {quality}개'
    else:
        count=len(data['works']);meta=f'{count}개 선정 사례 · 제작 연구'
    color=(int(mo)-1)%3
    return f'''<article class="report dfn-archive-card" data-date="{day}">
<a class="dfn-cover dfn-archive-cover" href="daily/{day}.html" aria-label="{day} 영상 리포트 보기"><span class="dfn-cover-art dfn-date-art dfn-date-art--{color}" aria-hidden="true"><span class="dfn-date-year">{yr} <span>VIDEO FIELD NOTES</span></span><strong>{mo}<span>.</span>{dy}</strong><span class="dfn-date-edition">DAILY ARCHIVE <span>{count} CASES</span></span></span><span class="dfn-cover-tag">일일 리포트</span><span class="dfn-cover-cta" aria-hidden="true">리포트 보기 ↗</span></a>
<h3 class="dfn-card-title"><time datetime="{day}">{day}</time> 영상 레퍼런스</h3><p class="dfn-muted dfn-archive-meta">{esc(meta)}</p></article>'''


def main(argv=None):
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--date',help='render one date and the archive')
    modes.add_argument('--all',action='store_true',help='explicitly regenerate all dated pages')
    args=parser.parse_args(argv)
    reports=read_reports()
    (ROOT/'daily').mkdir(exist_ok=True)
    target=args.date or reports[0][0]
    selected=reports if args.all else [(day,data) for day,data in reports if day==target]
    if not selected:
        raise ValueError(f'no date {target}')
    for day,data in selected:
        (ROOT/'daily'/f'{day}.html').write_text(render_detail(day,data),encoding='utf-8')
    (ROOT/'index.html').write_text(template('archive.html',latest=reports[0][0],count=len(reports),cards='\n'.join(archive_card(day,data) for day,data in reports)),encoding='utf-8')


if __name__=='__main__':
    main()
