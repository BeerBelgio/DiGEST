import os
import unittest
from pathlib import Path
import json
from xml.etree import ElementTree as ET
from copy import deepcopy
from projection import project, sha, GAUGES, read
from .patrimony_review import review

class PatrimonyReview(unittest.TestCase):
    def test_persisted_display(self):
        raw = Path(os.environ['PATRIMONY_REVIEW_FILE']).read_bytes()
        pin = os.environ['PATRIMONY_REVIEW_PIN']
        doc = read(raw, pin)
        original = Path(os.environ['PATRIMONY_LEGACY']).read_bytes()
        self.assertEqual(doc['legacy'].encode(), original)
        self.assertFalse(doc['publication_authorized'])
        self.assertEqual(doc['credit_delta'], 0)
        svg, mapping, display, _ = review(raw, pin)
        fixture = json.loads(Path(os.environ['PATRIMONY_AGGREGATE']).read_bytes())
        baseline = project(original, sha(original), fixture)
        first, layout, panel, _ = review(baseline, sha(baseline))
        self.assertEqual(len(mapping), 10)
        self.assertEqual(mapping, layout)
        self.assertEqual(list(display), list(panel))
        desc = ET.fromstring(svg).find('{http://www.w3.org/2000/svg}desc').text
        self.assertIn('non-live', desc)
        for k, value in display.items():
            expected = str(doc['observation']['metrics'][k]) if k in GAUGES else panel[k]
            if k == 'LOC':
                loc = int(expected)
                if loc >= 1000:
                    expected = f'{loc//1000}.{(loc%1000)//100}K'
            self.assertEqual(value, expected)
            label = 'LINES OF CODE' if k == 'LOC' else k
            self.assertIn(label + ': ' + expected, desc)
        self.assertTrue(svg == review(raw, pin)[0])
        if doc['observation'] == fixture:
            self.assertTrue(first == svg)
        with self.assertRaises(ValueError):
            review(raw + b' ', pin)
        print('PATRIMONY_RENDER_PASS nuclei=10 metrics=8 replay=equal svg=' + sha(svg))

    def test_exact_display(self):
        raw=Path(os.environ['PATRIMONY_LEGACY']).read_bytes()
        a=json.loads(Path(os.environ['PATRIMONY_AGGREGATE']).read_text())
        p=project(raw,sha(raw),a)
        svg,mapping,display,proof=review(p,sha(p))
        self.assertEqual(list(display),['RELEASES','COMMITS','MERGES','SOURCE FILES','LOC','DOCS','PROJECTS','ACTIVITIES'])
        self.assertEqual([display[k] for k in GAUGES],['623','97.1K','361'])
        desc=ET.fromstring(svg).find('{http://www.w3.org/2000/svg}desc').text
        for k, v in display.items():
            label = 'LINES OF CODE' if k == 'LOC' else k
            self.assertIn(label + ': ' + v, desc)
        self.assertIn('non-live',desc)
        self.assertEqual(len(mapping),10)
        self.assertEqual(svg,review(p,sha(p))[0])
        b=deepcopy(a)
        b['metrics']['LOC']=0
        b['detail']['source']['loc_unique']=0
        q=project(raw,sha(raw),b)
        new,other,newdisplay,_=review(q,sha(q))
        self.assertEqual(other,mapping)
        self.assertEqual(newdisplay['LOC'],'0')
        self.assertNotEqual(new,svg)
        with self.assertRaises(ValueError): review(p,'0'*64)

if __name__=='__main__': unittest.main()
