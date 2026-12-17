"""I-PAR registry-only extension to the research profile. No import-time reading of local receipts."""
from pathlib import Path
import sys,math,json,hashlib
from collections import defaultdict
import importlib.util
ROOT=Path(__file__).resolve().parent
parent=ROOT.parent/'local_v30'
spec=importlib.util.spec_from_file_location('prior30',parent/'market.py')
legacy=importlib.util.module_from_spec(spec);spec.loader.exec_module(legacy)
P0=legacy.P0
FOLDER=P0/'ipar_partitions_v1'
PIN='3c139b5286a670f2fe84f32193f654d697b2b0af318aa0e8eaeeb65418518d45'
KEY='ipar_wellness'
read=legacy.read
def add(d):
 global core,pack13,compress_positions,decode_positions,encode_codes,decode_codes
 from abs_partition_v1 import core,pack13
 from abs_matrix_v1 import compress_positions,decode_positions,encode_codes,decode_codes,review_index
 assert core.digest(FOLDER/'index.json')==PIN
 spec=read(FOLDER/'index.json')
 assert set(spec)=={KEY}
 saved=d['reviewIndex'].copy()
 m=add_table(d,FOLDER,KEY,spec[KEY])
 assert m['industry']=='31'and m['view']=='production'and set(m['coverage'])=={'IDN'}
 review_index(d,FOLDER,spec)
 assert all(d['reviewIndex'].get(k)==v for k,v in saved.items())
 return m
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
  tags=dict(zip(axes,codes,strict=True));g=tags['geo'];c='IDN'
  assert g=='ID'and tags['freq']=='A' and m['frequency']=='annual'
  assert tags['activity']in {'96121','96122','96129','96230','86995'}
  assert all(m['periods'][j]<'2026'for j,*_ in data)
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
  local=False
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

previous,household,office,research,supply,EDITION_PIN,ALIASES,current,sha=[getattr(legacy,k)for k in ('previous','household','office','research','supply','EDITION_PIN','ALIASES','current','sha')]
PINS={**legacy.PINS,'ipar_partitions_v1':PIN}
FOLDERS=[*legacy.FOLDERS,FOLDER]
def register():
 assert sha(FOLDER/'index.json')==PIN
 return read(FOLDER/'index.json')
def file(base,name):
 if name.startswith('pro-ipar_')and Path(name).name==name and(FOLDER/name).is_file():return FOLDER/name
 return legacy.file(base,name)
def extensions():return {**legacy.extensions(),**register()}
def attach(d):
 old=legacy.attach(d);add(d)
 return {**old,**register()}
def prepare(d):
 from depth import fi
 attach(d)
 d['fieldIndex']=fi.build(d)[0]
 return d
