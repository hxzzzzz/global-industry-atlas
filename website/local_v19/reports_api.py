"""Authority links only. This module has no dependency on archived documents or network tools."""
import re
NODE_GROUPS={'media':'26','film':'26','screen':'26','production':'26','tv':'26','video':'26','shorts':'26','micro':'26','live':'26','games':'26',
 'music':'26','stage':'26','animation':'26','publishing':'26','venue':'26','rights':'26','chains':'29','estate':'15'}
NAME='report_links'
GROUPS=['current','context','international','archive']
FIELDS={
 'country':('^[A-Z]{3}$','An economy in the 15-country industry study.'),
 'industry':('^(0[1-9]|[12][0-9]|3[0-3])$','Two-digit industry group.'),
 'year':('^[0-9]{4}$','Observation year. Other periods are labelled archive, never a substitute for current values.'),
 'node':('^[a-z]+$','Named subindustry node, e.g. screen, chains, games, film.'),
 'table':('^[a-z0-9_]+$','Professional table in industry_catalog.'),
 'branch':('^.{1,160}$','Exact native branch code in the selected industry.'),
 'series':('^[a-f0-9]{16}$','An exact series in the selected professional table and geography.'),
 'edition':('^(latest|overview|detail|[0-9]{4}(-[0-9]{2})?)$','Optional publication for the selected professional table. No fallback to a different edition.'),
 'region':('^[A-Za-z0-9_.-]+$','Specific region identifier. No fallback to national reports.'),
 'group':('^(current|context|international|archive)$','Optional classification of returned links. Omit to include all groups.'),
 'page':('^[1-9][0-9]{0,5}$','Starts at 1.'),'limit':('^(100|[1-9][0-9]?)$','1–100, default 25.')}
OPS=('细分产业权威报告与原文。Authoritative reports by industry, scope and statistical year.',
 ['country','industry','year'],list(FIELDS)[3:])
def schema():
 return dict(type='object',additionalProperties=False,required=OPS[1],
    properties={k:dict(type='string',maxLength=160,pattern=val[0],description=val[1])for k,val in FIELDS.items()})
def document(doc):
 pars=[dict(name=k,required=k in OPS[1],schema=v,**{'in':'query'})for k,v in schema()['properties'].items()]
 res={**doc['paths']['/api/v1/industry_catalog']['get']['responses']}
 res['200']=dict(description='External citations only. Scope, reference years and edition are distinct. No report observations are copied.',
   content={'application/json':dict(schema={'type':'object','required':['version','rows','total','counts'],
   'properties':{'version':{'type':'string'},'counts':{'type':'object'},'total':{'type':'integer'},
   'rows':{'type':'array','items':{'type':'object','required':['id','title','institution','url','checked','kind','scope','years','group','original','adoption','method','basis','usesData','access'],
    'properties':{'group':{'type':'string','enum':GROUPS},'access':{'type':'string','enum':['free_pdf','online','abstract','partial','registration','paid']},'usesData':{'type':'boolean','description':'At least one release-specific coordinate is present in this local build.'},'original':{'type':'string'},'method':{'type':'array','items':{'type':'string'}},'adoption':{'type':'string'},'url':{'type':'string','format':'uri'},'years':{'type':'array','items':{'type':'integer'}}}}}}})})
 doc['paths']['/api/v1/'+NAME]={'get':dict(operationId=NAME,summary=OPS[0],parameters=pars,responses=res)}
 doc['info']['description']+=' Authoritative reading: /api/v1/report_links?country=CHN&industry=26&node=screen&year=2024. Follow external links for the original reports. Archive and international entries are contextual only.'
 return doc

