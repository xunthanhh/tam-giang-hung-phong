"""Render three looping original pentatonic cues for the campaign."""
from pathlib import Path
import wave
import numpy as np

RATE = 32000
OUT = Path(__file__).resolve().parents[1] / 'assets' / 'audio'
SCALE = (0, 3, 5, 7, 10)
PHRASES = ((0,2,3,4),(5,4,3,2),(1,2,4,3),(2,1,0,-1),
           (2,3,5,6),(7,6,5,3),(4,3,1,2),(3,1,0,0))

def pitch(degree):
    octave, note = divmod(degree,5)
    return 293.665 * 2**(octave+SCALE[note]/12)

def render(name,bpm,variant):
    beat = 60/bpm
    length = round(32*beat*RATE)
    mix = np.zeros(length)
    rng = np.random.default_rng(83)
    def place(start, sig, level):
        ix = (round(start*beat*RATE)+np.arange(len(sig)))%length
        mix[ix] += sig*level
    def voice(start,degree,beats,flute,amp):
        t=np.arange(round(beats*beat*RATE))/RATE
        f=pitch(degree)
        bend=1-.025*np.exp(-t*24)+.003*np.sin(2*np.pi*5*t)*np.minimum(t*4,1)
        phase=np.cumsum(2*np.pi*f*bend/RATE)
        if flute:
            env=np.minimum(1,t/.075)*np.minimum(1,(t[-1]-t)/.12)
            sig=(np.sin(phase)+.17*np.sin(2*phase)+.08*np.sin(3*phase))*env
            sig+=rng.normal(0,.024,len(t))*env*np.exp(-t*3)
        else:
            sig=sum(np.sin(k*phase)*np.exp(-t*(2+k*.85))/k for k in range(1,7))
            sig*=np.minimum(t*220,1)*np.minimum((t[-1]-t)*22,1)
        place(start,sig,amp)
    for bar,phrase in enumerate(PHRASES):
        root=(0,-2,-3,-1,0,-2,-1,0)[bar]
        for offset,duration,degree in zip((0,1.5,2.25,3),(1.35,.65,.65,.87),phrase):
            voice(bar*4+offset,degree+(1 if variant==2 else 0),duration,True,.26)
        for j,note in enumerate((root-5,root-2,root,root+2)):
            voice(bar*4+j+(.5 if j%2 else 0),note,2.1,False,.30 if j==0 else .19)
        for at in ((0,1.5,2,3.5) if variant==2 else (0,2.5) if variant==0 else (0,)):
            t=np.arange(round(.42*RATE))/RATE
            bass=np.sin(2*np.pi*(66*t+.9*(1-np.exp(-t*28))))*np.exp(-t*10)
            place(bar*4+at,bass,.28 if variant==2 else .15)
        if variant!=1:
            for at in (1,3):
                t=np.arange(round(.08*RATE))/RATE
                place(bar*4+at,np.sin(2*np.pi*1180*t)*np.exp(-t*84),.10)
    stereo=np.column_stack((mix+.12*np.roll(mix,round(.13*RATE)),
                            mix+.15*np.roll(mix,round(.19*RATE))))
    stereo*=.83/np.max(np.abs(stereo))
    with wave.open(str(OUT/(name+'.wav')),'wb') as f:
        f.setparams((2,2,RATE,0,'NONE','not compressed'))
        f.writeframes((32767*stereo).astype('<i2').tobytes())

if __name__=='__main__':
    render('qua_deo',98,0)
    render('ben_nuoc',76,1)
    render('trong_tran',122,2)

