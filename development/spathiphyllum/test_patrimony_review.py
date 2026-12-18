import os
import unittest
from pathlib import Path
import json
from xml.etree import ElementTree as ET
from copy import deepcopy
from projection import project, sha, GAUGES
from .patrimony_review import review

class PatrimonyReview(unittest.TestCase):
    def test_exact_display(self):
        raw=Path(os.environ['PATRIMONY_LEGACY']).read_bytes()
        a=json.loads(Path(os.environ['PATRIMONY_AGGREGATE']).read_text())
        p=project(raw,sha(raw),a)
        svg,mapping,display,proof=review(p,sha(p))
        self.assertEqual(list(display),['RELEASES','COMMITS','MERGES','SOURCE FILES','LOC','DOCS','PROJECTS','ACTIVITIES'])
        self.assertEqual([display[k] for k in GAUGES],['623','97109','361'])
        desc=ET.fromstring(svg).find('{http://www.w3.org/2000/svg}desc').text
        for k,v in display.items(): self.assertIn(k+': '+v,desc)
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