def choices(book,c,z,y,spec=(),reg='',coords=None,edition='latest'):
 from urllib.parse import quote
 tags=coords or {}
 table=next((x[6:]for x in spec if x.startswith('table:')),'')
 matches=[]
 for a in book['items'].values():
  if c not in a['countries'] or z not in a['industries']:continue
  area=reg and reg in a.get('areas',{}) and table=='nea_hours'
  if reg!=a['region'] and not area:continue
  if area and 'technology'in tags and tags['technology']not in a['areas'][reg]:continue
  if table and edition!='latest'and a.get('boundTable')==table and a['edition']!=edition:continue
  if any(k in tags and tags[k]not in opts for k,opts in a.get('restrict',{}).get(table,{}).items()):continue
  # Restrict a report to the coordinate, period and passage that it actually covers.
  local=a.get('readings',{}).get(table)
  yrs=next((a['targetYears'][s]for s in spec if s in a.get('targetYears',{})),a['years'])
  page=None
  if local:
   covered=[(yr,pg,ed) for row,yr,pg,ed in local['rows']if (ed==edition or edition=='latest'and ed in ('latest','overview'))and all(tags.get(ax,code)==code for ax,code in zip(local['axes'],row))]
   if not covered:continue
   yrs=sorted(set(yr for yr,_,_ in covered))
   page=next((p for yr,p,ed in covered if p and yr==y),None)or next((p for yr,p,ed in covered if p),None)
  narrow=len(spec)>0
  exact=narrow and any(q in a['targets']for q in spec)
  specific_parent=any(q.startswith('branch:'+prefix)for prefix in a.get('prefixes',[])for q in spec)
  if narrow and not exact and not specific_parent and not a['overview']:continue
  parent=narrow and not exact
  international=a['level']=='international'
  key='archive'if a.get('varying')or y not in yrs else 'international'if international else 'context'if parent else 'current'
  dist=min(abs(s-y) for s in yrs)
  priority=(GROUPS.index(key),int(international),int(parent),dist,0 if a['kind']in ('release','report','survey','yearbook')else 1,-int(a['edition'][:4]),a['id'])
  out=dict(**a,group=key,institution=book['institutions'][a['issuer']],parent=parent)
  for extra in ('readings','targetYears','archiveKey','sourceTitle'):out.pop(extra,None)
  out['years']=yrs
  for k in spec:
   if k in a.get('sections',{}):
    out['section']=a['sections'][k];break
  if area:
   out.update(level='regional',region=reg,regional_table=True)
  section=out.get('section')or a.get('chapters',{}).get(z)
  if page:section=dict(title=a['title'],scope=a['scope'],page=page)
  if section:
   out['section']=section
   if section.get('page'):out['url']=a['url'].split('#')[0]+'#page='+str(section['page'])
   if section.get('anchor'):out['url']=a['url'].split('#')[0]+'#:~:text='+quote(section['anchor'],safe='')
  matches.append((priority,out))
 return [b for _,b in sorted(matches,key=lambda t:t[0])]

def query(d,args,Error,paginate):
 if set(args)-FIELDS.keys()or not set(OPS[1])<=args.keys()or any(len(v)>160 or not re.fullmatch(FIELDS[k][0],v)for k,v in args.items()):
  raise Error(400,'报告查询参数格式错误')
 c,z,y=args['country'],args['industry'],args['year']
 book=d.get('reportBook')
 if not book:raise Error(503,'报告索引待更新')
 if c not in d['countries']or z not in d['directory']or y not in d['fieldIndex']['periods']:raise Error(400,'超出站点查询范围')
 if sum(k in args for k in ('node','branch','table'))>1:raise Error(400,'只接受一种细分层级')
 spec=[];coords={};edition=args.get('edition','latest');region=args.get('region','')
 if not 'table'in args and ('series'in args or 'edition'in args):raise Error(400,'请指定目标分表')
 if 'node'in args:
  if c!='CHN'or NODE_GROUPS.get(args['node'])!=z:raise Error(404,'该行业下无此专题')
  spec=['node:'+args['node']]
 if 'branch'in args:
  b=args['branch']
  if b not in d['paths'][z] or b not in d['branches']or not d['availability']['native'].get(b,{}).get(c):raise Error(404,'该行业下无此分支')
  spec=['branch:'+b,'src:'+d['branches'][b]['src']]
 if 'table'in args:
  k=args['table'];m=d['professional']['tables'].get(k)
  if not m or m['industry']!=z or c not in m['coverage']:raise Error(404,'此处无对应分表')
  if d.get('_public') and m['rights']!='open':raise Error(403,'受限分表')
  if edition!='latest'and edition not in m['metadata'].get('publishedEditions',{}):raise Error(400,'没有该版资料')
  spec=['table:'+k,'topic:'+m['topic']]
  if 'series'in args:
   from service import part
   reach=d['layers']['partitions'][k]['coverage'][c]
   selected=d.get('regionalChina',{}).get('areas',{}).get(region,{}).get('cnCode',region) if region and c=='CHN' else region
   if not region:selected=reach[7]
   if not selected or selected not in reach[5]:raise Error(404,'地区没有对应分表')
   r=next((r for r in part.load(d,m)if r[0]==args['series']),None)
   if r is None or not part.context(m,r,edition):raise Error(404,'该版没有对应序列')
   coords=dict(zip(m['axes'],r[1]))
   if coords.get('geo')!=selected:raise Error(404,'所选地区与序列不匹配')
 rows=choices(book,c,z,int(y),spec,region,coords,edition)
 counts={q:sum(e['group']==q for e in rows)for q in GROUPS}
 if 'group'in args:rows=[e for e in rows if e['group']==args['group']]
 return dict(version=d['version'],query=args,counts=counts,**paginate(rows,args))
