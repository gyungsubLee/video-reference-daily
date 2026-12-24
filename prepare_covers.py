"""Prepare responsive still-image covers only; no media downloads or browser bypass."""
from pathlib import Path
from datetime import date
from urllib.parse import urlparse, parse_qs
from concurrent.futures import ThreadPoolExecutor
import argparse
import hashlib
import io
import json
import re

import requests
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
Image.MAX_IMAGE_PIXELS = 40_000_000
MAX_BYTES = 12_000_000
MAX_IMAGE_HOSTS = {
    'i.ytimg.com','img.youtube.com','pbs.twimg.com','img.shuzhipunk.com','latentmatinee.com',
    'i0.hdslb.com','i1.hdslb.com','i2.hdslb.com','i3.hdslb.com','i4.hdslb.com','i5.hdslb.com',
    'pic1.zhimg.com','pic2.zhimg.com','pic3.zhimg.com','pic4.zhimg.com',
}


def image_urls(row):
    yt=row.get('yt')
    if yt and re.fullmatch(r'[A-Za-z0-9_-]{11}',yt):
        for _,url in row['links']:
            parsed=urlparse(url)
            if parsed.hostname in ('www.youtube.com','youtube.com') and parse_qs(parsed.query).get('v')==[yt]:
                return [f'https://i.ytimg.com/vi/{yt}/maxresdefault.jpg',f'https://i.ytimg.com/vi/{yt}/hqdefault.jpg']
            if parsed.hostname=='youtu.be' and parsed.path==f'/{yt}':
                return [f'https://i.ytimg.com/vi/{yt}/maxresdefault.jpg',f'https://i.ytimg.com/vi/{yt}/hqdefault.jpg']
    # Only accept a separately verified project-cover URL with explicit provenance.
    if row.get('image_verified') is True and row.get('image') and row.get('cover'):
        p=urlparse(row['image'])
        if p.scheme=='https' and p.hostname in MAX_IMAGE_HOSTS and not p.username and not p.password and not p.port:
            return [row['image']]
    return []


def get_image(url):
    # Never request video or audio. No retry after an access denial or rate limit.
    host=urlparse(url).hostname
    if host not in MAX_IMAGE_HOSTS:
        raise ValueError('unapproved image source')
    with requests.get(url,stream=True,timeout=(8,12),allow_redirects=False) as r:
        if r.status_code!=200:
            return r.status_code,None
        if r.headers.get('Content-Type','').split(';',1)[0].lower() not in {'image/jpeg','image/png','image/webp'}:
            return 415,None
        if int(r.headers.get('Content-Length','0') or '0')>MAX_BYTES:
            return 413,None
        b=bytearray()
        for chunk in r.iter_content(65536):
            b.extend(chunk)
            if len(b)>MAX_BYTES:return 413,None
    try:
        im=Image.open(io.BytesIO(b))
        if im.format not in {'JPEG','PNG','WEBP'} or min(im.size)<180:
            return 415,None
        im.load()
        return 200,ImageOps.exif_transpose(im).convert('RGB')
    except Exception:
        return 415,None


def cover(day, idx, row):
    urls=image_urls(row)
    if not urls:return {'id':idx,'reason':'정확한 공개 작품 이미지 미확보'}
    folder=ROOT/'assets/video-covers'/day
    folder.mkdir(parents=True,exist_ok=True)
    for u in urls:
        try:
            status,im=get_image(u)
        except requests.Timeout:return {'id':idx,'reason':'공개 이미지 연결 또는 읽기 시간 초과'}
        except requests.RequestException:return {'id':idx,'reason':'공개 이미지 DNS/연결 오류'}
        if status in (401,403,429,503):
            return {'id':idx,'reason':f'공개 이미지 HTTP {status} · 우회하지 않음'}
        if status!=200:
            if status==404 or status==415:continue
            return {'id':idx,'reason':f'공개 이미지 HTTP/파일 검증 {status}'}
        result={'id':idx,'image_source':u,'files':[]}
        for width in sorted({min(im.width,480),min(im.width,1120)}):
            out=im.copy()
            out.thumbnail((width,1120))
            p=folder/f'{idx:02d}-{out.width}.webp'
            out.save(p,'WEBP',quality=77,method=6)
            with Image.open(p) as rendered:
                assert rendered.format=='WEBP' and rendered.size==(out.width,out.height)
            b=p.read_bytes()
            result['files'].append({'path':p.relative_to(ROOT).as_posix(),'width':out.width,'height':out.height,
                'bytes':len(b),'gitsha':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()})
        return result
    return {'id':idx,'reason':'해당 공개 작품의 이미지 파일 부재 또는 해석 실패'}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--date',required=True)
    args=parser.parse_args()
    day=date.fromisoformat(args.date).isoformat()
    p=ROOT/'reports'/f'{day}.json'
    data=json.loads(p.read_text())
    if 'tracks' not in data:raise SystemExit('legacy: no cover conversion requested')
    if (data.get('cover_manifest') or []):
        raise SystemExit('existing manifest: preserve verified assets; do not overwrite')
    with ThreadPoolExecutor(max_workers=6) as pool:
        data['cover_manifest']=list(pool.map(lambda pair:cover(day,pair[0],pair[1]),enumerate(data['tracks'],1)))
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    n=sum(bool(m.get('files')) for m in data['cover_manifest'])
    print(f'{n}/{len(data["tracks"])} verified public still-image covers')


if __name__=='__main__':
    main()
