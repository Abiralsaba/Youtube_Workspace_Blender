"""Lantern Lane | original toy-scale character and set construction."""
import bpy as b, math, random
from math import pi,sin,cos,radians as rad
from mathutils import Vector
s=b.context.scene
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
b.context.preferences.edit.use_global_undo=False
materials={}
shapes={}
def group(name):
    global G
    G=b.data.collections.new(name)
    s.collection.children.link(G)
def mat(c):
    if c in materials:return materials[c]
    m=b.data.materials.new('Pigment '+c)
    rgb=[(int(c[i:i+2],16)/255)**2.2 for i in (0,2,4)]+[1.]
    m.diffuse_color=rgb
    m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=rgb
    bs.inputs['Roughness'].default_value=.35 if c in ['251629','332338'] else .73
    materials[c]=m
    return m
def obj(n,p,v,mesh=None):
    if p:n=p.name.split('.')[0]+'.'+n
    o=b.data.objects.new(n,mesh)
    G.objects.link(o)
    o.parent=p;o.location=v
    if not mesh:o.empty_display_type='PLAIN_AXES';o.empty_display_size=.085
    return o
def geo(c,vs,fs,smooth=True):
    me=b.data.meshes.new('LL_'+c);me.from_pydata(vs,[],fs);me.update()
    for f in me.polygons:f.use_smooth=smooth
    me.materials.append(mat(c))
    return me
def ring(p,n,v,rows,c,N=32):
    # tuples of (height, x radius, depth, [y offset])
    vs=[];fs=[]
    for j,row in enumerate(rows):
        z,x,y,*off=row
        for i in range(N):
            a=i*2*pi/N
            vs.append((x*cos(a),y*sin(a)+(off or [0])[0],z))
            if j:
                u=(j-1)*N+i;w=(j-1)*N+(i+1)%N
                fs.append((u,w,w+N,u+N))
    fs.extend([tuple(reversed(range(N))),tuple(range(len(vs)-N,len(vs)))])
    return obj(n,p,v,geo(c,vs,fs))
