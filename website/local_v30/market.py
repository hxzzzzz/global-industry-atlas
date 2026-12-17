from pathlib import Path
import sys,json,math,importlib.util
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parent
FOLDER=ROOT.parent/'local_v28'
spec=importlib.util.spec_from_file_location('prior28',FOLDER/'market.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
P0=prev.P0
read,sha,previous,household,office,EDITION_PIN=prev.read,prev.sha,prev.previous,prev.household,prev.office,prev.EDITION_PIN
research=prev.research
supply=prev.current
PINS={**prev.PINS,'culture_partitions_v1':'0177c9af4dca4edfd4fb6ec5c7c0366997d6506f13c203a27f2c8ed214152052'}
FOLDERS=[P0/k for k in PINS]
# The isolated worker imports service and market. It must never read the research archive.
ALIASES={(sid,y):k for sid,k in [('ae0848dd9a06dfc7','culture_venue_obs'),('4c79821db33978a4','culture_turnover_obs')]for y in ('2021','2023','2024','2025')}
def current():
 assert ALIASES=={(sid,y):('culture_venue_obs'if key=='entities'else'culture_turnover_obs')for sid,y,key in read(P0/'culture_stage_v1.json')['aliases']}
 path=FOLDERS[-1]/'index.json'
 assert sha(path)==PINS['culture_partitions_v1']
 out=read(path)
 assert set(out)=={'mct_operators','bj_stages','bj_districts','bj_operators'}and len(ALIASES)==8
 return out
def extensions():
 entries={**prev.extensions(),**current()};assert len(entries)==109
 return entries
def file(base,name):
 if name.startswith(('pro-bj_','pro-mct_')) and Path(name).name==name and (FOLDERS[-1]/name).is_file():return FOLDERS[-1]/name
 return prev.file(base,name)
def attach(d):
 global core,pack13,compress_positions,decode_positions,encode_codes,decode_codes
 before=prev.attach(d)
 from abs_partition_v1 import core,pack13
 from abs_matrix_v1 import compress_positions,decode_positions,encode_codes,decode_codes,review_index
 extra=current()
 for k,spec in extra.items():
  m=add_table(d,FOLDERS[-1],k,spec)
  assert m['industry']=='26'and m['view']=='production'and set(m['coverage'])=={'CHN'}
 review_index(d,FOLDERS[-1],extra)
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
  tags=dict(zip(axes,codes,strict=True));g=tags['geo'];c='CHN'
  assert g in (['CN']if key=='mct_operators'else ['p11']if key!='bj_districts'else['BJ'+str(i)for i in range(110101,110120)])
  for j,value,*_ in data:
   period=m['periods'][j]
   alias=ALIASES.get((sid,period))
   if alias:assert value==round(d['values'][alias]['CHN'][period]*(10000 if tags['measure']=='entities'else 1),6)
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
  local=key.startswith('bj_')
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
