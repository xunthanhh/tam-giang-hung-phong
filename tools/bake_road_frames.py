"""Bake small cyclic deformations from the campaign's original transparent sprites."""
from pathlib import Path
import math
import sys
import cv2
import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from game.campaign_residents import load_residents

directory=ROOT/'assets'/'sprites'
actors=load_residents(directory)
for name in ('bandit','bandit_attack','hai_nganh','dang_ho'):
    actors[name]=pygame.image.load(directory/(name+'.png'))

def bake(name, action):
    source=actors[name]
    scale=min(1,180/source.get_height())
    source=pygame.transform.smoothscale(source,(round(source.get_width()*scale),round(source.get_height()*scale)))
    w,h=source.get_size()
    rgba=np.frombuffer(pygame.image.tobytes(source,'RGBA'),np.uint8).reshape(h,w,4).copy()
    # Transparent RGB in the legacy cutouts still contains the original key colour.
    rgba[rgba[:,:,3]==0,:3]=0
    y,x=np.indices((h,w),dtype=np.float32)
    foot=np.clip((y/h-.53)/.43,0,1)
    side=np.tanh((x/w-.54)*7)
    upper=np.clip(1-y/(h*.78),0,1)
    frames=[]
    for i in range(12):
        phase=i*math.tau/12
        swing=math.sin(phase)
        if action=='walk':
            dx=h*.085*foot*side*swing+h*.018*upper*swing
            dy=-h*.052*foot*np.maximum(0,side*math.cos(phase))-h*.013*(1-foot)*abs(swing)
        elif action=='cut':
            load=i/11
            dx=h*upper*(.055*math.sin(load*math.pi)-.095*load)
            dy=h*upper*(.075*load-.035*math.sin(load*math.pi))
        else:
            dx=h*.012*upper*swing
            dy=h*.011*upper*math.cos(phase)
        frame=cv2.remap(rgba,x-dx,y-dy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
        frames.append(frame)
    sheet=np.concatenate(frames,axis=1)
    cv2.imwrite(str(directory/f'road_{name}_{action}.png'),cv2.cvtColor(sheet,cv2.COLOR_RGBA2BGRA))

for key,action in [('bandit','walk'),('bandit','idle'),('bandit_attack','cut'),('hai_nganh','idle'),('dang_ho','idle'),
                   ('buffalo0','walk'),('dog0','walk'),('porter0','walk')]:
    bake(key,action)

# The cart faces left in the painting. Rotate the spokes inside the original rim.
cart=actors['cart'].subsurface((0,94,433,302))
cart=pygame.transform.smoothscale(cart,(216,151))
rgba=np.frombuffer(pygame.image.tobytes(cart,'RGBA'),np.uint8).reshape(151,216,4).copy()
y,x=np.indices(rgba.shape[:2],dtype=np.float32)
u,v=(x-178)/31,(y-109)/37
inside=u*u+v*v<1
frames=[]
for i in range(12):
    angle=i*math.tau/96  # eight matching spokes
    sx=178+31*(u*math.cos(angle)-v*math.sin(angle))
    sy=109+37*(u*math.sin(angle)+v*math.cos(angle))
    rotated=cv2.remap(rgba,sx,sy,cv2.INTER_LINEAR)
    frames.append(np.where(inside[:,:,None],rotated,rgba))
cv2.imwrite(str(directory/'road_cart_roll.png'),cv2.cvtColor(np.concatenate(frames,axis=1),cv2.COLOR_RGBA2BGRA))
