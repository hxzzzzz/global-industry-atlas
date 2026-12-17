from pathlib import Path
import sys,json,math,importlib.util
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parent
FOLDER=ROOT.parent/'local_v27'
spec=importlib.util.spec_from_file_location('prior27',FOLDER/'market.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
P0=prev.P0
read,sha,previous,household,office,EDITION_PIN=prev.read,prev.sha,prev.previous,prev.household,prev.office,prev.EDITION_PIN
research=prev.current
PINS={**prev.PINS,'ember_partitions_v1':'103db76b5a5024e384cd200e3eb0223e919097df0510c5f84cb5a4cb57357e49','aies_partitions_v1':'6b0a2b53b36e945706baf8021294bd8a6653f64a47a0e368c8097c2b1b1c009b'}
FOLDERS=[P0/k for k in PINS]
def current():
 out={}
 for folder in FOLDERS[-2:]:
  assert sha(folder/'index.json')==PINS[folder.name]
  out.update(read(folder/'index.json'))
 assert len(out)==42 and all(k.startswith(('ember_','us_aies_')) for k in out)
 return out
def extensions():
 entries={**prev.extensions(),**current()};assert len(entries)==105
 return entries
def file(base,name):
 for folder,prefix in zip(FOLDERS[-2:],('pro-ember_','pro-us_aies_'),strict=True):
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
   assert m['industry']==('05'if k.startswith('ember_')else k[-2:])
   assert m['view']==('trade'if k.startswith('ember_net_imports')else'market'if k.startswith('ember_demand')else'production')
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
 assert m['id']==key and key not in d['professional']['tables']and m['rights']==('open'if key.startswith('ember_')else'research')
 topic=m['topic'];group=read(folder/'topics.json')[topic]
 assert group[0]==m['industry'] and d['professional']['topics'].setdefault(topic,group)==group
 iso={d['macro']['areas'][c]['iso2']:c for c in d['countries']}
 assert len(iso)==15 and set(iso.values())==set(pack13.ISO3.values())
 masks={};by_country=defaultdict(dict);seen=defaultdict(list);chosen={}
 axes=m['axes'];dims=[{c:i for i,c in enumerate(sorted(m['vocab'][name]))}for name in axes]
 assert math.prod(map(len,dims))<2**53
 for sid,codes,data,*editions in core.unpack(folder/m['file'],m):
  tags=dict(zip(axes,codes,strict=True));g=tags['geo'];c='IDN'if key=='tapera_flpp_province'and g.startswith('ID-FLPP-')else iso[g]
  assert (tags['freq']=='A')==(m['frequency']=='annual')
  ordinal=0
  for lookup,x in zip(dims,codes,strict=True):ordinal=ordinal*len(lookup)+lookup[x]
  active=tuple(m['periods'][r[0]]for r in data if r[1]is not None)
  assert active and list(active)==sorted(set(active)) and ordinal not in by_country[c]
  by_country[c][ordinal]=masks.setdefault(tuple(sorted({p[:4]for p in active})),len(masks))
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
   place[g]=sorted({t[:4] for t in p})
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
