"""Offline audio department. Original synthesis, voice tracking and bilingual subtitles."""
import json,math,wave,random,array,sys,subprocess,shutil
from pathlib import Path
from math import sin,exp,pi
RATE=24000
def wav(path,samples):
    data=array.array('h',(int(max(-.98,min(.98,a))*32767) for a in samples))
    if sys.byteorder!='little':data.byteswap()
    with wave.open(str(path),'wb') as w:
        w.setparams((1,2,RATE,0,'NONE',''));w.writeframes(data.tobytes())
def clock(t):
    m,ms=divmod(round(t*1000),1000);m,s=divmod(m,60);h,m=divmod(m,60)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'
def subtitles(ep,out):
    for j,lang in enumerate(('bn','en')):
        with (out/(lang+'.srt')).open('w',encoding='utf8') as f:
            for i,(a,b,n,*words) in enumerate(ep['lines'],1):
                f.write(f'{i}\n{clock(a)} --> {clock(b)}\n{words[j]}\n\n')
    (out/'Cue_sheet.txt').write_text(ep['title']+'\n\n'+'\n\n'.join(f'{i:03}.wav   {n}    {a:.2f}s — {b:.2f}s    ({b-a:.2f}s)\n{bn}\n{en}' for i,(a,b,n,bn,en) in enumerate(ep['lines'],1)),encoding='utf8')
def generate(ep,out,voices,music=True):
    out.mkdir(parents=True,exist_ok=True);voices.mkdir(parents=True,exist_ok=True)
    subtitles(ep,out)
    size=ep['seconds']*RATE
    bed=array.array('f',[0])*size
    fx=array.array('f',[0])*size
    dub=array.array('f',[0])*size
    def note(dst,start,freq,gain,length=.67,kind='bell'):
        base=round(start*RATE);rng=random.Random(base)
        smooth=0
        for i in range(min(round(length*RATE),size-base)):
            t=i/RATE;u=t/length;phase=2*pi*freq*t
            if kind=='meow':
                phase=2*pi*(freq*t+68*t*t-120*t*t*t)+.45*sin(t*35)
                a=(sin(phase)+.29*sin(2*phase)+.18*sin(3*phase))*sin(pi*u)**1.4
            elif kind=='wind':
                smooth=.96*smooth+.04*rng.uniform(-1,1)
                a=smooth*sin(pi*u)
            elif kind=='wood':
                a=(sin(phase)+.24*sin(phase*2.01)+.15*sin(phase*3))*exp(-4.6*u)
            else:a=(sin(phase)+.23*sin(phase*3.01)*exp(-5*u)+.12*sin(phase*4.02))*exp(-5*u)
            dst[base+i]+=gain*a*min(1,t*180,(1-u)*25)
    # A six-bar answering phrase in D major, composed for this pilot.
    if music:
        tune=[[74,78,81,0,78,76],[71,74,78,0,73,0],[69,74,76,78,0,74],[71,0,69,0,0,0],
              [74,76,78,81,83,0],[81,0,78,76,74,0]]
        hz=lambda m:440*2**((m-69)/12)
        for bar in range((ep['seconds']+2)//3):
            root=[50,47,43,45,47,50][bar%6]
            for beat in [0,1.5]:
                note(bed,3*bar+beat,hz(root),.076,1.41,'wood')
                note(bed,3*bar+beat+.24,hz(root+7),.044,1,'wood')
            for j,m in enumerate(tune[bar%6]):
                if m:note(bed,bar*3+j*.5,hz(m),.060 if j==0 else .047,.84)
    for t,kind in ep.get('sounds',[]):
        if kind=='meow':note(fx,t,521,.125,.59,kind)
        elif kind=='whoosh':note(fx,t,0,.64,1.44,'wind')
        elif kind=='chime':
            for j,m in enumerate([659,880,1108]):note(fx,t+j*.091,m,.125,.84)
        elif kind=='pluck':note(fx,t,392,.11,.36,'wood')
    energy={}
    for i,(a,b,n,bn,en) in enumerate(ep['lines'],1):
        path=voices/f'{i:03}.wav'
        if not path.exists():continue
        with wave.open(str(path),'rb') as w:
            if w.getsampwidth()!=2 or w.getnchannels()!=1 or w.getframerate()!=RATE:
                raise ValueError(f'{path} needs 24 kHz mono PCM 16-bit WAV. Use record.html or convert with ffmpeg.')
            audio=array.array('h',w.readframes(w.getnframes()))
        if sys.byteorder!='little':audio.byteswap()
        if len(audio)>round((b-a)*RATE)+1:raise ValueError(f'{path} exceeds {b-a:.2f} seconds. Retake or edit timing.')
        peak=max([abs(m) for m in audio] or [0])
        if peak<40:raise ValueError(f'{path} seems silent')
        gain=min(10,19600/peak)/32768
        for j,m in enumerate(audio):dub[round(a*RATE)+j]+=gain*m
        energy[str(i)]=[]
        for u in range(0,round((b-a)*RATE)+2000,2000):
            rms=math.sqrt(sum((m*gain)**2 for m in audio[max(0,u-960):u+960])/1920)
            energy[str(i)].append(min(1,max(0,(rms-.007)*8)**.7))
    (out/'energy.json').write_text(json.dumps(energy))
    wav(out/'Score.wav',bed);wav(out/'Effects.wav',fx);wav(out/'Dialogue.wav',dub)
    wav(out/'Mix.wav',((m*(.53 if energy else 1)+e+v)*min(1,(size-i)/18000) for i,(m,e,v) in enumerate(zip(bed,fx,dub))))
    print('Recorded dialogue:',len(energy),'of',len(ep['lines']),flush=True)
