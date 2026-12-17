"""One read-only query contract for HTTP and MCP."""
import json,re
OPS={
 'catalog':('检索经济体、行业和指标',[],['q']),
 'series':('读取一个经济体的一项序列',['indicator','country'],['year']),
 'compare':('比较同指标多个经济体或同口径多来源',['indicator','country'],['year']),
 'sources':('查来源、许可和原始定义',[],['indicator']),
 'coverage':('查非空区间、缺报和统计边界',['indicator'],['country']),
 'quality':('查跨源差异、结构异常和修订历史',[],['country','year'])}
FIELDS={'q':'中文或 ISO3 搜索词','indicator':'指标代码。compare 可用逗号连接两个来源的同一行业金额','country':'ISO3 大写，compare 可用逗号连接多个','year':'统计期，如 2024 或 2026-Q3'}
OPS.update({
 'economies':('经济体目录',[],['q']),'regions':('地区及原样本出处',[],['q']),
 'industries':('细分产业和指标代码',[],['q']),'indicators':('指标目录',[],['q']),
 'trade':('各经济体进出口及伙伴份额',['country','year'],['partner','flow']),
 'relationships':('产品投入关系',['country'],['product']),
 'input-output':('产品投入数据',['country'],['product']),
 'updates':('版本与数据日期',[],[]),'revisions':('历史修订',[],['country','year'])})
FIELDS.update(partner='贸易伙伴代码',flow='EXGR 或 IMGR',product='使用方产品，如 C29')
def schema(op):
 desc,req,opt=OPS[op]
 return {'type':'object','properties':{key:{'type':'string','description':FIELDS[key],'maxLength':160} for key in req+opt},'required':req,'additionalProperties':False}
def openapi():
 out={'openapi':'3.1.0','info':{'title':'全球产业观察 · 只读','version':'1.0.0','description':'不接受本地引用项的数值分发请求。缺报值为 null。'},'servers':[{'url':'http://127.0.0.1:8765'}],'paths':{}}
 for op,(title,req,opt) in OPS.items():
  params=[{'in':'query','name':k,'required':k in req,'schema':v} for k,v in schema(op)['properties'].items()]
  resp={str(code):{'description':text,'content':{'application/json':{'schema':{'type':'object','additionalProperties':True}}}} for code,text in [(200,'成功'),(400,'参数错误'),(403,'仅本地出处'),(404,'没有此指标或地区')]}
  out['paths']['/api/v1/'+op]={'get':dict(operationId=op,summary=title,parameters=params,responses=resp)}
 return out
class Error(Exception):
 def __init__(self,status,msg):self.status=status;super().__init__(msg)
