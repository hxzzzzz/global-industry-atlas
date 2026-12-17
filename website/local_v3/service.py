from pathlib import Path
import importlib.util
source=Path(__file__).resolve().parent.parent/'local_v2'/'service.py'
spec=importlib.util.spec_from_file_location('base_service',source)
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
OPS=base.OPS
Error=base.Error
openapi=base.openapi
schema=base.schema
def query(d,op,args):
 response=base.query(d,op,args)
 if op=='regions':
  g=d['filmRegions']
  names={**g['labels'],'su':'Suzhou','kun':'Kunshan','high':'Kunshan High-Tech Zone'}
  q=args.get('q','').casefold()
  extra={}
  for key,en in names.items():
   local=g['local'].get(key)
   name=local['name'] if local else key
   if q not in (key+' '+en+' '+name+' 电影 票房').casefold():continue
   extra[key]=dict(name=name,en=en,level=local['level'] if local else ('单列统计单元' if key=='新疆生产建设兵团' else '省级'),
      parent=local['parent'] if local else 'CN',periods=['2025'] if local else sorted(g['tables']),
      sources=[g['sources'][local['source']]] if local else [g['sources'][t['key']] for t in g['tables'].values()],
      policy='local',notes='2023 地区票房加总与全国值不符，跨断点变化暂停计算。')
  response.update(filmRegions=extra,scope=response['scope']+' 电影地区数据仅提供来源和覆盖。地区按当年原表，键为项目内部标识。')
  t=d['territories']
  areas={}
  for c,levels in t['values'].items():
   for level,groups in levels.items():
    for code,locations in groups.items():
     for k,years in locations.items():
      if q not in (' '.join([c,d['countries'][c],level,k,t['names'][k]])).casefold():continue
      row=areas.setdefault(c+'-'+level+'-'+k,dict(country=c,code=k,name=t['names'][k],level=level,source=t['sources'][level],currency=t['units'][c],policy='local',coverage={}))
      row['coverage'][code]=[min(years),max(years),len(years)]
  response.update(territories=areas)
 return response
