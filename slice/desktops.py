"""The same task inside different Linux desktops on the same virtual screen. App and grader do not change."""
import subprocess,time,os,sys,signal
import gui_env
from gui_env import Env
from facts import facts,grade
from mcp_gen import replay
import run_slice as R
from layouts import geo,Placed
MAC='''mkdir -p $HOME/.config/plank $HOME/.config/xfce4/xfconf/xfce-perchannel-xml
cat > $HOME/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml <<X
<?xml version="1.0"?><channel name="xfwm4" version="1.0"><property name="general" type="empty"><property name="theme" type="string" value="Arc"/><property name="button_layout" type="string" value="CHM|O"/><property name="title_alignment" type="string" value="center"/><property name="use_compositing" type="bool" value="true"/></property></channel>
X
cat > $HOME/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml <<X
<?xml version="1.0"?><channel name="xfce4-panel" version="1.0"><property name="configver" type="int" value="2"/><property name="panels" type="array"><value type="int" value="1"/><property name="panel-1" type="empty"><property name="position" type="string" value="p=6;x=0;y=0"/><property name="length" type="uint" value="100"/><property name="position-locked" type="bool" value="true"/><property name="size" type="uint" value="26"/><property name="plugin-ids" type="array"><value type="int" value="1"/><value type="int" value="2"/><value type="int" value="3"/></property></property></property><property name="plugins" type="empty"><property name="plugin-1" type="string" value="applicationsmenu"/><property name="plugin-2" type="string" value="separator"><property name="expand" type="bool" value="true"/><property name="style" type="uint" value="0"/></property><property name="plugin-3" type="string" value="clock"/></property></channel>
X
/usr/lib/x86_64-linux-gnu/xfce4/xfconf/xfconfd & sleep 1; xfwm4 & xfdesktop --disable-wm-check & xfce4-panel -d & sleep 1; plank & wait'''
KDE='''export QT_QPA_PLATFORM=xcb KDE_FULL_SESSION=true KDE_SESSION_VERSION=5 XDG_CURRENT_DESKTOP=KDE LIBGL_ALWAYS_SOFTWARE=1; mkdir -p $HOME/.config; printf "[Compositing]\\nEnabled=false\\n" > $HOME/.config/kwinrc; kwin_x11 & sleep 2; plasmashell & wait'''
def swap(e,script):
    """Replace the simple window manager with a desktop session."""
    e.ps[1].kill(); e.ps[1].wait(); env=dict(e.env,XDG_DATA_DIRS='/usr/share',XDG_CONFIG_DIRS='/etc/xdg',PATH='/usr/bin:/bin:/usr/sbin')
    p=subprocess.Popen(['dbus-run-session','bash','-c',script],env=env,stdout=open(e.dir+'/de.log','w'),stderr=subprocess.STDOUT,start_new_session=True); return p
if __name__=='__main__':
    st=replay(R.STEPS+[R.CHANGE]); bad=0
    for i,(name,script,wait) in enumerate((('windows-style (KDE Plasma)',KDE,14),('mac-style (Xfce + Plank)',MAC,7))):
        e=Env(150+i,(1920,1080),1,fill=False); p=swap(e,script); e.call('ping')   # the app drops a connection that stays silent for 10 s
        try:
            time.sleep(wait); sh=lambda c:subprocess.run(c,shell=True,env=e.env,capture_output=True,text=True).stdout
            wid=sh("xdotool search --name '^CADCraft'").split()[0]
            sh("wmctrl -r CADCraft -b remove,maximized_vert,maximized_horz"); time.sleep(.5); e.x('windowactivate',wid,'windowsize',wid,1300,820,'windowmove',wid,300,90); time.sleep(1.5)
            g=geo(e); h=Placed(e,g); t=time.time(); h.solve(); a=grade(facts(e.ents()),st[-2]); h.change(); b=grade(facts(e.ents()),st[-1]); bad+=not(a['passed'] and b['passed'])
            mb=sum(int(x) for x in sh(f"ps -o rss= -s {os.getsid(p.pid)}").split())/1024
            print(f"{name:28} wm {sh('wmctrl -m | head -1').strip()} window {g} solve {a['passed']} change {b['passed']} {time.time()-t:.0f}s desktop {mb:.0f} MB",flush=True); e.shot(f'desktop_{i}.png')
        except Exception as x: bad+=1; print(name,'ERR',repr(x)[:300],flush=True); e.shot(f'desktop_{i}.png')
        finally: os.killpg(p.pid,signal.SIGKILL); e.ps.pop(1); e.close()
    sys.exit(bad>0)
