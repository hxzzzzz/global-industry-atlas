"""Visible explanations are part of the classification contract."""
LABEL={
 'ipar_register':('印尼旅游部 I-PAR 项目登记，按业务与主体规模分列。不可推算活跃门店、企业家数或市场规模。','Indonesian I-PAR tourism project registrations by activity and entity size. These cannot establish active outlets, company counts or market size.'),
 'culture_margin':('同公报、同年、同一经营分组的营业利润除以营业收入。只适用于报送样本。','Operating profit over revenue in the same year, bulletin and segment. Reporting population only.'),
 'culture_segment':('文化市场经营分项。统计报送和审核覆盖随年度变化。','Cultural business segment. Reporting coverage may change by year.'),
 'power_source':('按特定电源统计实际发电环节，含来源方估算。月值不代表全年。','Generation by specific source. Includes publisher estimates. Monthly values are not annual totals.'),
 'us_factory':('美国私营雇主制造企业的年末分项库存、委外、燃料或购电。','US private manufacturing employers. Inventory by stage, contract work, fuel or purchased power.'),
 'us_service':('按具体作业、处理工序或服务方式分列，限美国雇主企业。','US employer firms by a specific process or mode of service delivery.'),
 'us_activity':('美国雇主企业的行业估计。部分行业合并，不能按名称再拆分。','US employer industry estimate. Combined activities cannot be further split without evidence.'),
 'ai_application':('被投企业总部所在国，指定 AI 应用的已披露私募和风投金额。仅限样本，类别重叠。','Disclosed PE and venture investment in this AI application sample by recipient headquarters. Categories overlap.'),
 'ai_domain':('按被投企业总部和行业分组，仅限披露样本。','Disclosed AI investment sample by recipient headquarters and field.'),
 'ru_flat':('限公寓楼住宅使用面积。新开工和竣工流量与在建存量单列。','Living area of apartments. Starts, completions and work in progress are distinct.'),
 'flpp_type':('印尼 FLPP 项目按住宅类型统计的融资套数，限本项目。','Homes financed by dwelling type within FLPP only.'),
 'flpp_program':('印尼 FLPP 项目整体住房融资，不能代表全市场。','Financing under the Indonesian FLPP program only.'),

 'motor_type':('按轻型商用车、重型卡车或大型客车分别记录产量，具体范围见原表。','Production by vehicle class. See original coverage.'),
 'motor_group':('分车型的生产或新车注册、销量。合并及缺报范围按原注。','Production, new registrations or sales by segment. Partial coverage varies.'),
 'ip_filing':('知识产权申请业务按类型和申请人属地分组，不是获批数。','Applications by type and residence. Not grants.'),
 'ip_output':('按主管机构的授权或注册服务统计，不能直接除以当年申请。','Office grants or registrations. Filing cohorts differ.'),
 'ip_stock':('有效权利存量，仅作背景。','Rights in force, context only.'),
 'ip_result':('分母是本年处理总量。期内结果构成不代表申请成功率，程序差异限制跨国比较。','Shares of outcomes within the year, not cohort probabilities. Procedures vary.'),
 'ip_process':('专利主管机构当年业务处理量或用时。','Office activity and processing times.'),
 'hces_meals':('印度家庭支出调查，按城乡及所选分组分别发布。每人每 30 天，统计期为上年 8 月至当年 7 月。不得推算全国合计或营业额。','Indian household survey, by residence and selected stratum. Per person per 30 days, August to July. No national aggregate or sales inference.'),
 'fies_business':('日本两人及以上家庭特定消费业务的户均支出。支出与服务提供方收入范围不同。','Spending on a specific activity per Japanese household of two or more people. Coverage differs from provider revenue.'),
 'fies_group':('日本两人及以上家庭的分类消费支出，未拆到具体服务或经营环节。','Japanese household spending by category, households of two or more. No specific business operation inferred.'),
 'fies_item':('日本两人及以上家庭的具体消费项目，按户统计。不能代表全行业营业额','Itemised spending of Japanese households of two or more people. Not total sales.'),
 'fies_outlay':('日本两人及以上家庭支出。电影与戏剧等合并发布','Japanese households of two or more people. Cinema and theatre are combined.'),
 'abs_turnover':('澳大利亚零售调查分组，营业额按当期价格。原值、季调和趋势不可相加','Australian retail turnover subgroup, current prices. Do not sum original, adjusted and trend estimates.'),
 'detail':('分行业、产品或具体服务的实报','Observed industry, product or service'),
 'sector':('行业汇总，未细分业务','Industry total, no business breakdown'),
 'parent':('只有上级行业，不能用作本行业数据','Parent sector only, not an observation for this industry'),
 'trade':('仅代表跨境流量，不推断本地生产或消费','Cross-border flows only. No domestic output or use inferred'),
 'profit_sample':('盈利企业占比含净利润为零的企业（净利润 ≥ 0），仅限年收入 3 万至 500 万加元的经营主体。同年报税主体数见下','Share with net profit ≥ 0 among businesses with CAD 30,000–5 million in annual revenue. Same-year tax-filer count below'),
 'sample_revenue':('同一收入带内的户均收入，仅限年收入 3 万至 500 万加元的企业','Mean revenue per business in the CAD 30,000–5 million band only'),
 'filers':('限年收入 3 万至 500 万加元的经营主体','Tax filers with CAD 30,000–5 million in revenue only'),
 'mx_mix':('墨西哥普查私营及国有经济单位，限本分类。每单位供应收入以百万比索计，六项占比依次为转售、服务、生产或开采产品销售、租赁、来料加工、其他。含企业内调拨。','Mexican private and parastatal census units in this activity. Million MXN per unit. Shares in order of resale, services, production or extraction, rentals, contract work and other revenue. Includes intra-firm transfers.'),
 'coffee':('咖啡加工的具体产品或环节，按原分类范围','Coffee processing by product or step in the original classification'),
 'process':('具体运输、仓储或服务环节','Defined transport, storage or service activity'),
 'park_mix':('游乐园与主题公园样本，自营餐饮和商店合计占当月销售额比重。两项收入已核对总额','Amusement and theme park sample. In-house shops and dining combined as a share of monthly sales. Both components reconcile to the total'),
 'operation':('特定环节、业务分项或经营分组','Specific business activity or operating segment'),
 'unincorporated':('非公司制调查估计，按有无经常雇工分组。允许 1 个单位的舍入差','Unincorporated survey estimates by regular hired worker status. One establishment rounding tolerance'),
 'participation':('特定活动参与调查，仅代表受访群体需求','Participation in the specified activity. Survey demand only'),
 'adoption':('按具体使用场景统计，不能推作供应商销售','Adoption by application. Not supplier sales'),
 'sector_margin':('限额以上法人企业，按同一业态和版次复核利润总额占营业收入比重','Above-threshold corporate entities. Profit divided by revenue for the same segment and edition'),
 'retail_mix':('同一业态连锁零售企业统一配送商品购进额占商品购进总额。原值为分子，比例为本站计算','Central purchases as a share of chain retail purchases in the same format. Observed numerator, calculated percentage'),
 'aviation_margin':('民航分环节利润总额占营业收入比，同期同单位复算','Civil aviation segment profit divided by revenue for the same period and unit'),
 'outlet':('连锁餐饮营业额与门店总数之比。门店数按年末，不能当同店增长','Chain turnover per year-end outlet. Not same-store growth'),
 'purchase':('统一配送商品购进额占同期购进额比重','Central purchases divided by purchases in the same period'),
 'inventory':('美国新房库存周期，按同一调整口径的销售速度计算，使用原表月数','US new homes inventory at the corresponding sales pace. Published months of supply'),
 'room_use':('按酒店规模和床位或客房公布的净入住率，分母限可用容量','Published net occupancy by hotel size and bed or room capacity available'),
 'bed_use':('按诊疗类型公布的床位使用率，限同类可用床日','Published occupancy by type of care, relative to available bed-days'),
 'load':('民航正班载运率或客座率，按航线范围使用官方口径','Published scheduled service load factor by route group'),
 'format_sample':('按业态统计连锁率，仅限协会调查，暂不升至竞争分析','Chain share by format. Association survey only, no market concentration inferred'),
 'vehicle':('车辆按动力划分，限所选车型及统计范围','Fleet by powertrain for the indicated vehicle type and scope'),
 'care':('医疗服务功能或机构经营类型分组','Health care function or institutional type'),
 'recycling':('按废弃物与处理环节交叉统计','Waste stream by treatment operation'),
 'power':('能源品种及发电、供热或设备环节','Energy source by generation, heat or capacity stage')}
