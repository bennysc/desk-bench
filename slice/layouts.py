"""Same task with the window at different sizes and places. The solver finds the window; nothing is told to it."""
import subprocess,time,sys
from gui_env import Env
from facts import facts,grade
from mcp_gen import replay
import run_slice as R
def geo(e):
    o=subprocess.run(['xwininfo','-name','CADCraft'],env=e.env,capture_output=True,text=True).stdout
    return tuple(int([l for l in o.splitlines() if l.strip().startswith(k)][0].split()[-1]) for k in('Absolute upper-left X','Absolute upper-left Y','Width','Height'))
class Placed(R.Hand):
    def __init__(h,e,g):
        h.g=g; super().__init__(e); h.s=g[2]/e.call('ui.inspect')['window'][0]
        c=e.click; h.click=lambda x,y:c(g[0]+x,g[1]+y)
    def tool(h,n): r=h.b[n]; h.click((r[0]+r[2]/2)*h.s,(r[1]+r[3]/2)*h.s)
    def at(h,x,y): k=h.c[3]/h.v['height']; h.click((h.c[0]+h.c[2]/2+(x-h.v['center'][0])*k)*h.s,(h.c[1]+h.c[3]/2-(y-h.v['center'][1])*k)*h.s)
if __name__=="__main__":
    st=replay(R.STEPS+[R.CHANGE])
    for i,(name,x,y,w,hh,sc) in enumerate((('large, centred',160,60,1600,960,1),('right half',960,0,960,1080,1),('left half',0,0,960,1080,1),('small, lower right',880,440,1024,620,1),('odd offset, 1.25x',37,53,1500,900,1.25),('smallest allowed',500,200,900,560,1),('partly off screen',700,300,1400,900,1))):
        e=Env(110+i,(1920,1080),sc,fill=False)
        try:
            time.sleep(1.2); wid=subprocess.run(['xdotool','search','--name','^CADCraft'],env=e.env,capture_output=True,text=True).stdout.split()[0]
            subprocess.run(['wmctrl','-r','CADCraft','-b','remove,maximized_vert,maximized_horz'],env=e.env); time.sleep(.3)
            e.x('windowsize',wid,w,hh,'windowmove',wid,x,y); time.sleep(.8); g=geo(e); h=Placed(e,g)
            if abs(g[2]-w)>40 or abs(g[3]-hh)>60: print(f'{name:20} INVALID asked {(x,y,w,hh)} got {g}',flush=True); raise RuntimeError('window did not take the requested size')
            miss=[t for t in('Rectangle','Circle','Move') if t not in h.b]; px=h.c[3]/h.v['height']*h.s
            if miss: print(name,g,'tools not visible:',miss,flush=True)
            else:
                h.solve(); a=grade(facts(e.ents()),st[-2])['passed']; h.change(); b=grade(facts(e.ents()),st[-1])['passed']
                print(f'{name:20} asked {(x,y,w,hh)} got {g} solve {a} change {b} | tool {h.b["Circle"][2]*h.s:.0f}px, px per mm {px:.1f}',flush=True)
            e.shot(f'layout{i}.png')
        except Exception as ex: print(name,'ERR',repr(ex)[:250],flush=True)
        e.close()
