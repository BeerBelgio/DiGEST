"""Experimental local mapping: no acquisition, live writer or arbitrary execution."""
from copy import deepcopy
import math,re,sys,json
from pathlib import Path
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'runtime'))
from contract import canonical,digest,strict_load,validate,LABELS
from renderer_registry import render
from functools import lru_cache
SCHEMA='aglab-mapping-session/0.1'
LIMIT=10**9
ID=re.compile(r'[a-z][a-z0-9-]{0,23}\Z')

def base_doc():return strict_load((ROOT/'runtime/fixtures/initial.json').read_bytes())
def targets(renderer):
 if renderer=='studio37':
  return [f'count:{k}' for k in LABELS if k!='PROJECTS']+[f'nucleus:{i}:{k}' for i in range(8) for k in ('observed','cycles')]
 if renderer=='signal-bars':return [f'bar:{i}' for i in range(1,5)]
 raise ValueError('Unknown renderer')
def number(v,lo=0,hi=LIMIT):
 if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError('Numeric value outside range')
 return v
def exact(x,keys):
 if not isinstance(x,dict) or set(x)!=set(keys.split()):raise ValueError('Unexpected fields')
def demo():
 rows=[{'id':'activity','label':'Activity','unit':'events','value':0,'quality':'synthetic'},{'id':'cycles','label':'Cycles','unit':'events','value':0,'quality':'synthetic'},{'id':'commits','label':'Commits','unit':'events','value':11,'quality':'synthetic'},{'id':'audience','label':'Audience','unit':'people','value':24,'quality':'synthetic'},{'id':'unknown','label':'Unavailable','unit':'events','value':None,'quality':'missing'}]
 return {'schema':SCHEMA,'dataset':{'source':'synthetic-demo','metrics':rows},'preset':{'renderer':'studio37','rules':[{'source':'commits','target':'count:COMMITS','gain':1,'curve':'linear'},{'source':'activity','target':'nucleus:0:observed','gain':1,'curve':'linear'},{'source':'cycles','target':'nucleus:0:cycles','gain':1,'curve':'linear'}]},'timeline':{'tick':0,'rates':{'activity':5,'cycles':1,'commits':5,'audience':3,'unknown':0}}}
def bar_preset():return {'renderer':'signal-bars','rules':[{'source':k,'target':f'bar:{i}','gain':1,'curve':'linear'} for i,k in enumerate(('activity','cycles','audience','unknown'),1)]}
def checked(s):
 exact(s,'schema dataset preset timeline')
 if s['schema']!=SCHEMA:raise ValueError('Unknown session schema')
 d,p,t=s['dataset'],s['preset'],s['timeline'];exact(d,'source metrics');exact(p,'renderer rules');exact(t,'tick rates')
 if d['source']!='synthetic-demo':raise ValueError('Only synthetic datasets accepted')
 rows=d['metrics'];rules=p['rules'];ts=targets(p['renderer']);ids=set()
 if not isinstance(rows,list) or not 1<=len(rows)<=64 or not isinstance(rules,list) or not 1<=len(rules)<=64:raise ValueError('Dataset/rule budget exceeded')
 for r in rows:
  exact(r,'id label unit value quality');k=r['id']
  if not isinstance(k,str) or not ID.fullmatch(k) or k in ids:raise ValueError('Invalid/duplicate ID')
  ids.add(k)
  for key,n in [('label',60),('unit',24)]:
   if not isinstance(r[key],str) or not 1<=len(r[key])<=n or any(ord(c)<32 or 0xD800<=ord(c)<=0xDFFF for c in r[key]):raise ValueError('Invalid label/unit')
  if r['value'] is None:
   if r['quality']!='missing':raise ValueError('Missing value must be explicit')
  elif r['quality']!='synthetic':raise ValueError('Only synthetic values accepted')
  else:number(r['value'])
 if type(t['tick']) is not int or not 0<=t['tick']<=10**6 or not isinstance(t['rates'],dict) or set(t['rates'])!=ids:raise ValueError('Invalid timeline')
 for rate in t['rates'].values():number(rate)
 seen=set()
 for r in rules:
  exact(r,'source target gain curve')
  if r['source'] not in ids or r['target'] not in ts or (r['source'],r['target']) in seen or r['curve'] not in ('linear','saturation'):raise ValueError('Invalid/duplicate mapping')
  seen.add((r['source'],r['target']));number(r['gain'],0,100)
 return s

def resolve(s):
 checked(s);rows={r['id']:r for r in s['dataset']['metrics']};t=s['timeline'];values={k:None if r['value'] is None else number(r['value']+t['tick']*t['rates'][k]) for k,r in rows.items()};groups={}
 for r in s['preset']['rules']:
  v=values[r['source']];v=None if v is None else v*r['gain'];v=None if v is None else (100*(1-math.exp(-v/100)) if r['curve']=='saturation' else v)
  groups.setdefault(r['target'],[]).append((r['source'],v))
 # Stable order + explicit sum, no silent missing-as-zero; half-up for integer targets.
 mapped={k:None if any(v is None for _,v in group) else math.floor(number(math.fsum(v for _,v in sorted(group)))+.5) for k,group in groups.items()}
 return values,mapped,groups,rows
@lru_cache(maxsize=1)
def live_anchor():return render('studio37',base_doc())
def preview(s):
 values,mapped,groups,rows=resolve(s);renderer=s['preset']['renderer'];doc=base_doc()
 if renderer=='studio37':
  for k,v in mapped.items():
   if v is None:raise ValueError('Studio 37 requires known mapped values: '+k)
   parts=k.split(':')
   if parts[0]=='count':doc['counts'][parts[1]]=v
   else:doc['nuclei'][int(parts[1])][parts[2]]=v
  validate(doc);a=live_anchor();result=render(renderer,doc,a.state)
  svg=result.svg;state=result.state
 else:
  metrics=[{'id':f'bar-{k.split(":")[1]}','value':v} for k,v in sorted(mapped.items())];result=render(renderer,{'schema':'aglab-metrics/0.1','source':'synthetic','metrics':metrics});state=None
  root=ET.fromstring(result.svg);ns={'s':'http://www.w3.org/2000/svg'};aliases={f'bar-{k.split(":")[1]}':' + '.join(rows[src]['label'] for src,_ in sorted(groups[k]))[:60] for k in mapped}
  for e in root.findall('s:text',ns):
   if e.text in aliases:e.text=aliases[e.text]
  root.find('s:desc',ns).text='; '.join(f'{aliases[m["id"]]}: {m["value"] if m["value"] is not None else "unavailable"}' for m in metrics)
  svg=ET.tostring(root,encoding='utf-8',xml_declaration=True)
 return {'renderer':renderer,'svg':svg,'state':state,'values':values,'mapped':mapped,'sha256':digest(svg),'session_sha256':digest(canonical(s)),'publication_authorized':False}
