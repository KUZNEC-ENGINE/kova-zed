#!/usr/bin/env python3
"""Backwards-compatible Kova LSP proxy adding opt-in standard LSP features."""
import json,re,sys,subprocess,threading,queue,time,os
from pathlib import Path
from kon_lsp import Wire,read,pos,offset,rng,uri_path
from collections import defaultdict

TYPES=['namespace','type','struct','enum','interface','typeParameter','parameter','variable','property','enumMember','function','method','keyword','comment','string','number','operator']
SYMBOL_KIND={2:'namespace',5:'type',6:'method',7:'property',8:'property',10:'enum',11:'interface',12:'function',13:'variable',14:'variable',23:'struct',26:'typeParameter'}
MASK=re.compile(r'//[^\r\n]*|r?"{3}[\s\S]*?"{3}|r#*"(?:\\.|[^"\\])*"#*|\'(?:\\.|[^\'\\])*\'')
def mask(s):
    return MASK.sub(lambda m: ''.join('\n' if c=='\n' else ' ' for c in m.group()),s)
def matching(s,i,a,b):
    depth=0
    for j in range(i,len(s)):
        if s[j]==a: depth+=1
        if s[j]==b:
            depth-=1
            if depth==0: return j+1
    return len(s)
def functions(s,uri):
    clean=mask(s); out=[]
    pattern=r'(?m)\b(?:fn|iterator)\s+(?:\([^()\n]*\)\s*(?:\.|->)\s*)?(?:[A-Za-z_]\w*\s*\.\s*)?([a-zA-Z_]\w*)\s*(?:<[^{}\n]*>)?\s*\('
    for m in re.finditer(pattern,clean):
        # Function types and lambdas do not have a name.
        par=matching(clean,m.end()-1,'(',')')
        brace=clean.find('{',par)
        line=clean.find('\n',par)
        if brace<0 or (line!=-1 and line<brace): continue
        end=matching(clean,brace,'{','}')
        out.append({'name':m[1],'kind':12,'uri':uri,'range':rng(s,m.start(),end),
                    'selectionRange':rng(s,m.start(1),m.end(1)),
                    'data':{'start':m.start(),'end':end,'body':brace}})
    return out
def key(uri):
    p=uri_path(uri)
    return os.path.normcase(os.path.normpath(str(p))) if p else uri

def location(res):
    if isinstance(res,list): res=res[0] if res else None
    if isinstance(res,dict) and 'targetUri' in res:
        return {'uri':res['targetUri'],'range':res['targetSelectionRange']}
    return res if isinstance(res,dict) and 'uri' in res and 'range' in res else None

