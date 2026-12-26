"""Mid-task, by mouse only: move, resize, maximize the window, pan and zoom. None of it may change the grade."""
import subprocess,time,sys
from gui_env import Env
from facts import facts,grade
from mcp_gen import replay
import run_slice as R
from layouts import geo,Placed
def drag(e,a,b,btn=1):
    f=e.frames(); e.x('mousemove',*map(round,a)); time.sleep(.1); e.x('mousedown',btn)
    for k in range(1,9): e.x('mousemove',*(round(a[i]+(b[i]-a[i])*k/8) for i in(0,1))); time.sleep(.03)
    e.x('mouseup',btn); time.sleep(.6)
if __name__=='__main__':
    st=replay(R.STEPS+[R.CHANGE]); e=Env(130,(1920,1080),1,fill=False); bad=0
    try:
        time.sleep(1.2); wid=subprocess.run(['xdotool','search','--name','^CADCraft'],env=e.env,capture_output=True,text=True).stdout.split()[0]
        subprocess.run(['wmctrl','-r','CADCraft','-b','remove,maximized_vert,maximized_horz'],env=e.env); time.sleep(.3)
        e.x('windowsize',wid,900,560,'windowmove',wid,500,200); time.sleep(.8)
        h=Placed(e,geo(e)); un=lambda:len(e.call('drawing.inspect')['undo']); view=lambda:(e.call('ui.inspect')['view'])
        def relook():
            u=e.call('ui.inspect'); h.g=geo(e); h.c=u['canvasRect']; h.v=u['view']; L=e.call('ui.elements'); L=L.get('elements',L) if isinstance(L,dict) else L; h.b={}
            for x in L:
                if x.get('visible',True) and x['role']=='button' and x['rect'][2]<60: h.b.setdefault(x['label'],x['rect'])
            c=e.click; g=h.g; h.click=lambda x,y:Env.click(e,g[0]+x,g[1]+y)
        relook(); h.tool('Rectangle'); h.say('0,0'); h.say('100,60')
        def step(name,fn,look):
            global bad
            b,u=look(),un(); fn(); relook(); a=look(); ok=a!=b and un()==u; bad+=not ok; print(('ok  ' if ok else 'BAD ')+name,b,'->',a,'undo steps added',un()-u,flush=True)
        x,y,w,q=geo(e)
        step('drag title bar',lambda:drag(e,(x+400,y-10),(x+100,y-90)),lambda:geo(e))
        x,y,w,q=geo(e); step('drag corner to resize',lambda:drag(e,(x+w,y+q),(x+w+400,y+q+300)),lambda:geo(e))
        for i,(cx,cy,r) in enumerate(R.HOLES[:3]): h.tool('Circle'); h.say(f'{cx},{cy}'); h.say(str(r))
        cen=lambda:(h.g[0]+h.c[0]+h.c[2]/2,h.g[1]+h.c[1]+h.c[3]/2)
        step('pan with middle button',lambda:drag(e,cen(),(cen()[0]-90,cen()[1]+60),2),view)
        def wheel():
            e.x('mousemove',*map(round,cen())); e.x('click',4); time.sleep(.6)
        step('zoom with wheel',wheel,view)
        x,y,w,q=geo(e)
        def dbl(): e.x('mousemove',x+400,y-10,'click','--repeat',2,'--delay',80,1); time.sleep(.9)
        step('double-click title to maximize',dbl,lambda:geo(e))
        x,y,w,q=geo(e); W=lambda:e.click(x+w-27,y-9)
        step('title-bar button to un-maximize',W,lambda:geo(e))
        relook(); h.tool('Zoom Extents'); time.sleep(.5); relook()
        for cx,cy,r in R.HOLES[3:]: h.tool('Circle'); h.say(f'{cx},{cy}'); h.say(str(r))
        g=grade(facts(e.ents()),st[-2]); print('graded after all of it',g); bad+=not g['passed']; e.shot('/tmp/vm.png')
        relook(); h.change(); g=grade(facts(e.ents()),st[-1]); print('change after all of it',g); bad+=not g['passed']
    finally: e.close()
    sys.exit(bad>0)
