"""Render the 2D game trailer 'Đèn cuối canh ba' with close-range choreography."""

import argparse
import math
import os
from pathlib import Path
import sys
import wave

import cv2
import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from game.env_fx import make_cloud, make_fog
from game.melee_art import atlas
from tools.trailer_audio import SR, _dan_tranh_note, _drum, _gong, _load_wav_mono, _mix, _slash, _thunder, _wood_break


MEDIA = ROOT / 'assets' / 'trailer_melee'
W, H, FPS = 1280, 720, 30
BAR = 49
GOLD = (246, 210, 155)
IVORY = (248, 237, 219)

# Shot length is in frames. Camera x and y identify the centre of the crop.
EDIT = [
    ('road',      147, 'map_5', 'mist',  (636,370,1.00), (647,389,1.065)),
    ('cart',       95, 'cart',  'ash',   (628,348,1.02), (659,371,1.14)),
    ('ambush',    204, 'map_1', 'fire',  (683,376,1.07), (629,384,1.16)),
    ('ashes',     106, 'map_2', 'ash',   (615,388,1.12), (618,382,1.035)),
    ('patrol',    115, 'map_2', 'ash',   (615,428,1.30), (657,430,1.35)),
    ('hamlet',    109, 'map_6', 'water', (639,360,1.00), (628,383,1.04)),
    ('ferry',     161, 'map_3', 'water', (644,375,1.04), (652,405,1.17)),
    ('lantern',    60, 'lamp',  'drip',  (642,359,1.04), (664,365,1.125)),
    ('hold',      135, 'hold',  'hold',  (629,377,1.06), (644,399,1.145)),
    ('order',     125, 'map_7', 'oil',   (645,389,1.15), (658,416,1.26)),
    ('board',     114, 'map_4', 'storm', (624,375,1.04), (644,401,1.095)),
    ('duel',      238, 'map_4', 'storm', (646,404,1.14), (662,424,1.25)),
    ('resolve',   113, 'face',  'drip',  (646,361,1.02), (636,362,1.085)),
    ('title',     155, 'map_3', 'water', (629,365,1.02), (642,375,1.065)),
]

VOICE = {
    'road':      (.96, 3.35, 'Đặng Hổ bảo trong xe có thóc. Ta đã tin ông ấy.', 'NamMinh', '+6%', '-8Hz'),
    'cart':      (.22, 2.70, 'Thóc đâu? Sao lại có mật lệnh trong xe?', 'NamMinh', '+9%', '-7Hz'),
    'ambush':    (2.73, 3.80, 'Bách! Đi tìm Bà Tư Sương. Đừng quay lại!', 'NamMinh', '+4%', '-19Hz'),
    'ashes':     (.39, 2.73, 'Anh Bách… họ bắt được ông ấy rồi.', 'NamMinh', '+4%', '+9Hz'),
    'ferry':     (1.28, 5.05, 'Theo đèn của ta. Muốn cứu Đặng Hổ, phải lên thuyền trước canh ba.', 'NamMinh', '+14%', '+17Hz'),
    'hold':      (.76, 3.37, 'Người đã đi rồi. Ai dám đổi lệnh áp giải?', 'NamMinh', '+3%', '-8Hz'),
    'order':     (.71, 2.89, 'Đợi chúng lên thuyền. Rồi khép cửa phá.', 'NamMinh', '+5%', '-18Hz'),
    'resolve':   (.48, 2.80, 'Ta đã bỏ ông ấy lại một lần.', 'NamMinh', '-6%', '-8Hz'),
}

# Individual contacts mark visible blade clashes, timing recoil, particles and sound.
CONTACTS = {'ambush': (2.03, 4.62), 'patrol': (2.04,), 'duel': (1.72, 3.65, 5.91)}
START = {}
count = 0
for name, frames, *_ in EDIT:
    START[name] = count/FPS
    count += frames
TOTAL = count/FPS


