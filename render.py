from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import urlparse
import json

ROOT=Path(__file__).resolve().parent
sources=sorted((ROOT/'reports').glob('*.json'),reverse=True)
assert sources, 'no reports'
for src in sources:
    date.fromisoformat(src.stem)
def esc(value): return escape(str(value),quote=True)
def link(url,label):
    parsed=urlparse(url)
    if parsed.scheme != 'https' or not parsed.netloc or parsed.username: raise ValueError(url)
    return f'<a href="{esc(url)}">{esc(label)}</a>'
def render(src,base):
    r=json.loads(src.read_text(encoding='utf-8'))
    archive=''.join(f'<li><a href="{base}daily/{s.stem}.html">{s.stem}</a></li>' for s in sources)
    cards=[]
    for i,w in enumerate(r['works']):
        tag=('오늘 한 편 · ' if i==0 else '')+w['type']
        primary=link(w['link'],w['label'])
        extra=' · '+link(w['extra'],'제작진 인터뷰') if w.get('extra') else ''
        cards.append(f'<li><article><p class="tag{" pick" if i==0 else ""}">{esc(tag)}</p><h2>{esc(w["title"])}</h2><p class="meta">{esc(w["info"])}</p><p>{esc(w["about"])}</p><p>{primary}{extra}<br><small>{esc(w["check"])}</small></p></article></li>')
    return f"""<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{src.stem} · 영상 제작 레퍼런스</title><link rel="stylesheet" href="{base}style.css"></head>
<body><main><header><div class="kicker"><a href="{base}index.html">VIDEO REFERENCE DAILY</a> · <time datetime="{src.stem}">{src.stem}</time> KST</div><h1>영상 제작 레퍼런스</h1><p>{esc(r['summary'])}</p></header>
<ol aria-label="오늘의 작품">{''.join(cards)}</ol>
<section class="exercise"><h2>오늘 적용할 것</h2><p>{esc(r['exercise'])}</p></section>
<footer><nav aria-label="날짜별 리포트"><h2>지난 리포트</h2><ul>{archive}</ul></nav></footer></main></body></html>
"""
(ROOT/'daily').mkdir(exist_ok=True)
(ROOT/'index.html').write_text(render(sources[0],''),encoding='utf-8')
for src in sources:
    (ROOT/'daily'/f'{src.stem}.html').write_text(render(src,'../'),encoding='utf-8')
