"""One task, end to end: MCP goal -> scripted GUI solution -> mid-task change -> grade.
Usage: python3 run_slice.py [--size 1920x1080] [--scale 1] [--display 90]"""
import argparse,time,sys
from gui_env import Env
from facts import facts,grade
from mcp_gen import replay
HOLES=[(10,10,3),(90,10,3),(90,50,3),(10,50,3),(50,30,8)]
STEPS=[('plate','rectang',{'p1':[0,0],'p2':[100,60]})]+[(f'h{i}','circle',{'center':[x,y],'radius':r}) for i,(x,y,r) in enumerate(HOLES)]
CHANGE=('chg','move',{'ref':'h4','delta':[0,-10]})
PROMPT='Draw a 100 x 60 mm plate with its lower-left corner at 0,0. Add four 3 mm radius holes 10 mm in from each corner and one 8 mm radius hole in the centre.'
CHANGE_PROMPT='Move the centre hole down 10 mm.'
class Hand:
    """Scripted solver: real pointer and keyboard only. The control port is read for layout, never used to edit."""
    def __init__(h,e):
        h.e=e; e.ex('new',{'metric':True}); time.sleep(.8); e.ex('zoom',{'mode':'window','p1':[-20,-60],'p2':[140,80]}); time.sleep(.8)
        u=e.call('ui.inspect'); h.s=e.size[0]/u['window'][0]; h.c=u['canvasRect']; h.v=u['view']; L=e.call('ui.elements'); L=L.get('elements',L) if isinstance(L,dict) else L; h.b={}
        for x in L:
            if x.get('visible',True) and x['role']=='button' and x['rect'][2]<60: h.b.setdefault(x['label'],x['rect'])
    def tool(h,n): r=h.b[n]; h.e.click((r[0]+r[2]/2)*h.s,(r[1]+r[3]/2)*h.s)
    def at(h,x,y): k=h.c[3]/h.v['height']; h.e.click((h.c[0]+h.c[2]/2+(x-h.v['center'][0])*k)*h.s,(h.c[1]+h.c[3]/2-(y-h.v['center'][1])*k)*h.s)
    def say(h,t): h.e.type(t); h.e.key('Return')
    def solve(h):
        h.tool('Rectangle'); h.say('0,0'); h.say('100,60')
        for x,y,r in HOLES: h.tool('Circle'); h.say(f'{x},{y}'); h.say(str(r))
    def change(h): h.at(58,30); h.tool('Move'); h.say('0,0'); h.say('0,-10')
if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--size',default='1920x1080'); a.add_argument('--scale',type=float,default=1); a.add_argument('--display',type=int,default=90); a=a.parse_args()
    st=replay(STEPS+[CHANGE]); goal,goal2=st[-2],st[-1]; bad=0
    def show(n,g,want):
        global bad; ok=g['passed']==want; bad+=not ok; print(('ok  ' if ok else 'BAD ')+n,g)
    show('empty drawing must fail',grade([],goal),False); show('reversed order must pass',grade(replay(STEPS[::-1])[-1],goal),True)
    w=[s for s in STEPS]; w[1]=('h0','circle',{'center':[10,10],'radius':4}); show('wrong radius must fail',grade(replay(w)[-1],goal),False)
    show('duplicate hole must fail',grade(replay(STEPS+[STEPS[1]])[-1],goal),False); show('ignored change must fail',grade(goal,goal2),False)
    e=Env(a.display,tuple(map(int,a.size.split('x'))),a.scale)
    try:
        e.check(a.scale); h=Hand(e); t=time.time(); h.solve(); show('GUI solution',grade(facts(e.ents()),goal),True); e.shot('after_solve.png')
        h.change(); show('GUI change',grade(facts(e.ents()),goal2),True); e.shot('after_change.png'); print('gui seconds',round(time.time()-t,1))
    finally: e.close()
    sys.exit(bad>0)
