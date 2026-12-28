from pathlib import Path
import sys, subprocess, json, threading, queue, time, tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'))
from kon_lsp import Wire, read, pos
class Client:
 def __init__(self,args,root):
  self.p=subprocess.Popen(args,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  self.w=Wire(self.p.stdin); self.q=queue.Queue(); self.n=0
  def reader():
   while (msg:=read(self.p.stdout)) is not None: self.q.put(msg)
  threading.Thread(target=reader,daemon=True).start()
 def send(self,m,p=None,i=None):
  msg={'method':m,'params':p}
  if i is not None: msg['id']=i
  self.w.send(msg)
 def wait(self,pred):
  t=time.monotonic()+15
  while True:
   x=self.q.get(timeout=max(.01,t-time.monotonic()))
   if pred(x):return x
   if 'method' in x and 'id' in x:self.w.send({'id':x['id'],'result':None})
 def req(self,m,p=None):
  self.n+=1; i=self.n;self.send(m,p,i);r=self.wait(lambda x:x.get('id')==i and 'method' not in x)
  if 'error' in r:raise AssertionError(r)
  return r.get('result')
 def init(self,root):
  r=self.req('initialize',{'processId':None,'rootUri':root.as_uri(),'capabilities':{},'workspaceFolders':[{'uri':root.as_uri(),'name':'test'}]})
  self.send('initialized',{});return r['capabilities']
 def close(self):
  self.req('shutdown');self.send('exit');self.p.stdin.close();self.p.wait(timeout=5)
  if self.p.returncode: raise AssertionError(self.p.stderr.read().decode())
def main(kova,kon):
 with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
  root=Path(d); f=root/'main.kova'
  s='fn square(x: u8) u8 {\n    return x * x\n}\n\nfn main() u8 {\n    let answer = square(7)\n    return answer\n}\n'
  f.write_text(s);uri=f.as_uri();doc={'textDocument':{'uri':uri}}
  c=Client([sys.executable,str(ROOT/'server/kova_proxy.py'),kova,'lsp'],root)
  caps=c.init(root);assert all(caps[x] for x in ('inlayHintProvider','callHierarchyProvider','semanticTokensProvider','completionProvider'))
  c.send('textDocument/didOpen',{'textDocument':{'uri':uri,'languageId':'kova','version':1,'text':s}})
  hov=c.req('textDocument/hover',{**doc,'position':pos(s,s.index('answer'))});print('hover local',hov)
  hints=c.req('textDocument/inlayHint',{**doc,'range':{'start':pos(s,0),'end':pos(s,len(s))}});print('inlays',hints)
  assert any('u8' in x['label'] for x in hints),hints
  sem=c.req('textDocument/semanticTokens/full',doc);assert len(sem['data'])>=10;print('semantic tokens',len(sem['data'])//5)
  items=c.req('textDocument/prepareCallHierarchy',{**doc,'position':pos(s,s.index('square(7)'))});assert items and items[0]['name']=='square'
  incoming=c.req('callHierarchy/incomingCalls',{'item':items[0]});print('incoming',incoming);assert incoming and incoming[0]['from']['name']=='main'
  outgoing=c.req('callHierarchy/outgoingCalls',{'item':incoming[0]['from']});assert outgoing and outgoing[0]['to']['name']=='square'
  assert c.req('textDocument/definition',{**doc,'position':pos(s,s.index('square(7)'))})
  c.close()
  f=root/'scene.kon'; uri=f.as_uri(); doc={'textDocument':{'uri':uri}}
  s='Scene { name: "Forest", entities: [Entity { id: "tree", position: Vec3(0, 0, 1) }] }'
  f.write_text(s); c=Client([sys.executable,str(ROOT/'server/kon_lsp.py'),'--parser',kon],root); caps=c.init(root); assert caps['completionProvider']
  c.send('textDocument/didOpen',{'textDocument':{'uri':uri,'languageId':'kon','version':1,'text':s}})
  diag=c.wait(lambda x:x.get('method')=='textDocument/publishDiagnostics');assert not diag['params']['diagnostics'],diag
  comp=c.req('textDocument/completion',{**doc,'position':pos(s,s.index('id:'))});assert any(x['label']=='position' for x in comp)
  fmt=c.req('textDocument/formatting',{**doc,'options':{'tabSize':4,'insertSpaces':True}});assert fmt and '\n' in fmt[0]['newText']
  bad='Scene { name: "森林", name: "second" }'
  c.send('textDocument/didChange',{**doc,'textDocument':{'uri':uri,'version':2},'contentChanges':[{'text':bad}]})
  diag=c.wait(lambda x:x.get('method')=='textDocument/publishDiagnostics' and x['params'].get('version')==2);print('strict KON',diag['params']['diagnostics']);assert 'DuplicateKey' in diag['params']['diagnostics'][0]['message']
  bad='Scene { entities: [Entity {id:"x"}, Entity {id:"x",position:Vec3(1,2)}] }'
  c.send('textDocument/didChange',{'textDocument':{'uri':uri,'version':3},'contentChanges':[{'text':bad}]})
  diag=c.wait(lambda x:x.get('method')=='textDocument/publishDiagnostics' and x['params'].get('version')==3);print('scene warnings',diag['params']['diagnostics']);assert len(diag['params']['diagnostics'])==2
  c.close()
  print('All LSP tests passed')
if __name__=='__main__':main(*[str(Path(p).resolve()) for p in sys.argv[1:]])

