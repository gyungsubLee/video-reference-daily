from pathlib import Path
from html.parser import HTMLParser
import copy
from datetime import date, timedelta
import importlib.util
import json
import tempfile
import unittest
import shutil
import contextlib
import io

ROOT=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('video_render',ROOT/'render.py')
render=importlib.util.module_from_spec(spec)
spec.loader.exec_module(render)

class Inspect(HTMLParser):
    def __init__(self):
        super().__init__();self.cards=[];self.dates=[];self.links=[];self.images=[];self.templates=[];self.text=[]
    def handle_starttag(self,t,a):
        d=dict(a)
        if t=='article':
            if 'data-track' in d:self.cards.append(d['data-track'])
            if 'data-date' in d:self.dates.append(d['data-date'])
        if t=='a':self.links.append(d.get('href',''))
        if t=='img':self.images.append(d)
        if t=='template':self.templates.append(d['id'])
    def handle_data(self,d):self.text.append(d)
def inspect(s):
    p=Inspect();p.feed(s);return p

class ReportTests(unittest.TestCase):
    def test_approved_detail_and_manifest(self):
        p=inspect((ROOT/'daily/2026-12-24.html').read_text())
        self.assertEqual(p.cards.count('trend'),10)
        self.assertEqual(p.cards.count('quality'),10)
        self.assertEqual(len(p.images),18)
        self.assertEqual(len(p.templates),21)
        self.assertEqual(len([i for i in p.images if i['loading']=='eager']),2)
        for i in p.images:self.assertTrue((ROOT/'daily'/i['src']).is_file())
        self.assertIn('https://open.douyin.com/player/video?vid=7680953738341768549&autoplay=0&mode=pc',p.links)
        self.assertIn('https://www.youtube.com/watch?v=Q4wE2MtExsg',p.links)
        self.assertIn('https://x.com/Foyege24/status/2133872405978423338',p.links)
        self.assertIn('2026-12-24-original.html',p.links)
    def test_archive_latest_links_and_counts(self):
        p=inspect((ROOT/'index.html').read_text())
        days=[d for d,_ in render.read_reports()]
        self.assertEqual(p.dates,days)
        for day in days:self.assertTrue((ROOT/'daily'/f'{day}.html').is_file())
        self.assertIn('daily/'+days[0]+'.html',p.links)
        self.assertIn('인기 10개 · 완성도 10개',''.join(p.text))
    def test_legacy_contents_not_lost(self):
        for d,data in render.read_reports():
            if 'tracks' in data:continue
            p=inspect((ROOT/'daily'/f'{d}.html').read_text())
            self.assertEqual(p.cards,['legacy']*len(data['works']))
            all_text=''.join(p.text)
            for w in data['works']:
                self.assertIn(w['title'],all_text)
                self.assertIn(w['about'],all_text)
                self.assertIn(w['check'],all_text)
                self.assertIn(w['link'],p.links)
                if w.get('extra'):self.assertIn(w['extra'],p.links)
            self.assertIn(data['summary'],all_text)
            self.assertIn(data['exercise'],all_text)
        self.assertTrue((ROOT/'archive/original/2026-12-24.json').exists())
    def test_validation_bad_links_and_short_counts(self):
        data=json.loads((ROOT/'reports/2026-12-24.json').read_text())
        bad=copy.deepcopy(data);bad['tracks'][0]['links'][0][1]='javascript:alert(1)'
        with self.assertRaises(ValueError):render.validate_current('2026-12-24',bad)
        bad=copy.deepcopy(data);bad['tracks']=bad['tracks'][:-1];bad['coverage_note']='';bad['cover_manifest']=[]
        with self.assertRaises(ValueError):render.validate_current('2026-12-24',bad)
        bad=copy.deepcopy(data);bad['cover_manifest'][0]['files'][0]['path']='../../bad.webp'
        with self.assertRaises(ValueError):render.validate_current('2026-12-24',bad)
    def test_next_date_default_does_not_rewrite_prior(self):
        original=render.ROOT
        with tempfile.TemporaryDirectory() as t:
            copy_root=Path(t)/'repo'
            shutil.copytree(ROOT,copy_root,ignore=shutil.ignore_patterns('.git','__pycache__'))
            render.ROOT=copy_root
            try:
                previous={p.name:p.read_bytes() for p in (copy_root/'daily').glob('*.html')}
                data=json.loads((copy_root/'reports/2026-12-24.json').read_text())
                next_day=(date.fromisoformat(max(p.stem for p in (copy_root/'reports').glob('*.json')))+timedelta(days=1)).isoformat()
                data.update(date=next_day,cover_manifest=[],coverage_note='테스트용 임시 데이터 (게시하지 않음)')
                data.pop('previous_issue',None)
                (copy_root/'reports'/f'{next_day}.json').write_text(json.dumps(data))
                render.main([])
                p=inspect((copy_root/'index.html').read_text())
                self.assertEqual(p.dates[0],next_day)
                self.assertEqual(inspect((copy_root/'daily'/f'{next_day}.html').read_text()).cards.count('quality'),10)
                for name,blob in previous.items():self.assertEqual((copy_root/'daily'/name).read_bytes(),blob)
            finally:render.ROOT=original

if __name__=='__main__':unittest.main()
