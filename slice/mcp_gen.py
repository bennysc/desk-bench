"""Headless CADCraft over MCP: makes the goal state and a state after every command."""
import json,subprocess,os
from gui_env import BIN
from facts import facts
class MCP:
    def __init__(s):
        s.p=subprocess.Popen([BIN+'/cadcraft-cli','mcp','--headless'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,env={'CADCRAFT_CONFIG_DIR':'','PATH':'/usr/bin','HOME':'/tmp'}); s.i=0
        s.rpc('initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'gen','version':'0'}})
        s.p.stdin.write('{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); s.p.stdin.flush()
    def rpc(s,m,p):
        s.i+=1; s.p.stdin.write(json.dumps({'jsonrpc':'2.0','id':s.i,'method':m,'params':p})+'\n'); s.p.stdin.flush()
        while True:
            r=json.loads(s.p.stdout.readline())
            if r.get('id')==s.i: return r
    def tool(s,n,a):
        r=s.rpc('tools/call',{'name':n,'arguments':a})
        if 'error' in r or r['result'].get('isError'): raise RuntimeError(r)
        return json.loads(r['result']['content'][0]['text'])
def replay(steps):
    m=MCP(); m.tool('new_drawing',{'metric':True}); states=[]; ids={}
    for name,cmd,p in steps:
        p=dict(p)
        if 'ref' in p: p['handles']=[ids[p.pop('ref')]]
        r=m.tool('execute',{'command':cmd,'params':p}); ids[name]=r.get('handle') if isinstance(r,dict) else None
        states.append(facts(m.tool('query_entities',{'limit':500})['entities']))
    m.p.kill(); return states
