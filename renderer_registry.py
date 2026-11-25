"""Experimental dispatch boundary. No DES, dynamic imports or automatic mapping."""
from dataclasses import dataclass
from xml.etree import ElementTree as ET
import json
from copy import deepcopy

@dataclass(frozen=True)
class Result:
    svg: bytes
    state: dict | None
    report: dict
    checkpoint: bytes | None = None

REGISTRY = {
    'studio37': {'id':'studio37','input_schema':'studio37-lab-input/0.1','state':'persistent','identity':'BeerBelgio / Studio 37 (private)','output':'image/svg+xml'},
    'signal-bars': {'id':'signal-bars','input_schema':'aglab-metrics/0.1','state':'none','identity':'Neutral technical probe','output':'image/svg+xml'},
}

def metric_fixture():
    return {'schema':'aglab-metrics/0.1','source':'synthetic','metrics':[{'id':'alpha','value':12},{'id':'beta','value':4},{'id':'gamma','value':None},{'id':'delta','value':8}]}

def validate_metrics(doc):
    import re
    if not isinstance(doc,dict) or set(doc)!={'schema','source','metrics'} or doc['schema']!='aglab-metrics/0.1' or doc['source']!='synthetic':
        raise ValueError('Invalid synthetic metric envelope')
    rows=doc['metrics']
    if not isinstance(rows,list) or not 1<=len(rows)<=12:raise ValueError('Expected 1–12 metrics')
    ids=set()
    for row in rows:
        if not isinstance(row,dict) or set(row)!={'id','value'}:raise ValueError('Invalid metric')
        k,v=row['id'],row['value']
        if not isinstance(k,str) or not re.fullmatch('[a-z][a-z0-9-]{0,23}',k) or k in ids:raise ValueError('Invalid or duplicate metric ID')
        if v is not None and (type(v) is not int or not 0<=v<=10**9):raise ValueError('Invalid metric value')
        ids.add(k)
    return sorted(rows,key=lambda r:r['id'])

def bars(doc):
    rows=validate_metrics(doc); peak=max((r['value'] or 0 for r in rows),default=0) or 1
    h=64+len(rows)*42
    svg=ET.Element('svg',{'xmlns':'http://www.w3.org/2000/svg','viewBox':f'0 0 600 {h}','width':'600','height':str(h),'role':'img','aria-labelledby':'title desc'})
    ET.SubElement(svg,'title',{'id':'title'}).text='Signal bars — synthetic metrics'
    ET.SubElement(svg,'desc',{'id':'desc'}).text='; '.join(f"{r['id']}: {r['value'] if r['value'] is not None else 'unavailable'}" for r in rows)
    ET.SubElement(svg,'rect',{'width':'600','height':str(h),'fill':'#f5f2eb'})
    for i,r in enumerate(rows):
        y=36+i*42; v=r['value']; k=r['id']
        ET.SubElement(svg,'text',{'x':'16','y':str(y+15),'font-size':'13','fill':'#181715'}).text=k
        ET.SubElement(svg,'rect',{'x':'180','y':str(y),'width':'310','height':'20','fill':'#ddddd5'})
        if v is not None:ET.SubElement(svg,'rect',{'x':'180','y':str(y),'width':str(round(v/peak*310,3)),'height':'20','fill':'#386a49'})
        ET.SubElement(svg,'text',{'x':'500','y':str(y+15),'font-size':'12','fill':'#181715'}).text=str(v) if v is not None else 'N/A'
    return Result(ET.tostring(svg,encoding='utf-8',xml_declaration=True),None,{'renderer':'signal-bars','count':len(rows),'missing':sum(r['value'] is None for r in rows),'publication_authorized':False})

def render(renderer_id,doc,previous=None):
    if renderer_id=='studio37':
        from standalone_cli import generate
        from contract import read_bundle
        bundle=generate(deepcopy(doc),deepcopy(previous));svg,state,report=read_bundle(bundle)
        return Result(svg,state,report,bundle)
    if renderer_id=='signal-bars':
        if previous is not None:raise ValueError('Stateless renderer does not accept memory')
        return bars(deepcopy(doc))
    raise ValueError('Unknown renderer')