class Proxy:
    def __init__(self,args):
        self.p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.native=Wire(self.p.stdin); self.client=Wire(sys.stdout.buffer)
        self.docs={}; self.pending={}; self.lock=threading.Lock(); self.serial=0
        self.init_ids=set(); self.encoding='utf-16'
        self.jobs=queue.Queue(); self.cancel=set()
    def ask(self,method,params,timeout=4):
        q=queue.Queue()
        with self.lock:
            self.serial+=1; i=f'kova-zed-internal-{self.serial}'; self.pending[i]=q
        try:
            self.native.send({'id':i,'method':method,'params':params})
            return q.get(timeout=timeout).get('result')
        except queue.Empty: return None
        finally:
            with self.lock: self.pending.pop(i,None)
    def receive(self):
        try:
            while (m:=read(self.p.stdout)) is not None:
                i=m.get('id')
                if isinstance(i,str) and i.startswith('kova-zed-internal-') and 'method' not in m:
                    with self.lock: q=self.pending.get(i)
                    if q: q.put(m)
                    continue
                if i in self.init_ids and 'result' in m:
                    self.init_ids.discard(i)
                    caps=m['result']['capabilities']
                    caps['inlayHintProvider']=True
                    caps['callHierarchyProvider']=True
                    caps['semanticTokensProvider']={'legend':{'tokenTypes':TYPES,'tokenModifiers':['declaration']},'full':True}
                self.client.send(m)
        except (OSError,ValueError): pass
    def source(self,uri):
        if key(uri) in self.docs: return self.docs[key(uri)]
        try:
            p=uri_path(uri)
            return p.read_text(encoding='utf-8') if p and p.suffix=='.kova' and p.stat().st_size<4_000_000 else ''
        except OSError: return ''
    def hover(self,uri,s,i):
        h=self.ask('textDocument/hover',{'textDocument':{'uri':uri},'position':pos(s,i)})
        if isinstance(h,dict):
            c=h.get('contents',{})
            return c.get('value','') if isinstance(c,dict) else str(c)
        return ''
    def def_at(self,uri,s,i):
        return location(self.ask('textDocument/definition',{'textDocument':{'uri':uri},'position':pos(s,i)}))
    def item_at(self,loc):
        if not loc: return None
        uri=loc['uri']; s=self.source(uri)
        i=offset(s,loc['range']['start'])
        fs=functions(s,uri)
        # Native definition is authoritative; restrict to the declaration's name span.
        return next((f for f in fs if offset(s,f['selectionRange']['start'])<=i<offset(s,f['selectionRange']['end'])),None)
    def inlays(self,p):
        uri=p['textDocument']['uri']; s=self.source(uri); clean=mask(s)
        a,b=offset(s,p['range']['start']),offset(s,p['range']['end'])
        out=[]
        for m in re.finditer(r'\b(?:let|var)\s+([a-zA-Z_]\w*)\s*=',clean):
            if not a<=m.start(1)<=b: continue
            h=self.hover(uri,s,m.start(1)); name=re.escape(m[1])
            typ=re.search(r'(?:let|var)?\s*\b'+name+r'\s*:\s*([^\r\n=]+)',h)
            if typ or (h and '\n' not in h and re.fullmatch(r'[?\[\]A-Za-z0-9_:<>, !]+',h)):
                label=(typ[1] if typ else h).strip()
                if label and label!='unknown':
                    out.append({'position':pos(s,m.end(1)),'label':': '+label,'kind':1,'paddingRight':True})
            if len(out)>=100: break
        return out
    def semantic(self,p):
        uri=p['textDocument']['uri']; s=self.source(uri); clean=mask(s)
        # Native symbols and hover are used to identify declarations and references.
        symbols=self.ask('textDocument/documentSymbol',p) or []
        found={}
        for sym in symbols:
            loc=sym.get('location',{}); rg=sym.get('selectionRange') or loc.get('range')
            if not rg: continue
            typ=SYMBOL_KIND.get(sym.get('kind'))
            if not typ: continue
            a,b=offset(s,rg['start']),offset(s,rg['end'])
            if a<b and '\n' not in s[a:b]: found[a]=(b,typ,1)
        for m in re.finditer(r'\b(?:let|var)\s+([a-zA-Z_]\w*)',clean):
            found[m.start(1)]=(m.end(1),'variable',1)
        # Classify calls using native definition; bounded work, no guess for unresolved names.
        deadline=time.monotonic()+1.8
        for m in re.finditer(r'\b([a-zA-Z_]\w*)\s*(?:<[^{}\n]*>)?\s*\(',clean):
            a=m.start(1)
            if a in found or m[1] in ('if','for','match','fn','test','return'): continue
            if time.monotonic()>deadline: break
            h=self.hover(uri,s,a)
            if re.match(r'\s*(?:pub\s+)?(?:fn|iterator)\b',h):
                found[a]=(m.end(1),'method' if re.search(r'(?:\.|->)\s*$',clean[max(0,a-3):a]) else 'function',0)
        data=[]; last_line=last_col=0
        for a,(b,t,mod) in sorted(found.items()):
            q=pos(s,a); end=pos(s,b)
            if end['line']!=q['line']: continue
            line,col=q['line'],q['character']
            data.extend([line-last_line,col-last_col if line==last_line else col,end['character']-col,TYPES.index(t),mod])
            last_line,last_col=line,col
        return {'data':data}
    def prepare(self,p):
        uri=p['textDocument']['uri']; s=self.source(uri); i=offset(s,p['position'])
        local=next((x for x in functions(s,uri) if offset(s,x['selectionRange']['start'])<=i<offset(s,x['selectionRange']['end'])),None)
        item=local or self.item_at(self.def_at(uri,s,i))
        return [item] if item else []
    def incoming(self,p):
        item=p['item']; uri=item['uri']; s=self.source(uri)
        refs=self.ask('textDocument/references',{'textDocument':{'uri':uri},'position':item['selectionRange']['start'],'context':{'includeDeclaration':False}}) or []
        groups={}
        for loc in refs:
            u=loc['uri']; text=self.source(u); a=offset(text,loc['range']['start']); b=offset(text,loc['range']['end'])
            if not re.match(r'\s*(?:<[^{}\n]*>)?\s*\(',mask(text[b:])): continue
            caller=next((f for f in functions(text,u) if f['data']['body']<a<f['data']['end']),None)
            if caller:
                key=(u,caller['data']['start'])
                groups.setdefault(key,{'from':caller,'fromRanges':[]})['fromRanges'].append(loc['range'])
        return list(groups.values())
    def outgoing(self,p):
        it=p['item']; uri=it['uri']; s=self.source(uri)
        cur=next((f for f in functions(s,uri) if f['selectionRange']==it['selectionRange']),None)
        if not cur: return []
        a,b=cur['data']['body'],cur['data']['end']
        groups={}; deadline=time.monotonic()+4
        for m in re.finditer(r'\b([a-zA-Z_]\w*)\s*(?:<[^{}\n]*>)?\s*\(',mask(s[a:b])):
            i=a+m.start(1)
            if time.monotonic()>deadline: break
            target=self.item_at(self.def_at(uri,s,i))
            if target:
                key=(target['uri'],target['data']['start'])
                groups.setdefault(key,{'to':target,'fromRanges':[]})['fromRanges'].append(rng(s,i,a+m.end(1)))
        return list(groups.values())
    def worker(self):
        handlers={'textDocument/inlayHint':self.inlays,'textDocument/semanticTokens/full':self.semantic,
                  'textDocument/prepareCallHierarchy':self.prepare,'callHierarchy/incomingCalls':self.incoming,
                  'callHierarchy/outgoingCalls':self.outgoing}
        while True:
            m=self.jobs.get()
            if m is None: return
            i=m['id']
            if i in self.cancel: self.cancel.discard(i); self.client.send({'id':i,'error':{'code':-32800,'message':'Cancelled'}}); continue
            try: self.client.send({'id':i,'result':handlers[m['method']](m.get('params') or {})})
            except Exception as e: self.client.send({'id':i,'error':{'code':-32603,'message':str(e)}})
    def serve(self):
        threading.Thread(target=self.receive,daemon=True).start()
        threading.Thread(target=self.worker,daemon=True).start()
        own={'textDocument/inlayHint','textDocument/semanticTokens/full','textDocument/prepareCallHierarchy','callHierarchy/incomingCalls','callHierarchy/outgoingCalls'}
        try:
            while (m:=read(sys.stdin.buffer)) is not None:
                method=m.get('method'); p=m.get('params') or {}; d=p.get('textDocument',{})
                if method=='initialize': self.init_ids.add(m['id'])
                elif method=='textDocument/didOpen': self.docs[key(d['uri'])]=d['text']
                elif method=='textDocument/didChange': self.docs[key(d['uri'])]=p['contentChanges'][-1]['text']
                elif method=='textDocument/didClose': self.docs.pop(key(d['uri']),None)
                elif method=='$/cancelRequest': self.cancel.add(p['id'])
                if method in own: self.jobs.put(m); continue
                self.native.send(m)
                if method=='exit': break
        finally:
            self.jobs.put(None)
            try: self.p.stdin.close(); self.p.wait(timeout=3)
            except (OSError,subprocess.TimeoutExpired): self.p.kill()
if __name__=='__main__':
    Proxy(sys.argv[1:]).serve()