def ease(value):
    f = min(1., max(0., value))
    return f*f*(3-2*f)


def sample(t, keys):
    """Interpolate stage marks through an authored movement track."""
    for (first, a), (last, b) in zip(keys, keys[1:]):
        if t <= last:
            return a+(b-a)*ease((t-first)/(last-first))
    return keys[-1][1]


def hero_run(t):
    return 'bac_run_a' if int(t*9) % 2 == 0 else 'bac_run_b'


def actors(name, t):
    # pose, ground x/y, size at original 720p, direction, lean in degrees, altitude
    if name == 'road':
        return [(hero_run(t) if t < 2.5 else 'bac_ready', sample(t, [(0,150),(2.5,495)]), 571, 145, 1, 0, 0),
                ('hai_run' if t < 2.9 else 'hai_nganh', sample(t, [(0,20),(2.9,372)]), 580, 136, 1, 0, 0)]
    if name == 'ambush':
        bac = hero_run(t) if t < 1.36 else 'bac_wind' if t < 1.95 else 'bac_strike' if t < 2.30 else 'bac_guard' if t < 2.72 else 'bac_ready'
        if t > 4.95:
            bac = hero_run(t)
        x = sample(t, [(0,220),(1.32,461),(2.08,525),(2.84,479),(4.95,470),(6.8,88)])
        guard = 'bandit_attack' if 1.66 < t < 2.12 else 'bandit'
        ex = sample(t, [(0,930),(1.8,663),(2.08,655),(2.49,737),(6.8,789)])
        dx = sample(t, [(0,298),(3.18,415),(4.32,580),(4.62,631),(5.02,650)])
        return [(bac, x, 565, 207, 1 if t < 4.95 else -1, 0, 3*math.sin(t*51) if 'run' in bac else 0),
                (guard, ex, 565, 193, -1, 7*math.exp(-10*max(0,t-2.1)) if t >= 2.1 else 0, 0),
                ('dang_ho_attack' if 4.30 < t < 4.91 else 'dang_ho', dx, 583, 229, 1, -8 if 4.38 < t < 4.91 else 0, 0),
                ('tank_attack' if 4.19 < t < 4.64 else 'tank', sample(t, [(0,1110),(3.63,917),(4.62,790),(5.10,854)]), 582, 218, -1, 0, 0)]
    if name == 'ashes':
        return [('bac_crouch', 469, 566, 173, 1, 0, 0), ('hai_nganh', 621, 565, 171, -1, 0, 0)]
    if name == 'patrol':
        hai = 'hai_run' if t < 1.66 else 'hai_strike' if t < 2.35 else 'hai_nganh'
        return [(hai, sample(t,[(0,334),(1.6,535),(2.04,632),(2.44,610)]), 565, 200, 1, 0, 0),
                ('bandit_attack' if 1.59 < t < 2.09 else 'bandit', sample(t,[(0,1015),(1.85,757),(2.04,752),(2.66,893)]), 568, 199, -1, 0, 0),
                ('bac_guard', 355, 587, 192, 1, 0, 0)]
    if name == 'hamlet':
        return [(hero_run(t), 303+t*113, 570, 138, 1, 0, 3*math.sin(t*49)),
                ('hai_run', 211+t*113, 577, 133, 1, -4*math.sin(t*26), 3*math.sin(t*49+2))]
    if name == 'ferry':
        return [('tu_offer' if t > 2.27 else 'tu_wait', 734, 566, 173, -1, 1.6*math.sin(t*2.5), 0),
                ('bac_ready', sample(t,[(0,381),(1.6,564)]), 572, 197, 1, 0, 0)]
    if name == 'hold':
        return [('bac_crouch', sample(t,[(0,510),(1.1,616)]), 580, 196, 1, 2*math.sin(t*3), 0),
                ('hai_nganh', 809, 565, 176, -1, 0, 0)]
    if name == 'order':
        return [('khoa_order', 679, 540, 201, -1, 1.2*math.sin(t*2.8), 0), ('captain_ready', 826, 557, 168, -1, 0, 0)]
    if name == 'board':
        jump = ease((t-.80)/1.48)
        pose = 'bac_jump' if .80 < t < 2.28 else hero_run(t) if t < .8 else 'bac_crouch'
        return [(pose, sample(t,[(0,143),(.8,315),(2.28,528),(2.73,578)]), 568, 203, 1, -7*math.sin(math.pi*jump), 155*math.sin(math.pi*jump)),
                ('captain_ready', 874, 558, 232, -1, 0, 0)]
    if name == 'duel':
        hx = sample(t,[(0,471),(1.72,548),(2.35,441),(3.65,559),(4.35,518),(5.91,581),(6.55,554)])
        ex = sample(t,[(0,850),(1.72,707),(2.35,803),(3.65,717),(4.45,740),(5.91,711),(6.55,771)])
        hp = 'bac_ready'
        cp = 'captain_ready'
        for start, pose, enemy in [(1.02,'bac_guard','captain_wind'),(1.55,'bac_guard','captain_strike'),
                                  (1.97,'bac_crouch','captain_strike'),(2.49,'bac_ready','captain_ready'),
                                  (3.06,'bac_wind','captain_wind'),(3.53,'bac_strike','captain_strike'),
                                  (3.99,'bac_ready','captain_ready'),(4.77,'bac_wind','captain_wind'),
                                  (5.70,'bac_strike','captain_strike'),(6.07,'bac_guard','captain_ready'),
                                  (6.67,'bac_ready','captain_ready')]:
            if t >= start:
                hp,cp = pose,enemy
        return [(hp,hx,574,222,1,-9 if hp=='bac_strike' else 0,0), (cp,ex,573,240,-1,8 if cp=='captain_strike' else 0,0)]
    return []


