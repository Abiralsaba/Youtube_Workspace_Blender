"""Run inside Blender. Input times use seconds. World space is Z-up, front is -Y."""
import sys,os,json,math
from pathlib import Path
base=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(base/'studio'))
from world import *
ep=json.loads(Path(sys.argv[sys.argv.index('--')+1]).read_text(encoding='utf8'))
out=base/'output'/ep['id'];out.mkdir(parents=True,exist_ok=True)
actors();scene();p,k=props()
s.frame_end=int(ep['seconds']*24)
s.render.use_persistent_data=True
s.render.filepath='//frames/'
def frame(t):return min(s.frame_end,1+round(t*24))
def key(o,prop,t,v):
    setattr(o,prop,v);o.keyframe_insert(data_path=prop,frame=frame(t))
def rot(o,t,x=0,y=0,z=0):key(o,'rotation_euler',t,(rad(x),rad(y),rad(z)))
for o in [p,k]:
    if o.name not in ep['props']:o.hide_render=True;o.hide_viewport=True
    for t,x,y,z,rx,ry,rz in ep['props'].get(o.name,[]):
        key(o,'location',t,(x,y,z));rot(o,t,rx,ry,rz)
group('DIRECTOR | Shot cameras')
for i,(t,label,pos,aim,lens,push) in enumerate(ep['shots']):
    end=ep['shots'][i+1][0] if i+1<len(ep['shots']) else ep['seconds']
    cam=camera(pos,aim,lens);cam.name='%02d '%(i+1)+label
    mark=s.timeline_markers.new(cam.name,frame=frame(t));mark.camera=cam
    key(cam,'location',t,pos);key(cam,'location',end,Vector(pos).lerp(Vector(aim),push))
    key(cam.data.dof,'focus_distance',t,(Vector(aim)-Vector(pos)).length)
    key(cam.data.dof,'focus_distance',end,(Vector(aim)-Vector(pos)).length*(1-push))
    if not i:first=cam
s.camera=first
envfile=out/'energy.json'
energy=json.loads(envfile.read_text()) if envfile.exists() else {}
def pulse(t,a,b):return max(0,min(1,(t-a)*4,(b-t)*4))
for index,(name,d) in enumerate(cast.items()):
    if name not in ep['cast']:
        g=b.data.collections['CAST | '+name];g.hide_render=True;g.hide_viewport=True;continue
    x,y,turn=ep['cast'][name];root=d['ROOT'];root.location=(x,y,0);root.rotation_euler.z=rad(turn)
    cat=name=='Milo'
    track=ep.get('moves',{}).get(name,[])
    def travel(t):
        if not track:return x,y,turn,0
        if t<track[0][0]:return *track[0][1:],0
        for (u,x0,y0,z0),(v,x1,y1,z1) in zip(track,track[1:]):
            if u<=t<v:
                w=(t-u)/(v-u)
                dist=math.hypot(x1-x0,y1-y0)
                stride=0 if v-u<.1 else math.sin(w*2*pi*max(1,round(dist/.7)))*min(1,dist*3)
                return x0+(x1-x0)*w,y0+(y1-y0)*w,z0+(z1-z0)*w,stride
        return *track[-1][1:],0
    for f in range(0,24*ep['seconds']+1,2):
        t=f/24
        q=2.8*t+index*1.6
        act={a:pulse(t,u,v) for u,v,n,a in ep['actions'] if n==name}
        def g(a):return act.get(a,0)
        speaking=0;level=0
        for i,(start,end,n,*_) in enumerate(ep['lines']):
            if n==name and start<=t<end:
                speaking=pulse(t,start,end)
                a=energy.get(str(i+1))
                level=(a[min(len(a)-1,round((t-start)*12))] if a else (.16+.8*abs(sin(13*t)*cos(5.1*t)))*speaking)
        blink=max(.058,min(1,abs((t+index*.67)%3.46-1.12)*10))
        for side in 'LR':key(d['eye'+side],'scale',t,(1,1,blink))
        xx,yy,yaw,stride=travel(t)
        if track:rot(root,t,0,0,yaw)
        if cat:
            leap=0
            for u,v,n,verb in ep['actions']:
                if n==name and verb=='jump' and u<=t<=v:
                    # Two hops relative to the action window, shortened for brief cues.
                    q1=min(1,(v-u)/7)
                    leap=g('jump')*max(0,1-((t-u-4.45*(v-u)/7)/(.35*q1))**2,1-((t-u-5.74*(v-u)/7)/(.39*q1))**2)
            key(root,'location',t,(xx+.16*leap,yy,.69*leap+.02*stride**2))
            rot(d['head'],t,4*sin(q)+22*g('sniff')-26*g('jump'),9*sin(q),-15*g('sniff')+12*g('jump'))
            rot(d['tail'],t,0,23*sin(q),24*sin(q*1.4))
            for side in 'LR':
                step=32*stride*(1 if side=='L' else -1)
                rot(d['leg'+side+'F'],t,-114*leap+step,0,0)
                rot(d['leg'+side+'B'],t,24*leap-step,0,0)
            continue
        if track:
            key(root,'location',t,(xx,yy,.036*stride**2))
            for side in 'LR':
                ang=(1 if side=='L' else -1)*stride
                rot(d['hip'+side],t,27*ang)
                rot(d['knee'+side],t,max(0,-19*ang))
                rot(d['foot'+side],t,-19*ang)
        tilt=g('dream')+g('cheer')
        nod=sin(8*t)*(4*speaking+9*g('nod'))
        rot(d['body'],t,2*sin(q)+6*g('down'),2*sin(q*.51),3*sin(q*.57))
        rot(d['head'],t,2*sin(q)+nod+19*g('down')-16*tilt+6*g('remember'),4*cos(q*.67)-9*g('ask'),6*sin(q*.53)+(12 if name=='Ryan' else -12)*g('ask'))
        for j,side in [(-1,'R'),(1,'L')]:
            key(d['look'+side],'location',t,(.012*sin(q*.51),-.036,.018*(tilt-g('down'))))
            key(d['brow'+side],'location',t,(j*.241,-.5,.164+.034*(g('ask')+tilt)+.012*speaking))
            wave=g('cheer')*(1 if (side=='R') else .5)
            gesture=(g('ask')+g('point')+.36*g('show'))*(side=='R')
            rot(d['arm'+side],t,-4-23*j*stride-35*gesture-31*g('remember')+4*sin(q)*j,-j*(13+26*gesture+wave*(86+9*sin(9*t))),0)
            rot(d['elbow'+side],t,-12-44*gesture-57*g('remember')-19*wave,-j*24*wave,0)
            hold=any(n==name and side==which and a<=t<b for a,b,n,which in ep.get('holds',[]))
            if hold:
                rot(d['arm'+side],t,-50,-j*7,0);rot(d['elbow'+side],t,-50,0,0)
        key(d['mouth'],'scale',t,(.77+.36*level,1,.01+level))
        key(d['smile'],'scale',t,(1,.85,1) if level<.15 else (.001,)*3)
for area in b.context.screen.areas:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False
s.frame_set(1)
b.context.preferences.filepaths.save_version=0
b.ops.wm.save_as_mainfile(filepath=str(out/'Episode.blend'),compress=True)
