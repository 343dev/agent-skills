"""Locale contracts and attribution fail-closed behavior."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str((Path(__file__).resolve().parents[2] / 'crypto-aml')/'scripts'))
from make_demos import build
from render_report import render
from localization import catalog, resolve_language, number, date
from attribution import normalize_goplus, screen_goplus


class LocalizationTests(unittest.TestCase):
    def test_priority(self):
        self.assertEqual(resolve_language('de','ru','en'),'de')
        self.assertEqual(resolve_language(None,'ru','en'),'ru')
        with self.assertRaises(ValueError):resolve_language()
    def test_no_implicit_language(self):
        r=build('unknown');r.pop('language')
        with self.assertRaises(ValueError):render(r)
    def test_english_catalog_and_safe_content(self):
        report = build('cex')
        original = copy.deepcopy(report['evidence'])
        document = render(report)
        self.assertIn('lang="en"', document)
        self.assertEqual(report['evidence'], original)
        self.assertIn('connect-src', document)
        self.assertIn('DEMO', document)

    def test_only_english_catalog_is_bundled(self):
        catalogs = Path(__file__).resolve().parents[2] / 'crypto-aml/assets/locales'
        self.assertEqual({path.name for path in catalogs.glob('*.json')}, {'en.json'})

    def test_missing_narrative_translation_rejected(self):
        report = build('high')
        report['presentation'] = {'language': 'ru', 'ui': catalog(report)[1]}
        with self.assertRaisesRegex(ValueError, 'presentation.text'):
            render(report, 'ru')
    def test_arbitrary_catalog(self):
        r=build('unknown');r['language']='es';r['content_language']='es'
        _,en=catalog(build('unknown'))
        with self.assertRaises(ValueError):catalog(r)
        r['presentation']={'language':'es','ui':en}
        # Completeness validation is deterministic; linguistic truth needs review.
        self.assertEqual(catalog(r)[0],'es')
        r['presentation']['ui']['print']=''
        with self.assertRaises(ValueError):catalog(r)
    def test_format(self):
        self.assertIn(',',number(1234.5,'de'))
        self.assertIn('янв',date('2026-01-03T12:00:00Z','ru'))
    def test_provider_claims(self):
        rows=normalize_goplus({'code':1,'result':{'mixer':'1','phishing_activities':'0'}},'0x'+'a'*40,'ethereum','S','E','2026-01-03T00:00:00Z')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['verification'],'provider_claim')
        self.assertEqual(normalize_goplus({'code':1,'result':{}},'a','ethereum','S','E','date'),[])
        with self.assertRaises(ValueError):normalize_goplus({'code':0},'a','ethereum','S','E','date')
    def test_provider_outage(self):
        r=build('unknown')
        with tempfile.TemporaryDirectory() as d:
            screen_goplus(r,Path(d)/'provider','0x'+'a'*40,'ethereum',lambda url:(None,{'url':url,'retrieved_at':'2026-01-03T00:00:00Z','status':'unavailable'}))
        self.assertEqual(r['sources'][-1]['status'],'unavailable')
        self.assertEqual(r['address_assessment']['risk'],'UNKNOWN')


if __name__=='__main__':unittest.main()
