from pathlib import Path
import sys,json,math,importlib.util
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parent
FOLDER=ROOT.parent/'local_v26'
spec=importlib.util.spec_from_file_location('prior26',FOLDER/'market.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
P0=prev.P0
read,sha,previous,household,office,EDITION_PIN=prev.read,prev.sha,prev.previous,prev.household,prev.current,prev.EDITION_PIN
PINS={**prev.PINS,'ai_housing_partitions_v1':'61058838068f844873d1bf777b41f5666804fb5ce9f2d4da6b991d60439cde7f','tapera_partitions_v1':'0ebaccdddf3391d79b729309a8e09f6cdccc3f5ef3a772c584c35eb75a364e6f'}
FOLDERS=[P0/k for k in PINS]
def current():
 out={}
 for folder in FOLDERS[-2:]:
  assert sha(folder/'index.json')==PINS[folder.name]
  out.update(read(folder/'index.json'))
 assert len(out)==10 and all(k.startswith(('eto_','tapera_flpp_','cbr_')) for k in out)
 return out
def extensions():
 entries={**prev.extensions(),**current()};assert len(entries)==63
 return entries
def file(base,name):
 for folder,prefix in zip(FOLDERS[-2:],(('pro-eto_','pro-cbr_'),'pro-tapera_'),strict=True):
  if name.startswith(prefix)and Path(name).name==name and (folder/name).is_file():return folder/name
 return prev.file(base,name)
def attach(d):
 global core,pack13,compress_positions,decode_positions,encode_codes,decode_codes
 before=prev.attach(d)
 from abs_partition_v1 import core,pack13
 from abs_matrix_v1 import compress_positions,decode_positions,encode_codes,decode_codes,review_index
 extra=current()
 for folder in FOLDERS[-2:]:
  block=read(folder/'index.json')
  for k,spec in block.items():
   m=add_table(d,folder,k,spec)
   assert m['industry']==('22'if k.startswith('eto_')else'15')
   assert m['view']==('company'if k.endswith('_investment')else'market'if k.startswith('tapera')else'production')
  review_index(d,folder,block)
 return {**before,**extra}
def prepare(d):
 from depth import fi
 attach(d)
 d['fieldIndex']=fi.build(d)[0]
 return d
def add_table(d,folder,key,spec):
 m={**read(folder/('pro-'+key+'.json')),**spec}
 assert core.digest(folder/('pro-'+key+'.json'))==spec['sha']
 assert core.digest(folder/m['file'])==m['sha256']==spec['raw']
 assert core.digest(folder/m['download']['name'])==m['download']['sha256']
 assert m['id']==key and key not in d['professional']['tables']and m['rights']=='research'
 topic=m['topic'];group=read(folder/'topics.json')[topic]
 assert group[0]==m['industry'] and d['professional']['topics'].setdefault(topic,group)==group
 iso={d['macro']['areas'][c]['iso2']:c for c in d['countries']}
 assert len(iso)==15 and set(iso.values())==set(pack13.ISO3.values())
 masks={};by_country=defaultdict(dict);seen=defaultdict(list);chosen={}
 axes=m['axes'];dims=[{c:i for i,c in enumerate(sorted(m['vocab'][name]))}for name in axes]
 assert math.prod(map(len,dims))<2**53
 for sid,codes,data,*editions in core.unpack(folder/m['file'],m):
  tags=dict(zip(axes,codes,strict=True));g=tags['geo'];c='IDN'if key=='tapera_flpp_province'and g.startswith('ID-FLPP-')else iso[g]
  if key=='eto_disclosed_investment':
   ready=[m['periods'][j]for j,x,flag,*rest in data if x is not None and not flag]
   m.setdefault('eligible',{}).setdefault(g,{})[tags['measure']]=ready
  ordinal=0
  for lookup,x in zip(dims,codes,strict=True):ordinal=ordinal*len(lookup)+lookup[x]
  active=tuple(m['periods'][r[0]]for r in data if r[1]is not None)
  assert active and list(active)==sorted(set(active)) and ordinal not in by_country[c]
  by_country[c][ordinal]=masks.setdefault(active,len(masks))
  seen[g].extend(active)
  if sid==m['areas'][g][2]:chosen[g]=[min(active),max(active)]
 assert set(by_country)==set(m['coverage']) and set(chosen)==set(seen)==set(m['areas'])
 positions={};codes={};desc={};reach={};place={}
 for c,table in by_country.items():
  local=key=='tapera_flpp_province'
  places=sorted(seen)if local else[d['macro']['areas'][c]['iso2']]
  for g in places:
   p=seen[g];a=m['areas'][g]
   assert a[1]==len(p)
   desc[g]=[*a,min(p),max(p),*chosen[g]]
   place[g]=sorted(set(p))
  periods=[p for g in places for p in seen[g]]
  a=m['coverage'][c]
  assert a[:2]==[len(table),len(periods)]
  exemplar,=[g for g in places if m['areas'][g][2]==a[2]]
  reach[c]=[*a,min(periods),max(periods),places,'regional'if local else'country',exemplar]
  positions[c]=compress_positions(sorted(table))
  code_list=[table[k]for k in sorted(table)]
  codes[c]=encode_codes(code_list)
  assert list(decode_positions(positions[c]))==sorted(table)and list(decode_codes(codes[c]))==code_list
 d['professional']['tables'][key]=m
 d['coordinates'][key]=positions
 d['layers']['partitions'][key]=dict(input=m['sha'],areas=desc,coverage=reach)
 d['availability']['tables'][key]=dict(input=m['sha'],positions=codes,years=[list(periods)for periods in masks],place=place)
 return m
