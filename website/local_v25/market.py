"""v25 market inputs. Authenticate both earlier and additional table sets and rebuild every observation mask."""
from pathlib import Path
import sys,json,hashlib,importlib.util,collections,math
ROOT=Path(__file__).resolve().parent
P0=ROOT.parents[1]/'data/p0_v2'
spec=importlib.util.spec_from_file_location('previous_market',ROOT.parent/'local_v24/market.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
read=prev.read;sha=prev.sha;previous=prev.extensions
PINS={**prev.PINS,'jp_market_partitions_v1':'741c56533ef4f257ccb14eaac31d3ac270282b0fe650d46596916fcda6109b37','in_dining_partitions_v1':'93c845c486202af4e7d8b5c0322bb7a6521e861f704725573a94a1286dbdf780'}
FOLDERS=[P0/k for k in PINS]
EDITION_PIN='1dfb434cff623654efe0a337bf36c2f2bd9d8931a9f51c1ff80c3332ec691530'
def current():
 out={}
 for p in FOLDERS[2:]:
  assert sha(p/'index.json')==PINS[p.name]
  if p==FOLDERS[-1]:
   p=ROOT/'hces'
   assert sha(p/'index.json')==EDITION_PIN
  sub=read(p/'index.json')
  assert not out.keys()&sub.keys()
  out.update(sub)
 assert len(out)==40
 return out
def extensions():
 ext={**previous(),**current()};assert len(ext)==48
 return ext
def file(base,name):
 for p,pattern in zip((FOLDERS[2],ROOT/'hces'),('pro-jp_cons_','pro-hces_'),strict=True):
  if name.startswith(pattern)and (p/name).is_file():return p/name
 return prev.file(base,name)
def attach(d):
 import abs_matrix_v1 as au
 import in_dining_stage_v1 as hces,jp_market_stage_v1 as fies
 before=prev.attach(d)
 ext=current()
 for folder,iso,loc,rights in [(fies.STAGE,'JPN','JP','open'),(ROOT/'hces','IND','IN','research')]:
  tables=read(folder/'index.json')
  for k,spec in tables.items():
   f=folder/f'pro-{k}.json'
   m={**read(f),**spec}
   assert k==m['id'] and k not in d['professional']['tables'] and m['rights']==rights and m['view']=='market'
   assert spec==ext[k]and sha(f)==spec['sha'] and sha(folder/m['file'])==m['sha256']==spec['raw']
   assert sha(folder/m['download']['name'])==m['download']['sha256']
   assert set(m['coverage'])=={iso}
   top=m['topic'];fields=read(folder/'topics.json')[top]
   assert fields[0]==m['industry']and d['professional']['topics'].setdefault(top,fields)==fields
   d['professional']['tables'][k]=m
   axes=[{x:i for i,x in enumerate(sorted(m['vocab'][a]))}for a in m['axes']]
   assert m['axes'][0]=='geo'and math.prod(map(len,axes))<2**53
   places=collections.defaultdict(list);counts=collections.Counter();chosen={};ordinals={};masks={}
   for sid,codes,obs,*variants in au.core.unpack(folder/m['file'],m):
    g=codes[0];assert g==loc or (iso=='IND'and k=='hces_in_meals_a10s'and g in {x[0]for x in hces.REG.values()})
    pos=0
    for values,code in zip(axes,codes,strict=True):pos=pos*len(values)+values[code]
    periods=[m['periods'][r[0]]for r in obs if r[1]is not None]
    assert periods and sorted(set(periods))==periods and pos not in ordinals
    ordinals[pos]=masks.setdefault(tuple(sorted({q[:4]for q in periods})),len(masks))
    places[g].extend(periods);counts[g]+=1
    if m['areas'][g][2]==sid:chosen[g]=[min(periods),max(periods)]
   assert set(places)==set(m['areas'])==set(chosen) and sum(counts.values())==m['stats']['series']
   assert all(v[:2]==[counts[g],len(places[g])]for g,v in m['areas'].items())
   info={g:v+[min(places[g]),max(places[g])]+chosen[g]for g,v in m['areas'].items()}
   reach=m['coverage'][iso]+[m['start'],m['end'],sorted(info),'mixed'if len(info)>1 else'country',loc]
   assert reach[:3]==[len(ordinals),m['stats']['numbers'],info[loc][2]]
   positions=au.compress_positions(sorted(ordinals));bits=[ordinals[i] for i in sorted(ordinals)]
   mask=au.encode_codes(bits)
   assert list(au.decode_positions(positions))==sorted(ordinals)and list(au.decode_codes(mask))==bits
   d['coordinates'][k]={iso:positions}
   d['layers']['partitions'][k]=dict(input=m['sha'],areas=info,coverage={iso:reach})
   d['availability']['tables'][k]=dict(input=m['sha'],positions={iso:mask},years=[list(v)for v in masks],place={g:sorted({t[:4]for t in dates})for g,dates in places.items()})
  au.review_index(d,folder,tables)
 return {**before,**ext}
def prepare(d):
 from depth import fi
 attach(d)
 d['fieldIndex']=fi.build(d)[0]
 return d
