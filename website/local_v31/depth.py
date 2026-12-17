"""D12. Annual, view-specific national evidence derived from actual v20 observations."""
from pathlib import Path
from collections import Counter,defaultdict
import math,sys,re,json,hashlib,base64,gzip,csv
ROOT=Path(__file__).resolve().parent
PRE=ROOT.parent/'local_v20'
SITE=PRE/'site'
E=ROOT/'evidence/v3'
SURVEY=ROOT.parents[1]/'01_项目规划/产业深度核验_v1'
_saved=sys.path[:]
try:
 sys.path.append(str(ROOT.parent/'local_v17'))
 import field_index as fi
finally:sys.path[:]=_saved
SOURCE='09d47b369abba5e31710e8c4ab8ba6dc0cbc7689a0c9a175ab677120f79eb7e7'
def digest(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def jsonb(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def save(p,b):
 if p.exists():assert p.read_bytes()==b,p
 else:
  with p.open('xb')as f:f.write(b)
import market
def read():
 assert digest(SITE/'data.json')==SOURCE
 return market.prepare(json.loads((SITE/'data.json').read_bytes()))
VIEWS=fi.ORDER[:4]
CAFE={'mxc_311921','mxc_311922','mxc_311923','asi_1987_213'}
NAMED=CAFE|{'mxc_493120','mxc_493130','mxc_484111','mxc_484121','mxc_624211','mxc_722515'}
def positive(x):return fi.real(x)and x>0
def classify_native(d,c,k,b,i,t,v,r,x):
 src=b['src'];code=str(b['code']);m=d['meta'][i]
 if r=='parent':return (1,'parent',0)if src=='oecd'else None
 if r=='sector':return 2,'sector',0
 if v not in VIEWS or r not in fi.SPECIFIC:return
 if v=='trade':return 3,'trade',0
 if src=='fpd':
  # A tax-filer revenue band is not a census of the whole sector.
  n=d['values'].get(k+'_count',{}).get(c,{}).get(t)
  if (len(code)==6 and i.endswith('_profitable')and positive(n)and 0<=x<=100
    and all(not d['flags'].get(j+':'+c+':'+t) for j in (i,k+'_count'))):
   return 5,'profit_sample',6,n
  if i.endswith('_revenue')and positive(n):return 4,'sample_revenue',1,n
  return 3,'filers',0
 if src=='mxc':
  from mx22 import score
  checked=score(d,c,k,t,i,v,x)
  if checked:return checked
 if k in NAMED:return 4,'coffee' if k in CAFE else 'process',int(i.endswith('_M000A'))*2+int(k=='mxc_311923')
 if src=='mxc'and len(code)<4:return 2,'sector',0
 if src=='jps':
  if i=='jps_14_m_2':
   keys=['jps_14_m_'+str(j)for j in range(3)]
   a=[d['values'][mid].get(c,{}).get(t)for mid in keys]
   if (all(fi.real(q)and q>=0 for q in a)and positive(a[0])and a[1]+a[2]==a[0]
    and all(not d['flags'].get(j+':'+c+':'+t)for j in keys)):
    return 5,'park_mix',8,a[0],a[1],round(100*x/a[0],6)
  if re.search('自营|入场及设施|团体入场|一般入场|机械购置|机床购置|信息设备|定制软件|系统集成|报纸广告|电视广告|销售信用业务|电力设施系统|通信设施系统|主机服务|代收费|规划设计|详细设计|企业短租|个人短租|长期租赁|水质|土壤|平日场地收费|球童服务费|餐饮|客房|教材销售额|课程会费',b['metrics'][i])and '同比'not in b['metrics'][i]:
   return 4,'operation',1
 if src=='asuse'and i.endswith('_count_CA'):
  pair=[d['values'].get(k+'_count_'+q,{}).get(c,{}).get(t)for q in ('CH','CO')]
  if all(fi.real(n)and n>=0 for n in pair)and abs(sum(pair)-x)<=1:return 4,'unincorporated',3,*pair
 if src=='ausplay':return 4,'participation',0
 if src=='arts'and re.search('放映|制作|发行|场次|微短剧',b['name']):return 4,'operation',1
 if src in ('ai','cloud')and b['name']in ('语音识别','文本挖掘','云数据库托管','云文件存储','付费云算力'):return 4,'adoption',2
 return 3,'detail',int(src in ('products','farm'))
def classify_table(k,m,tags,x):
 def specific(axis):
  return tags.get(axis,'').upper() not in ('','ALL','T','_T','TOTAL','TOTAL_N','TOTAL_ALL','UNK','UNKNOWN','OTHER','OTH','OTHERS')
 a=tags.get('measure')
 if k=='ipar_wellness':
  assert tags['geo']=='ID' and tags['activity']in ('96121','96122','96129','96230','86995')
  if a in ('micro','small','medium','large'):
   return 4,'ipar_register',1+4*int(tags['activity']=='96121')+int(a=='micro')
  return 3,'ipar_register',0
 if k=='mct_operators':
  if a=='margin':return 5,'culture_margin',int(tags['activity']=='stage')
  return 3,'culture_segment',int(a=='revenue')
 if k.startswith('ember_'):
  return 4,'power_source',int(x>0)*3+int(a in ('wind','solar'))
 if k.startswith('us_aies_'):
  # Concrete operating breakdowns, not the number of digits in an industry code.
  code=tags['activity']
  if a in ('INV_E_WIP_VAL','INV_E_FIN_VAL','INV_E_MAT_VAL','ELEC_PRCH_KWH_NUM','EXPS_FUEL_VAL','EXPS_CONTRACT_VAL'):
   return 4,'us_factory',int(a=='INV_E_WIP_VAL')+int(x>0)
  if code in ('493120','493130','484121','484122','512132','812310','812320','812922','722330','512191','336340','336350','621492','621512','334412','334418'):
   return 4,'us_service',int(a=='RCPT_TOT_VAL')
  return 3,'us_activity',int(a=='RCPT_TOT_VAL')
 if k=='eto_disclosed_investment':
  if a in ('computer_vision','facial_recognition','nlp','robotics','speech_recognition','semiconductor','cyber_security'):
   return 4,'ai_application',int(x>0)+int(a=='robotics'and x>0)
  return 3,'ai_domain',int(a=='software')
 if k=='cbr_apartments':return 4,'ru_flat',int(a=='launched')
 if k=='tapera_flpp_program':
  return (4,'flpp_type',int(a=='landed'))if a in ('landed','apartments')else(3,'flpp_program',int(a=='housing'))
 if k in ('oica_market','oica_production'):
  if a=='all':return 2,'sector',0
  if a in ('light','heavy','bus')and not(tags['geo']in ('CA','US')or(tags['geo']=='IN'and a in ('heavy','bus'))):
   return 4,'motor_type',{'heavy':3,'light':2,'bus':1}[a]
  return 3,'motor_group',int(a=='passenger')
 if k=='ip_applications':return 4,'ip_filing',int(a=='b44_resident')
 if k=='ip_activity':
  if a.endswith('_in_force'):return 2,'ip_stock',0
  return (3 if a.endswith('_total')else 4),'ip_output',int(a=='a61_resident')
 if k=='ip_processing':
  if a.startswith('share_'):return 4,'ip_result',3 if a=='share_granted'else 2
  return 4,'ip_process',int(a.endswith('_months'))
 if k.startswith('hces_in_meals_'):
  assert tags['geo']=='IN' and tags['residence'] in ('rural','urban')
  return (4 if a in ('076','280','283')else 3),'hces_meals',4*int(a=='280')+2*int(tags['unit']=='inr30')+int(tags['residence']=='urban')
 if k.startswith('jp_cons_'):
  # Exact activities, contracts and service channels. Commodity names alone do not qualify.
  if a in ('753','75X','75B','384','400','403','404','731','732','734','735','757','758','88Y','762','763','722','723','724','727','770','771','772','773','774','775','776','777','875','876','835','845','877','878','872','861','862','540','84X','887','541'):
   return 4,'fies_business',2
  return 3,'fies_group',1
 if k.startswith('fies_jp_'):
  if a in ('total','meals','general'):return 2,'sector',0
  if a in ('393','391','39B','39X','88A','88B','886'):return 4,'fies_item',4 if a in ('393','886')else 2
  return 3,'fies_outlay',1
 if k.startswith('abs_aus_'):
  if a in ('04','08','11','17','20','21'):return 2,'sector',0
  return 3,'abs_turnover',(3 if tags['adjustment']=='11'else 0)+(1 if a in ('19','01')else 0)
 if m['view']=='trade':return 3,'trade',0
 if k=='caac_operators'and specific('stage'):
  if a=='margin':return 5,'aviation_margin',6
  return 4,'operation',1
 if k=='nbs_chains'and tags['kind']=='by_sector'and specific('sector'):
  if a in ('avg_per_outlet','central_share'):return 5,'outlet'if a=='avg_per_outlet'else'purchase',5*int(tags['sector']=='fast')+int(a=='avg_per_outlet')
  return 4,'operation',1
 if k in ('nbs_retail','nbs_retail_early','nbs_dining_formats')and tags.get('kind')=='format'and specific('sector'):
  if a=='central'and k=='nbs_retail':return 5,'retail_mix',4
  return 4,'operation',2
 if k in ('nbs_dining','nbs_stays')and tags['kind']=='by_sector'and specific('sector')and tags['sector']!='other_stays':
  if a=='margin':return 5,'sector_margin',5
  return 4,'operation',2
 if k=='us_nrs_housing'and a=='supply'and x>=0:return 5,'inventory',4
 if k=='eu_tour_occ_anor'and specific('hotelsize')and 0<=x<=100:return 5,'room_use',4
 if k=='eu_hlth_co_bedoc'and specific('hlthcare')and 0<=x<=100:return 5,'bed_use',4
 if k=='caac_scheduled'and specific('route')and a in ('passenger','load')and 0<=x<=100:return 5,'load',4
 if k=='ccas_chain'and specific('segment')and a=='share':return 4,'format_sample',2
 if k.startswith('cnnic_')and 'coverage'in tags:return 3,'detail',0
 if k.startswith('eu_isoc_')and 'indic_is'in tags and tags['indic_is']not in ('E_AI','E_CC'):
  if re.search('行政流程|营销|文本挖掘|生产流程|客户关系|语音识别|数据库|办公软件|物流',m['vocab']['indic_is'][tags['indic_is']][0]):return 4,'adoption',2
 if k.startswith('eu_avia')and specific('tra_cov')and tags.get('schedule')in ('SCHED','NSCHED'):return 4,'operation',3
 if k.startswith('eu_road')and specific('mot_nrg'):return 4,'vehicle',2
 if k.startswith('eu_hlth')and any(specific(a)for a in ('owner','hlthcare','icha11_hc')):return 4,'care',2
 if k.startswith('eu_tour')and specific('accomunit'):return 4,'operation',2
 if k.startswith('eu_env')and specific('waste')and specific('wst_oper'):return 4,'recycling',2
 if k.startswith('eu_nrg')and tags.get('siec')in ('RA300','RA420','RA310','RA320','RA100','RA110','RA120','RA130','RA200','RA400','RA500','RA600','N9000','G3000')and any(specific(a)for a in ('operator','nrg_bal','plant_tec')):return 4,'power',2
 if k.startswith('eu_sts')and tags.get('cpa2_1')in ('CPA_F410011','CPA_F410012','CPA_F410013'):return 4,'operation',1
 if k.startswith(('us_nrs_','nbs_','caac_','caict_','nea_','sport_','cnnic_'))and any(specific(a)for a in ('stage','service','segment','technology','operator','route','channel','band','format','sport')):return 4,'operation',1
 return 3,'detail',0
def calculate(d):
 # Index points to a real series and period. One representative observation per branch, view, year and access class.
 rows={};counts=defaultdict(Counter)
 def push(c,z,v,k,i,t,x,scope,result,doc=''):
  if not result:return
  level,rule,priority,*aux=result
  y=t[:4];key=c,z,y,v,k,scope
  score=(level,priority,t,i)
  if key not in rows or score>rows[key][0]:rows[key]=score,[level,rule,i,t,x,doc,*aux]
 for c in d['countries']:
  for z,paths in d['paths'].items():
   parent=d['coverage'][z][c]['parent']
   for k in dict.fromkeys(paths+([parent]if parent in d['branches']else[])):
    b=d['branches'][k]
    for i in b['metrics']:
     m=d['meta'][i];vs=d['values'][i].get(c,{})
     if not vs or fi.classify(d['grain'],k,i)or m['policy']=='link':continue
     v,r=fi.branch_view(k,b,i,z,m)if k!=parent else (fi.VIEWS[m['perspective']],'parent')
     if v not in VIEWS and r not in ('parent','sector'):continue
     if v not in VIEWS:v='background'
     seen=set()
     for t,x in vs.items():
      if not fi.real(x):continue
      if r in fi.SPECIFIC and v in VIEWS and t[:4]not in seen:
       counts[c,z,t[:4]][v]+=1;seen.add(t[:4])
      label=classify_native(d,c,k,b,i,t,v,r,x)
      push(c,z,v,k,i,t,x,m['policy'],label)
 print('native',len(rows),flush=True)
 for k,m in d['professional']['tables'].items():
  v=m['view'];z=m['industry']
  if v not in VIEWS or m['rights']=='link':continue
  area={a[7]:c for c,a in d['layers']['partitions'][k]['coverage'].items()if c in d['countries']and a[6]in ('country','mixed')and a[7]}
  if not area:continue
  file=market.file(SITE,m['file']);assert digest(file)==m['sha256']
  records=json.loads(gzip.decompress(base64.b64decode(file.read_text().split('"')[3])))
  refs={(tuple(code),pt[0]):(pt[1],pt[3])for _,code,ps,*_ in records for pt in ps}if k in ('mct_operators','caac_operators','nbs_chains','nbs_dining','nbs_stays','nbs_retail')else{}
  for i,code,ps,*_ in records:
   tags=dict(zip(m['axes'],code));c=area.get(tags['geo'])
   if not c:continue
   seen=set()
   for pt in ps:
    n,x=pt[:2]
    if not fi.real(x):continue
    t=m['periods'][n];y=t[:4]
    if k.startswith('ember_') and (k not in ('ember_generation_yearly','ember_generation_monthly') or tags['measure']not in ('solar','wind','hydro','bioenergy','coal','gas','nuclear')):continue
    if k.startswith('eto_') and (k!='eto_disclosed_investment'or pt[2]or tags['measure']in ('all','general_purpose','other')):continue
    if k=='tapera_flpp_bank':continue
    if k=='mct_operators'and (i,t) in market.ALIASES:continue
    if y not in seen and not(k in ('oica_market','oica_production','ip_activity')and (tags['measure']=='all'or tags['measure'].endswith('_in_force'))):counts[c,z,y][v]+=1;seen.add(y)
    label=classify_table(k,m,tags,x)
    if label[1]in ('aviation_margin','purchase','outlet','sector_margin','retail_mix','culture_margin'):
     def val(a,u):
      changed={**tags,'measure':a,'unit':u}
      value,source=refs.get((tuple(changed[axis]for axis in m['axes']),n),(None,None))
      return value if source==pt[3]else None
     a,b,factor={'culture_margin':('profit','revenue',100),'sector_margin':('profit','revenue',100),'retail_mix':('central','purchases',100),'aviation_margin':('profit','revenue',100),'purchase':('central','purchases',100),'outlet':('turnover','stores',10000)}[label[1]]
     num=val(a,'cny8');den=val(b,'stores'if b=='stores'else 'cny8')
     if label[1]=='retail_mix'and positive(den)and 0<=x<=den:
      label=(*label,den,round(100*x/den,6))
     elif label[1]!='retail_mix'and fi.real(num)and positive(den)and abs(x-num*factor/den)<=0.000051:
      label=(*label,num,den,factor)
     else:label=4,'operation',1
    push(c,z,v,k,i,t,x,m['rights'],label,pt[3]if len(pt)>3 else '')
  del records
 result={};stats=Counter()
 for (c,z,y,v,k,scope),(score,row)in sorted(rows.items()):
  result.setdefault(c,{}).setdefault(z,{}).setdefault(y,[]).append([v,k,scope,*row])
  stats[row[1]]+=1
 for c in d['countries']:
  for z in d['directory']:
   for y in d['fieldIndex']['periods']:
    a=d['fieldIndex']['cells'][c][z].get(y,[0]*8)
    assert [counts[c,z,y][v]for v in VIEWS]==a[:4],(c,z,y,counts[c,z,y],a)
 print(len(rows),stats)
 return result
if __name__=='__main__':
 if not __debug__:raise RuntimeError('Assertions required')
 d=read();data=calculate(d);save(E/'depth-v3.json.gz',gzip.compress(jsonb(data),compresslevel=4,mtime=0))