def formula(r):
 _,k,_,_,rule,i,t,x,key,*p=r
 if rule=='mx_mix':return f'{x} / {p[0]} ≈ {p[1]} · CSV #{p[2]} · '+' / '.join(str(a)+'%'for a in p[3:])
 if rule=='park_mix':return f'{p[1]} + {x} = {p[0]} · {x} / {p[0]} × 100 = {p[2]}%'
 if rule=='unincorporated':return f'{p[0]} + {p[1]} ≈ {x}'
 if rule=='retail_mix':return f'{x} / {p[0]} × 100 ≈ {p[1]}%'
 if rule in ('outlet','purchase','aviation_margin','sector_margin','culture_margin'):return f'{p[0]} / {p[1]} × {p[2]} ≈ {x}'
 if rule in ('profit_sample','sample_revenue'):return 'n = '+str(p[0])
 return ''
def resolve(d,r):
 v,k,policy,n,rule,i,t,x,doc,*p=r
 if k in d['professional']['tables']:
  m=d['professional']['tables'][k];src=m['docs'][doc];a=d['business']['codes'][k][i]
  url=src['url'];srcname=m['provider'];unit=m['vocab']['unit'][a['unit']][0]
  labels=[' · '.join([m['title'][lang]]+[m['vocab'][key][val][lang]for key,val in a.items()if key not in ('freq','geo','unit')])for lang in [0,1]]
 else:
  b=d['branches'][k];m=d['meta'][i];unit=m['unit'];srcname=m['provider']
  url=m.get('byYear',{}).get(t)or m.get('byYear',{}).get(t[:4])or m['url']
  labels=[m['label'],m.get('scope')or b['english']];a={}
  if b['src']=='arts':
   source=d['arts']['receipts'][d['arts']['tables'][i][t][1]]
   url=source['url'];srcname=source['provider']
 return dict(view=v,branch=k,access=policy,level=n,rule=rule,indicator=i,period=t,value=x,unit=unit,labels=labels,source=srcname,url=url,document=doc,dimensions=a,check=formula(r),basis=LABEL[rule])
