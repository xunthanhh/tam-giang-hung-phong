"""World-space residents and stalls. Ambient figures occupy separate depth lanes."""
import math
import cv2
import numpy as np
import pygame

SHEETS = {
    'villagers': ('porter','fisher','patrol','vendor'),
    'animals': ('buffalo','hen','duck','dog'),
}
STALLS = ('fish_booth','veg_booth','rice_booth','pottery','fish_trays','veg_trays','cart','cage')

def load_residents(directory):
    sprites={}
    for sheet in (*SHEETS,'market','quest_items'):
        if sheet=='quest_items':
            keys=('herbs','mortar','fish_pass','half_tally','order','shackles','dispatch','river_map')
        elif sheet=='market':
            keys=STALLS
        else:
            keys=tuple(f'{kind}{i}' for kind in SHEETS[sheet] for i in (0,1))
        raw=cv2.imread(str(directory/(sheet+'.png')))
        rgb=cv2.cvtColor(raw,cv2.COLOR_BGR2RGB)
        r,g,b=np.moveaxis(rgb.astype(np.int16),-1,0)
        excess=g-np.maximum(r,b)
        alpha=np.clip((85-excess)*4,0,255).astype(np.uint8)
        rgb[:,:,1]=np.minimum(g,np.maximum(r,b)+12)
        pixels=np.dstack((rgb,alpha))
        h,w=alpha.shape
        for i,key in enumerate(keys):
            row,col=divmod(i,4)
            cell=pixels[row*h//2:(row+1)*h//2,col*w//4:(col+1)*w//4].copy()
            sprite=pygame.image.frombuffer(cell.tobytes(),(cell.shape[1],cell.shape[0]),'RGBA')
            sprites[key]=sprite.subsurface(sprite.get_bounding_rect(min_alpha=40)).copy()
    return sprites

# World position, patrol radius, time between turns, height and depth relative to the player's feet.
RESIDENTS={
    5: [('dog',1780,102,5,51,15)],
    9: [('porter',780,60,14,150,-58)],
    6: [('duck',390,85,7,32,-46),('duck',425,81,7,27,-44),
        ('hen',740,47,6,35,16),('vendor',1040,0,6,132,-53),
        ('porter',1370,250,10,143,-23),('fisher',1615,0,6,140,-30),
        ('dog',1870,135,6,52,18),('vendor',2210,26,7,134,-63),
        ('porter',2520,180,10,138,-27),('hen',2840,72,7,32,14),
        ('fisher',3240,31,7,130,-51),('duck',3790,95,9,32,-47)],
    10:[('duck',470,90,8,36,-25),('duck',510,85,8,30,-24),('fisher',2190,40,8,165,12)],
    7: [('patrol',480,175,8,135,-65),('patrol',550,175,8,135,-66),('dog',1860,110,6,49,-36)],
    3: [('fisher',1620,33,7,171,18)],
}
MARKET=[('veg_booth',958,212,-66),('veg_trays',1160,52,-39),
        ('fish_booth',1515,222,-65),('fish_trays',1710,45,-32),
        ('rice_booth',2090,224,-72),('cart',2350,98,-38),
        ('pottery',2750,183,-61),('cage',2920,67,-30)]

def draw_residents(view,game,stage,floor,tint,front=False):
    visible=[]
    # Market stalls already belong to the continuous painting. Overlaying the
    # old booth cutouts duplicated roofs, tables and their ground shadows.
    for i,(kind,center,radius,period,h,d) in enumerate(RESIDENTS.get(stage,())):
        if stage==6 and kind in ('vendor','porter','fisher'):
            continue
        if (d>0)!=front or abs(center-game.camera-640)>1150+radius:
            continue
        phase=game.elapsed*math.pi/period+(0 if kind=='patrol' else i*.74)
        x=center+radius*math.sin(phase)
        speed=math.cos(phase)
        facing=(1 if speed>=0 else -1) if radius else -1
        stride=abs(x-center)/(14 if h>90 else 7)
        frame=int(stride)%2 if radius and kind!='hen' else int(game.time*(1.1 if kind=='hen' else .7)+i)%2
        bob=abs(math.sin(math.pi*stride))*1.8*abs(speed) if radius else math.sin(game.time*2+i)*.65
        pose=kind+str(frame)
        if stage in (5,6,9) and kind in ('porter','buffalo','dog'):
            pose=f'road_{kind}0_walk_{int(x/(4 if kind=="dog" else 6)+i*3)%12}'
        visible.append((d,pose,x,h,facing,bob))
    for depth,key,wx,height,facing,bob in sorted(visible):
        view.actor(key,view.project_x(wx,game.camera),floor+depth-bob,height,facing,tint)
    if stage==6 and not front:
        for i,p in enumerate(game.market_people):
            wx=p['x']
            if not game.camera-300<wx<game.camera+1600:continue
            role=p['role']; moving=abs(p['speed'])>5
            feet=view.market_foot(game,wx,floor)+p['depth']
            if role=='rider':
                pose=f'mount_hai_{int(p["stride"]/16)%12}' if moving else 'mount_hai_0'
                height=220
            elif role in ('hai','lam'):
                pose=f'veteran_{role}_walk_{int(p["stride"]/11)%12}' if moving else f'veteran_sneak_{role}_0'
                height=160
            elif role=='porter':
                pose=f'road_porter0_walk_{int(p["stride"]/7)%12}' if moving else 'porter0'
                height=143
            else:
                pose=role+'0';height=136
            view.actor(pose,view.project_x(wx,game.camera),feet,height,p['facing'],tint)