def ball(p,n,v,scale,c,r=(0,0,0),N=24):
    key=(c,N)
    if key not in shapes:
        vs=[(0,0,-1)];fs=[]
        for j in range(1,N//2):
            a=pi*(j/(N//2)-.5)
            for i in range(N):
                h=i*2*pi/N;vs.append((cos(a)*cos(h),cos(a)*sin(h),sin(a)))
                u=1+(j-1)*N+i;w=1+(j-1)*N+(i+1)%N
                if j==1:fs.append((0,w,u))
                else:fs.append((u-N,w-N,w,u))
        top=len(vs);vs.append((0,0,1))
        for i in range(N):fs.append((top-N+i,top-N+(i+1)%N,top))
        shapes[key]=geo(c,vs,fs)
    o=obj(n,p,v,shapes[key]);o.scale=scale;o.rotation_euler=r;return o
def box(p,n,v,size,c,B=.025,r=(0,0,0)):
    x,y,z=[u/2 for u in size]
    vs=[(a*x,d*y,h*z) for h in (-1,1) for a,d in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    fs=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    o=obj(n,p,v,geo(c,vs,fs,False));o.rotation_euler=r
    if B:
        m=o.modifiers.new('Soft edges','BEVEL');m.width=B;m.segments=3;m.harden_normals=True
    return o
def line(p,n,pts,c,w,closed=False):
    d=b.data.curves.new(n,'CURVE');d.dimensions='3D';d.resolution_u=6;d.bevel_depth=w;d.bevel_resolution=3;d.use_fill_caps=True
    q=d.splines.new('BEZIER');q.bezier_points.add(len(pts)-1);q.use_cyclic_u=closed
    for a,t in zip(q.bezier_points,pts):
        a.co=t;a.handle_left_type='AUTO';a.handle_right_type='AUTO'
    d.materials.append(mat(c))
    return obj(n,p,(0,0,0),d)
def hoop(p,n,x,y,z,a,h,c,w,tilt=0):
    return line(p,n,[(x+a*cos(i*pi/6),y+tilt*cos(i*pi/6),z+h*sin(i*pi/6)) for i in range(12)],c,w,True)
milk='FFF1CF';ink='251629';coal='382532';gold='FFBB43';rust='BC4C28';cream='FFF6E7'
cast={}
def human(name,skin,shirt,light,legs):
    group('CAST | '+name)
    D=cast[name]={}
    root=D['ROOT']=obj(name,None,(0,0,0))
    dad=name=='Dadu';girl=name=='Noor'
    hair='E3DACC' if dad else '372131'
    for j in [-1,1]:
        k='L' if j>0 else 'R'
        u=D['hip'+k]=obj('hip'+k,root,(j*.186,0,.72))
        ball(u,'trouser',(0,0,-.137),(.148,.15,.249),legs)
        l=D['knee'+k]=obj('knee'+k,u,(0,0,-.298))
        ball(l,'shin',(0,0,-.126),(.127,.128,.213),legs)
        ball(l,'sock',(0,0,-.203),(.13,.132,.05),milk)
        f=D['foot'+k]=obj('foot'+k,l,(0,0,-.268))
        ball(f,'shoe',(0,-.049,-.013),(.156,.222,.126),'7E3927' if dad else 'A94234' if girl else '204055')
        ball(f,'sole',(0,-.05,-.088),(.158,.226,.064),milk)
        line(f,'trim',[(-.083,-.18,.056),(0,-.19,.08),(.083,-.18,.056)],gold,.018)
    body=D['body']=obj('body',root,(0,0,.676))
    hem=-.24 if girl else -.116
    ring(body,'tunic',(0,0,0),[(hem,.393,.282),(hem+.02,.413,.30),(.19,.349,.267),(.45,.342,.23),(.57,.293,.192),(.61,.17,.15)],shirt)
    ring(body,'border',(0,0,0),[(hem+.037,.414,.301),(hem+.071,.408,.299)],light)
    if girl:
        for i in range(-4,5):
            a=i*.282
            ball(body,'embroidery',(.395*sin(a),-.294*cos(a),hem+.119),(.022,.021,.022),gold,N=12)
    box(body,'placket',(0,-.261,.31),(.092,.035,.413),light,.015,(-.146,0,0))
    for i in range(3):ball(body,'button',(0,-.295+.014*i,.204+.105*i),(.027,.021,.027),gold,N=16)
    ball(body,'neck',(0,0,.6),(.171,.162,.178),skin)
    ring(body,'collar',(0,0,.565),[(0,.224,.207),(.078,.19,.176)],light)
    for j in [-1,1]:
        k='L' if j>0 else 'R'
        a=D['arm'+k]=obj('arm'+k,body,(j*.333,0,.494))
        a.rotation_euler.y=-j*.20
        ball(a,'sleeve',(0,0,-.105),(.129,.145,.217),shirt)
        e=D['elbow'+k]=obj('elbow'+k,a,(0,0,-.269))
        ball(e,'lowerSleeve',(0,0,-.086),(.113,.122,.179),shirt)
        ball(e,'cuff',(0,0,-.195),(.116,.127,.064),light)
        f=D['hand'+k]=obj('hand'+k,e,(0,0,-.221))
        ball(f,'palm',(0,0,-.082),(.101,.105,.137),skin)
        ball(f,'thumb',(-j*.055,-.079,-.062),(.055,.059,.084),skin,(-.43,0,0))
    pivot=D['head']=obj('head',body,(0,0,.64))
    h=obj('face',pivot,(0,0,.494))
    if girl:
        ball(h,'veil',(0,.08,-.08),(.741,.656,.809),'704096',N=40)
        ring(h,'cape',(0,0,0),[(-.864,.41,.27),(-.79,.504,.356),(-.52,.635,.464),(-.25,.68,.514)],'8753B5')
        ball(h,'scarf',(0,-.071,-.538),(.62,.504,.253),'A87ADA')
        ball(h,'lining',(0,-.183,-.014),(.683,.563,.694),'D6A6F4',N=40)
        ball(h,'bonnet',(0,-.147,-.031),(.631,.56,.642),'573169',N=40)
    else:
        ball(h,'hair',(0,.079,.188),(.689,.575,.574),hair,N=36)
        for j in [-1,1]:
            ball(h,'ear',(j*.635,0,-.054),(.127,.099,.142),skin)
            ball(h,'innerEar',(j*.683,-.082,-.064),(.057,.019,.076),'CA6951')
            ball(h,'sideburn',(j*.579,-.041,.154),(.108,.17,.243),hair)
    a=obj('features',h,(0,-.305 if girl else 0,-.054 if girl else 0))
    if girl:a.scale=(.914,.98,.919)
    ball(a,'skin',(0,0,0),(.648,.567,.615),skin,N=48)
    ball(a,'chin',(0,-.047,-.146),(.608,.531,.446),skin,N=40)
    if dad:
        ball(a,'beard',(0,-.137,-.286),(.582,.479,.416),hair,N=40)
        for i in range(-3,4):
            ball(a,'curl',(i*.116,-.41+.015*i*i,-.52+.019*i*i),(.137,.145,.177),hair)
        ring(h,'tupi',(0,0,.395),[(0,.625,.554),(.05,.65,.574),(.23,.574,.52),(.301,.496,.434),(.338,.19,.17),(.34,.01,.01)],cream)
        ring(h,'weave',(0,0,.44),[(0,.652,.578),(.043,.641,.565)],'DEAD65')
        for i in range(-6,7):
            t=i*.23
            ball(h,'stitch',(.61*sin(t),-.558*cos(t),.554),(.027,.023,.041),'DEAD65',N=12)
    if name=='Ryan':
        for i in range(-3,4):
            t=i*.284
            ball(h,'lock',(.623*sin(t),-.458*cos(t),.415+.064*sin(4*t)),(.191,.153,.169+.041*cos(4*t)),hair,(.05,-.45,0))
        ball(h,'quiff',(-.106,-.217,.595),(.401,.298,.206),hair,(0,-.28,0))
        for i in [-1,1]:ball(h,'tuft',(.15*i,0,.671),(.083,.138,.214),hair,(.2,i*.69,0))
    if girl:
        for i in range(5):ball(h,'petal',(.48+.077*sin(i*1.257),-.494,-.46+.077*cos(i*1.257)),(.06,.038,.061),milk)
        ball(h,'brooch',(.48,-.542,-.46),(.058,.029,.058),gold)
    for j in [-1,1]:
        k='L' if j>0 else 'R'
        eye=D['eye'+k]=obj('eye'+k,a,(j*.238,-.529,-.039))
        eye.rotation_euler.z=j*.304
        ball(eye,'eyeWhite',(0,0,0),(.116,.048,.144),cream)
        gaze=D['look'+k]=obj('look'+k,eye,(0,-.036,0))
        ball(gaze,'iris',(0,0,0),(.092,.044,.122),'633224')
        ball(gaze,'pupil',(0,-.02,.012),(.079,.044,.103),ink)
        ball(gaze,'glint',(-.031,-.063,.064),(.031,.012,.033),'FFFFFF',N=16)
        ball(gaze,'spark',(.033,-.061,-.028),(.014,.009,.014),cream,N=12)
        brow=D['brow'+k]=obj('brow'+k,a,(j*.241,-.5,.164))
        line(brow,'brow',[(-.095,-.026*j,-.008),(0,-.015,.019),(.095,.04*j,-.016)],'69555A' if dad else hair,.025)
        ball(a,'cheek',(j*.389,-.461,-.194),(.096,.015,.046),'EB816A',(0,0,j*.63))
        if dad:
            hoop(a,'rim',j*.242,-.63,-.031,.193,.193,'493143',.018,.033*j)
            line(a,'temple',[(j*.428,-.595,0),(j*.606,-.31,.022),(j*.664,0,.035)],'493143',.017)
    if dad:
        line(a,'bridge',[(-.055,-.665,-.024),(0,-.678,.004),(.055,-.665,-.024)],coal,.015)
        for j in [-1,1]:ball(a,'moustache',(.113*j,-.602,-.211),(.154,.076,.063),'FFFAEC',(0,j*.22,0))
    ball(a,'nose',(0,-.576,-.136),(.101 if dad else .064,.064,.055),'CF7453' if dad else skin)
    mouth=D['mouth']=obj('mouth',a,(0,-.621 if dad else -.552,-.317 if dad else -.274))
    ball(mouth,'inside',(0,0,0),(.107,.023,.067),'5E2330')
    ball(mouth,'tongue',(0,-.02,-.03),(.072,.009,.027),'EF7978')
    ball(mouth,'teeth',(0,-.02,.035),(.084,.008,.022),cream)
    mouth.scale.z=.01
    smile=D['smile']=obj('smile',a,mouth.location)
    line(smile,'lips',[(-.11,.009,.022),(0,-.01,-.019),(.11,.009,.022)],'742C2D',.015)
    root.scale=(1,)*3 if not dad else (1.22,)*3
def kitten():
    group('CAST | Milo')
    D=cast['Milo']={}
    root=D['ROOT']=obj('Milo',None,(0,0,0))
    fur='F18A2B'
    for i in [-1,1]:
        for j in [-1,1]:
            k=('L' if i>0 else 'R')+('F' if j<0 else 'B')
            leg=D['leg'+k]=obj('leg'+k,root,(i*.148,j*.171,.249))
            ball(leg,'leg',(0,0,-.08),(.095,.094,.155),fur)
            ball(leg,'paw',(0,-.032,-.18),(.1,.123,.073),milk)
    body=D['body']=obj('body',root,(0,0,.3))
    ball(body,'fur',(0,.028,.054),(.274,.344,.31),fur)
    t=D['tail']=obj('tail',body,(0,.252,.014))
    line(t,'tail',[(0,0,0),(.24,.16,.11),(.391,.139,.32),(.434,.107,.49)],fur,.064)
    ball(t,'tip',(.434,.106,.497),(.07,.07,.116),cream)
    ball(body,'band',(0,-.145,.208),(.289,.251,.094),'178577')
    ball(body,'bell',(0,-.396,.161),(.062,.054,.062),gold)
    h=D['head']=obj('head',body,(0,-.191,.445))
    ball(h,'face',(0,0,0),(.416,.34,.334),fur,N=36)
    for j in [-1,1]:
        ear=obj('ear',h,(j*.245,0,.173));ear.rotation_euler.y=j*.283
        ring(ear,'outer',(0,0,0),[(0,.151,.123),(.266,.024,.029),(.278,.008,.01)],fur)
        ring(ear,'inner',(0,-.056,.024),[(0,.108,.076),(.201,.009,.013)],'E77965')
        ball(h,'patch',(j*.084,-.296,-.107),(.13,.056,.095),cream)
        k='L' if j>0 else 'R'
        e=D['eye'+k]=obj('eye'+k,h,(j*.166,-.307,.016))
        ball(e,'pupil',(0,0,0),(.061,.032,.085),ink)
        ball(e,'glint',(-.015,-.031,.033),(.018,.009,.018),cream)
        for q in [-1,1]:line(h,'whisker',[(j*.172,-.326,-.098),(j*.311,-.307,-.097+q*.042),(j*.464,-.279,-.11+q*.069)],coal,.005)
    for i in [-1,0,1]:ball(h,'stripe',(.094*i,-.255,.209),(.03,.018,.089),rust,(-.66,0,0))
    ball(h,'nose',(0,-.361,-.068),(.046,.025,.028),coal)
def actors():
    human('Ryan','C88054','098A87','6CD6BA','203748')
    human('Noor','DF9669','783C9D','DBABEF','443666')
    human('Dadu','B86D45','FFE1A3','BE7133','976342')
    kitten()
def scene():
    group('SET | Banyan courtyard')
    R=random.Random(58)
    green=['78B442','409458','A5C946','32866B']
    ball(None,'earth',(0,0,-.4),(25,25,.363),'AACC66',N=64)
    ball(None,'courtyard',(0,0,-.212),(6.5,4,.214),'F1C786',N=64)
    box(None,'sky',(0,13,4),(70,.3,25),'9CE5E7',0)
    for i in range(-6,7):
        ball(None,'hills',(i*2,9,R.uniform(-1,0)),(3,1,R.uniform(2.7,4.5)),'6BB99C')
        for j in range(3):ball(None,'cloud',(i*3+j*.59,11,4.4+sin(i*7)+.34*(j%2)),(1,.4,.57),cream)
    for i in range(85):
        x=R.uniform(-6,6);y=R.uniform(-3,3)
        if -2.15<x<2.15 and -1.1<y<1:continue
        ball(None,'fleck',(x,y,-.21*((x/6.5)**2+(y/4)**2)),(R.uniform(.045,.16),.048,.008),R.choice(['E4AB68','FFDF97']),N=12)
    for j in [-1,1]:
        home=obj('house'+str(j),None,(j*3.84,4,0));home.rotation_euler.z=-j*.195
        wall='FFAC60' if j==-1 else 'F47C54'
        box(home,'limewash',(0,0,1.53),(3.82,2.78,3.22),wall,.068)
        box(home,'foundation',(0,0,.126),(4.22,3.48,.31),'B76243')
        for k in [-1,1]:
            box(home,'post',(k*1.73,-1.61,1.467),(.142,.144,2.82),milk)
            for z in [.342,2.52]:box(home,'postBand',(k*1.73,-1.61,z),(.195,.201,.123),'27938B')
            box(home,'roof',(0,k*.866,3.215),(4.48,2.106,.155),'196A70',.052,(-k*.464,0,0))
            for i in range(-11,12):
                ball(home,'roofRib',(i*.194,k*.87,3.291),(.047,1.077,.068),'2E8B88',(-k*.464,0,0),N=12)
        for i in range(-10,11):ball(home,'fret',(i*.21,-1.78,2.711),(.116,.052,.122),milk,N=16)
        x=j*.88
        box(home,'jamb',(x,-1.44,1.289),(1.137,.121,2.234),milk)
        box(home,'door',(x,-1.516,1.25),(.931,.109,2.12),'126368')
        for i in range(-2,3):box(home,'panel',(x+i*.174,-1.574,1.24),(.145,.027,1.89),'128884',.009)
        ball(home,'knob',(x+.32,-1.644,1.31),(.065,.075,.067),gold)
        box(home,'window',(-x,-1.397,1.63),(1.095,.126,1.262),milk)
        for i in [-1,1]:
            box(home,'shutter',(-x+i*.603,-1.534,1.63),(.313,.121,1.253),'11757D')
            for k in [-1,1]:box(home,'glass',(-x+i*.205,-1.47,1.63+k*.262),(.363,.06,.478),'324A53')
    for i in range(-9,10):
        box(None,'fence',(i*.286,3.69,.46),(.223,.14,1.07+.066*cos(i)), 'F4CB83',.061)
    for z in [.2,.74]:box(None,'rail',(0,3.6,z),(5.7,.102,.107),'BC7543')
    # turquoise dome and slim minaret on the distant skyline
    for x,y,z,r in [(0,7.4,2.24,1.17),(1.42,7.44,3.23,.28)]:
        ring(None,'tower',(x,y,0),[(-.1,r,r),(z,r,r)],'FFE0A1')
        ring(None,'balcony',(x,y,z),[(-.13,1.08*r,1.08*r),(.012,r,r)],milk)
        ring(None,'dome',(x,y,z),[(a*r,d*r,d*r) for a,d in [(0,.82),(.13,.937),(.288,.97),(.57,.866),(.77,.664),(1,.284),(1.23,.015)]],'1FA49F')
        ball(None,'finial',(x,y,z+1.25*r),(.055,.055,.19),gold)
    for i in [-1,1]:
        for x,y,z in [(4.24,.38,3.49),(2.28,4.76,3.941),(5.65,1.46,4.4)]:
            line(None,'bark',[(x*i,y,0),((x+.166)*i,y,1.63),(x*i,y,z)],'945231',.224)
            for k in range(12):ball(None,'leaf',(x*i+R.uniform(-1,1),y+R.uniform(-.72,.72),z+R.uniform(-.41,.79)),(.86,.78,.866),R.choice(green))
    for i in range(52):
        x=R.uniform(-6,6);y=R.choice([R.uniform(.6,2.53),R.uniform(-3,-2.08)])
        if abs(x)<2.54:continue
        ball(None,'hedge',(x,y,.063),(.536,.449,R.uniform(.27,.577)),R.choice(green),N=16)
        for k in range(6):
            a=R.uniform(-.92,.92)
            ball(None,'blade',(x+.32*sin(a),y-.34,.267),(.071,.05,.28),R.choice(green),(0,a,0),N=12)
        for k in range(2):ball(None,'flower',(x+R.uniform(-.35,.35),y-.416,R.uniform(.263,.474)),(.066,.07,.066),R.choice([milk,'FF5D46',gold]),N=12)
    line(None,'twine',[(-5,2,4.42),(0,2,3.147),(5,2,4.42)],'895333',.012)
    for i in range(-9,10):
        x=i*.48;z=3.147+.051*x*x
        obj('bunting',None,(x,2,z),geo(['E65046','00A59B','FFC43F',milk][i%4],[(-.161,0,-.016*x),(0,0,-.27),(.161,0,.016*x)],[(0,1,2)],False))
    for x in [-2.87,2.87]:
        z=3.53
        line(None,'cord',[(x,2,z),(x,2,z-.227)],coal,.012)
        ball(None,'lantern',(x,2,z-.427),(.162,.162,.244),gold)
        for q in [-1,1]:ball(None,'cap',(x,2,z-.427+q*.212),(.124,.124,.047),rust)
    group('STAGE | Lighting')
    world=s.world=b.data.worlds.new('Honey daylight');world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.75,.86,1,1)
    world.node_tree.nodes['Background'].inputs[1].default_value=.81
    def light(v,power,size,color):
        d=b.data.lights.new('Softbox','AREA');o=obj('Softbox',None,v,d)
        o.rotation_euler=(Vector((0,0,1.1))-Vector(v)).to_track_quat('-Z','Y').to_euler()
        d.energy=power;d.shape='DISK';d.size=size;d.color=color
    light((-3,-4,6),540,4,(1,.846,.671));light((2,2,5),660,3,(1,.872,.621))
    s.render.engine='CYCLES';s.cycles.samples=20;s.cycles.use_denoising=False;s.cycles.max_bounces=3
    s.render.resolution_x=1920;s.render.resolution_y=1080;s.render.resolution_percentage=100
    s.render.fps=24;s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=-.34
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
def camera(pos,target,lens=54):
    d=b.data.cameras.new('Lens');cam=obj('Camera',None,pos,d)
    cam.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    d.lens=lens;d.clip_end=120;d.dof.use_dof=True;d.dof.focus_distance=(Vector(target)-Vector(pos)).length;d.dof.aperture_fstop=.37
    s.camera=cam
    return cam
def pose():
    for name,x,y,z in [('Ryan',-1.61,.12,.14),('Noor',-.19,.09,.095),('Dadu',1.39,.38,-.19),('Milo',.441,-.774,.08)]:
        o=cast[name]['ROOT'];o.location=(x,y,0);o.rotation_euler.z=z
    cast['Ryan']['armR'].rotation_euler=(.29,1.79,0)
    cast['Ryan']['elbowR'].rotation_euler=(.46,.52,0)
    cast['Noor']['head'].rotation_euler.y=.133
    cast['Dadu']['head'].rotation_euler.y=-.08
    cast['Milo']['head'].rotation_euler.y=-.146
    camera((0,-10.1,2.22),(0,0,1.46),55)
def props():
    group('PROPS | Lost and found')
    p=obj('Wallet',None,(0,0,0))
    box(p,'leather',(0,0,0),(.466,.132,.304),'B3232D',.061)
    box(p,'flap',(0,-.061,.055),(.467,.061,.174),'E34132',.029)
    ball(p,'snap',(0,-.096,-.012),(.041,.015,.041),gold)
    for i in range(-5,6):
        box(p,'seam',(i*.037,-.069,-.112),(.021,.009,.007),'FFBC70',.002)
    for j in [-1,1]:
        ball(p,'leaf',(j*.05,.066,0),(.04,.014,.071),'6CE6BD',(0,j*.64,0))
    k=obj('Kite',None,(0,0,0))
    corners=[(0,0,.438),(-.405,0,.08),(0,0,-.512),(.405,0,.08)]
    for i,c in enumerate(['139CAA',gold,'2CBFC2','FF6A39']):
        obj('fabric',k,(0,0,0),geo(c,[(0,-.072,.08),corners[i],corners[(i+1)%4]],[(0,1,2)],False))
    line(k,'spar',[(0,-.01,.43),(0,-.082,.08),(0,-.009,-.508)],milk,.011)
    line(k,'bow',[(-.405,-.007,.08),(0,-.084,.08),(.405,-.007,.08)],milk,.011)
    line(k,'ribbon',[(0,0,-.5),(.042,0,-.676),(-.096,0,-.88),(-.025,0,-1.05)],gold,.017)
    for z,x in [(-.68,.043),(-.88,-.095)]:
        for j in [-1,1]:ball(k,'tie',(x+.047*j,0,z),(.076,.016,.036),'DD3035',(0,-j*.39,0))
    return p,k
