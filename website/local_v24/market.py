"""Fixed consumer-market additions for the main build. No cache or live requests."""
import json,sys,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
P0=ROOT.parents[1]/'data/p0_v2'
sys.path.append(str(P0))
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
FOLDERS=[P0/(prefix+'_partitions_v1')for prefix in ['abs','jp']]
PINS={'abs_partitions_v1': 'cd7b72c7edc373fb56f6268caf4c4c0bdb43ea4d0c0b2d0a4ba3f6ea45b50834', 'jp_partitions_v1': '9c5c8d838d49e141a4335b64d142e32d4b5f448455ab84ca4e85e90bfef7d082'}
def extensions():
 result={}
 for folder in FOLDERS:
  assert sha(folder/'index.json')==PINS[folder.name]
  ext=read(folder/'index.json')
  assert not set(result)&set(ext)
  result.update(ext)
 assert len(result)==8
 return result
def file(base,name):
 for folder in FOLDERS:
  if name.startswith(('pro-abs_','pro-fies_'))and (folder/name).is_file():return folder/name
 return base/name
def attach(d):
 import abs_matrix_v1 as au,jp_partitions_v1 as jp
 ext=extensions()
 a=au.attach(d);b=jp.STAGE
 tables=json.loads((b/'index.json').read_bytes())
 add={}
 for k,spec in tables.items():
  file=b/f'pro-{k}.json';m={**json.loads(file.read_bytes()),**spec}
  assert au.core.digest(file)==spec['sha']and au.core.digest(b/m['file'])==spec['raw']==m['sha256']
  assert au.core.digest(b/spec['download']['name'])==spec['download']['sha256']
  assert k==m['id']and k not in d['professional']['tables']and m['rights']=='open'
  top=m['topic'];assert d['professional']['topics'].setdefault(top,jp.TOPICS[top])==jp.TOPICS[top]
  d['professional']['tables'][k]=m
  dimensions=[sorted(m['vocab'][i])for i in m['axes']]
  ords={};masks={}
  for sid,codes,rows in au.core.unpack(b/m['file'],m):
   pos=0
   for axis,code in zip(dimensions,codes,strict=True):pos=pos*len(axis)+axis.index(code)
   periods=tuple(sorted({m['periods'][q[0]][:4]for q in rows if q[1]is not None}))
   assert periods and pos not in ords;ords[pos]=masks.setdefault(periods,len(masks))
  assert len(ords)==m['stats']['series']
  span=[m['start'],m['end']]
  d['coordinates'][k]=dict(JPN=au.compress_positions(sorted(ords)))
  d['layers']['partitions'][k]=dict(input=m['sha'],areas=dict(JP=m['areas']['JP']+span+span),coverage=dict(JPN=m['coverage']['JPN']+span+[['JP'],'country','JP']))
  d['availability']['tables'][k]=dict(input=m['sha'],positions=dict(JPN=au.encode_codes([ords[p]for p in sorted(ords)])),years=list(masks),place=dict(JP=sorted(set(t for years in masks for t in years))))
  add[k]=m
 au.review_index(d,b,tables)

 assert set(ext)==set(a)|set(tables)
 for k in ext:
  block=d['availability']['tables'][k]
  block['years']=list(map(list,block['years']))
 return ext
def prepare(d):
 from depth import fi as field_index
 attach(d)
 d['fieldIndex']=field_index.build(d)[0]
 return d