def extract_tiles(path):
    sheet = cv2.imread(str(path),cv2.IMREAD_COLOR)
    if sheet is None:
        raise FileNotFoundError(path)
    h,w = sheet.shape[:2]
    return [sheet[int(r*h/2)+2:int((r+1)*h/2)-2, int(c*w/2)+2:int((c+1)*w/2)-2].copy()
            for r in range(2) for c in range(2)]


def tint_value(kind, t):
    if kind == 'storm':
        blue = 14*math.sin(t*2)
        return (181+int(blue),206+int(blue),237)
    if kind == 'fire':
        flicker = int(11*math.sin(t*12)+7*math.sin(t*21))
        return (255,193+flicker,155+flicker)
    return {'ash':(203,202,201), 'water':(200,204,228), 'hold':(234,202,156),
            'oil':(245,218,181)}.get(kind,(247,238,214))


class Trailer:
    def __init__(self):
        pygame.font.init()
        self.stage = pygame.Surface((W,H))
        self.frame_out = pygame.Surface((W,H))
        self.fx = pygame.Surface((W,H),pygame.SRCALPHA)
        self.cover = pygame.Surface((W,H))
        self.maps = {f'map_{i}': self.resize(cv2.imread(str(ROOT/'assets'/'bg'/f'map_{i}.png')))
                     for i in (1,2,3,4,5,6,7)}
        self.maps.update(zip(('cart','hold','lamp','face'),map(self.resize,extract_tiles(MEDIA/'inserts.png')),strict=True))
        self.sprites = {key: pygame.image.load(ROOT/'assets'/'sprites'/f'{key}.png') for key in
                        ('hai_nganh','bandit','bandit_attack','dang_ho','dang_ho_attack','tank','tank_attack')}
        self.sprites.update(atlas(MEDIA/'bac.png',('bac_ready','bac_run_a','bac_run_b','bac_crouch','bac_wind','bac_strike','bac_guard','bac_jump')))
        self.sprites.update(atlas(MEDIA/'cast.png',('hai_run','hai_strike','tu_wait','tu_offer','captain_ready','captain_wind','captain_strike','khoa_order')))
        self.native_left = {'bandit','bandit_attack','tank','tank_attack','captain_ready','captain_wind'}
        self.sizes = {}
        self.particles = np.random.default_rng(121).random((380,5))
        self.xx,self.yy = np.meshgrid(np.arange(W,dtype=np.float32),np.arange(H,dtype=np.float32))
        x,y = self.xx/W,self.yy/H
        self.water_masks = {
            'map_3': np.clip((y-.46)*15,0,1)*np.clip((.73-y)*18,0,1)*np.clip((.71-x)*7,0,1),
            'map_6': np.clip((y-.42)*12,0,1)*np.clip((.70-y)*18,0,1)*np.clip((x-.36)*9,0,1),
            'map_4': np.clip((y-.22)*9,0,1)*np.clip((.64-y)*9,0,1)*np.clip((abs(x-.71)-.11)*9,0,1),
        }
        self.smoke = make_cloud(470,220,(133,139,145),77,91)
        self.mist = make_fog(580,120,(181,185,198),.69,58,71)
        self.shadow = pygame.Surface((172,42),pygame.SRCALPHA)
        self.radial(self.shadow,(8,11,15),144)
        self.glows = {}
        for name,rgb,size in [('fire',(255,128,47),(610,356)),('lamp',(255,183,84),(306,325)),('blue',(123,165,232),(560,340))]:
            shape = pygame.Surface(size,pygame.SRCALPHA)
            self.radial(shape,rgb,131)
            self.glows[name] = shape
        self.vignette = pygame.Surface((W,H),pygame.SRCALPHA)
        alphas = pygame.surfarray.pixels_alpha(self.vignette)
        alphas[:] = np.clip(((2*x-1)**2*.77+(2*y-1)**2*.70-.36)*78,0,126).T.astype(np.uint8)
        del alphas
        fonts = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        self.title = pygame.font.Font(fonts/'palab.ttf',77)
        self.chapter = pygame.font.Font(fonts/'pala.ttf',33)
        self.caption = pygame.font.Font(fonts/'segoeui.ttf',25)
        self.small = pygame.font.Font(fonts/'pala.ttf',22)
        self.labels = {}

    @staticmethod
    def resize(image):
        return cv2.resize(image,(W,H),interpolation=cv2.INTER_CUBIC)

    @staticmethod
    def radial(surface, rgb, opacity):
        surface.fill((*rgb,0))
        x = np.linspace(-1,1,surface.get_width())[:,None]
        y = np.linspace(-1,1,surface.get_height())[None,:]
        alpha = pygame.surfarray.pixels_alpha(surface)
        alpha[:] = (np.maximum(0,1-x*x-y*y)**2*opacity).astype(np.uint8)
        del alpha

    def backdrop(self, key, t):
        source = self.maps[key]
        mask = self.water_masks.get(key)
        if mask is not None:
            scatter = np.sin(self.yy*.105+t*3.1)*2.8 + np.sin(self.yy*.039-t*2.0)*4.5
            lift = np.sin(self.xx*.016+t*2.77-self.yy*.031) * (9.5 if key=='map_4' else 2.1)
            source = cv2.remap(source,self.xx+scatter*mask,self.yy+lift*mask,cv2.INTER_LINEAR,
                               borderMode=cv2.BORDER_REPLICATE)
        rgb = cv2.cvtColor(source,cv2.COLOR_BGR2RGB)
        self.stage.blit(pygame.image.frombuffer(rgb,(W,H),'RGB'),(0,0))

    def light(self, key, x, y, alpha):
        lit = self.glows[key]
        lit.set_alpha(max(0,min(255,int(alpha))))
        self.stage.blit(lit,lit.get_rect(center=(x,y)))

    def atmosphere(self, name, kind, t, front=False):
        self.fx.fill((0,0,0,0))
        if not front:
            if kind in ('mist','ash','fire','water','hold'):
                cloth = self.smoke if kind in ('fire','ash') else self.mist
                for i in range(4):
                    y = {'fire':244,'ash':320,'hold':442}.get(kind,339)+i*28+25*math.sin(t*.83+i)
                    self.fx.blit(cloth,((i*419+t*(19+i*7))%(W+560)-560,y))
            if kind == 'fire':
                self.light('fire',780,319,136+48*math.sin(t*9)+18*math.sin(t*15))
                self.light('fire',436,465,75+20*math.sin(t*6))
            if kind in ('hold','oil','water'):
                x = 746 if kind=='water' else 666
                self.light('lamp',x,376,106+31*math.sin(t*10)+22*math.sin(t*18))
            if kind == 'storm':
                strike = max(0,1-abs(t-1.17)*12)+max(0,1-abs(t-5.74)*11)
                self.light('blue',707,229,125+117*min(1,strike))
                if strike > .01:
                    self.fx.fill((148,178,217,int(67*min(1,strike))))
        active = self.particles[260:] if front else self.particles[:260]
        if kind in ('storm','drip'):
            rain = active if kind=='storm' else active[::3]
            for a,b,c,d,e in rain:
                depth = (.95+c*.9) if front else (.56+c*.4)
                x = (a*(W+180)-t*(360+d*430)*depth)%(W+180)-80
                y = (b*H+t*(475+180*d)*depth)%H
                tail = (12+24*e)*depth
                pygame.draw.aaline(self.fx,(163,197,224,int(35+50*depth)),(x,y),(x-17*depth,y+tail))
            if front and kind == 'storm':
                for a,b,c,d,e in active[::3]:
                    age = (t*(1.2+d*.8)+a*17)%1
                    y = 482+b*181
                    x = c*W
                    rw = (3+13*age)*(y-385)/229
                    pygame.draw.ellipse(self.fx,(156,191,211,int(74*(1-age))),
                                        (x-rw,y-rw*.25,rw*2,max(2,rw*.50)),1)
            if not front and kind == 'storm':
                for a,b,c,d,e in active[::4]:
                    age = (t*.96+a*21)%1
                    x = (a*(W+100)+age*(108+b*90))%(W+100)-50
                    y = 269+140*b-age*(76+67*c)+185*age*age
                    if y < 451 and (x<495 or x>1010):
                        opacity = int(106*math.sin(math.pi*age)*(1-d*.6))
                        pygame.draw.circle(self.fx,(189,215,231,opacity),(x,y),1+int(e>.83))
        elif kind in ('ash','fire','hold'):
            for a,b,c,d,e in active[::2 if kind=='fire' else 4]:
                x = (a*W+t*(34+88*d)+33*math.sin(t*1.3+b*8))%W
                y = 255+(b*474-t*(31+91*c))%481
                level = max(0,.5+.5*math.sin(a*69+t*4))
                color = (255,125+int(d*99),68,int(130*level)) if kind=='fire' else (209,193,174,int(79*level))
                pygame.draw.circle(self.fx,color,(x,y),1+int(front and e>.71))
        elif kind == 'water' and name != 'title':
            for a,b,c,d,e in active[::4]:
                x = (a*W+t*(14+33*d))%W
                y = 334+b*153
                if self.water_masks['map_6' if name=='hamlet' else 'map_3'][int(y),int(x)]>.25:
                    pygame.draw.aaline(self.fx,(234,165,125,int(27+64*c)),(x,y),(x+4+18*c,y))
        self.stage.blit(self.fx,(0,0))

    def draw_actor(self, state, kind, t):
        pose,x,y,height,facing,angle,altitude = state
        key = pose,height,facing,tint_value(kind,t)
        if key not in self.sizes:
            image = self.sprites[pose]
            mirror = (facing==-1) != (pose in self.native_left)
            if mirror:
                image = pygame.transform.flip(image,True,False)
            image = pygame.transform.smoothscale(image,(round(height*image.get_width()/image.get_height()),height))
            image.fill((*key[-1],255),special_flags=pygame.BLEND_RGBA_MULT)
            self.sizes[key] = image
        image = self.sizes[key]
        if angle:
            image = pygame.transform.rotozoom(image,angle,1.0)
        foot = y - altitude + 1.8*math.sin(t*4+x*.02)
        bounds = image.get_rect(midbottom=(round(x),round(foot)))
        shade = pygame.transform.smoothscale(self.shadow,(round(height*.56),round(height*.14)))
        shade.set_alpha(255-round(min(150,altitude*.65)))
        self.stage.blit(shade,shade.get_rect(center=(x,y-1)))
        if kind == 'storm' and altitude < 22:
            reflect = pygame.transform.flip(image,False,True)
            reflect = pygame.transform.smoothscale(reflect,(reflect.get_width(),round(height*.27)))
            reflect.set_alpha(68)
            self.stage.blit(reflect,reflect.get_rect(midtop=(x+2*math.sin(t*9),y-2)))
        self.stage.blit(image,bounds)

    def impact(self, name, t):
        self.fx.fill((0,0,0,0))
        energy = 0.
        possible = CONTACTS.get(name,())
        for i,cue in enumerate(possible):
            age = t-cue
            if not -0.09 < age < .48:
                continue
            location = {'ambush':((615,450),(746,448)), 'patrol':((719,458),),
                        'duel':((606,440),(655,440),(660,438))}[name][i]
            x,y = location
            if -.075 < age < .16:
                opacity = int(147*max(0,1-abs(age)*6.4))
                for j in range(15):
                    angle = -1.29+.091*j+age*1.4
                    pygame.draw.aaline(self.fx,(250,226,178,opacity),
                       (x+44*math.sin(angle),y+65*math.cos(angle)),(x+70*math.sin(angle),y+99*math.cos(angle)))
            if age >= 0:
                for a,b,c,d,e in self.particles[20:69]:
                    ang = math.tau*a
                    speed = 189+b*474
                    px = x+math.cos(ang)*speed*age
                    py = y+math.sin(ang)*speed*age+390*age*age
                    trail = 3+e*11
                    opacity = int(235*max(0,1-age/(.16+c*.29)))
                    pygame.draw.aaline(self.fx,(255,148+int(d*96),79,opacity),
                                       (px,py),(px-trail*math.cos(ang),py-trail*math.sin(ang)))
                energy = max(energy,max(0,1-age/.27))
        self.stage.blit(self.fx,(0,0))
        return energy

    def text(self, font, value, at, color=IVORY, opacity=255):
        key = font,value,color
        if key not in self.labels:
            self.labels[key] = font.render(value,True,color),font.render(value,True,(12,10,13))
        face, shadow = self.labels[key]
        face.set_alpha(opacity)
        shadow.set_alpha(opacity)
        bounds = face.get_rect(center=at)
        self.frame_out.blit(shadow,bounds.move(2,2))
        self.frame_out.blit(face,bounds)

    def frame(self, spec, index):
        name, duration, key, kind, a, b = spec
        t = index/FPS
        elapsed = START[name]+t
        self.backdrop(key,t)
        self.atmosphere(name,kind,t)
        for actor in sorted(actors(name,t),key=lambda actor:actor[2]):
            self.draw_actor(actor,kind,t)
        strike = self.impact(name,t)
        self.atmosphere(name,kind,t,front=True)
        self.stage.blit(self.vignette,(0,0))
        u = ease(index/(duration-1))
        cx,cy,z = (x+(y-x)*u for x,y in zip(a,b))
        if name == 'duel' and 2.65 < t < 4.62:
            cx,cy,z = 624+28*ease((t-2.65)/1.97),440,1.43
        elif name == 'duel' and t >= 4.62:
            cx,cy,z = 665,417,1.287+ease((t-4.62)/2.0)*.075
        elif name == 'patrol' and 1.43 < t < 2.72:
            cx,cy,z = 657,434,1.49
        cw, ch = W/z,(H-2*BAR)/z
        cx = min(W-cw/2,max(cw/2,cx))
        cy = min(H-ch/2,max(ch/2,cy))
        rgb = pygame.surfarray.array3d(self.stage).swapaxes(0,1)
        lean = 1.15*math.sin(t*2.3) if kind=='storm' else 0
        transform = cv2.getRotationMatrix2D((cx,cy),lean,z)
        transform[:,2] += (W/2-cx+strike*4*math.sin(113*t), H/2-cy+strike*3*math.sin(78*t))
        resized = cv2.warpAffine(rgb,transform,(W,H),borderMode=cv2.BORDER_REPLICATE)
        self.frame_out.blit(pygame.image.frombuffer(resized,(W,H),'RGB'),(0,0))
        pygame.draw.rect(self.frame_out,(9,10,13),(0,0,W,BAR))
        pygame.draw.rect(self.frame_out,(9,10,13),(0,H-BAR,W,BAR))
        for line,(delay,length,words,*_) in VOICE.items():
            p = elapsed-(START[line]+delay)
            if 0 < p < length:
                self.text(self.caption,words,(W//2,H-BAR//2),IVORY,int(255*ease(p/.16)*ease((length-p)/.23)))
        if name == 'road' and 1.2 < t < 4.3:
            self.text(self.small,'ĐÀNG TRONG · ĐẦU THẾ KỶ XVIII',(W//2,85),GOLD,int(255*ease((t-1.2)/.55)*ease((4.3-t)/.55)))
        if name == 'title':
            self.fx.fill((7,9,15,153))
            self.frame_out.blit(self.fx,(0,0))
            opacity = int(255*ease((t-.28)/.85)*ease((duration/FPS-t)/.68))
            self.text(self.title,'HUYẾT LỘ TAM GIANG',(W//2,299),GOLD,opacity)
            self.text(self.chapter,'Đèn cuối canh ba',(W//2,389),IVORY,opacity)
            self.text(self.small,'Phim mở đầu game 2D · Truyện hư cấu lấy cảm hứng từ Đàng Trong',(W//2,639),IVORY,opacity)
        fade = 1-ease(t/.64) if name=='road' else 1-ease((duration/FPS-t)/.59) if name=='title' else 0
        if fade:
            self.cover.set_alpha(round(255*fade))
            self.frame_out.blit(self.cover,(0,0))
        return self.frame_out


def blade_sound():
    t = np.arange(int(.39*SR))/SR
    ring = sum(amp*np.sin(math.tau*freq*t)*np.exp(-decay*t) for amp,freq,decay in
               [(.34,1121,14),(.24,1527,18),(.18,2194,26),(.16,3053,27),(.12,4380,51)])
    return ring*np.minimum(1,t/.004)


def score(path):
    n = round(TOTAL*SR)
    t = np.arange(n,dtype=np.float32)/SR
    voice,music = np.zeros(n,np.float32),np.zeros(n,np.float32)
    duck = np.ones(n,np.float32)
    rng = np.random.default_rng(328)
    air = np.convolve(rng.standard_normal(n,dtype=np.float32),np.ones(23,dtype=np.float32)/23,mode='same')
    music[:] = air*np.interp(t,[0,START['ambush'],START['ashes'],START['ferry'],START['board'],START['resolve'],TOTAL],
                             [.12,.22,.09,.16,.40,.15,.0])
    music += np.sin(math.tau*55*t+.096*np.sin(t*4.5))*(.027+.021*np.clip((t-START['hold'])/10,0,1))
    for cue,pitch in [(1.2,293.66),(2.67,349.23),(4.1,392),(START['hamlet']+.56,440),
                      (START['hamlet']+2.04,392),(START['ferry']+.24,349.23),(START['ferry']+2.1,293.66),
                      (START['title']+.41,293.66),(START['title']+1.92,392)]:
        _mix(music,cue,_dan_tranh_note(pitch,2.9),.24)
    for name,end,step in [('ambush','ashes',.61),('patrol','hamlet',.44),('board','resolve',.47)]:
        for i,cue in enumerate(np.arange(START[name],START[end]-.18,step)):
            _mix(music,cue,_drum(.52,56 if i%4==0 else 76),.38 if i%4==0 else .22)
    for when,sound,gain in [
        (START['cart']+.19,_wood_break,.37),(START['ambush']-.035,_thunder,.29),
        (START['lantern']+.11,_wood_break,.14),(START['hold']+.56,_wood_break,.24),
        (START['order']+3.31,_drum,.44),(START['board']+.70,_thunder,.52),
        (START['board']+2.26,_drum,.60),(START['duel']+5.75,_thunder,.47),
        (START['title']+.28,_gong,.51),
    ]:
        _mix(music,when,sound(),gain)
    for name,cues in CONTACTS.items():
        for cue in cues:
            cue += START[name]
            _mix(music,cue-.14,_slash(.22),.39)
            _mix(music,cue,blade_sound(),.75)
    for name,(delay,length,*_) in VOICE.items():
        path_in = MEDIA/'voice'/f'{name}.wav'
        if not path_in.is_file():
            continue
        clip = _load_wav_mono(str(path_in))[:round(length*SR)].copy()
        fade = min(960,len(clip))
        if fade:
            clip[-fade:] *= np.linspace(1,0,fade)
        start = START[name]+delay
        _mix(voice,start,clip,.95)
        duck[max(0,round((start-.09)*SR)):round(start*SR)+len(clip)+SR//7] = .43
    duck = np.convolve(np.pad(duck,650,mode='edge'),np.ones(1301,np.float32)/1301,mode='valid')
    stereo = np.stack((music*duck+voice+air*.013,music*.96*duck+voice+np.roll(air,470)*.015),axis=1)
    stereo *= (np.minimum(1,t/.32)*np.minimum(1,(TOTAL-t)/.75))[:,None]
    stereo *= .95/max(.95,np.max(np.abs(stereo)))
    with wave.open(str(path),'wb') as out:
        out.setparams((2,2,SR,0,'NONE','not compressed'))
        out.writeframes((stereo*32767).astype(np.int16).tobytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scratch',type=Path,required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--contact',action='store_true')
    mode.add_argument('--audio-only',action='store_true')
    args = parser.parse_args()
    args.scratch.mkdir(parents=True,exist_ok=True)
    if args.audio_only:
        score(args.scratch/'score.wav')
        return
    trailer = Trailer()
    if args.contact:
        stills = [(spec,round(spec[1]*.53)) for spec in EDIT]
        stills += [(EDIT[2],round(FPS*2.06)),(EDIT[11],round(FPS*5.94))]
        grid = pygame.Surface((1280,720))
        for i,(spec,frame) in enumerate(stills):
            grid.blit(pygame.transform.smoothscale(trailer.frame(spec,frame),(320,180)),(320*(i%4),180*(i//4)))
        pygame.image.save(grid,args.scratch/'contact.jpg')
        return
    writer = cv2.VideoWriter(str(args.scratch/'picture.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),FPS,(W,H))
    if not writer.isOpened():
        raise RuntimeError('Could not open intermediate MP4 encoder')
    try:
        for spec in EDIT:
            print(spec[0],flush=True)
            for i in range(spec[1]):
                surface = trailer.frame(spec,i)
                rgb = np.frombuffer(pygame.image.tobytes(surface,'RGB'),np.uint8).reshape(H,W,3)
                writer.write(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
    finally:
        writer.release()
    score(args.scratch/'score.wav')


if __name__ == '__main__':
    main()
