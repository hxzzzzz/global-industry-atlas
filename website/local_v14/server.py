"""python3 -B server.py [--port 8765 | --mcp]"""
import argparse,json,sys,mimetypes
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
from service import OPS,query,schema,Error,openapi
ROOT=Path(__file__).resolve().parent
def serve(folder,port):
 pro_files={}
 from regional_service import nbs_allowed
 if nbs_allowed(data):
  r=data['regionalChina']['bundle']
  pro_files['/'+r['name']]=('application/octet-stream',r['sha256'])
 for m in data.get('professional',{}).get('tables',{}).values():
  if m['rights']=='open'or (m['rights']=='research'and not data.get('_public')):
   pro_files['/'+m['file']]=('application/javascript',m['sha256'])
   pro_files['/pro-'+m['id']+'.json']=('application/json',m['sha'])
   if m['download']:pro_files['/'+m['download']['name']]=('application/octet-stream',m['download']['sha256'])
 class Handler(BaseHTTPRequestHandler):
  def reply(self,status,payload,ctype='application/json'):
   body=payload if isinstance(payload,bytes) else json.dumps(payload,ensure_ascii=False).encode()
   self.send_response(status);self.send_header('Content-Type',ctype+'; charset=utf-8');self.send_header('Content-Length',str(len(body)))
   self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
   self.end_headers();self.wfile.write(body)
  def do_GET(self):
   if self.headers.get('Host','').split(':')[0] not in ('127.0.0.1','localhost'):return self.reply(403,{'error':'仅限本机'})
   try:
    u=urlsplit(self.path);p=u.path
    if p=='/':p='/index.html'
    if p in ('/index.html','/style.css','/app.js','/snapshot.js','/map-license.txt','/world-drawing.js','/world-annual.parquet'):
     return self.reply(200,(folder/p[1:]).read_bytes(),mimetypes.guess_type(p)[0] or 'text/plain')
    if p in {'/fpd-'+k+'.js'for k in data['fpd']['parts']}:return self.reply(200,(folder/p[1:]).read_bytes(),'application/javascript')
    if p in {'/mx-'+k+'.js' for k in data['mexico']['parts']}:return self.reply(200,(folder/p[1:]).read_bytes(),'application/javascript')
    if p in {'/trade-'+c+'.js' for c in data['trade']['parts']}:return self.reply(200,(folder/p[1:]).read_bytes(),'application/javascript')
    if p in pro_files:
     import hashlib
     ctype,want=pro_files[p]
     try:body=(folder/p[1:]).read_bytes()
     except OSError:raise Error(503,'专业表不可用')
     if hashlib.sha256(body).hexdigest()!=want:raise Error(503,'专业表校验失败')
     return self.reply(200,body,ctype)
    files=data.get('accounts',{})
    if files and p in {'/accounts-'+k+'-'+g+'.js'for k,m in files.items()for g in m['parts']}:return self.reply(200,(folder/p[1:]).read_bytes(),'application/javascript')
    if files and (p in {'/accounts-'+s+'.json' for s in files}or p=='/national-editions.json'):return self.reply(200,(folder/p[1:]).read_bytes())
    if 'io' in data and p in {'/io-'+k+'.js'for k in data['io']['parts']}:return self.reply(200,(folder/p[1:]).read_bytes(),'application/javascript')
    if p=='/io-manifest.json'and'io'in data:return self.reply(200,(folder/p[1:]).read_bytes())
    if p=='/trade-manifest.json':return self.reply(200,data['trade'])
    if (files and p in {'/accounts-'+s+'.parquet'for s in files}|{'/national-editions.parquet'})or (p=='/industry-input-output.parquet'and'io'in data)or p in ('/trade-flows.parquet','/mx-dictionary.json','/mx-metadata.zip','/mx-census.parquet'):
     file=folder/p[1:]
     self.send_response(200);self.send_header('Content-Length',str(file.stat().st_size));self.send_header('Content-Type',mimetypes.guess_type(p)[0]or'application/octet-stream')
     self.send_header('X-Content-Type-Options','nosniff');self.end_headers()
     import shutil
     with file.open('rb')as f:shutil.copyfileobj(f,self.wfile)
     return
    if p in ('/observations.parquet','/profiles.parquet'):return self.reply(200,(folder/p[1:]).read_bytes(),'application/octet-stream')
    if p=='/profiles-dictionary.json':return self.reply(200,(folder/'profiles-dictionary.json').read_bytes())
    if p=='/openapi.json':return self.reply(200,openapi())
    if not p.startswith('/api/v1/'):raise Error(404,'未找到')
    q=parse_qs(u.query,keep_blank_values=True,max_num_fields=10)
    if any(len(v)>1 for v in q.values()):raise Error(400,'参数重复')
    self.reply(200,query(data,p[8:],{k:v[0] for k,v in q.items()}))
   except Error as e:self.reply(e.status,dict(error=str(e),version=data['version']))
   except (ValueError,OSError):self.reply(400,{'error':'请求格式错误或资源不可用'})
  def log_message(self,*args):pass
 with ThreadingHTTPServer(('127.0.0.1',port),Handler) as server:
  print('http://127.0.0.1:'+str(server.server_port)+'/',flush=True)
  try:server.serve_forever()
  except KeyboardInterrupt:pass
def rpc(q):
 if not isinstance(q,dict) or q.get('jsonrpc')!='2.0':return dict(jsonrpc='2.0',id=None,error=dict(code=-32600,message='Invalid Request'))
 if 'id' not in q:return
 response={'jsonrpc':'2.0','id':q['id']}
 method=q.get('method');p=q.get('params',{})
 if not isinstance(p,dict):return dict(response,error=dict(code=-32602,message='Invalid params'))
 if method=='initialize':
  supported=['2025-11-25','2025-06-18','2025-03-26','2024-11-05']
  ver=p.get('protocolVersion')
  result=dict(protocolVersion=ver if ver in supported else '2025-06-18',capabilities={'tools':{'listChanged':False}},serverInfo=dict(name='industry-atlas',version=openapi()['info']['version']))
 elif method=='ping':result={}
 elif method=='tools/list':result={'tools':[dict(name=k,description=v[0],inputSchema=schema(k),annotations={'readOnlyHint':True}) for k,v in OPS.items()]}
 elif method=='tools/call':
  try:
   if not isinstance(p.get('name'),str):raise Error(400,'工具名称无效')
   result={'content':[{'type':'text','text':json.dumps(query(data,p['name'],p.get('arguments',{})),ensure_ascii=False)}],'isError':False}
  except Error as e:result={'content':[{'type':'text','text':str(e)}],'isError':True}
 else:return dict(response,error=dict(code=-32601,message='Method not found'))
 return dict(response,result=result)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--mcp',action='store_true');p.add_argument('--port',type=int,default=8765);p.add_argument('--site',type=Path,default=ROOT/'site');a=p.parse_args()
 data=json.loads((a.site/'data.json').read_text())
 data['_folder']=str(a.site.resolve())
 if a.mcp:
  for line in sys.stdin:
   try:r=rpc(json.loads(line))
   except ValueError:r=dict(jsonrpc='2.0',id=None,error=dict(code=-32700,message='Parse error'))
   if r:print(json.dumps(r,ensure_ascii=False),flush=True)
 else:serve(a.site,a.port)
