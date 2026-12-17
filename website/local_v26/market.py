from pathlib import Path
import sys,json,math,importlib.util
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parent
FOLDER=ROOT.parent/'local_v25'
spec=importlib.util.spec_from_file_location('household25',FOLDER/'market.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
P0=prev.P0
read,sha,previous,household,EDITION_PIN=prev.read,prev.sha,prev.previous,prev.current,prev.EDITION_PIN
PINS={**prev.PINS,'oica_partitions_v1':'daf466aabd274b73c529d92c588469a73d0d69dab85811b89c81d5146a89d6a9','ip_office_partitions_v1':'b179a25be4d549bf021f518e11208892a343f15ac971e98d3f7fffea4dde2eb9'}
FOLDERS=[P0/k for k in PINS]
def current():
 out={}
 for folder in FOLDERS[-2:]:
  assert sha(folder/'index.json')==PINS[folder.name]
  out.update(read(folder/'index.json'))
 assert set(out)=={'oica_market','oica_production','ip_activity','ip_processing','ip_applications'}
 return out
def extensions():
 entries={**prev.extensions(),**current()};assert len(entries)==53
 return entries
def file(base,name):
 for folder,prefix in zip(FOLDERS[-2:],('pro-oica_','pro-ip_'),strict=True):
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
   assert m['industry']==('09'if k.startswith('oica')else'33')
   assert m['view']==('market'if k=='oica_market'else'production')
   assert all(set(r[3])<=set(m['metadata']['publishedEditions'])and r[3]for r in core.unpack(folder/m['file'],m)if len(r)>3)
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
 assert m['id']==key and key not in d['professional']['tables']and m['rights']=='open'
 topic=m['topic'];group=read(folder/'topics.json')[topic]
 assert group[0]==m['industry'] and d['professional']['topics'].setdefault(topic,group)==group
 iso={d['macro']['areas'][c]['iso2']:c for c in d['countries']}
 assert len(iso)==15 and set(iso.values())==set(pack13.ISO3.values())
 masks={};by_country=defaultdict(dict);seen=defaultdict(list);chosen={}
 axes=m['axes'];dims=[{c:i for i,c in enumerate(sorted(m['vocab'][name]))}for name in axes]
 assert math.prod(map(len,dims))<2**53
 for sid,codes,data,*editions in core.unpack(folder/m['file'],m):
  tags=dict(zip(axes,codes,strict=True));g=tags['geo'];c=iso[g]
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
  g=d['macro']['areas'][c]['iso2'];p=seen[g];a=m['areas'][g]
  assert a==m['coverage'][c] and a[:2]==[len(table),len(p)]
  desc[g]=[*a,min(p),max(p),*chosen[g]]
  reach[c]=[*a,min(p),max(p),[g],'country',g]
  positions[c]=compress_positions(sorted(table))
  code_list=[table[k]for k in sorted(table)]
  codes[c]=encode_codes(code_list);place[g]=sorted(set(p))
  assert list(decode_positions(positions[c]))==sorted(table)and list(decode_codes(codes[c]))==code_list
 d['professional']['tables'][key]=m
 d['coordinates'][key]=positions
 d['layers']['partitions'][key]=dict(input=m['sha'],areas=desc,coverage=reach)
 d['availability']['tables'][key]=dict(input=m['sha'],positions=codes,years=[list(periods)for periods in masks],place=place)
 return m
