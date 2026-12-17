"""Local regional series by explicit publisher, metric, period and edition."""
OPS={
 'regional_catalog':('地区经济指标、统计范围及可用来源。Regional accounts and dimensions.',['country'],[]),
 'regional_series':('地区序列或同年截面。按版本读原表；可同时列出所有版本。Region time series or annual cross-section.',['country','source','metric'],['region','year','edition'])}
HELP=dict(source='nbs (China Statistical Yearbook), tl2 or tl3 (OECD). Country and source must match the catalogue.',
 region='Regional ID within this country and source, e.g. CN19. Specify region or year or both.',
 edition='Yearbook edition, latest or all. Fixed editions never backfill missing years. OECD uses latest only.')
OC={
 '_T':['全部活动','All activities'],'A':['农林牧渔','Agriculture, forestry and fishing'],'BTE':['工业（不含建筑）','Industry excluding construction'],'C':['制造业','Manufacturing'],'F':['建筑','Construction'],'GTI':['批零、运输、住宿餐饮','Trade, transport, accommodation and food'],'J':['信息和通信','Information and communication'],'K':['金融和保险','Finance and insurance'],'L':['房地产','Real estate'],'M_N':['专业与行政服务','Professional and administrative services'],'OTQ':['公共管理、教育和卫生','Public administration, education and health'],'RTU':['文娱及其他服务','Arts and other services']}
def nbs_allowed(d):
 return bool(d.get('regionalChina')) and d['regionalChina'].get('rights')in (('open',)if d.get('_public')else('research','open'))
def series_request(d,op,args,Error):
 c=args['country']
 a=d.get('regionalChina') if c=='CHN' else None
 if c not in d['macro']['areas']:raise Error(400,'无效经济体')
 t=d['territories']
 o=t['values'].get(c,{})
 res=dict(version=d['version'],query=args)
 if op=='regional_catalog':
  rs={}
  if a:
   public=nbs_allowed(d)
   rs['nbs']=dict(source=a['source'],terms=a['terms'],credit=a['credit'],accessible=public,rights=a['rights'],areas=a['areas'],metrics=a['metrics'],units=a['units'],
                   editions=sorted(set(m['edition']for m in a['docs'].values())),documents=a['docs'] if public else {k:r['url']for k,r in a['docs'].items()})
  for k,v in o.items():
   if k not in ('tl2','tl3'):continue
   # A publication build requires independent clearance and the local snapshot is never public.
   rs[k]=dict(source='OECD '+k.upper(),url=t['sources'][k],accessible=not d.get('_public'),unit='million '+t['units'][c],
           metrics={i:dict(names=OC.get(i,[i,i]),years=sorted({y for rows in z.values()for y in rows}))for i,z in v.items()},
           areas={x:t['names'].get(x,x) for x in sorted({x for rows in v.values()for x in rows}) if not x.endswith('ZZ')})
  return dict(**res,sources=rs)
 reg=args.get('region');y=args.get('year');src=args['source'];m=args['metric'];ed=args.get('edition','latest')
 if not y and not reg:raise Error(400,'请指定地区或年份')
 rows=[]
 if src in ('tl2','tl3') and m in o.get(src,{}):
  if d.get('_public'):raise Error(403,'研究版地区序列未获公开许可')
  if ed!='latest':raise Error(400,'地区表未提供该版次')
  panel=o[src][m]
  areas=sorted(x for x in panel if not x.endswith('ZZ'))
  years=sorted({v for r in panel.values()for v in r})
  if (y and y not in years)or(reg and reg not in areas):raise Error(400,'地区或年份不可用')
  for code in [reg] if reg else areas:
   for period in [y]if y else years:
    rows.append(dict(region=code,name=t['names'].get(code,code),period=period,value=panel[code].get(period),flag=t['flags'].get('/'.join([c,src,m,code,period]),'')))
  return dict(**res,rows=rows,url=t['sources'][src],unit='million '+t['units'][c],metric=OC.get(m,[m,m]),measure='gross value added at current prices')
 if src!='nbs'or not a or m not in a['data']:raise Error(400,'无效来源或指标')
 if not nbs_allowed(d):raise Error(403,'地区资料只允许研究使用')
 metric=a['metrics'][m]
 yrs=list(map(str,metric['years']))
 if (y and y not in yrs)or(reg and reg not in a['areas']):raise Error(400,'地区或年份不可用')
 if ed not in ('all','latest')and ed not in {str(a['docs'][r[1]]['edition'])for z in a['data'][m].values()for cells in z.values()for r in cells}:raise Error(400,'该指标没有所选版次')
 docs={};alerts={}
 for entry in a['alerts']:alerts.setdefault(tuple(entry[:2]),[]).append(entry[2:])
 for code in [reg]if reg else a['areas']:
  for period in [y]if y else yrs:
   cells=a['data'][m][code].get(period,[])
   matches=cells if ed=='all'else cells[:1]if ed=='latest'else [r for r in cells if str(a['docs'][r[1]]['edition'])==ed]
   for text,key,locator in matches or [(None,None,None)]:
    if key:docs[key]=a['docs'][key]
    levels=[float(v) for v,_,_ in cells if v!=None]
    gap=(max(levels)-min(levels))*200/(abs(max(levels))+abs(min(levels))) if len(set(levels))>1 else 0 if len(levels)>1 else None
    rows.append(dict(region=code,names=a['areas'][code]['names'],period=period,value=float(text)if text else None,display=text,locator=locator,source_key=key,
        edition=docs[key]['edition']if key else None,status='unavailable_in_edition'if not key else'blank'if text is None else'reported',
        flags=alerts.get((key,code),[]),edition_count=len(cells),edition_gap_pct=gap))
 return dict(**res,rows=rows,documents=docs,metric=metric,unit=a['units'][metric['unit']],rights=a['rights'],credit=a['credit'],terms=a['terms'])
