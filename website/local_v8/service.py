"""One validation path for HTTP and MCP. NSO reporting years refer to the first year."""
from pathlib import Path
import importlib.util,re
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('atlas7',ROOT.parent/'local_v7/service.py')
prev=importlib.util.module_from_spec(spec);spec.loader.exec_module(prev)
Error,OPS,schema=prev.Error,prev.OPS,prev.schema
part_id=prev.part_id
def openapi():
 x=prev.openapi();x['info']['version']='1.3.0'
 x['info']['description']='One contract for HTTP and local stdio MCP. ASI uses the first year of April–March financial years. CPI bases are separate. Only metadata and coverage are available for local-only sources.'
 x['paths']['/api/v1/series']['get']['description']='Example: indicator=asi_2008_2640_n15&country=IND&year=2024. For prices use indicator=incpi_2024_01_idxC&country=IND&year=2026-11. Null means no data, never a zero.'
 return x
def expected(d,k,c,a):
 vs=d['values'][k].get(c,{})
 if not vs:return []
 if d['meta'][k].get('sourceKind')=='book':return sorted(vs)
 if a['src']=='asi':
  ys=d['indiaFactory'][a['edition']]['years']
  return [str(i)for i in range(int(ys[0][:4]),int(ys[-1][:4])+1)]
 if a['src']=='incpi':
  start,end=d['meta'][k]['window']
  return [str(y)+'-'+str(m).zfill(2)for y in range(int(start[:4]),int(end[:4])+1)for m in range(1,13)if start<=str(y)+'-'+str(m).zfill(2)<=end]
 if d['meta'][k]['frequency']=='年':
  return [str(i)for i in range(int(min(vs)),int(max(vs))+1)]
 return sorted(vs)
def query(d,op,args):
 if not isinstance(args,dict)or not isinstance(op,str)or any(not isinstance(v,str)for v in args.values()):raise Error(400,'参数类型有误')
 out=prev.query(d,op,args)
 k=args.get('indicator','')
 r=d['meta'].get(k)
 if op=='regions':
  q=args.get('q','').casefold()
  rows=d['branches'].get('services_idfoodall',{}).get('regions',[])
  out['indonesiaFoodReportingAreas']=[dict(name=z,label=e,table=1)for z,e,_ in rows if q in ('Indonesia IDN 印尼 印度尼西亚 '+z+' '+e).casefold()]
 if op=='quality' and args.get('country','IND')=='IND':
  out['issues']=list(out.get('issues',[]))+[x for x in d['surveyChecks']if args.get('year',x['period'])==x['period']and args.get('indicator','')in ['',*x['indicators']]]
 if op=='quality' and args.get('country','CHN')=='CHN' and args.get('year','2014')=='2014':
  out['issues']=list(out.get('issues',[]))+[dict(country='CHN',period='2014',sector='services_cnsalons',kind='inconsistent_vintages',indicators=['services_cnsalons_spacea','services_cnsalons_spaceb'],status='unresolved',notes='两版表 1 营业面积不一致，不自动拼接。')]
 if not r or op not in ('sources','series','coverage','compare'):return out
 a=d['branches'].get(r['sector'],{})
 family=a.get('src')
 if family not in ('asi','incpi','services'):return out
 out.update(frequency=r['frequency'],locator=r['locator'],perspective=r['perspective'],note_en=r['noteEn'])
 if family=='asi':out.update(source_kind=r.get('sourceKind','endpoint'),alternative=r.get('alternative'),source_conflict=r.get('sourceConflict'),classification='NIC '+a['edition'],code=a['nic'],field=r['fieldCode'],unit_source=r['rawUnit'],reporting_year='April to March, first year')
 if family=='incpi':out.update(price_base=a['base'],item_code=a['item'],coicop=a['coicop'],area=r['region'])
 if op=='coverage':
  for row in out['rows']:
   c=row['country']
   row['missing']=[t for t in expected(d,k,c,a)if t not in row['periods']]
 if op in ('series','compare'):
  if r['policy']!='open':raise Error(403,'受限序列')
  out['query']=args;out['rows']=[]
  for c in args['country'].split(','):
   vs=d['values'][k].get(c,{})
   periods=expected(d,k,c,a)
   for t in [args['year']]if args.get('year')else periods:
    v=vs.get(t)
    flag=d['flags'].get(k+':'+c+':'+t,'' if v is not None else'no_record')
    if v is None and not flag:flag='no_record'
    warning={'no_record':'原表无记录或超出覆盖','null_in_source':'原表该字段为空'}.get(flag,flag)
    row=dict(country=c,period=t,indicator=k,value=v,unit=r['unit'],flag=flag,warnings=[warning]if warning else[],notes=[],url=r.get('byYear',{}).get(t,r['url']))
    if family=='asi':
     row['fiscal_year']=t+'-'+str(int(t)+1)[-2:]
     if c=='IND':
      issues=[x for x in d['surveyChecks']if x['period']==t and k in x['indicators']]
      if issues:row.update(warnings=[x['notes']for x in issues],warnings_en=[x['notes_en']for x in issues],derived_growth=False)
    out['rows'].append(row)
 return out

