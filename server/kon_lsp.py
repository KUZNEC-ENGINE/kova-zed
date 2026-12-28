#!/usr/bin/env python3
"""KON language server using the reference KON parser. Python 3.10+."""
import argparse, json, os, re, subprocess, sys, tempfile, threading, urllib.parse
from pathlib import Path
from collections import defaultdict

def read(stream):
    headers = {}
    while True:
        line = stream.readline()
        if not line: return None
        if not line.strip(): break
        k, v = line.decode('ascii').split(':', 1)
        headers[k.lower()] = v.strip()
    return json.loads(stream.read(int(headers['content-length'])))

class Wire:
    def __init__(self, stream):
        self.stream, self.lock = stream, threading.Lock()
    def send(self, value):
        body = json.dumps({'jsonrpc':'2.0', **value}, ensure_ascii=False).encode('utf-8')
        with self.lock:
            self.stream.write(f'Content-Length: {len(body)}\r\n\r\n'.encode()+body)
            self.stream.flush()

def pos(s, i):
    return {'line':s.count('\n',0,i),'character':len(s[s.rfind('\n',0,i)+1:i].encode('utf-16-le'))//2}
def offset(s, p):
    lines=s.splitlines(keepends=True)
    if p['line']>=len(lines): return len(s)
    n=sum(map(len,lines[:p['line']]))
    target=p['character']
    for c in lines[p['line']]:
        if target<=0: break
        target-=len(c.encode('utf-16-le'))//2
        n+=1
    return n
def rng(s,a,b): return {'start':pos(s,a),'end':pos(s,b)}
def uri_path(uri):
    u=urllib.parse.urlparse(uri)
    if u.scheme!='file': return None
    p=urllib.parse.unquote(u.path)
    if os.name=='nt' and re.match(r'^/[A-Za-z]:',p): p=p[1:]
    return Path(p)

TOK = re.compile(r'//[^\r\n]*|"(?:\\.|[^"\\])*"|[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|[{}\[\](),:]')
SCHEMA = {
    'Scene': {'name':'String','entities':'Array of Entity or Light'},
    'Entity': {'id':'String','position':'Vec3','rotation':'Vec3','scale':'Vec3','mesh':'Resource','collider':'Capsule','visible':'bool','layer':'Integer'},
    'Light': {'id':'String','position':'Vec3','rotation':'Vec3','color':'Color','intensity':'Float'},
}
TUPLES={'Vec3':('Float',3),'Color':('Float',3),'Resource':('String',1),'Capsule':('Float',2)}
def toks(s): return [(m.group(),m.start(),m.end()) for m in TOK.finditer(s) if not m.group().startswith('//')]
def tree(s):
    t=toks(s); i=0
    def val():
        nonlocal i
        start=i; tag=None
        if i>=len(t): raise ValueError()
        x,a,b=t[i]; i+=1
        if re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*',x) and i<len(t) and t[i][0] in ('{','('):
            tag=x; x=t[i][0]; i+=1
        n={'tag':tag,'kind':x,'start':a,'end':b,'children':[]}
        if x in ('{','[','('):
            end={'{':'}','[':']','(':')'}[x]
            while i<len(t) and t[i][0]!=end:
                key=None
                if x=='{':
                    key=t[i]; i+=1
                    if t[i][0]!=':': raise ValueError()
                    i+=1
                child=val(); child['key']=key
                n['children'].append(child)
                if i<len(t) and t[i][0]==',': i+=1
                else: break
            if i>=len(t) or t[i][0]!=end: raise ValueError()
            n['end']=t[i][2]; i+=1
        return n
    return val()
def schema_notes(s):
    """Only scene conventions from KON_SPEC; unknown custom tags/fields remain legal."""
    try: root=tree(s)
    except (ValueError,IndexError,RecursionError): return []
    if root['tag']!='Scene': return []
    out=[]
    def warn(n,msg):
        out.append({'range':rng(s,n['start'],n['end']),'severity':2,'source':'KUZNEC scene','message':msg})
    ids={}
    def walk(n):
        tag=n['tag']
        if tag in TUPLES and n['kind']=='(':
            typ,count=TUPLES[tag]
            if len(n['children'])!=count: warn(n,f'{tag} expects {count} values')
            else:
                for c in n['children']:
                    if typ=='String' and not c['kind'].startswith('"'): warn(c,f'{tag} expects a string')
                    if typ=='Float' and not re.fullmatch(r'-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?',c['kind']): warn(c,f'{tag} expects a number')
        if tag in ('Entity','Light'):
            id_node=next((x for x in n['children'] if x.get('key') and x['key'][0]=='id'),None)
            if id_node:
                try: name=json.loads(id_node['kind'].replace(r'\0',r'\u0000'))
                except ValueError: name=None
                if not isinstance(name,str): warn(id_node,'Entity id should be a string')
                elif name in ids: warn(id_node,f'Duplicate scene id: {name}')
                else: ids[name]=True
        for c in n['children']: walk(c)
    walk(root); return out

class Kon:
    def __init__(self, exe):
        self.exe=exe; self.wire=Wire(sys.stdout.buffer); self.docs={}; self.timers={}
    def run_parser(self,s,mode):
        # The reference executable receives only a temporary file containing the buffer.
        with tempfile.TemporaryDirectory(prefix='kon-lsp-') as d:
            f=Path(d)/'buffer.kon'; f.write_bytes(s.encode('utf-8'))
            p=subprocess.run([self.exe,mode,str(f)],capture_output=True,timeout=10,
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            return p.returncode,p.stdout.decode('utf-8',errors='replace')+p.stderr.decode('utf-8',errors='replace')
    def diagnose(self,uri,s,v):
        try:
            rc,out=self.run_parser(s,'check')
            if rc==0: ds=schema_notes(s)
            else:
                m=re.search(r'fault:\s*(?:Fault\.)?(\w+),\s*offset:\s*(\d+)',out)
                i=len(s.encode('utf-8')[:int(m[2])].decode('utf-8','ignore')) if m else 0
                message=m[1] if m else out.strip()[:500] or 'KON validation failed'
                ds=[{'range':rng(s,i,min(i+1,len(s))),'severity':1,'source':'KON','message':message}]
        except (OSError,subprocess.TimeoutExpired) as e:
            ds=[{'range':rng(s,0,0),'severity':1,'source':'KON','message':f'Parser unavailable: {e}'}]
        if self.docs.get(uri)==(s,v):
            self.wire.send({'method':'textDocument/publishDiagnostics','params':{'uri':uri,'version':v,'diagnostics':ds}})
    def setdoc(self,uri,s,v):
        self.docs[uri]=(s,v)
        if uri in self.timers: self.timers[uri].cancel()
        tim=threading.Timer(.25,self.diagnose,args=(uri,s,v)); tim.daemon=True; self.timers[uri]=tim; tim.start()
    def completion(self,s,i):
        stack=[]; prev=None
        for token,a,b in toks(s[:i]):
            if token in ('{','[','('): stack.append((token,prev))
            elif token in ('}',']',')') and stack: stack.pop()
            prev=token
        tag=next((name for op,name in reversed(stack) if op=='{'),None)
        items=[]
        for key,typ in SCHEMA.get(tag,{}).items():
            items.append({'label':key,'kind':5,'detail':typ,'insertText':key+': '})
        for name in list(SCHEMA)+list(TUPLES):
            items.append({'label':name,'kind':7,'detail':'KUZNEC typed tag'})
        for name in ('true','false','null'): items.append({'label':name,'kind':14})
        return items
    def handle(self,m):
        p=m.get('params') or {}; method=m.get('method'); uri=p.get('textDocument',{}).get('uri')
        if method=='initialize':
            return {'capabilities':{'textDocumentSync':{'openClose':True,'change':1,'save':True},'completionProvider':{'triggerCharacters':[':','{','[',',']},'hoverProvider':True,'documentFormattingProvider':True},'serverInfo':{'name':'KON Reference LSP'}}
        if method=='textDocument/didOpen':
            d=p['textDocument']; self.setdoc(uri,d['text'],d['version'])
        elif method=='textDocument/didChange': self.setdoc(uri,p['contentChanges'][-1]['text'],p['textDocument']['version'])
        elif method=='textDocument/didSave' and uri in self.docs:
            s,v=self.docs[uri]; self.setdoc(uri,s,v)
        elif method=='textDocument/didClose':
            self.docs.pop(uri,None)
            if uri in self.timers: self.timers.pop(uri).cancel()
            self.wire.send({'method':'textDocument/publishDiagnostics','params':{'uri':uri,'diagnostics':[]}})
        elif uri in self.docs:
            s,v=self.docs[uri]
            if method=='textDocument/completion': return self.completion(s,offset(s,p['position']))
            if method=='textDocument/hover':
                i=offset(s,p['position'])
                for word,a,b in toks(s):
                    if a<=i<b:
                        desc = SCHEMA.get(word) or TUPLES.get(word)
                        if not desc:
                            desc=next((f'{tag}.{word}: {fields[word]}' for tag,fields in SCHEMA.items() if word in fields),None)
                        if desc: return {'contents':{'kind':'plaintext','value':f'{word}: {desc}'},'range':rng(s,a,b)}
            if method=='textDocument/formatting':
                rc,out=self.run_parser(s,'fmt')
                if rc==0: return [{'range':rng(s,0,len(s)),'newText':out}]
                return []
        return None
    def serve(self):
        while (m:=read(sys.stdin.buffer)) is not None:
            if m.get('method')=='exit': break
            try:
                result=self.handle(m)
                if 'id' in m: self.wire.send({'id':m['id'],'result':result})
            except Exception as e:
                if 'id' in m: self.wire.send({'id':m['id'],'error':{'code':-32603,'message':str(e)}})

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--parser',required=True)
    Kon(p.parse_args().parser).serve()

