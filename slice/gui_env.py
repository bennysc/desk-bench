import re,subprocess,os,socket,json,time,shutil,signal
BIN=os.environ.get('CADCRAFT_BIN_DIR','/home/claude/src/cadcraft/target/debug'); APP=BIN+'/cadcraft'
class Env:
    """One episode: own X display, own window manager, own app profile, own control port."""
    def __init__(s,n=10,size=(1920,1080),scale=None,fill=True):
        s.n=n; s.size=size; s.dir=f'/tmp/ep{n}'; shutil.rmtree(s.dir,ignore_errors=True)
        for d in('cfg','run','home','out'): os.makedirs(f'{s.dir}/{d}',mode=0o700)
        s.port=7900+n
        s.env={'DISPLAY':f':{n}','HOME':s.dir+'/home','XDG_RUNTIME_DIR':s.dir+'/run','CADCRAFT_CONFIG_DIR':s.dir+'/cfg','PATH':'/usr/bin:/bin','LANG':'C.UTF-8',
               'VK_ICD_FILENAMES':'/usr/share/vulkan/icd.d/lvp_icd.json','WINIT_UNIX_BACKEND':'x11','RUST_LOG':'warn'}
        s.env.update({k:v for k,v in os.environ.items() if k in('CADCRAFT_CONTROLS_ONLY','CADCRAFT_BY_HAND')})   # the setups
        if scale: s.env['WINIT_X11_SCALE_FACTOR']=str(scale)
        nul=subprocess.DEVNULL; s.ps=[]
        [os.path.exists(p) and os.remove(p) for p in (f"/tmp/.X{n}-lock",f"/tmp/.X11-unix/X{n}")]
        s.ps.append(subprocess.Popen(['Xvfb',f':{n}','-screen','0',f'{size[0]}x{size[1]}x24','-ac','+extension','RANDR','-nolisten','tcp'],stdout=nul,stderr=nul))
        for _ in range(100):
            if os.path.exists(f'/tmp/.X11-unix/X{n}'): break
            time.sleep(.05)
        os.makedirs(s.dir+'/home/.config/openbox'); rc=open('/etc/xdg/openbox/rc.xml').read()   # full defaults: title-bar drag, double-click maximize, edge resize
        rule='<decor>no</decor><maximized>yes</maximized>' if fill else '<decor>yes</decor><maximized>no</maximized>'
        rc=rc.replace('<applications>','<applications><application class="*" type="normal">'+rule+'</application>',1)
        rc=re.sub('<titleLayout>.*?</titleLayout>','<titleLayout>NLMC</titleLayout>',rc)          # no minimize: there is no taskbar to bring it back
        rc=re.sub('<action name="Iconify"/>','',rc)
        rc=re.sub(r'<keyboard>.*?</keyboard>','<keyboard></keyboard>',rc,flags=re.S)               # no shortcuts that start programs
        for c in('Root','Desktop'): rc=re.sub(rf'<context name="{c}">.*?</context>','',rc,flags=re.S)   # no desktop menu
        open(s.dir+'/home/.config/openbox/rc.xml','w').write(rc)
        s.ps.append(subprocess.Popen(['openbox','--config-file',s.dir+'/home/.config/openbox/rc.xml'],env=s.env,stdout=nul,stderr=nul))
        s.log=open(s.dir+'/app.log','w'); t=time.time()
        s.app=subprocess.Popen([APP,'--control',str(s.port)],env=s.env,stdout=s.log,stderr=s.log,cwd=s.dir); s.ps.append(s.app)
        s.sock=None
        while time.time()-t<90:
            try:
                s.sock=socket.create_connection(('127.0.0.1',s.port),2); break
            except OSError:
                if s.app.poll() is not None: raise RuntimeError('app exited '+open(s.dir+'/app.log').read()[-1500:])
                time.sleep(.1)
        s.sock.settimeout(70); s.f=s.sock.makefile('r'); s.used=time.time()
        tok=[os.path.join(r,f) for r,_,fs in os.walk(s.dir) for f in fs if f.endswith('.token')]
        s.token=open(tok[0]).read().strip(); s.i=0; s.boot=time.time()-t
    def check(s,scale):
        '''Refuse to start an episode unless the window is exactly the screen at the asked scale.'''
        time.sleep(1); wid=subprocess.run(['xdotool','search','--name','^CADCraft'],env=s.env,capture_output=True,text=True).stdout.split()[0]
        s.x('windowmove',wid,0,0,'windowsize',wid,*s.size); time.sleep(.6)
        for _ in range(40):
            w=s.call('ui.inspect')['window']; o=subprocess.run(['xwininfo','-name','CADCraft'],env=s.env,capture_output=True,text=True).stdout
            g={k:int(l.split()[-1]) for l in o.splitlines() for k in('Absolute upper-left X','Absolute upper-left Y','Width','Height') if l.strip().startswith(k)}
            got=(g.get('Absolute upper-left X'),g.get('Absolute upper-left Y'),g.get('Width'),g.get('Height'))
            if got==(0,0,*s.size) and abs(w[0]*scale-s.size[0])<1: return got
            time.sleep(.1)
        raise RuntimeError(f'display check failed: window {got}, points {w}, want {s.size} at {scale}x')
    def call(s,m,p=None):
        s.i+=1; line=(json.dumps({'id':s.i,'method':m,'params':p or {},'token':s.token})+'\n').encode()
        # The app hangs up on us after about ten quiet minutes, and a model may think for longer than that.
        # Only then do we call again: at any other time a lost connection means that something is wrong.
        if time.time()-s.used>60: s.redial()
        s.sock.sendall(line); r=json.loads(s.f.readline()); s.used=time.time()
        if not r.get('ok'): raise RuntimeError(f"{m}: {r.get('error')}")
        return r.get('result')
    def redial(s):
        s.f.close(); s.sock.close()
        s.sock=socket.create_connection(('127.0.0.1',s.port),5); s.sock.settimeout(70); s.f=s.sock.makefile('r')
    def ex(s,c,p=None): return s.call('engine.execute',{'command':c,'params':p or {}})
    def x(s,*a): subprocess.run(['xdotool',*map(str,a)],env=s.env,check=True)
    def frames(s): return s.call('ui.inspect')['perf']['uiFrames']
    def settle(s,before,limit=8):
        '''Wait until the app has drawn after the action and then stopped changing.'''
        # The app answers control requests in order with its input queue, once per drawn frame.
        t=time.time(); last=None
        while time.time()-t<limit:
            u=s.call('ui.inspect'); sig=(u['focus'].get('id'),str(u['snap'])); q=s.call('cmdline.state'); sig+=(q['prompt'],q['buffer'],q['history'][-1:])
            if u['perf']['uiFrames']>=before+2 and sig==last: return
            last=sig
        s.late=getattr(s,'late',0)+1
    def click(s,x,y,b=1):
        f=s.frames(); s.x('mousemove',round(x),round(y)); s.settle(f); f=s.frames(); s.x('click',b); s.settle(f)
    def type(s,t): f=s.frames(); s.x('type','--delay','25',t); s.settle(f)
    def key(s,k): f=s.frames(); s.x('key',k); s.settle(f)
    def shot(s,p): subprocess.run(['import','-window','root',p],env=s.env,check=True)
    def ents(s): return s.ex('entities',{'limit':500})['entities']
    def close(s):
        for p in reversed(s.ps):
            p.send_signal(signal.SIGKILL); p.wait()