def query(d,op,args):
 if op not in OPS:raise Error(404,'未知端点')
 _,req,opt=OPS[op]
 if not isinstance(args,dict) or set(args)-set(req+opt) or not set(req)<=set(args) or any(not isinstance(v,str) or not v.strip() or len(v)>160 for v in args.values()):raise Error(400,'缺参、未知参数或格式错误')
 def parts(k):
  a=args[k].split(',') if k in args else []
  if (op!='compare' and len(a)>1) or len(a)!=len(set(a)):raise Error(400,'非法或重复的参数列表')
  return a
 cs=parts('country');ms=parts('indicator');yr=args.get('year')
 if not set(cs)<=set(d['countries']) or not set(ms)<=set(d['meta']):raise Error(404,'未知经济体或指标')
 if yr and not re.fullmatch(r'(19|20)[0-9]{2}(-Q[1-4]|-0[1-9]|-1[0-2])?',yr):raise Error(400,'统计期格式错误')
 result={'version':d['version'],'query':args}
 def out(**items):return {**result,**items}
 if op in ('catalog','economies','indicators','industries','regions'):
  q=args.get('q','').casefold()
  def search(group):return {k:v for k,v in group.items() if q in (k+' '+v).casefold()}
  if op=='economies':return out(economies=search(d['countries']))
  if op=='regions':
   states={'US-FIPS-'+k:v['name'] for k,v in d['geoDetails'].items() if k!='00000'}
   return out(regions=search({'CN':'中国','CN-44':'广东','CN-4403':'深圳','CN-440305':'南山',**states}),scope='中国 2025 年规上工业增加值增速。美国 BEA 按州及哥伦比亚特区分行业增加值，数值仅本地参考。',links=[d['links'][k] for k in ['cng','gdg','szg','nsg']]+[d['meta']['bea_21_va']['url']])
  if op=='indicators':return out(indicators=search({m:r['label'] for m,r in d['meta'].items()}))
  if op=='industries':return out(industries={k:b for k,b in d['branches'].items() if q in (k+' '+b['name']+' '+b['english']).casefold()})
  return out(directory=search({k:' · '.join(v) for k,v in d['directory'].items()}),countries=search(d['countries']),sectors=search(d['sectors']),indicators=search({m:r['label'] for m,r in d['meta'].items()}))
 if op=='trade':
  flow=args.get('flow','EXGR');cp=args.get('partner')
  if flow not in ('EXGR','IMGR') or '-' in yr:raise Error(400,'年度或流向有误')
  items=d['partners'][cs[0]][flow]
  if cp and cp not in items:raise Error(404,'伙伴不存在')
  total=items['W'].get(yr)
  return out(rows=[dict(partner=k,name=d['partnerNames'][k],value=v.get(yr),share=v[yr]*100/total if yr in v and total else None) for k,v in items.items() if not cp or k==cp],unit='百万美元',basis='全行业，份额分母为世界。区域和成员不可加总。',source=d['flowLinks']['partnersfull'])
 if op in ('input-output','relationships'):
  a=d['supply'].get(cs[0],{});product=args.get('product')
  if product and product not in a:raise Error(404,'本地区无该产品')
  return out(rows=[dict(supplier=k,consumer=y,flows=v) for y,g in a.items() if not product or product==y for k,v in g.items()],year=2020,unit='百万欧元',basis='基本价格，数值及原始标记。来源金额未拆分的项不作零处理。',source=d['flowLinks']['io'])
 if op=='updates':return out(sources=sorted(set((r['provider'],r['version'],r['retrieved']) for r in d['meta'].values())))
 if op=='revisions':return out(revisions=query(d,'quality',args)['revisions'])
 meta={m:d['meta'][m] for m in (ms or d['meta'])}
 if op=='sources':return out(sources=meta)
 if op=='quality':
  return out(hold=[r for r in d['hold'] if (not cs or r['iso3'] in cs) and (not yr or str(r['year'])==yr)],issues=[r for r in d['issues'] if (not cs or r['country'] in cs) and (not yr or r['period']==yr)],revisions=[r for r in d['revisions']+[{k:v for k,v in item.items() if k not in ('old','new')} for item in d['revisionEvidence']] if (not cs or r['country'] in cs) and (not yr or str(r['year'])==yr)])
 if op=='compare' and len(cs)*len(ms)<2:raise Error(400,'至少选择两个经济体或同指标双来源')
 if len(ms)>1 and set(ms) not in [{'un_agr','wb_agr'},{'un_man','wb_man'}]:raise Error(400,'不可直接比较不同口径')
 if op=='compare' and len(cs)>1 and any(v['unit']=='百万本币' for v in meta.values()):raise Error(400,'本币不可跨国直接比较')
 if op!='coverage' and any(v['policy']!='open' for v in meta.values()):raise Error(403,'仅允许查阅出处，请用 sources')
 rows=[]
 for m,r in meta.items():
  if yr and ('季' if '-Q' in yr else '月' if '-' in yr else '年')!=r['frequency']:raise Error(400,'频率不符')
  for c in cs or d['countries']:
   vs=d['values'][m].get(c,{})
   periods=sorted(vs)
   if m.startswith('un_'):periods=list(map(str,range(2000,2025)))
   elif periods and r['frequency']=='年':periods=list(map(str,range(int(periods[0]),int(periods[-1])+1)))
   elif periods and r['frequency'] in ('月','季'):
    suffixes=[f'-{i:02}' for i in range(1,13)] if r['frequency']=='月' else [f'-Q{i}' for i in range(1,5)]
    start,end=periods[0],periods[-1]
    periods=[str(y)+s for y in range(int(start[:4]),int(end[:4])+1) for s in suffixes if start<=str(y)+s<=end]
   if op=='coverage':
    rows.append(dict(country=c,count=len(vs),periods=sorted(vs),missing=[t for t in periods if t not in vs]));continue
   for t in [yr] if yr else periods:
    warnings=[]
    if t not in vs:warnings.append('缺报或未覆盖')
    if m.startswith('un_') and any(e['iso3']==c and str(e['year'])==t for e in d['hold']):warnings.append('分项加总异常，暂停结构图')
    if m.startswith(('un_','wb_')):
     for issue in d['issues']:
      if issue['country']==c and issue['period']==t and issue['sector']==r['sector']:warnings.append(issue)
    notes=[x for x,years in d['notes'].get(m+':'+c,[]) if int(t[:4]) in years]
    rows.append(dict(country=c,period=t,indicator=m,value=vs.get(t),unit=r['unit'],flag=d['flags'].get(m+':'+c+':'+t,''),warnings=warnings,notes=notes))
 return out(sources=meta,rows=rows)
