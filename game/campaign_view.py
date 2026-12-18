"""Draw the campaign using the game's 2D sets and sword animation sheets."""

import math
from collections import OrderedDict
from functools import cached_property
from pathlib import Path

import numpy as np
import cv2
import pygame

from game.campaign_data import FINAL_SCENE
from game.campaign import (
    GEAR, DIFFICULTIES, ENEMIES, PRACTICE_LINE, PRACTICE_POST, SWORD_FORMS, MARTIAL_MOVES, Travel,
    lien_hoan_phase,
    MARKET_CART_START, MARKET_TEA_X, TEA_APPROACH_TIME, TEA_SIT_TIME, TEA_MIN_STAY, TEA_STAND_TIME, tea_approach,
    RESCUE_CART, RESCUE_OFFSETS, RESCUE_SEATS, RESCUE_BOARDING_TIME, RESCUE_UNMOOR_TIME, RESCUE_DEPART_TIME,
)
from game.campaign_residents import load_residents, draw_residents
from game.campaign_siege_view import load_brothers, load_raid_sprites, draw_siege, siege_status
from game.campaign_rescue_art import load_boxing_sprites, load_prison_wagon, load_rescue_sprites, load_tea_sprites, load_school_sprites, load_pass_riders, load_pass_people, load_locomotion_v5, load_captain_sprites
from game.campaign_ambience import CampaignAmbience
from game.campaign_data import PRISON_ESCORT, PASS_ESCORT, PASS_LOOKOUT, PASS_RIDER_DEPTHS, PASS_DISMOUNT_TIME, PASS_BASE_LENGTH, pass_prison_point, ENDINGS, FERRY_CROSSING, FERRY_LANDING, OPENING, PRACTICE, SCENES, TRAVEL_LINES
from game.env_fx import EnvironmentFX
from game.wardrobe import COATS, dye
from game.hud_icons import skill_glyph
from game.melee_art import atlas, bach_combat_atlas, acrobatic_atlas


ROOT = Path(__file__).resolve().parents[1]
SIZE = 1280,720
WORLD_SCALE = .80
PITCH_CROP = 42
GOLD = 238,199,133
IVORY = 250,245,233
MUTED = 217,211,201
NIGHT = 20,22,21
RED = 203,79,64
PANORAMA_SOURCES = {
    5: ('vo_duong_mo_rong.png',),
    7: ('trai_quan_v1.png','hac_lam_v3_final.png'),
    9: ('thien_ly_mountain_v3.png','thien_ly_ridge_v2.png','thien_ly_camp_v3.png','hac_lam_v3_final.png'),
}
RESCUE_LIGHTING = {
    7: {'lanterns':[],'tint':(245,247,249),'vig':(26,31,36),'grade_alpha':3,
        'actor_tint':(250,248,244),'fog':[],'sway':[],'wind':-12.,'rain':False},
    3: {'lanterns':[],'tint':(245,247,249),'vig':(26,31,36),'grade_alpha':3,
        'actor_tint':(250,248,244),'fog':[],'sway':[],'wind':-10.},
    10: {'lanterns':[],'tint':(245,247,249),'vig':(26,31,36),'grade_alpha':3,
         'actor_tint':(250,248,244),'fog':[],'sway':[],'wind':-12.},
    9: {'tint':(245,247,249), 'vig':(26,31,36), 'grade_alpha':3,
        'actor_tint':(250,248,244),'fog':[], 'sway':[], 'wind':-13.},
    2: {'lanterns': [],'tint':(244,248,247),'vig':(26,32,31),'grade_alpha':4,
        'actor_tint':(250,248,244),'fog':[],'sway':[],'wind':-9.},
    5: {
        'sun': None,
        'tint': (248,249,247),
        'vig': (27,29,27),
        'grade_alpha': 3,
        'actor_tint': (255,250,244),
        'fog': [],
        'wind': -10.,
        'sway_amp': .65,
    },
    6: {
        'sun': None,
        'tint': (224,231,231),
        'vig': (28,31,31),
        'grade_alpha': 6,
        'actor_tint': (248,246,240),
        'fog': [], 'sway': [], 'wind': -9.,
    },
}
ENEMY_NAMES = {'guard':'Lính kiếm','spearman':'Hộ vệ cầm giáo','raider':'Thủy tặc','elite':'Hộ vệ','captain':'Đội trưởng Hộ vệ'}
SPEAR_STRIDE = (1,1,2,2,3,3,3,3,2,2,1,1)
RESCUE_CAPTIVE_POSITIONS = (37,-18,-74)
RESCUE_CAPTIVE_HEIGHTS = (165,163,160)


OPENING_SHOTS = (
    (3, 'Phá Tam Giang · Cuối canh ba', 'Bến đã vắng. Dưới mái chèo cuối cùng, con nước vẫn lên.'),
    (6, 'Xóm chài', 'Bà Tư Sương treo đèn bên hiên. Ngoài phá, người ta trông đốm sáng ấy mà tìm lối về.'),
    (9, 'Đường Thiên Lý', 'Qua khỏi xóm là con đường đất đỏ. Muốn đưa gạo qua truông, phải đi từ lúc sương còn dày.'),
    (5, 'Võ đường dưới chân đèo', 'Thầy Đặng Hổ đặt thanh kiếm xuống: “Đứng cho vững đã, Bách.”'),
    (5, 'Dốc Thiên Lý · Tảng sáng', 'Bách đến chỗ hẹn. Chưa nghe bánh gỗ lăn, đã nghe tiếng vỏ đao chạm khóa thắt lưng.'),
    (5, 'Hai Ngạnh', '“Anh Bách! Em đây. Chờ đã… dưới chân dốc có lính tuần.”'),
)
SHOT_SECONDS = 8.
OPENING_SECONDS = len(OPENING_SHOTS)*SHOT_SECONDS


# The order matches SWORD_FORMS. Airborne motion affects the sprite, not its ground shadow.
FORM_HOPS = (12, 63, 49, 18, 73)



class CampaignView:
    @staticmethod
    def contact_motion(actor,time):
        hit=actor.contact
        if hit is None:return 0.,0.
        age=time-hit.time
        duration=.30+.16*hit.strength
        if not 0<=age<duration:return 0.,0.
        u=age/duration
        # Load, recoil, counterbalance and settle while keeping the foot pivot.
        knots=((0.,0.),(.12,1.),(.35,.78),(.72,-.12),(1.,0.))
        response=0.
        for (start,a),(end,b) in zip(knots,knots[1:]):
            if start<=u<=end:
                t=(u-start)/(end-start)
                response=a+(b-a)*t*t*(3-2*t)
                break
        slide=-hit.push*WORLD_SCALE*max(0.,1-age/.15)**2
        lean=-hit.direction*hit.strength*19*response
        return slide,lean

    def contact_particles(self,actor,game,feet):
        hit=actor.contact
        if hit is None:return
        age=game.time-hit.time
        if not 0<=age<.42:return
        px=self.project_x(hit.origin+hit.direction*12,game.camera)
        if not -45<px<SIZE[0]+45:return
        layer=pygame.Surface((128,112),pygame.SRCALPHA)
        speeds=(76,146,107,168,56,123) if hit.strength>.75 else (76,146,107,56)
        for i,speed in enumerate(speeds):
            life=.25+.024*i
            if age>=life:continue
            dx=hit.direction*speed*age
            dy=(-90+21*i)*age+255*age*age
            tail=pygame.Vector2(60+dx,51+dy)
            head=tail+pygame.Vector2(hit.direction*(5 if hit.blade else 2),-2+age*12)
            rgba=(*( (176+10*i,38+4*i,34+3*i) if hit.blade else (180,153,116) ),
                  round(220*min(1.,(life-age)/.09)))
            pygame.draw.line(layer,rgba,tail,head,2)
            pygame.draw.circle(layer,rgba,head,2 if i%3!=0 else 1)
        if age<.075:
            color=(237,208,160,round(210*(1-age/.075)))
            pygame.draw.line(layer,color,(54,48),(63,53),2)
        self.world_image(layer,(round(px)-60,round(feet-hit.height*WORLD_SCALE)-51),feet+.1)

    @staticmethod
    def grade_skin(image, pose):
        painted=pose.startswith(('boxing_','kungfu_','veteran_'))
        if painted and '_kit' in pose:
            return  # These are graded before recolouring the garments.
        human=('bac_', 'dao_', 'boxing_', 'paint_', 'form_', 'stride_', 'bandit',
               'tank','captain_', 'dang_ho','hai_', 'khoa_', 'tu_', 'man2_', 'tea_guest',
               'tea_bach','fisher','porter','patrol','vendor','road_bandit','road_porter',
               'road_dang','road_hai','guild_bach','guild_hai_','guild_lam_','vo_', 'school_', 'kungfu_', 'veteran_', 'ride_idle','canter')
        if not pose.startswith(human) or pose.startswith(('vo_tru_bao','guild_hai_ma','guild_lam_ma')):
            return
        region=image.get_rect()
        if pose.startswith('vo_cham_ngua'):
            region.size=(region.width//3,region.height*2//3)
        elif pose.startswith(('ride_idle','canter')):
            region.height=region.height*2//5
        upper_limit=region.height*.56
        region=region.clip(image.get_bounding_rect(min_alpha=1))
        if not region.width or not region.height:
            return
        tile=image.subsurface(region)
        area=pygame.surfarray.pixels3d(tile)
        alpha=pygame.surfarray.array_alpha(tile)
        # Only warm, visible pixels can pass the skin blend below. Working with
        # those pixels also avoids interpolating a whole transparent atlas cell.
        mask=(area[:,:,0]>66)&(area[:,:,0]>area[:,:,1])&(area[:,:,1]>area[:,:,2])&(alpha>0)
        coords=np.nonzero(mask)
        if not coords[0].size:
            return
        rgb=area[coords].astype(np.float32)
        r,g,b=rgb.T
        # Soft chroma boundaries preserve ink outlines and avoid abrupt bands across muscles.
        weight=(np.clip((r-g-6)/12,0,1)*np.clip((g-b-3)/11,0,1)*
                np.clip((g/r.clip(1)-.49)/.16,0,1)*np.clip((b/r.clip(1)-.22)/.15,0,1)*
                np.clip((r-66)/44,0,1)*np.clip((1.02-(g-b)/(r-g).clip(1)+.9)/.4,0,1))
        light=.30*r+.59*g+.11*b
        if painted:
            weight*=np.clip((r-g-18)/14,0,1)*np.clip((light-100)/45,0,1)
        bach=('bac_', 'dao_', 'boxing_', 'paint_', 'form_', 'stride_', 'man2_bach',
              'tea_bach', 'ride_idle', 'canter', 'vo_quyen', 'vo_moc', 'vo_buoc', 'guild_bach',
              'vo_kiem', 'vo_bo_kiem', 'vo_chem_', 'school_jab', 'school_cross', 'school_hook',
              'school_uppercut', 'school_spin', 'school_roll', 'school_cut', 'school_chop', 'school_walk', 'kungfu_', 'veteran_')
        pupil=pose.startswith(('vo_mon_sinh_', 'vo_de_tu_kiem_', 'school_pupil_'))
        dojo_clothed=pose.startswith(('vo_thay_ho','school_master','school_hai','school_lam','vo_cham_ngua','guild_hai_','guild_lam_','road_porter0_walk'))
        if pose.startswith(bach) or pupil or dojo_clothed:
            opaque=alpha[coords]>180
            if pupil or dojo_clothed:
                # The students wear ochre tunics. Sample their brighter face and arms
                # above the belt so the uniform does not set the skin exposure.
                upper=(coords[1]+region.top)<upper_limit
                weight*=upper*np.clip((light-96)/42,0,1)
            skin=(weight>.56)&opaque
            if skin.any():
                low,center,high=np.percentile(light[skin],(15,50,85))
                # Shadow and highlight distances measured on the first displayed walking pose.
                delta=light-center
                contrast=np.where(delta<0,38.675/max(1.,center-low),29.72/max(1.,high-center))
                delta*=np.clip(contrast,.65,1.65)
                levels=(-180,-68,-32,0,35,74,180)
                palette=((26,75,116,156,184,207,231),
                         (19,49,80,111,138,163,197),
                         (15,34,55,78,101,128,165))
                target=np.column_stack([np.interp(delta,levels,c) for c in palette])
                blend=np.clip(weight*1.8,0,1)[:,None]
                area[coords]=np.rint(rgb+(target-rgb)*blend).astype(np.uint8)
                return
        # Midtone sampled from the player's reference: RGB 169,131,92.
        levels=(0,65,101,138,183,255)
        colors=((22,79,122,169,205,244),(17,58,90,131,167,222),(14,42,60,92,126,188))
        target=np.column_stack([np.interp(light,levels,channel) for channel in colors])
        area[coords]=np.rint(rgb+(target-rgb)*(.80*weight[:,None])).astype(np.uint8)

    def __init__(self):
        self.env = EnvironmentFX(*SIZE)
        self.ambience = CampaignAmbience(SIZE)
        self.fx = pygame.Surface(SIZE,pygame.SRCALPHA)
        self.frame = pygame.Surface(SIZE)
        self.depth_queue=None
        self.depth_base=None
        self.world_overlay_queue=None
        fonts=Path(pygame.font.match_font('arial') or '').parent
        self.fonts={}
        for size in (16,19,22,27,36,57):
            weight=fonts/'seguisb.ttf'
            self.fonts[size]=pygame.font.Font(str(weight),size) if weight.is_file() else pygame.font.SysFont('arial',size,bold=True)
        title_path=fonts/'timesbd.ttf'
        self.title_font=pygame.font.Font(str(title_path),58) if title_path.is_file() else pygame.font.SysFont('arial',54,bold=True)
        media = ROOT/'assets'/'trailer_melee'
        self.sprites = atlas(media/'bac.png',('bac_ready','bac_run_a','bac_run_b','bac_crouch',
                                               'bac_wind','bac_strike','bac_guard','bac_jump'))
        self.sprites.update(atlas(media/'cast.png',('hai_run','hai_strike','tu_wait','tu_offer',
                                                    'captain_ready','captain_wind','captain_strike','khoa_order')))
        for key in ('hai_nganh','dang_ho','bandit','bandit_attack','tank','tank_attack'):
            self.sprites[key] = pygame.image.load(ROOT/'assets'/'sprites'/f'{key}.png')
        strides=atlas(ROOT/'assets'/'sprites'/'bac_stride.png',tuple(f'stride_{i}' for i in range(8)))
        strides.update(atlas(ROOT/'assets'/'sprites'/'dao_stride.png',tuple(f'dao_stride_{i}' for i in range(8))))
        for key,frame in strides.items():
            bounds=frame.get_bounding_rect(min_alpha=50)
            self.sprites[key]=frame.subsurface(bounds).copy()
        mounts=atlas(ROOT/'assets'/'sprites'/'bac_horse.png',
                     ('horse_idle','ride_idle',*(f'canter_{i}' for i in range(6))))
        for key,frame in mounts.items():
            self.sprites[key]=frame.subsurface(frame.get_bounding_rect(min_alpha=50)).copy()
        horse=self.sprites['horse_idle'].copy()
        pixels=pygame.surfarray.pixels3d(horse)
        rgb=pixels.astype(np.float32)
        light=rgb @ np.array((.2126,.7152,.0722),dtype=np.float32)
        pixels[:]=np.rint(np.clip(light[...,None]+(rgb-light[...,None])*.78,0,255)).astype(np.uint8)
        del pixels
        self.sprites['yard_horse']=horse
        self.sprites.update(bach_combat_atlas(ROOT/'assets/sprites/bach_kiem_24.png'))
        portrait=self.sprites['paint_light_0'].subsurface((165,36,100,100))
        self.hero_portrait=pygame.transform.smoothscale(portrait,(52,52))
        portrait_mask=pygame.Surface((52,52),pygame.SRCALPHA)
        pygame.draw.circle(portrait_mask,(255,255,255,255),(26,26),25)
        self.hero_portrait.blit(portrait_mask,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
        pivots=(
            (122,367,637,888,1138,1400),
            (125,369,630,882,1143,1400),
            (113,368,619,865,1119,1399),
            (118,371,627,883,1143,1400),
            (123,370,620,868,1148,1400),
        )
        self.sprites.update(acrobatic_atlas(ROOT/'assets/sprites/bach_lien_chieu_kiem.png',pivots,'form_cut'))
        self.sprites.update(acrobatic_atlas(ROOT/'assets/sprites/bach_lien_chieu_dao.png',pivots,'form_dao'))
        self.sprites.update(load_residents(ROOT/'assets'/'sprites'))
        self.sprites.update(load_rescue_sprites(ROOT/'assets/sprites'))
        self.sprites.update(load_tea_sprites(ROOT/'assets/sprites'))
        self.sprites.update(load_boxing_sprites(ROOT/'assets/sprites'))
        self.sprites.update(load_school_sprites(ROOT/'assets/sprites'))
        self.sprites.update(load_pass_riders(ROOT/'assets/sprites'))
        self.sprites.update(load_pass_people(ROOT/'assets/sprites'))
        self.sprites.update(load_locomotion_v5(ROOT/'assets/sprites'))
        self.sprites.update(load_captain_sprites(ROOT/'assets/sprites'))
        self.sprites.update(load_brothers(ROOT/'assets/sprites'))
        self.sprites.update(load_raid_sprites(ROOT/'assets/sprites'))
        cargo=pygame.image.load(ROOT/'assets/sprites/pass_rice_cargo_v2.png')
        self.sprites['pass_cargo']=cargo.subsurface(cargo.get_bounding_rect(min_alpha=100)).copy()
        for filename, rows in (
                ('vo_duong', ('quyen', 'kiem', 'mon_sinh')),
                ('vo_duong_bo_phap', ('buoc', 'bo_kiem', 'su_phu')),
                ('vo_duong_dam_moc', ('moc',)),
                ('vo_duong_kiem_thep', ('chem_ngang','chem_bo','de_tu_kiem')),
                ('vo_duong_thay_ho', ('thay_ho',)),
                ('vo_duong_cham_ngua', ('cham_ngua',)),
                ('vo_duong_bao', ('tru_bao',))):
            sheet = pygame.image.load(ROOT/'assets'/'sprites'/f'{filename}.png')
            w,h = sheet.get_size()
            for row,name in enumerate(rows):
                columns = {'cham_ngua':4, 'tru_bao':2}.get(name,6)
                for col in range(columns):
                    left,top = col*w//columns,row*h//len(rows)
                    cell = sheet.subsurface((left,top,(col+1)*w//columns-left,(row+1)*h//len(rows)-top))
                    self.sprites[f'vo_{name}_{col}'] = cell.subsurface(cell.get_bounding_rect(min_alpha=75)).copy()
        pupil=self.sprites['vo_quyen_0']
        side=pupil.get_height()//3
        face=pupil.subsurface((int(pupil.get_width()*.63)-side//2,0,side,side))
        self.pupil_portrait=pygame.transform.smoothscale(face,(52,52))
        self.pupil_portrait.blit(portrait_mask,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
        self.grade_skin(self.hero_portrait,'bac_portrait')
        self.grade_skin(self.pupil_portrait,'bac_portrait')
        self.rescue_wagon=load_prison_wagon(ROOT/'assets/sprites/man2_prison_wagon.png')
        self.rescue_water=pygame.Surface((SIZE[0],220),pygame.SRCALPHA)
        self.sprites.update(atlas(ROOT/'assets'/'sprites'/'bac_dao.png',
                            tuple('dao_'+p for p in ('ready','run_a','run_b','crouch','wind','strike','guard','jump'))))
        sample=pygame.image.load(ROOT/'assets/sprites/rescue_sampan.png')
        sample=sample.subsurface(sample.get_bounding_rect(min_alpha=45))
        self.rescue_boat=pygame.transform.smoothscale(sample,(211,42))
        self.rescue_gunwale=self.rescue_boat.subsurface((0,26,211,16))
        self.prep_art=pygame.transform.smoothscale(pygame.image.load(ROOT/'assets/bg/an_nghia_vo_kho.png'),SIZE)
        self.meeting_art=self.world_backdrop(5,SIZE[0]+round((SCENES[0].length-SIZE[0])*WORLD_SCALE))
        for filename,names in (('an_nghia_ngoi',('bach','hai','lam')),('an_nghia_ky_ma',('hai_ma','lam_ma'))):
            sheet=pygame.image.load(ROOT/'assets/sprites'/f'{filename}.png')
            w,h=sheet.get_size()
            for row,name in enumerate(names):
                for col in range(4):
                    left,top=col*w//4,row*h//len(names)
                    cell=sheet.subsurface((left,top,(col+1)*w//4-left,(row+1)*h//len(names)-top))
                    # Seated frames already share one stool baseline in the atlas.
                    # Keep the cell origin when an outstretched hand widens the silhouette.
                    if filename=='an_nghia_ky_ma':
                        cell=cell.subsurface(cell.get_bounding_rect(min_alpha=75))
                    self.sprites[f'guild_{name}_{col}']=cell.copy()
        for filename,rows in (('ho_tieu_hanh_quan',('spear_march','dao_march')),
                              ('ho_tieu_giao_chien',('spear_strike','dao_strike')),
                              ('ky_ma_dung',('rider_rest',)),
                              ('ho_tieu_nghi_chan',('camp_rest',))):
            sheet=pygame.image.load(ROOT/'assets/sprites'/f'{filename}.png')
            w,h=sheet.get_size()
            columns=2 if filename=='ky_ma_dung' else 4 if filename=='ho_tieu_nghi_chan' else 6
            for row,name in enumerate(rows):
                for col in range(columns):
                    left,top=col*w//columns,row*h//len(rows)
                    cell=sheet.subsurface((left,top,(col+1)*w//columns-left,(row+1)*h//len(rows)-top))
                    self.sprites[f'{name}_{col}']=cell.subsurface(cell.get_bounding_rect(min_alpha=60)).copy()
        for filename,names,columns in (
                ('dong_doi_bo_chien',('flank_hai','flank_lam'),8),
                ('doi_xuong_ngua',('descend_bach','descend_hai','descend_lam'),4),
                ('ngua_buoc_re',('tether',),3)):
            sheet=pygame.image.load(ROOT/'assets/sprites'/f'{filename}.png')
            w,h=sheet.get_size()
            for row,name in enumerate(names):
                for col in range(columns):
                    x,y=col*w//columns,row*h//len(names)
                    cell=sheet.subsurface((x,y,(col+1)*w//columns-x,(row+1)*h//len(names)-y))
                    self.sprites[f'{name}_{col}']=cell.subsurface(cell.get_bounding_rect(min_alpha=60)).copy()
        wagon=pygame.image.load(ROOT/'assets/sprites/xe_ruong_thien_ly.png')
        for n in range(12):
            width=wagon.get_width()//12
            self.sprites[f'pass_wagon_{n}']=wagon.subsurface((n*width,0,width,wagon.get_height()))
        self.sprites['guild_table']=pygame.image.load(ROOT/'assets/sprites/an_nghia_ban_thap.png')
        table=self.sprites['guild_table']
        self.sprites['guild_table']=table.subsurface(table.get_bounding_rect(min_alpha=60)).copy()
        self.meeting_shadow=pygame.Surface((160,30),pygame.SRCALPHA)
        for inset in range(14):
            rect=self.meeting_shadow.get_rect().inflate(-inset*7,-inset*2)
            pygame.draw.ellipse(self.meeting_shadow,(31,35,30,3+inset*4),rect)
        self.meeting_line=None
        self.meeting_since=0.
        icons=pygame.image.load(ROOT/'assets/sprites/an_nghia_hanh_trang.png')
        self.gear_icons=[]
        for i in range(len(GEAR)):
            width=icons.get_width()//len(GEAR)
            tile=icons.subsurface((i*width,0,width,icons.get_height()))
            tile=tile.subsurface(tile.get_bounding_rect(min_alpha=90))
            ratio=42/max(tile.get_size())
            self.gear_icons.append(pygame.transform.smoothscale(tile,tuple(max(1,round(n*ratio)) for n in tile.get_size())))
        self.gear_signature=None
        self.gear_frames=set()
        self.native_left = {'bandit','bandit_attack','tank','tank_attack','captain_ready','captain_wind'}
        self.native_left.update(f'school_master_{i}' for i in range(12))
        self.native_left.update(f'school_{name}_{i}' for name in ('hai','lam') for i in range(12))
        for file in (ROOT/'assets'/'sprites').glob('road_*.png'):
            sheet=pygame.image.load(file)
            width=sheet.get_width()//12
            for i in range(12):
                key=f'{file.stem}_{i}'
                self.sprites[key]=sheet.subsurface((i*width,0,width,sheet.get_height()))
                if file.stem.startswith(('road_bandit','road_cart')):
                    self.native_left.add(key)
        self.scene_index = None
        self.sprite_cache = OrderedDict()
        self.standing_heights = {}
        self.caption_cache = {}
        self.panel_cache = {}
        self.camera_zoom = pygame.Surface(SIZE)
        self.prison_vehicle_layer=pygame.Surface((720,260),pygame.SRCALPHA)
        self.combat_zoom = 1.
        self.zoom_time = None
        self.travel_backdrops = {}
        self.travel_shade = pygame.Surface(SIZE,pygame.SRCALPHA)
        self.market_entry=pygame.image.load(ROOT/'assets/bg/market_entry_v4.png')
        self.market_panorama=pygame.image.load(ROOT/'assets/bg/market_landing_v4.png')
        for x in range(SIZE[0]):
            opacity=round(220-146*min(1.,max(0.,(x-265)/825))**1.35)
            pygame.draw.line(self.travel_shade,(13,14,20,opacity),(x,0),(x,SIZE[1]))
        self.black = pygame.Surface(SIZE)

    def text(self, text, x, y, size, color=IVORY, align='topleft'):
        if self.world_overlay_queue is not None:
            self.world_overlay_queue.append(('text',(text,x,y,size,color,align)))
            return
        key = text,size,color
        if key not in self.caption_cache:
            if len(self.caption_cache)>450:
                self.caption_cache.clear()
            self.caption_cache[key] = self.fonts[size].render(text,True,color)
        image = self.caption_cache[key]
        self.frame.blit(image,image.get_rect(**{align:(round(x),round(y))}))

    def panel(self, rect, alpha=223):
        key=rect.size,alpha
        if key not in self.panel_cache:
            panel=pygame.Surface(rect.size,pygame.SRCALPHA)
            pygame.draw.rect(panel,(24,32,35,alpha),panel.get_rect(),border_radius=8)
            pygame.draw.rect(panel,(101,117,117,165),panel.get_rect(),width=1,border_radius=8)
            self.panel_cache[key]=panel
        self.frame.blit(self.panel_cache[key],rect.topleft)

    def bar(self,x,y,w,h,portion,color):
        if self.world_overlay_queue is not None:
            self.world_overlay_queue.append(('bar',(x,y,w,h,portion,color)))
            return
        pygame.draw.rect(self.frame,(33,31,38),(x,y,w,h),border_radius=3)
        fill = round((w-4)*max(0.,min(1.,portion)))
        if fill > 0:
            pygame.draw.rect(self.frame,color,(x+2,y+2,fill,h-4),border_radius=2)

    @staticmethod
    def project_x(x, camera):
        center=SIZE[0]/2
        return center+(x-camera-center)*WORLD_SCALE

    @staticmethod
    def ground(y):
        return (y-PITCH_CROP)*SIZE[1]/(SIZE[1]-PITCH_CROP)

    @staticmethod
    def pass_ground(world_x,floor):
        # This profile matches the new hill painting, in background-pixel space.
        pixel=128+.8*world_x
        if pixel<2627:
            phase=max(0.,min(1.,pixel/2627))*4
            i=min(3,int(phase))
            u=phase-i
            u=u*u*(3-2*u)
            levels=(.82,.74,.84,.74,.80)
            return 720*(levels[i]+(levels[i+1]-levels[i])*u)+5
        u=min(1.,max(0.,(pixel-2627)/700))
        return (581*(1-u)+(floor+5)*u)

    def pass_pitch(self,world_x):
        left=self.pass_ground(world_x-90,self.ground(568))
        right=self.pass_ground(world_x+90,self.ground(568))
        return max(-6.,min(6.,-math.degrees(math.atan2(right-left,144))))

    def horse_dust(self,x,y,phase,strength):
        region=pygame.Rect(round(x-42),round(y-39),84,45)
        if region.right<0 or region.left>SIZE[0]:
            return
        self.fx.fill((0,0,0,0),region)
        opacity=round(82*(1-phase)**1.7)
        for i in range(4):
            spread=(i-1.5)*(2+phase*9)*strength
            radius=(2.5+phase*(5+i))*strength
            rect=pygame.Rect(round(x+spread-phase*8-radius),round(y-2-phase*(6+i*2)-radius*.5),
                             max(2,round(radius*2)),max(2,round(radius)))
            pygame.draw.ellipse(self.fx,(172+i*3,156+i*3,129+i*3,opacity),rect)
        self.frame.blit(self.fx,region,region)

    @staticmethod
    def resize_art(image,size):
        scaled=pygame.transform.smoothscale(image,size)
        alpha=pygame.surfarray.array_alpha(scaled) if scaled.get_masks()[3] else None
        rgb=pygame.surfarray.array3d(scaled)
        softened=cv2.GaussianBlur(rgb,(0,0),.65)
        pygame.surfarray.blit_array(scaled,cv2.addWeighted(rgb,1.25,softened,-.25,0))
        if alpha is not None:
            pixels=pygame.surfarray.pixels_alpha(scaled)
            pixels[:]=alpha
            del pixels
        return scaled

    def actor(self, pose, x, y, height, facing, color, alpha=255, lean=0, reflect=False, lift=0., shadow=True):
        if not -250 < x < SIZE[0]+250:
            return
        if self.depth_queue is not None:
            depth=self.depth_base if self.depth_base is not None else y
            self.depth_queue.append((depth,len(self.depth_queue),(pose,x,y,height,facing,color,alpha,lean,reflect,lift,shadow)))
            return
        height=round(height*WORLD_SCALE)
        shadow_height=height
        if pose.startswith(('school_','kungfu_','mount_','veteran_')):
            height=round(height*self.sprites[pose].get_height()/300)
        key = pose,height,facing,color
        if key not in self.sprite_cache:
            if len(self.sprite_cache)>=650:
                self.sprite_cache.popitem(last=False)
            base=pose.split("_kit",1)[0]
            opposite=self.sprite_cache.get((pose,height,-facing,color))
            if opposite is not None and not base.startswith('vo_cham_ngua'):
                scaled=pygame.transform.flip(opposite[0],True,False)
            else:
                image=self.sprites[pose]
                if ((facing==-1) != (base in self.native_left)):
                    image=pygame.transform.flip(image,True,False)
                scaled=self.resize_art(image,(round(height*image.get_width()/image.get_height()),height))
                self.grade_skin(scaled,base)
                if pose in self.gear_frames:
                    dye(scaled,base,self.gear_signature)
                elif base.startswith(('mount_', 'guild_', 'school_', 'veteran_', 'road_hai', 'hai_nganh')):
                    tokens=base.split('_')
                    brother=next((n for n in ('hai','lam') if n in tokens),None)
                    if brother:
                        dye(scaled,base,brother=brother)
                scaled.fill((*color,255),special_flags=pygame.BLEND_RGBA_MULT)
            grounded=pose.startswith(('school_','kungfu_','mount_','veteran_','road_',
                'man2_','stride_','boxing_','paint_','bac_','dao_','spear_',
                'tea_guest','tea_bach','porter','fisher','vendor','patrol',
                'horse_','ride_','canter','hen','duck','dog','buffalo'))
            gap=scaled.get_height()-scaled.get_bounding_rect(min_alpha=100).bottom if grounded else 0
            self.sprite_cache[key]=(scaled,gap,scaled.get_bounding_rect(min_alpha=1))
        else:
            self.sprite_cache.move_to_end(key)
        image,gap,visible=self.sprite_cache[key]
        pivot=pygame.Vector2(0,image.get_height()/2-gap)
        if lean:
            image=pygame.transform.rotozoom(image,lean,1.)
            pivot.rotate_ip(-lean)
        if alpha<255:
            image=image.copy()
            image.set_alpha(alpha)
        if shadow:
            shadow=pygame.Rect(round(x-shadow_height*.28),round(y-8),round(shadow_height*.56),16)
            self.fx.fill((0,0,0,0),shadow)
            pygame.draw.ellipse(self.fx,(15,12,13,33),shadow)
            pygame.draw.ellipse(self.fx,(16,13,14,59),shadow.inflate(-8,-4))
            pygame.draw.ellipse(self.fx,(12,10,11,83),shadow.inflate(-18,-9))
            self.frame.blit(self.fx,shadow,shadow)
        if reflect:
            mirror=pygame.transform.flip(image,False,True)
            mirror=pygame.transform.smoothscale(mirror,(mirror.get_width(),max(11,round(height*.19))))
            mirror.set_alpha(58)
            self.frame.blit(mirror,mirror.get_rect(midtop=(x,y-4)))
        if lean:
            self.frame.blit(image,image.get_rect(center=(round(x-pivot.x),round(y-lift-pivot.y))))
        else:
            rect=image.get_rect(midbottom=(round(x),round(y-lift+gap)))
            self.frame.blit(image,(rect.x+visible.x,rect.y+visible.y),visible)

    def flush_world_actors(self):
        actors=self.depth_queue
        overlays=self.world_overlay_queue
        self.depth_queue=None
        self.world_overlay_queue=None
        if actors is not None:
            for _,__,args in sorted(actors,key=lambda item:(item[0],item[1])):
                if args[0]=='image':
                    self.frame.blit(args[1],args[2])
                else:
                    self.actor(*args)
        if overlays is not None:
            for method,args in overlays:
                getattr(self,method)(*args)

    def world_image(self,image,position,depth):
        if self.depth_queue is None:
            self.frame.blit(image,position)
        else:
            self.depth_queue.append((depth,len(self.depth_queue),('image',image.copy(),position)))

    def route_panel(self,stage):
        if stage==7:return pygame.image.load(ROOT/'assets/bg/trai_quan_v1.png')
        if stage in (3,10):
            return pygame.image.load(ROOT/'assets/bg'/('ben_tam_giang_v7.png' if stage==3 else 'lach_coc_v7.png'))
        if stage==5:
            return pygame.image.load(ROOT/'assets'/'bg'/'vo_duong_mo_rong.png')
        if stage==2:
            return pygame.image.load(ROOT/'assets/bg/hac_lam_v3_final.png')
        panels={5:('road',0),9:('road',1),1:('forest',0),2:('forest',1),
                3:('water',0),10:('water',1),8:('fort',0),7:('fort',1),
                4:('ending',0),11:('ending',1)}
        name,row=panels[stage]
        sheet=pygame.image.load(ROOT/'assets'/'bg'/f'route_{name}.png')
        w,h=sheet.get_size()
        art=sheet.subsurface((0,row*(h//2)+2,w,h//2-4))
        return self.rescue_daylight(art,forest=True) if stage==2 else art

    def equipped_pose(self,game,pose):
        if game.uses_dao and pose.startswith('bac_'):
            pose='dao_'+pose[4:]
        elif game.uses_dao and pose.startswith('stride_'):
            pose='dao_'+pose
        signature=(game.outfit,game.trousers,game.shoes,game.hat,game.weapon)
        if self.gear_signature!=signature:
            for old in self.gear_frames:
                self.sprites.pop(old,None)
            self.gear_frames.clear()
            self.sprite_cache.clear()
            self.gear_signature=signature
        key=f'{pose}_kit{signature}'
        if key not in self.sprites:
            self.sprites[key]=self.sprites[pose]
            self.gear_frames.add(key)
        return key

    def hero_height(self,pose):
        if pose.startswith(('veteran_','kungfu_','school_')):
            return 171
        reference=('boxing_jab_0' if pose.startswith('boxing_') else
                   'paint_light_0' if pose.startswith(('paint_','form_')) else
                   'man2_bach_8' if pose.startswith('man2_bach_') else
                   'stride_0' if pose.startswith('stride_') else 'bac_ready')
        if reference not in self.standing_heights:
            self.standing_heights[reference]=self.sprites[reference].get_bounding_rect(min_alpha=90).height
        standing=self.standing_heights[reference]
        return 171*self.sprites[pose].get_height()/max(1,standing)

    def status_portrait(self,game):
        if game.index==0 and not game.dojo_departing and not game.home_return:
            return self.pupil_portrait
        signature=tuple(getattr(game,field) for field,_,_ in GEAR)
        if getattr(self,'portrait_gear',None)!=signature:
            frame=self.sprites['paint_light_0'].copy()
            self.grade_skin(frame,'paint_light_0')
            dye(frame,'paint_light_0',signature)
            portrait=pygame.transform.smoothscale(frame.subsurface((165,36,100,100)),(52,52))
            mask=pygame.Surface((52,52),pygame.SRCALPHA)
            pygame.draw.circle(mask,(255,255,255,255),(26,26),25)
            portrait.blit(mask,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
            self.hero_portrait=portrait
            self.portrait_gear=signature
        return self.hero_portrait

    def preparation(self,game,target,camera,status,confirmation,lane):
        self.frame.blit(self.prep_art,(0,0))
        self.text('AN NGHĨA ĐƯỜNG',231,96,27,GOLD,'center')
        pose='bac_guard' if game.uses_dao else 'bac_ready'
        self.actor(self.equipped_pose(game,pose),345,628+2*math.sin(pygame.time.get_ticks()*.002),
                   510,1,(250,247,238))
        self.panel(pygame.Rect(544,37,695,643),245)
        self.text('Võ khố',577,54,36,IVORY)
        self.text('Chọn hành trang cho Trần Bách',579,103,19,MUTED)
        for i,(attr,label,items) in enumerate(GEAR):
            top=146+i*58
            active=i==game.gear_slot
            rect=pygame.Rect(572,top,636,52)
            pygame.draw.rect(self.frame,(59,51,37) if active else (33,35,34),rect,border_radius=4)
            if active:
                pygame.draw.rect(self.frame,GOLD,rect,2,border_radius=4)
            icon=self.gear_icons[i]
            self.frame.blit(icon,icon.get_rect(center=(603,top+26)))
            self.text(label,641,top+11,22,IVORY)
            self.text(items[getattr(game,attr)],1185,top+11,22,GOLD if active else IVORY,'topright')
            if attr=='outfit':
                pygame.draw.circle(self.frame,COATS[game.outfit],(892,top+25),10)
                pygame.draw.circle(self.frame,(157,169,164),(892,top+25),10,1)
        self.text('2 ngón · Chuyển ô     3 ngón · Đổi món',579,451,22,GOLD)
        self.text(f'Xòe tay · Độ khó: {DIFFICULTIES[game.difficulty]}',579,493,19,MUTED)
        self.text('1 ngón · Xuất phát',579,552,27,IVORY)
        self.bar(580,601,381,8,confirmation,GOLD)
        if camera is None:
            self.text('Giữ tay ở giữa khung',1184,581,19,MUTED,'topright')
        else:
            self.webcam_image(camera,pygame.Rect(991,519,211,119),lane)
        target.blit(self.frame,(0,0))

    @cached_property
    def finale_poster(self):
        path = ROOT / 'assets' / 'menu' / 'tam_giang_finale_poster.png'
        try:
            illustration = pygame.image.load(str(path)).convert()
        except (OSError, pygame.error):
            return None
        width, height = SIZE
        scale = max(width / illustration.get_width(), height / illustration.get_height())
        scaled = pygame.transform.smoothscale_by(illustration, scale)
        poster = pygame.Surface(SIZE).convert()
        poster.blit(scaled, scaled.get_rect(center=poster.get_rect().center))
        shade = pygame.Surface((580, height), pygame.SRCALPHA)
        for x in range(shade.get_width()):
            opacity = round(216 * (1 - (x / shade.get_width()) ** 2) ** 2)
            pygame.draw.line(shade, (14, 17, 17, opacity), (x, 0), (x, height - 1))
        poster.blit(shade, (0, 0))
        return poster

    @cached_property
    def finale_titles(self):
        from game.hud_modern import draw_text

        title = pygame.Surface(SIZE, pygame.SRCALPHA)
        controls = pygame.Surface(SIZE, pygame.SRCALPHA)
        draw_text(title, 'TAM GIANG HÙNG PHONG', (65, 212), 17, (199, 185, 157))
        draw_text(title, 'Tam Giang đã', (61, 245), 51, IVORY, serif=True, shadow=True)
        draw_text(title, 'yên sóng', (61, 302), 51, IVORY, serif=True, shadow=True)
        draw_text(title, 'Cả ba chuyến đò đã về làng an toàn.', (65, 396), 19, MUTED, bold=False)
        button = pygame.Rect(65, 465, 240, 54)
        pygame.draw.rect(controls, (29, 32, 31), button, border_radius=5)
        pygame.draw.rect(controls, (124, 118, 103), button, 1, border_radius=5)
        draw_text(controls, 'Về trang chủ', (80, 475), 17)
        draw_text(controls, 'Giữ 1 ngón để xác nhận', (80, 497), 12, MUTED, bold=False)
        draw_text(controls, '2 ngón · Chơi lại chuyến đò cuối', (65, 541), 15, MUTED, bold=False)
        return title, controls

    def draw_finale_poster(self, now, point_progress):
        if getattr(self, '_finale_since', None) is None:
            self._finale_since = now
            self._finale_previous = self.frame.copy()
        age = now - self._finale_since
        if age < .45:
            self.frame.blit(self._finale_previous, (0, 0))
            self.fade(age / .45)
            return

        self._finale_previous = None
        self.frame.blit(self.finale_poster, (0, 0))
        self.fade(1 - (age - .45) / 1.05)
        for layer, start, duration in zip(self.finale_titles, (.95, 1.65), (.75, .45)):
            progress = max(0., min(1., (age - start) / duration))
            layer.set_alpha(round(255 * progress * progress * (3 - 2 * progress)))
            self.frame.blit(layer, (0, 0))
        if age >= 1.65 and point_progress > 0:
            width = round(228 * min(1., point_progress))
            pygame.draw.rect(self.frame, (210, 196, 162), (71, 515, width, 2))

    def guild_homecoming(self,game,target,point_progress=0.):
        self.frame.blit(self.meeting_art,(-round(game.camera*WORLD_SCALE),0))
        floor=self.ground(game.floor)
        tint=(250,248,244)
        self.draw_dojo_class(game,floor,tint)
        self.actor(f'school_master_{int(game.time*2.2)%4}',
                   self.project_x(game.scene.waypoint+39,game.camera),floor-25,165,-1,tint)
        self.actor(self.equipped_pose(game,'man2_bach_8'),self.project_x(game.x,game.camera),floor,
                   self.hero_height('man2_bach_8'),1,tint)
        for i,name in enumerate(('hai','lam')):
            self.actor(f'veteran_sneak_{name}_0',self.project_x(game.x-220-170*i,game.camera),
                       floor+(8,0)[i],171,1,tint)
        self.panel(pygame.Rect(35,30,510,57),240)
        self.text('An Nghĩa Đường · Trở về',55,47,27,GOLD)
        if game.finale_completed:
            pose=f'school_hai_{int(game.time*4.5)%12}'
            self.actor(pose,self.project_x(game.x+180,game.camera),floor+10,171,-1,tint)
        if game.dialogue>=0:
            self.dialogue(game,point_progress)
        elif game.finale_completed:
            self.panel(pygame.Rect(265,548,750,150),245)
            self.text('Tam Giang đã yên sóng',640,565,36,GOLD,'midtop')
            self.text('Ba thuyền về làng. Ở sân võ, Bách bắt đầu dạy lớp môn sinh đầu tiên.',640,620,19,IVORY,'midtop')
            self.text('1 ngón · Về menu     /     2 ngón · Chơi lại chuyến đò cuối',640,663,16,MUTED,'midtop')
        else:
            self.panel(pygame.Rect(292,553,696,142),245)
            self.text('Đã hoàn thành · Giữ An Nghĩa Đường' if game.defense_completed else 'Đã hoàn thành · Phá trại cứu huynh đệ' if game.siege_completed else 'Đã hoàn thành · Cứu dân chài',640,574,27,GOLD,'midtop')
            self.text('Bách cùng huynh đệ đã về võ đường an toàn.',640,620,19,IVORY,'midtop')
            self.text('2 ngón · Cứu ba thuyền     /     3 ngón · Tái đấu     /     1 ngón · Menu' if game.defense_completed else '2 ngón · Nhận nhiệm vụ mới     /     1 ngón · Về menu',640,660,19,MUTED,'midtop')
        if game.travel:
            self.fade(1-min(1.,max(0.,game.travel.elapsed-game.travel.fade_out)/.45))
        target.blit(self.frame,(0,0))

    def meeting(self,game,target,point_progress=0.):
        self.frame.blit(self.meeting_art,(-round(game.camera*WORLD_SCALE),0))
        floor=self.ground(game.floor)
        tint=(255,250,245)
        self.draw_dojo_class(game,floor,tint)
        elapsed=game.time-game.contract_start
        speaking=game.dialogue!=1
        beat=(0,1,2,3,4,5,4,3,2,1,0,0)
        frame=beat[int(elapsed*2.8)%len(beat)] if speaking else 0
        self.actor(f'school_master_{frame}',self.project_x(game.scene.waypoint+39,game.camera),floor-65,self.school_height(floor,floor-65),-1,tint)
        self.actor('school_walk_0',self.project_x(game.scene.waypoint-140,game.camera),floor-45,self.school_height(floor,floor-45),1,tint)
        self.actor(f'school_hai_{int(game.time*4.5)%12}',
                   self.project_x(game.scene.waypoint+300,game.camera),floor-42,self.school_height(floor,floor-42),-1,tint)
        self.actor(f'school_lam_{int(game.time*4.5+4)%12}',
                   self.project_x(game.scene.waypoint+455,game.camera),floor-65,self.school_height(floor,floor-65),-1,tint)
        self.panel(pygame.Rect(35,30,398,57),230)
        self.text('An Nghĩa Đường · Nhận nhiệm vụ',55,47,22,GOLD)
        self.dialogue(game,point_progress)
        target.blit(self.frame,(0,0))

    def dojo_time_passage(self,game,target):
        progress=min(1.,max(0.,(game.time-game.later_since)/2.8))
        eased=progress*progress*(3-2*progress)
        destination=game.scene.waypoint-140
        camera=(game.scene.waypoint-480)*eased
        floor=self.ground(game.floor)
        tint=(255,250,245)
        self.frame.blit(self.meeting_art,(-round(camera*WORLD_SCALE),0))
        self.draw_dojo_class(game,floor,tint,camera=camera)
        project=lambda wx:self.project_x(wx,camera)
        self.actor('school_master_0',project(game.scene.waypoint+39),floor-65,
                   self.school_height(floor,floor-65),-1,tint)
        for name,offset,depth in (('hai',300,42),('lam',455,65)):
            frame=int(game.time*4.5+(4 if name=='lam' else 0))%12
            self.actor(f'school_{name}_{frame}',project(game.scene.waypoint+offset),
                       floor-depth,self.school_height(floor,floor-depth),-1,tint)
        wx=game.x+(destination-game.x)*eased
        approach=max(0.,(eased-.91)/.09)
        feet=floor-45*approach
        pose=f'school_walk_{int((wx-game.x)/6)%12}' if progress<.98 else 'school_walk_0'
        self.actor(pose,project(wx),feet,self.school_height(floor,feet),1,tint)
        self.school_dust(project(wx),feet,(game.time*2.3)%1,.25)
        if .12<progress<.88:
            self.panel(pygame.Rect(386,46,508,86),227)
            self.text('Một thời gian sau…',640,58,27,IVORY,'midtop')
            self.text('Thầy Đặng Hổ gọi Bách tới chính điện.',640,101,19,GOLD,'midtop')
        target.blit(self.frame,(0,0))

    def world_backdrop(self,stage,width):
        if stage in PANORAMA_SOURCES:
            directory=ROOT/'assets'/'bg'
            panorama=directory/f'panorama_{stage}_{width}.png'
            if panorama.is_file():
                baked_at=panorama.stat().st_mtime_ns
                if all((directory/name).stat().st_mtime_ns<=baked_at for name in PANORAMA_SOURCES[stage]):
                    art=pygame.image.load(panorama)
                    if art.get_size()==(width,SIZE[1]):
                        return art.convert()
        # One surface uses the same pixel scale as floor props. The viewport
        # can move from either end without resizing individual buildings.
        world=pygame.Surface((width,SIZE[1]))
        if stage==7:
            # Keep the prison building at its original aspect ratio. Extend the
            # approach with an existing road rather than stretching the hut.
            camp=self.route_panel(stage)
            camp=pygame.transform.smoothscale(camp,(round(camp.get_width()*720/camp.get_height()),720))
            road=self.route_panel(2)
            road=pygame.transform.smoothscale(road,(width,720))
            world.blit(road,(0,0))
            left=width-camp.get_width()
            camp=camp.convert_alpha()
            alpha=pygame.surfarray.pixels_alpha(camp)
            alpha[:90,:]=np.linspace(0,255,90,dtype=np.uint8)[:,None]
            del alpha
            world.blit(camp,(left,0))
            return world
        if stage==5:
            art=self.route_panel(stage)
            height=round(art.get_height()*width/art.get_width())
            panel=self.resize_art(art,(width,height))
            world.blit(panel,(0,-round(max(0,height-SIZE[1])*.75)))
            return world
        if stage==6:
            # Preserve architecture proportions: two native-height paintings,
            # with only the matching bamboo/road edges overlapped.
            world.fill((43,63,85))
            entry=pygame.transform.smoothscale(self.market_entry,
                (round(self.market_entry.get_width()*720/self.market_entry.get_height()),720))
            landing=pygame.transform.smoothscale(self.market_panorama,
                (round(self.market_panorama.get_width()*720/self.market_panorama.get_height()),720))
            start=width-landing.get_width()
            world.blit(entry,(0,0))
            # Match both dirt-road horizons. A short edge blend avoids the old
            # ghosted houses caused by superimposing hundreds of scenery pixels.
            world.blit(landing,(start,0),(0,0,landing.get_width(),15))
            overlap=24
            landing=landing.convert_alpha()
            alpha=pygame.surfarray.pixels_alpha(landing)
            alpha[:overlap,:]=np.linspace(0,255,overlap,dtype=np.uint8)[:,None]
            del alpha
            world.blit(landing,(start,15))
            return world
        if stage in (1,9):
            # Three new, equally projected road paintings; no swap on dismount.
            overlap=300
            original_width=SIZE[0]+round((PASS_BASE_LENGTH-SIZE[0])*WORLD_SCALE)
            panel_width=math.ceil((original_width+2*overlap)/3)
            for i,name in enumerate(('mountain','ridge','forest')):
                filename={'mountain':'thien_ly_mountain_v3.png','ridge':'thien_ly_ridge_v2.png','forest':'thien_ly_camp_v3.png'}[name]
                source=pygame.image.load(ROOT/'assets/bg'/filename)
                panel=self.resize_art(source,(panel_width,SIZE[1]))
                left=i*(panel_width-overlap)
                if i:
                    for x in range(overlap):
                        column=panel.subsurface((x,0,1,SIZE[1])).copy()
                        t=x/(overlap-1)
                        column.set_alpha(round(255*t*t*(3-2*t)))
                        world.blit(column,(left+x,0))
                    world.blit(panel,(left+overlap,0),(overlap,0,panel_width-overlap,SIZE[1]))
                else:
                    world.blit(panel,(left,0))
            if width>original_width:
                left=original_width-260
                art=self.route_panel(2)
                art=art.subsurface((art.get_width()//2,0,art.get_width()-art.get_width()//2,art.get_height()))
                tail=self.resize_art(art,(width-left,SIZE[1]))
                for x in range(260):
                    column=tail.subsurface((x,0,1,SIZE[1])).copy()
                    u=x/259
                    column.set_alpha(round(255*u*u*(3-2*u)))
                    world.blit(column,(left+x,0))
                world.blit(tail,(left+260,0),(260,0,tail.get_width()-260,SIZE[1]))
            return world
        return pygame.transform.smoothscale(self.route_panel(stage),(width,SIZE[1]))

    @staticmethod
    def rescue_daylight(art,*,forest=False):
        """Grade each painted panel once, before stretching it across the world."""
        rgb=pygame.surfarray.array3d(art).astype(np.float32)
        luma=rgb @ np.array((.2126,.7152,.0722),dtype=np.float32)
        if forest:
            fill=(1.-luma/255.)*5.
            shade=luma[...,None]+(rgb-luma[...,None])*.86
            grade=shade+fill[...,None]*np.array((.77,1.05,1.34),dtype=np.float32)
        else:
            height=np.linspace(0.,1.,art.get_height(),dtype=np.float32)[None,:]
            # The cooler tint follows bright air and clouds, leaving timber and foliage legible.
            horizon=np.clip((.49-height)/.24,0.,1.)
            horizon=horizon*horizon*(3.-2.*horizon)
            airy=np.clip((luma-119.)/96.,0.,1.)*horizon
            warmth=np.clip((rgb[...,0]-rgb[...,2]+8.)/52.,0.,1.)
            shoulder=np.maximum(luma-181.,0.)*(.08+.17*airy)
            chroma=.78-.34*airy
            grade=(luma-shoulder)[...,None]+(rgb-luma[...,None])*chroma[...,None]
            grade+=(airy*(.52+.48*warmth))[...,None]*np.array((-14.,-.5,13.),dtype=np.float32)
            sunlight=airy*np.clip((luma-183.)/56.,0.,1.)*np.clip((rgb[...,1]-rgb[...,2]-13.)/35.,0.,1.)
            grade+=sunlight[...,None]*np.array((8.,2.,-5.),dtype=np.float32)
        return pygame.surfarray.make_surface(np.rint(np.clip(grade,0.,255.)).astype(np.uint8))

    @property
    def modern(self):
        hud = getattr(self, '_modern_hud', None)
        if hud is None:
            from game.hud_modern import ModernHUD
            hud = ModernHUD(self)
            self._modern_hud = hud
        return hud

    def draw(self, game, target, *, bot='', camera=None, cam_ctrl=None, menu=False, camera_status='', waiting=False,
             checkpoint=None, confirmation=0., lane=0, point_progress=0.,
             menu_stage='main', stage_blend=1.0, pose='', guide_open=False, control_mode='1hand'):
        cam_pose = pose
        self.modern.control = control_mode
        if (not menu and game.index == 0 and game.home_return and game.finale_completed
                and game.mode == 'guild_rest' and self.finale_poster is not None):
            self.draw_finale_poster(game.time, point_progress)
            target.blit(self.frame, (0, 0))
            return
        self._finale_since = self._finale_previous = None
        if menu:
            self.title_screen(game,checkpoint,cam_ctrl or camera,camera_status,waiting,confirmation,lane,
                              menu_stage=menu_stage,stage_blend=stage_blend,pose=cam_pose)
            target.blit(self.frame,(0,0))
            return
        if game.mode=='mission_reward' and not menu:
            if not hasattr(self,'armory_reward'):
                from game.mission_result_armory import ArmoryResultPreview
                self.armory_reward=ArmoryResultPreview(self,proposal=False)
            self.armory_reward.draw(game.reward_elapsed,self.frame,confirmation,game)
            self.webcam_tile(camera,camera_status,waiting,confirmation,lane,dialogue=True,pose=cam_pose)
            target.blit(self.frame,(0,0))
            return
        if game.index==0 and game.home_return and game.mode!='prepare' and not menu:
            self.guild_homecoming(game,target,point_progress)
            self.webcam_tile(camera,camera_status,waiting,confirmation,lane,dialogue=True,pose=cam_pose)
            target.blit(self.frame,(0,0))
            return
        if game.mode=='later' and not menu:
            self.dojo_time_passage(game,target)
            self.webcam_tile(camera,camera_status,waiting,confirmation,lane,dialogue=True,pose=cam_pose)
            target.blit(self.frame,(0,0))
            return
        if game.index==0 and game.dialogue>=0 and not menu:
            self.meeting(game,target,point_progress)
            self.webcam_tile(camera,camera_status,waiting,confirmation,lane,dialogue=True,pose=cam_pose)
            target.blit(self.frame,(0,0))
            return
        if game.mode=='prepare' and not menu:
            self.preparation(game,target,camera,camera_status,confirmation,lane)
            return
        travel=game.travel
        if travel and travel.fade_out<=travel.elapsed<travel.title_end:
            self.draw_travel(travel)
            if waiting:
                self.camera_label(camera_status,True)
            target.blit(self.frame,(0,0))
            return
        scene=game.scene
        stage=scene.map_id
        if self.scene_index!=(game.index,stage):
            self.scene_index=(game.index,stage)
            width=SIZE[0]+round(max(0,scene.length-SIZE[0])*WORLD_SCALE)
            self.env.set_stage(stage,lighting=RESCUE_LIGHTING.get(stage),background=self.world_backdrop(stage,width))
            if stage in (2,3,6,7,10):
                self.env.parts=[p for p in self.env.parts if p.kind=='mote'][:8]
            if stage==3:self.env.cfg.pop('moon',None)
            if scene.map_id==8:
                self.env.cfg={**self.env.cfg,'rain':False}
            self.env.last_t=None
        boss_half=ENEMIES['captain'][0]/2
        self.env.danger = .70 if any(e.kind=='captain' and 0<e.health<=boss_half for e in game.enemies) else .12 if game.flash else 0.
        span=max(1,scene.length-SIZE[0])
        self.env.update(game.time,game.camera*.45,travel_fraction=game.camera/span)
        self.frame.fill((25,24,27))
        self.env.draw_back(self.frame)
        if stage not in (2,3,7,10):
            self.ambience.backdrop(self.frame,game,self.env.pan)
        self.draw_landmarks(game)
        cam=game.camera
        if scene.map_id in (2,3,6,7,9,10) or game.index==7:
            self.depth_queue=[]
            self.world_overlay_queue=[]
        tint=tuple(max(0,min(255,round(v/5)*5)) for v in self.env.actor_tint())
        floor=self.ground(game.floor)
        if game.index==0:
            self.draw_dojo_class(game,floor,tint)
        if scene.map_id==9:
            foot=lambda wx, ground=floor: self.pass_ground(wx,ground)
            if game.tether_x and not game.dismounting:
                for i,wx in enumerate(game.tether_x):
                    self.actor(f'mount_park_{i}',self.project_x(wx,cam),foot(wx)-(0,*PASS_RIDER_DEPTHS)[i],
                               236,1,tint)
            if not game.found:
                self.actor('horse_idle',self.project_x(275,cam),foot(275),177,1,tint)
            self.pass_ally(game,1,foot)
            # The escort stays on its own raised lane; the player catches up on horseback.
            cart_world=game.cart_x
            cart=self.project_x(cart_world,cam)
            for escort,(offset,depth) in zip(game.enemies,PASS_ESCORT):
                if depth>20:
                    self.draw_enemy(escort,game,tint,False)
            self.convoy(cart,foot(cart_world)-18,cart_world,tint,game.chest_on_cart and game.action!='pickup',cart_world<scene.waypoint)

            if game.bridge_reveal is not None:
                age=game.time-game.bridge_reveal
                if .7<age<28.:
                    self.draw_pass_prison(game,age,floor,tint)
            post=self.project_x(PASS_LOOKOUT,cam)
            pygame.draw.line(self.frame,(82,59,39),(post,foot(PASS_LOOKOUT)),(post,foot(PASS_LOOKOUT)-43),7)
            pygame.draw.circle(self.frame,(170,136,83),(round(post),round(foot(PASS_LOOKOUT)-38)),6,2)
        elif scene.map_id==9:
            self.actor('horse_idle',self.project_x(2800,cam),floor,132,-1,tint)
        reflect = scene.map_id in (4,8)
        if game.index!=7:draw_residents(self,game,stage,floor,tint)
        if game.index==3:
            self.draw_tea_stall(game,floor,tint)
        self.draw_activity(game,floor,tint)
        if game.index in (5,6,7):draw_siege(self,game,floor,tint)
        if game.index==4:
            self.draw_pier(game,floor,tint)
        elif game.index==FINAL_SCENE:
            self.final_pier(game,floor,tint)
        if game.index==5:
            self.draw_tide(game)
        if scene.npc and game.index not in (1,4) and not game.practicing and (game.index not in (1,8) or not game.inspected):
            self.actor(('tu_offer' if game.elapsed<4 else 'tu_wait') if game.index==4 else 'school_master_0' if game.index==0 else scene.npc,self.project_x((scene.length-230 if game.index==1 else scene.waypoint+39),cam),floor-4,171 if game.index==0 else 157,-1,tint,reflect=reflect)
        if game.index==3:
            foot=lambda wx, ground=floor: self.market_foot(game,wx,ground)
            if game.tea_nearby:
                self.marker(self.project_x(MARKET_TEA_X,cam),floor-41,game.time)
        if game.practicing:
            self.draw_practice_field(game,floor)
        elif (game.index not in (2,4) and not game.escorting and not game.inspected and game.dialogue<0 and game.bridge_reveal is None
              and not (game.index==6 and game.cell_opened_at is not None)
              and not (game.index==1 and game.found==2 and (game.stalking or game.escort_blocks))
              and not (game.index==3 and game.found==1 and game.market_cart_moving)):
            mx=self.project_x(game.interaction_x,cam)
            my=foot(game.interaction_x) if stage==9 or game.index==3 else floor
            if game.index==3 and game.rope_target is not None:
                mx+=34
                my-=103
            self.marker(mx,my,game.time,fingers=2 if game.rope_target is not None else 1)
        elif game.clear and game.rescue_castoff is None and game.index<len(SCENES)-1 and game.index!=7:
            self.marker(self.project_x(scene.length-81,cam),floor,game.time,True)
        if not game.practicing:
            for slot,enemy in enumerate(game.enemies):
                if game.index==1 and slot<len(PASS_ESCORT) and PASS_ESCORT[slot][1]>20:
                    continue
                self.draw_enemy(enemy,game,tint,reflect)
        if game.index==1:
            self.pass_ally(game,0,foot)
        x=self.project_x(game.x,cam)
        age=game.action_total-game.action_time
        lean = 0
        if game.stalking:
            pose='bac_crouch'
            lean=game.facing*3*math.sin(game.time*6)
        elif game.action=='pickup':
            lift=age/.52
            pose='bac_crouch' if lift<.65 else 'bac_guard'
            lean=-game.facing*11*math.sin(lift*math.pi)
        elif game.action=='dodge':
            phase=min(1.,age/game.action_total)
            pose='bac_crouch' if phase<.24 or game.carrying else 'bac_jump' if phase<.64 else 'bac_guard'
            lean=-game.dodge_direction*12*math.sin(math.pi*phase)
        elif game.action=='hurt':
            pose='bac_ready'
            lean = 14*game.facing
        elif game.action=='heavy':
            pose='bac_wind' if age<.29 else 'bac_strike' if age<.49 else 'bac_guard' if age<.59 else 'bac_ready'
            lean=-8*game.facing if age>.29 else 0
        elif game.action=='light':
            pose='bac_ready' if age<.06 else 'bac_wind' if age<.135 else 'bac_strike' if age<.28 else 'bac_ready'
        elif game.guarding:
            pose='bac_guard'
        elif game.moving:
            pose=f'stride_{int(game.walk_cycle/12)%8}'
        else:
            pose='bac_ready'
        if (game.index in (2,3) or game.index==1 and game.bridge_reveal is not None) and not game.uses_dao and not game.action and not game.guarding:
            if game.sword_draw==0 and game.moving:
                pose=f'man2_bach_{int(game.walk_cycle/12)%8}'
            elif game.sword_draw<1 or not game.moving:
                pose=f'man2_bach_{min(11,8+int(game.sword_draw*4))}'
        if game.action in ('light','heavy'):
            progress=age/game.action_total
            lean+=game.facing*(8*math.sin(progress*2*math.pi)-4*math.sin(progress*math.pi))
        if not game.boxing and not game.uses_dao and game.action in ('light','heavy','dodge'):
            progress=min(1.,age/game.action_total)
            lean=0
            if game.action=='dodge':
                # Open out of the tuck before the landing counter connects at 72%.
                keys=((0,'tumble',0),(.09,'tumble',1),(.18,'tumble',2),(.29,'tumble',3),
                      (.41,'tumble',4),(.52,'tumble',5),(.61,'land',0),(.67,'land',1),
                      (.71,'land',2),(.76,'land',3),(.85,'land',4),(.94,'land',5))
                _,part,frame=next(k for k in reversed(keys) if progress>=k[0])
                if game.carrying and part=='land':
                    frame=0 if progress<.8 else 5
                pose=f'paint_{part}_{frame}'
            else:
                phases=(0,.09,.21,.345,.55,.8) if game.action=='light' else (0,.14,.29,.433,.56,.76)
                frame=sum(progress>=threshold for threshold in phases)-1
                pose=f'paint_{game.action}_{frame}'
                # The hips lead into contact, then settle over the planted foot.
                hip_curve=(0,-3,1,11,8,0,0) if game.action=='light' else (0,-5,-8,5,12,6,0)
                end=phases[frame+1] if frame<5 else 1.
                u=(progress-phases[frame])/max(.001,end-phases[frame])
                u=u*u*(3-2*u)
                x+=game.facing*(hip_curve[frame]+u*(hip_curve[frame+1]-hip_curve[frame]))
        form_lift=0.
        if game.action=='sword_form':
            form=game.active_form
            form_index=SWORD_FORMS.index(form)
            finish=form.duration-form.contact
            keys=(0,form.contact*.22,form.contact*.52,form.contact*.79,
                  form.contact,form.contact+finish*.55)
            frame=sum(age>=key for key in keys)-1
            prefix='form_dao' if game.uses_dao else 'form_cut'
            pose=f'{prefix}_{form_index}_{frame}'
            # Ease onto the arc and let the planted foot settle before returning to idle.
            apex=form.contact*.59
            landing=form.contact+finish*.42
            air=min(1.,max(0.,age/landing))
            peak=apex/landing
            lift_phase=.5*air/peak if air<peak else .5+.5*(air-peak)/(1-peak)
            form_lift=FORM_HOPS[form_index]*math.sin(math.pi*lift_phase)**1.35
            lean=game.facing*math.sin(math.pi*age/form.duration)*(7 if form_index in (1,2,4) else -4)
        passenger_scale=1.
        if game.index==4 and game.elapsed<FERRY_CROSSING+FERRY_LANDING:
            bx,by,depth=self.ferry_position(game,floor)
            step=max(0.,(game.elapsed-FERRY_CROSSING)/FERRY_LANDING)
            ease=step*step*(3-2*step)
            x=(bx+25)*(1-ease)+x*ease
            floor=(by-8)*(1-ease)+floor*ease-3*math.sin(math.pi*step)
            pose=f'veteran_bach_walk_{int(step*24)%12}' if step>0 else 'veteran_bach_idle_0'
            height=171
        if stage==10:
            floor=self.ford_ground(game.x,floor)
        if stage==9 or game.index==3:
            floor=foot(game.x)
        boarding_lift=0.
        if game.rescue_castoff is not None:
            bx,by,cast,away=self.rescue_boat_position(game)
            boarding=min(1.,cast/RESCUE_BOARDING_TIME)
            eased=boarding*boarding*(3-2*boarding)
            depth=1.-.10*away
            x+=(bx-78*depth-x)*eased
            onto_boat=max(0.,(boarding-.32)/.68)
            onto_boat=onto_boat*onto_boat*(3-2*onto_boat)
            floor+=(by-7*depth-floor)*onto_boat
            boarding_lift=7*math.sin(math.pi*boarding)
            if not game.uses_dao:
                board_poses=(8,0,2,5,7,8)
                pose=f'man2_bach_{board_poses[min(5,int(boarding*6))]}'
            else:
                pose=f'stride_{min(7,int(eased*8))}' if boarding<1 else 'bac_ready'
            passenger_scale=1.-eased*(1.-.85*depth)
        lift=form_lift+boarding_lift
        if game.action=='dodge' and not game.boxing:
            lift=53*math.sin(math.pi*min(1.,phase/.64)) if not game.uses_dao else 32*math.sin(math.pi*min(1.,phase/.72))
        if game.bridge_reveal is not None:
            pose='bac_ready'
        if game.dismounting:
            pose=f'mount_descend_bach_{min(7,int((game.time-game.lookout_at)/PASS_DISMOUNT_TIME*8))}'
            x=self.project_x(game.tether_x[0],cam)
        elif game.mounted:
            pose=f'canter_{int(game.x/19)%6}' if game.moving else 'ride_idle'
        if (game.boxing and not (game.mounted or game.stalking
                                 or game.rescue_castoff is not None or game.bridge_reveal is not None)
                and game.action!='pickup'):
            pose,lean=self.boxing_pose(game,age)
        elif game.action=='switch_style' and not game.uses_dao:
            pose=f'man2_bach_{min(11,8+int(age/game.action_total*4))}'
        facing=game.facing
        if game.tea_since is not None:
            pose,depth,facing,lean=self.tea_pose(game)
            floor-=51*depth
        height=236 if game.dismounting else 181 if game.mounted else 166 if pose.startswith('stride_') else 175 if pose.startswith(('man2_bach_','tea_bach_')) else 188
        if game.stalking and not game.dismounting:
            pose=f'veteran_sneak_bach_{4+int(game.walk_cycle/16)%4 if game.moving else 3}'
            height=171
            lean=0.
            lift=0.
        holding=game.carrying or game.action=='pickup'
        if holding:
            pose=f'veteran_carry_{1+int(game.walk_cycle/13)%11 if game.moving else 0}' if game.carrying else 'man2_bach_0'
            height=171
            lean=0.
            lift=0.
        if game.index==0 and not game.dojo_departing:
            height=171
            lean=0.
            pose='school_cut_0' if game.practice>=3 else 'school_jab_0'
            if game.action in ('light','heavy'):
                contact=game.boxing_move.contact if game.boxing_move else .29 if game.action=='heavy' else .135
                step=self.school_attack_frame(age,game.action_total,contact)
                move=game.boxing_move.sprite if game.boxing_move else 'chop' if game.action=='heavy' else 'cut'
                pose=f'school_{move}_{step}'
            elif game.action=='dodge':
                step=min(11,int(age/max(.01,game.action_total)*12))
                pose=f'school_{game.practice_acrobat}_{step}'
                if game.practice_acrobat=='roll':
                    facing=game.dodge_direction
                lift=0.
            elif game.moving:
                pose=f'school_walk_{int(game.walk_cycle/6)%12}'
        elif game.index==0:
            if not game.action:
                pose=f'man2_bach_{int(game.walk_cycle/12)%8}' if game.moving else 'man2_bach_8'
                standing=self.sprites['man2_bach_8'].get_bounding_rect(min_alpha=90).height
                height=171*self.sprites[pose].get_height()/standing
            else:
                height=171
        if game.action=='martial_form':
            move=game.active_martial
            pose=f'kungfu_{move.sprite}_{min(23,int(age/move.duration*24))}'
            height=171
            lean=0.
        elif game.action=='lien_hoan':
            _,move,local=lien_hoan_phase(age)
            pose=f'kungfu_{move.sprite}_{min(23,int(local/move.duration*24))}'
            height=171
            lean=0.
        elif game.action=='unlock_cell':
            pose='bac_crouch'
            height=171
            lean=0.
        elif game.action=='draw_return':
            pose=f'man2_bach_{min(11,8+int(age/.22*4))}'
            height=171
            lean=0.
        if game.index==1 and game.mounted:
            if game.horse_rear_time:
                progress=1-game.horse_rear_time/game.horse_rear_total
                pose=f'mount_rear_{min(23,int(progress*24))}'
            else:
                pose=f'mount_bach_{int(game.horse_stride/16)%12}' if game.moving else 'mount_rear_0'
            height=236
            lean=self.pass_pitch(game.x)
            lift=1.6*max(0.,math.sin(game.horse_stride*math.tau/96)) if game.moving else 0.
        if game.index==1 and game.bridge_reveal is not None and game.dialogue>=0:
            delivery=game.time-game.bridge_reveal
            pose=f'veteran_drop_{min(11,int(delivery/1.5*12))}' if delivery<1.5 else 'veteran_bach_idle_0'
            lean=0.
            lift=0.
        elif game.index==1 and game.bridge_reveal is not None and not game.moving and not game.action:
            pose='veteran_bach_idle_0'
            lean=0.
        if game.index>=1 and not (game.mounted or game.dismounting):
            height=self.hero_height(pose)
        if game.index>=1 and game.moving and not game.uses_dao and not (game.action or game.boxing or game.guarding or game.mounted or game.stalking or game.carrying or game.tea_since is not None or game.rescue_castoff is not None):
            pose=f'veteran_bach_{game.gait}_{int(game.gait_phase*12)%12}'
            height=171
            lean=0.
            lift=0.
        lift+=game.air_height*WORLD_SCALE
        slide,impact_lean=self.contact_motion(game,game.time)
        x+=slide
        lean=impact_lean if game.action=='hurt' else lean+impact_lean
        self.actor(pose if game.index==0 and not game.dojo_departing else self.equipped_pose(game,pose),x,floor,
                   passenger_scale*height,facing,tint,lean=lean,reflect=reflect,lift=lift,shadow=game.rescue_castoff is None)
        self.contact_particles(game,game,floor)
        if game.index in (3,FINAL_SCENE):
            bx,by,_,away=self.rescue_boat_position(game)
            self.rescue_boat_layer(self.rescue_gunwale,bx,by,away,front=True)
        elif game.index==4:
            bx,by,_=self.ferry_position(game,self.ground(game.floor))
            self.rescue_boat_layer(self.rescue_gunwale,bx,by,0.,front=True)
        if game.index==1 and game.found==2:
            carrier=game.chest_owner
            if game.action=='pickup':
                lift=1 if game.carrying else min(1.,age/.52)
                lift=lift*lift*(3-2*lift)
                hand=x+game.facing*12
                source=self.project_x(game.interaction_x,cam)
                base=87 if game.chest_on_cart else 0
                cx=source+(hand-source)*lift
                cart_floor=foot(game.interaction_x)
                cy=(cart_floor-base)*(1-lift)+(floor-48)*lift
                depth=(floor if lift>.05 else cart_floor-18)+.1
                self.depth_base=depth
                self.loot_chest(cx,cy,tint)
                self.depth_base=None
                if lift>.88:
                    hands=pygame.Surface((64,32),pygame.SRCALPHA)
                    for side in (-1,1):
                        grip=(32+side*20,17)
                        elbow=(round(grip[0]+side*6),round(grip[1]-9))
                        pygame.draw.line(hands,(61,65,54),elbow,grip,6)
                        pygame.draw.ellipse(hands,(155,112,76),(grip[0]-3,grip[1]-3,7,5))
                    self.world_image(hands,(round(cx)-32,round(cy)-26),depth)
            elif not game.chest_on_cart and not game.carrying:
                wx=carrier.x if carrier else game.chest_x
                if game.bridge_reveal is not None:
                    if game.time-game.bridge_reveal>=1.5:
                        self.loot_chest(self.project_x(game.chest_x,cam),foot(game.chest_x),tint)
                else:
                    drop=game.chest_air/.42
                    height=51 if carrier else 51*drop+13*math.sin(math.pi*drop)
                    self.loot_chest(self.project_x(wx,cam),foot(wx)-height,tint)
        if game.index!=7:draw_residents(self,game,stage,self.ground(game.floor),tint,front=True)
        self.flush_world_actors()
        self.env.draw_front(self.frame)
        if stage!=2:
            self.ambience.foreground(self.frame,game)
        for born,wx in game.dust:
            elapsed=game.time-born
            if 0<=elapsed<.45:
                self.school_dust(self.project_x(wx,cam),self.pass_ground(wx,self.ground(game.floor)) if game.index==1 else self.ground(game.floor),elapsed/.45)
        for born,wx,depth,strength in game.hoof_dust:
            elapsed=game.time-born
            if 0<=elapsed<.7:
                dust_floor=self.pass_ground(wx,floor) if game.index==1 else floor
                self.horse_dust(self.project_x(wx,cam),dust_floor-depth,elapsed/.7,strength)
        for p in game.sparks:
            if p.life>0:
                at=(self.project_x(p.x,cam),floor+(p.y-game.floor)*WORLD_SCALE)
                fade=max(.15,min(1.,p.life*3.3))
                color=tuple(round(v*fade) for v in p.color)
                pygame.draw.aaline(self.frame,color,at,(at[0]-p.vx*.022,at[1]-p.vy*.022))
        if game.index==1 and game.found==2 and game.bridge_reveal is None:
            if game.carrying:
                label,anchor='Giao rương cho Hai Ngạnh',x
            elif game.chest_owner:
                label,anchor='Đang giữ rương',self.project_x(game.chest_owner.x,cam)
            else:
                label=(f'Hộ tiêu · còn {len(game.living)}/10' if game.escort_blocks and not game.stalking else 'Rương trên xe') if game.chest_on_cart else 'Rương rơi'
                anchor=self.project_x(game.cart_x if game.chest_on_cart else game.chest_x,cam)
            if 90<anchor<1190:
                tag_y=self.ground(game.floor)-185
                width=self.fonts[16].size(label)[0]+20
                self.panel(pygame.Rect(round(anchor-width/2),round(tag_y),width,27),214)
                self.text(label,anchor,tag_y+13,16,GOLD,'center')
                pygame.draw.polygon(self.frame,GOLD,[(anchor-4,tag_y+30),(anchor+4,tag_y+30),(anchor,tag_y+36)])
        dt=0. if self.zoom_time is None else min(.1,max(0.,game.time-self.zoom_time))
        self.zoom_time=game.time
        zoom=1.10 if game.index in (1,2,3) and game.living and (game.index==1 and game.ambush_time is not None or game.index==2 and any(abs(e.x-game.x)<250 for e in game.living) or game.index==3 and game.market_alert==3 and any(abs(e.x-game.x)<250 for e in game.living)) else 1.
        if game.index==7 and any(e.entry_at is None and abs(e.x-game.x)<280 for e in game.living):
            zoom=1.07
        self.combat_zoom+=(zoom-self.combat_zoom)*(1-math.exp(-dt*3))
        if self.combat_zoom>1.002:
            crop=pygame.Rect(0,0,round(1280/self.combat_zoom),round(720/self.combat_zoom))
            crop.center=(round(max(595,min(685,x))),round(360+min(1.,(self.combat_zoom-1)/.10)*30))
            crop.clamp_ip(self.frame.get_rect())
            # Both render targets are opaque. Resize their packed pixels directly.
            if self.frame.get_bytesize()==4 and self.camera_zoom.get_masks()==self.frame.get_masks():
                h,w=SIZE[1],SIZE[0]
                source=np.ndarray((h,w,4),np.uint8,buffer=self.frame.get_buffer(),strides=(self.frame.get_pitch(),4,1))
                dest=np.ndarray((h,w,4),np.uint8,buffer=self.camera_zoom.get_buffer(),strides=(self.camera_zoom.get_pitch(),4,1))
                cv2.resize(source[crop.top:crop.bottom,crop.left:crop.right],SIZE,dst=dest,interpolation=cv2.INTER_LINEAR)
                del source,dest
            else:
                pygame.transform.smoothscale(self.frame.subsurface(crop),SIZE,self.camera_zoom)
            self.frame,self.camera_zoom=self.camera_zoom,self.frame
        prompt = game.point_prompt if not bot else None
        if prompt:
            anchor_x, anchor_y = x, floor-232
            if self.combat_zoom>1.002:
                anchor_x = (anchor_x-crop.left)*SIZE[0]/crop.width
                anchor_y = (anchor_y-crop.top)*SIZE[1]/crop.height
            self.interaction_hint(prompt,anchor_x,anchor_y,point_progress)
        if game.index in (8, FINAL_SCENE):
            self.modern.storm_atmosphere(game)
        self.hud(game,bot,0. if point_progress else confirmation)
        if game.mode!='play':
            self.overlay(game)
        elif game.dialogue>=0:
            self.dialogue(game,point_progress)
        elif not travel:
            if game.practicing:
                self.practice_guide(game)
            else:
                self.route_guide(game,local_prompt=bool(prompt))
        if camera is not None or camera_status:
            self.webcam_tile(camera,camera_status,waiting,confirmation,lane,
                             dialogue=game.dialogue>=0 or game.mode!='play',pose=cam_pose)
        if travel:
            opacity = travel.elapsed/travel.fade_out if travel.elapsed<travel.fade_out else (
                (travel.finish-travel.elapsed)/(travel.finish-travel.title_end))
            self.fade(opacity)
        if guide_open:
            self.modern.guide_overlay(game)
        target.blit(self.frame,(0,0))

    def camera_label(self,status,waiting):
        width=self.fonts[19].size(status)[0]+32
        self.panel(pygame.Rect(640-width//2,20,width,40),248)
        self.text(status,640,40,19,(246,176,146) if waiting else IVORY,'center')

    def webcam_image(self,camera,rect,lane):
        pygame.draw.rect(self.frame,(30,33,32),rect)
        if camera is None:
            return
        self.frame.blit(pygame.transform.scale(camera,rect.size),rect)
        boundary=(rect.left,rect.left+round(.39*rect.width),rect.left+round(.61*rect.width),rect.right)
        for x in boundary[1:3]:
            pygame.draw.line(self.frame,(221,206,171),(x,rect.top),(x,rect.bottom-1))
        i=lane+1
        pygame.draw.rect(self.frame,GOLD,(boundary[i],rect.top,boundary[i+1]-boundary[i],rect.height),2)

    def webcam_tile(self,camera,status,waiting,confirmation,lane,dialogue=False,pose=''):
        self.modern.webcam(camera,status,waiting,confirmation,lane,dialogue=dialogue,pose=pose)

    def draw_activity(self,game,floor,tint):
        draw=pygame.draw
        surface=self.frame
        project=lambda x: round(self.project_x(x,game.camera))
        y=round(floor)
        if game.index==2:
            wx=min(game.scene.length+330,455+game.elapsed*197)
            cx=project(wx)
            lane=y-104
            rolling=wx<game.scene.length+330
            distance=wx-455
            self.far_bank_escort(cx,lane,distance,tint,rolling,.83)
        elif game.index==3:
            self.draw_rescue_dock(game,y,tint)
        elif game.index==5 and game.scene.evidence:
            x=project(game.scene.evidence[0].x)
            for dx in (-48,50):
                draw.line(surface,(90,72,52),(x+dx,y),(x+dx,y-75),6)
            if game.found:
                for dx in (-48,50):
                    draw.lines(surface,(146,119,80),False,[(x+dx,y-65),(x+dx*.9,y-44),(x+dx*.75,y-35)],3)
            else:
                draw.lines(surface,(146,119,80),False,[(x-48,y-65),(x,y-58),(x+50,y-65)],3)
            if game.channel_opened_at is not None:
                age=max(0.,game.time-game.channel_opened_at-1.2)
                wx=min(game.scene.length+250,1300+age*120)
                bx=project(wx);by=420+1.1*math.sin(game.time*2.5)
                depth=.65
                image=pygame.transform.smoothscale(self.rescue_boat,(round(211*depth),round(42*depth)))
                self.world_image(image,image.get_rect(midbottom=(bx,by+9)),by-10)
                self.actor('veteran_civilian_exit2_0',bx-27,by-5,160*depth,1,tint,shadow=False)
                for i in range(3):
                    draw.aaline(surface,(144,167,161),(bx-70-i*12,by+8+i*3),(bx-91-i*17,by+9+i*3))
        elif game.index==6 and game.scene.evidence:
            x=project(game.scene.waypoint)
            self.actor('shackles',project(game.scene.evidence[0].x),y,43,1,tint)
            self.actor('dispatch',x,y,77,1,tint)
            if game.inspected or game.dialogue>=0:
                self.actor('order',x+27,y-38,34,1,tint)
        elif game.index==9:
            self.actor('river_map',project(game.scene.waypoint+5),y-35,52,1,tint)

    @staticmethod
    def market_foot(game,wx,floor):
        approach=min(1.,max(0.,(wx-game.scene.waypoint+337)/160))
        return floor-49*approach*approach*(3-2*approach)

    def rescue_boat_position(self,game):
        dock=self.project_x(game.scene.waypoint,game.camera)
        cast=max(0.,game.time-game.rescue_castoff) if game.rescue_castoff is not None else 0.
        away=min(1.,max(0.,(cast-RESCUE_UNMOOR_TIME)/(RESCUE_DEPART_TIME-RESCUE_UNMOOR_TIME)))
        glide=away*away*(2-away)
        bob=1.7*math.sin(game.time*3)+1.9*away*math.sin(game.time*4.4)
        if game.index==FINAL_SCENE:
            return dock-130-350*glide,551+bob-22*glide,cast,away
        return dock+230+213*glide,551+bob-19*glide,cast,away

    def final_pier(self,game,floor,tint):
        for i,wx in enumerate((-48,62,155)):
            age=max(0.,game.time-game.boat_departures[i]) if i<len(game.boat_departures) else 0.
            if i<2 and age>7:continue
            x=self.project_x(wx-12*age*age,game.camera)
            y=472+34*i+2*math.sin(game.time*2.4+i)-age*2
            away=min(1.,age/7)
            if i==2:x,y,_,away=self.rescue_boat_position(game)
            self.draw_rescue_water(x-85,x,y,age,away,game.time)
            self.rescue_boat_layer(self.rescue_boat,x,y,away)
            for j in range(2):
                self.actor(f'veteran_civilian_exit{(i+j)%3}_7',x+22+j*48,y-8,105+j*5,-1,tint,shadow=False)
            if i<2:self.rescue_boat_layer(self.rescue_gunwale,x,y,away,front=True)
        dock=self.project_x(game.scene.waypoint,game.camera)
        pygame.draw.polygon(self.frame,(109,83,55),[(dock-104,548),(dock-69,543),(dock+12,floor),(dock-22,floor+3)])
        for slot,(name,dx) in enumerate((('hai',-45),('lam',85))):
            x,y=dock+dx,floor-15
            if game.rescue_castoff is not None:
                bx,by,age,_=self.rescue_boat_position(game)
                progress=min(1.,age/RESCUE_BOARDING_TIME)
                blend=progress*progress*(3-2*progress)
                x+=(bx-30+35*slot-x)*blend
                y+=(by-10-y)*blend
            self.actor(f'school_{name}_{int(game.time*4)%12}',x,y,152,-1,tint,shadow=game.rescue_castoff is None)

    def rescue_boat_layer(self,image,bx,by,away,front=False):
        depth=1.-.10*away
        if away:
            image=pygame.transform.smoothscale(image,(round(image.get_width()*depth),round(image.get_height()*depth)))
        self.world_image(image,image.get_rect(midbottom=(round(bx),round(by+14*depth))),by+(30 if front else -20))

    @staticmethod
    def rescue_exit_progress(age,index):
        return min(1.,max(0.,(age-.18-index*.28)/1.38))

    @staticmethod
    def rescue_oar(bx,by,cast,depth):
        phase=((cast-RESCUE_UNMOOR_TIME)*1.5)%1.
        stroke=phase*math.tau
        reach=min(1.,max(0.,(cast-RESCUE_BOARDING_TIME)/.23))
        hand=(bx+48*depth,by-48*depth)
        blade=(hand[0]+(16+29*math.sin(stroke))*reach*depth,
               hand[1]+(53+12*math.cos(stroke))*reach*depth)
        return hand,blade,phase

    def draw_pass_prison(self,game,age,floor,tint):
        """Each member follows the curved branch, rather than a floating rigid row."""
        distance=(age-.7)*155-260
        queue,overlays=self.depth_queue,self.world_overlay_queue
        self.depth_queue=None
        self.world_overlay_queue=None
        end=game.scene.length

        def point(s):
            value=pass_prison_point(s)
            return None if value is None else (value[0],floor+value[1],value[2])

        actors=[]
        cart=point(distance)
        if cart:
            actors.append((cart[1],-1,distance,cart))
        offsets=(-600,-500,-400,-300,-200,-100,330,430,530,630,730,830)
        for i,offset in enumerate(offsets):
            s=distance+offset
            pose=point(s)
            if pose:
                actors.append((pose[1]+(-8,8)[i%2]*pose[2],i,s,pose))
        for feet,i,s,(wx,base,depth) in sorted(actors):
            x=self.project_x(wx,game.camera)
            if i<0:
                layer=self.prison_vehicle_layer
                layer.fill((0,0,0,0))
                original=self.frame
                self.frame=layer
                self.rescue_transport(360,220,s,tint,True,depth=depth)
                self.frame=original
                layer.set_alpha(round(255*min(1.,s/65)))
                self.frame.blit(layer,(round(x-360),round(base-220)))
            else:
                weapon='blade' if i%4==1 else 'spear'
                # The first brace poses include a short planted step; march cycles
                # use the matching armour and keep the same body size.
                frame=int(s/22+i*.7)%6
                march='dao' if weapon=='blade' else 'spear'
                self.actor(f'{march}_march_{frame}',x,feet,(170 if march=='dao' else 183)*depth,
                           1,tint,alpha=round(255*min(1.,s/65)))
        self.depth_queue,self.world_overlay_queue=queue,overlays

    def far_bank_escort(self,x,y,distance,tint,rolling,depth):
        for front in (False,True):
            if front:
                self.rescue_transport(x,y,distance,tint,rolling,depth=depth)
            for i,(offset,lane) in enumerate(PRISON_ESCORT):
                if (lane>0)!=front:
                    continue
                phase=distance/(13*depth)+i*1.7
                step=int(phase)%6 if rolling else 0
                weapon='dao' if i in (1,4) else 'spear'
                self.actor(f'{weapon}_march_{step}',x+offset*WORLD_SCALE*depth,
                           y+lane*depth,163*depth,1,tint,
                           lift=abs(math.sin(phase*math.pi/3))*1.6*depth if rolling else 0.)

    def rescue_transport(self,x,floor,distance,tint,rolling,*,depth=1.,release_age=None):
        if not -290<x<SIZE[0]+195:
            return
        draw=pygame.draw
        body,gate_rect,gate,wheels=self.rescue_wagon
        step=int(distance/7)%12
        bounce=1.15*math.sin(distance/10)*depth if rolling else 0.
        bottom=floor-bounce
        shadow=pygame.Surface((max(1,round(272*depth)),max(1,round(14*depth))),pygame.SRCALPHA)
        pygame.draw.ellipse(shadow,(40,31,23,62),shadow.get_rect())
        self.frame.blit(shadow,(round(x-125*depth),round(floor-10*depth)))
        if rolling:
            dust=pygame.Surface((round(370*depth),round(48*depth)),pygame.SRCALPHA)
            for k in range(18):
                age=(distance/75+k*.381966)%1
                source=(-79,59,198)[k%3]
                at=(round((source+146-age*48)*depth),round((40-age*(13+k%8))*depth))
                radius=max(1,round((2+6*age)*depth))
                pygame.draw.ellipse(dust,(163,139,103,round(47*math.sin(math.pi*age))),
                                   (at[0],at[1],radius*2,radius))
            self.frame.blit(dust,(round(x-146*depth),round(floor-43*depth)))
        self.actor(f'road_buffalo0_walk_{step}' if rolling else 'buffalo0',x+198*depth,floor,142*depth,1,tint)
        self.actor(f'road_porter0_walk_{(step+4)%12}' if rolling else 'porter0',x+263*depth,floor-4*depth,163*depth,1,tint)
        # A shaded cage interior follows the timber frame, including its suspension travel.
        pygame.draw.rect(self.frame,tuple(int(c*.135) for c in tint),
                         (round(x-117*depth),round(bottom-120*depth),round(207*depth),round(63*depth)))
        for i,seat in enumerate(RESCUE_CAPTIVE_POSITIONS):
            progress=0. if release_age is None else self.rescue_exit_progress(release_age,i)
            if progress>=.5:
                continue
            near_door=min(1.,progress*2)
            px=x+(seat+(38-seat)*near_door)*depth
            pose=f'veteran_civilian_exit{i}_{min(3,int(progress*8))}'
            self.actor(pose,px,bottom-58*depth,120*depth,1,tint,shadow=False)
        wagon=body.copy()
        opening=0. if release_age is None else min(1.,release_age/.39)
        opening=opening*opening*(3-2*opening)
        door_width=round(gate_rect.width*(1.-.86*opening))
        moving_gate=pygame.transform.smoothscale(gate,(door_width,gate_rect.height)) if opening else gate
        wagon.blit(moving_gate,(gate_rect.right-door_width,gate_rect.top))
        for hub,wheel in wheels:
            image=pygame.transform.rotate(wheel,-math.degrees(distance*.8/27)%360) if distance else wheel
            wagon.blit(image,image.get_rect(center=hub))
        wagon.fill((*tint,255),special_flags=pygame.BLEND_RGBA_MULT)
        if depth!=1.:
            wagon=pygame.transform.smoothscale(wagon,(round(wagon.get_width()*depth),round(wagon.get_height()*depth)))
        self.frame.blit(wagon,(round(x-142*depth),round(bottom-wagon.get_height())))
        pole=round(x-100*depth)
        base=round(bottom-116*depth)
        top=round(base-39*depth)
        wave=math.sin(distance/16)*3
        draw.line(self.frame,(76,56,40),(pole,base),(pole,top),2)
        draw.polygon(self.frame,(124,53,43),[(pole,top),(pole-16*depth,top+2*depth),
                     (pole-34*depth,top+(8+wave)*depth),(pole-15*depth,top+12*depth),(pole,top+15*depth)])
        draw.aaline(self.frame,(176,135,78),(pole,top+2),(pole-30*depth,top+(8+wave)*depth))
        if release_age is None:
            draw.line(self.frame,(184,146,93),(x+15*depth,bottom-87*depth),(x+54*depth,bottom-90*depth),max(1,round(3*depth)))
            draw.aaline(self.frame,(224,189,133),(x+15*depth,bottom-89*depth),(x+54*depth,bottom-92*depth))
        elif release_age<.46:
            loose=24*(release_age/.46)**2
            draw.aalines(self.frame,(198,165,109),False,
                         [(x+15,bottom-87),(x+25,bottom-88+loose*.4),(x+33,bottom-90+loose)])

    def draw_rescue_water(self,dock,bx,by,cast,away,time):
        draw=pygame.draw
        water=self.rescue_water
        water.fill((0,0,0,0))
        horizon=500
        local_y=by-horizon
        depth=1.-.10*away
        draw.ellipse(water,(41,64,61,43),
                     (round(bx-93*depth),round(local_y+7),round(187*depth),round(12*depth)))
        for i in range(12):
            phase=(time*.31+i*.193)%1.
            x=dock+122+(i*53)%274+14*phase
            y=57+(i*29)%127
            width=16+(i%4)*7+24*phase
            alpha=round(53*math.sin(math.pi*phase))
            draw.arc(water,(212,225,220,alpha),pygame.Rect(round(x),y,round(width),5),.16,math.pi-.16)
        if away:
            stern=bx-94*depth
            width=26+81*away
            for side in (-1,1):
                for i in range(4):
                    x=stern-i*11*away
                    y=local_y+6+side*(i*3+2)
                    alpha=round((94-i*13)*min(1.,away*3.4))
                    draw.aalines(water,(205,221,218,alpha),False,
                                 [(x,y),(x-width*.40,y+side*(4+i)),
                                  (x-width*.78,y+side*(7+2*i)),(x-width,y+side*(8+2*i))])
        if cast>=RESCUE_UNMOOR_TIME:
            _,blade,phase=self.rescue_oar(bx,by,cast,depth)
            if phase<.62:
                grow=phase/.62
                rx=blade[0]-18*grow
                ry=max(local_y+9,blade[1]-horizon)
                width=16+50*grow
                draw.ellipse(water,(215,229,225,round(104*(1-grow))),
                             pygame.Rect(round(rx-width/2),round(ry),round(width),round(5+8*grow)),1)
        self.frame.blit(water,(0,horizon))

    def draw_rescue_dock(self,game,y,tint):
        draw=pygame.draw
        surface=self.frame
        project=lambda wx: self.project_x(wx,game.camera)
        cart=game.market_cart_x
        cx=project(cart)
        freed=game.found==2
        age=game.time-game.rescue_released_at if game.rescue_released_at is not None else None
        queue,overlays=self.depth_queue,self.world_overlay_queue
        self.depth_queue=self.world_overlay_queue=None
        layer=self.prison_vehicle_layer
        layer.fill((0,0,0,0))
        original=self.frame
        self.frame=layer
        self.rescue_transport(360,220,cart-MARKET_CART_START,tint,game.market_cart_moving,release_age=age)
        self.frame=original
        self.depth_queue,self.world_overlay_queue=queue,overlays
        self.world_image(layer,(round(cx-360),round(y-236)),y-16)
        dock=project(game.scene.waypoint)
        bx,by,cast,away=self.rescue_boat_position(game)
        self.draw_rescue_water(dock,bx,by,cast,away,game.time)
        if away==0.:
            retract=max(0.,(cast-RESCUE_BOARDING_TIME)/(RESCUE_UNMOOR_TIME-RESCUE_BOARDING_TIME))
            far_x=(bx-69)+(dock+10-(bx-69))*retract
            far_y=(by-11)+(509-(by-11))*retract
            draw.polygon(surface,(114,82,50),[(dock+8,509),(dock+20,507),(far_x+12,far_y-1),(far_x,far_y)])
            draw.aaline(surface,(178,142,94),(dock+8,508),(far_x,far_y))
            draw.aaline(surface,(128,105,75),(dock+44,500),(far_x+3,far_y+13*(1-retract)))
        depth=1.-.10*away
        self.rescue_boat_layer(self.rescue_boat,bx,by,away)

        if freed:
            walk_distance=max(0.,game.rescue_x-RESCUE_CART)
            spread=.56+.44*min(1.,walk_distance/120)
            step_out=47*max(0.,1.-walk_distance/235)
            for i,(offset,seat) in enumerate(zip(RESCUE_OFFSETS,RESCUE_SEATS)):
                release=1. if age is None else self.rescue_exit_progress(age,i)
                if release<.5:
                    continue
                dismount=(release-.5)*2
                dismount=dismount*dismount*(3-2*dismount)
                wx=game.rescue_x+offset*spread
                threshold=game.scene.waypoint+seat-offset
                board=min(1.,max(0.,(game.rescue_x-threshold+150)/150))
                eased=board*board*(3-2*board)
                path_x=project(min(wx,game.scene.waypoint))+step_out
                px=path_x+(bx+((i-1)*52+26)*depth-path_x)*eased
                bank_y=self.market_foot(game,wx,y)-8
                py=bank_y+(by-9*depth-bank_y)*eased
                px+=(cx+38-px)*(1-dismount)
                py+=(y-74-py)*(1-dismount)
                walk=max(0.,wx-RESCUE_CART)
                walking=game.rescue_speed>3 and board<1
                if release<1.:
                    pose=f'veteran_civilian_exit{i}_{min(7,int(release*8))}'
                elif board>=1.:
                    pose=f'veteran_civilian_exit{i}_0'
                elif 0.<board<1.:
                    pose=f'veteran_civilian_exit{i}_{max(0,7-int(board*8))}'
                else:
                    pose=f'veteran_civilian_walk{i}_{int(walk/11+i*2)%8}'
                height=(120+(RESCUE_CAPTIVE_HEIGHTS[i]-120)*dismount)*(1.-eased*(1.-.88*depth))
                lift=math.sin(math.pi*board)*3+3*math.sin(math.pi*dismount)
                lean=0.
                self.actor(pose,px,py,height,1,tint,lift=lift,lean=lean,shadow=board<.8)
            if cast>=RESCUE_BOARDING_TIME:
                hand,blade,_=self.rescue_oar(bx,by,cast,depth)
                draw.line(surface,(125,91,54),hand,blade,4)
                draw.aaline(surface,(190,151,92),hand,blade)

    @staticmethod
    def ford_ground(world_x,floor):
        knots=((690,floor),(805,533.),(895,544.),(990,523.),(1100,floor))
        if world_x<=690 or world_x>=1100:return floor
        for a,b in zip(knots,knots[1:]):
            if world_x<=b[0]:
                u=(world_x-a[0])/(b[0]-a[0]);u=u*u*(3-2*u)
                return a[1]+(b[1]-a[1])*u
        return floor

    def ferry_position(self,game,floor):
        u=min(1.,game.elapsed/FERRY_CROSSING)
        travel=u*u*(3-2*u)
        return self.project_x(-180+540*travel,game.camera),575+1.2*math.sin(game.time*2.6),1.

    def draw_landmarks(self,game):
        stage=game.scene.map_id
        t=game.time
        if stage in (2,6,9):
            ground=lambda wx:self.pass_ground(wx,self.ground(game.floor))-17 if stage==9 else self.ground(game.floor)-25
            self.ambience.road_wind(self.frame,game,ground)
        if stage in (2,5,6,7,9,10):
            for i in range(5):
                flight=t*(29+i%2*6)
                x=(flight+i*39+175*math.sin(i*1.8)-game.camera*.13)%1450-80
                y=175+i*5+13*math.sin(t*.51+i*.7)
                beat=math.sin(t*(6+i*.27)+i*2)
                wing=1.2 if math.sin(t*.9+i)>.63 else beat*5
                pygame.draw.aalines(self.frame,(72,74,63),False,
                    [(x-8,y-wing),(x-4,y-wing*.8-1),(x,y),(x+4,y-wing*.75-1),(x+7,y-wing)])
        if stage in (5,2,7):
            x=self.project_x(game.scene.length-420,game.camera)
            y=self.ground(game.floor)-3
            self.ambience.pennant(self.frame,x,y-106,t,(126,71,49),.63)

    def draw_pier(self,game,floor,tint):
        bx,by,_=self.ferry_position(game,floor)
        cast=game.elapsed
        self.draw_rescue_water(bx-220,bx,by,cast,0.,game.time)
        self.rescue_boat_layer(self.rescue_boat,bx,by,0.)
        landed=max(0.,min(1.,(cast-FERRY_CROSSING)/FERRY_LANDING))
        if cast>FERRY_CROSSING-.5:
            deck=self.project_x(720,game.camera)
            pygame.draw.polygon(self.frame,(113,86,57),
                [(bx+83,by-7),(deck+10,floor-3),(deck+10,floor+4),(bx+83,by)])
        # The ferryman walks from her seat onto the same landing as Bach.
        if landed<1:
            ease=landed*landed*(3-2*landed)
            tx=(bx-65)*(1-ease)+self.project_x(800,game.camera)*ease
            ty=(by-9)*(1-ease)+floor*ease
            pose=f'veteran_civilian_walk2_{int(landed*24)%8}' if landed else 'veteran_civilian_exit2_0'
            self.actor(pose,tx,ty,160,1,tint,shadow=landed>.6)
        else:
            walk=min(game.scene.waypoint+150,800+max(0.,cast-FERRY_CROSSING-FERRY_LANDING)*250)
            moving=walk<game.scene.waypoint+150
            facing=1 if moving else -1
            if game.pier_order_at is not None:
                walk=max(800.,game.pier_order_x-(game.time-game.pier_order_at)*130)
                moving=walk>800
                facing=-1
            pose=f'veteran_civilian_walk2_{int((walk-800)/11)%8}' if moving else 'veteran_civilian_exit2_7'
            self.actor(pose,self.project_x(walk,game.camera),floor-12,160,facing,tint)
        if cast<FERRY_CROSSING:
            stroke=cast*1.6
            hand=(bx-66,by-44)
            tip=(bx-92+25*math.sin(stroke),by+18+7*math.cos(stroke))
            pygame.draw.line(self.frame,(128,94,59),hand,tip,3)
            pygame.draw.ellipse(self.frame,(172,198,192),(tip[0]-8,tip[1]-2,22,5),1)
        if game.scene.evidence and not game.found:
            self.actor('half_tally',self.project_x(game.scene.evidence[0].x,game.camera),floor,27,1,tint)

    @staticmethod
    def school_height(floor,feet):
        depth=max(0.,min(1.,(feet-floor+170)/170))
        return 171*(.90+.10*depth)

    @staticmethod
    def school_attack_frame(age,duration,contact):
        if age<contact:
            return min(5,int(age/max(.01,contact)*6))
        return 6+min(5,int((age-contact)/max(.01,duration-contact)*6))

    def school_dust(self,x,y,phase,strength=1.):
        if not 0<=phase<1 or not -55<x<SIZE[0]+55:
            return
        rect=pygame.Rect(round(x-48),round(y-29),96,39).clip(self.frame.get_rect())
        if not rect.width or not rect.height:
            return
        self.fx.fill((0,0,0,0),rect)
        for j in range(6):
            drift=(j-2.5)*phase*14
            rise=math.sin(phase*math.pi)*(4+j%3*3)
            radius=2+phase*5
            alpha=round(65*strength*math.sin(math.pi*phase)*(1-phase))
            pygame.draw.ellipse(self.fx,(151,132,101,alpha),
                                (round(x+drift-radius),round(y-rise-radius/2),round(radius*2),max(1,round(radius))))
        self.frame.blit(self.fx,rect,rect)

    def dojo_bag(self,x,floor,height,facing,tint,age):
        # The post stays planted. Only the sack swings after contact.
        sway=math.sin(11*age)*math.exp(-4*age) if 0<=age<1.5 else 0.
        shadow=pygame.Rect(round(x+facing*height*.09-27),round(floor-5),54,9).clip(self.frame.get_rect())
        if shadow.width and shadow.height:
            self.fx.fill((0,0,0,0),shadow)
            pygame.draw.ellipse(self.fx,(26,29,22,48),shadow)
            self.frame.blit(self.fx,shadow,shadow)
        self.actor('vo_tru_bao_0',x+facing*height*.09,floor,height,facing,tint,shadow=False)
        top=floor-height*WORLD_SCALE*.95
        sack_height=height*.58
        dx=facing*height*.095*sway
        base=top+sack_height*WORLD_SCALE
        pygame.draw.aaline(self.frame,(87,78,59),(x,top),(x+dx*.22,top+7))
        self.actor('vo_tru_bao_1',x+dx*.65,base+5,sack_height,1,tint,
                   lean=facing*7*sway,shadow=False)

    def dojo_partners(self,x,floor,height,t,tint):
        # The partner answers the first student's movement half a drill later.
        for side,phase in ((1,0),(-1,.5)):
            cycle=(t*.54+phase)%1
            lean=math.sin(cycle*math.tau)
            self.actor(f'school_pupil_fist_{min(11,int(cycle*12))}',x-side*(height*.49-lean*2),
                       floor+(2 if side<0 else 0),height,side,tint)

    def draw_dojo_class(self,game,floor,tint,camera=None):
        if camera is None:
            camera=game.camera
        project=lambda wx:self.project_x(wx,camera)
        t=game.time
        shade=tuple(round(c*.94) for c in tint)
        for wx,depth,offset in ((350,133,.36),(1320,118,1.1),(2210,120,.75)):
            self.dojo_partners(project(wx),floor-depth,self.school_height(floor,floor-depth),t+offset,shade)
        walk=(t*24)%420
        self.actor(f'road_porter0_walk_{int(t*6)%12}',project(95+min(walk,420-walk)),
                   floor-157,self.school_height(floor,floor-157),1 if walk<210 else -1,shade)
        self.school_dust(project(95+min(walk,420-walk)),floor-157,(t*1.6)%1,.35)
        if game.dojo_departing:
            for wx,depth in ((2200,65),(2500,65),(2740,10)):
                self.actor('yard_horse',project(wx),floor-depth,210,1,tint)
            for name,wx in (('hai',2115),('lam',2415)):
                frame=int(t*4.5+(4 if name=='lam' else 0))%12
                self.actor(f'school_{name}_{frame}',project(wx),floor-30,
                           self.school_height(floor,floor-30),1,tint)
        else:
            self.actor(f'vo_cham_ngua_{(0,1,2,2,3,3,2,1)[int(t*2.8)%8]}',
                       project(2470),floor-142,self.school_height(floor,floor-142),1,shade)
        # Leave the player's practice lane and the master's meeting spot unobstructed.
        stations=((125,72,False),(630,81,True),(860,134,False),(1040,55,True),
                  (1610,145,False),(1860,85,True),(2060,53,False),(2640,92,True))
        for i,(wx,depth,steel) in enumerate(stations):
            if game.dojo_departing and wx>1850:
                continue
            feet=floor-depth
            h=self.school_height(floor,feet)
            facing=1 if i%3!=2 else -1
            frequency=.48+.035*(i%4)
            cycle=(t*frequency+i*.37)%1
            x=project(wx)
            target=x+facing*h*(.53 if steel else .27)
            age=(cycle-.38)%1/frequency
            row_tint=shade if depth>100 else tint
            self.dojo_bag(target,feet,h*.96,facing,row_tint,age)
            frame=min(11,int(cycle*12))
            pose=f'school_pupil_{"sword" if steel else "fist"}_{frame}'
            self.actor(pose,x,feet,h,facing,row_tint)
            if age<.38:
                self.school_dust(x,feet,age/.38,.32)
        if game.practicing:
            beat=(0,0,1,2,3,4,5,0)[int(t*2.4)%8]
            if game.action in ('light','heavy','dodge'):
                progress=(game.action_total-game.action_time)/max(.01,game.action_total)
                beat=6+min(5,int(progress*6))
            elif game.guarding:
                beat=8
            x=project(470)
            self.actor(f'school_master_{beat}',x,floor-17,self.school_height(floor,floor-17),-1,tint)
            self.text('Thầy Đặng Hổ',x,floor-156,16,IVORY,'midbottom')

    def draw_practice_field(self,game,floor):
        x=self.project_x(PRACTICE_POST,game.camera)
        self.dojo_bag(x,floor,176,1,(249,247,239),game.time-game.bag_hit_at)
        if game.practice==0:
            goal=self.project_x(PRACTICE_LINE,game.camera)
            pygame.draw.line(self.frame,GOLD,(goal-20,floor+4),(goal+20,floor+4),3)
            self.text('Vạch tập',goal,floor-19,16,IVORY,'midbottom')
        elif game.practice in (1,2,3,4):
            self.text('Bao tập',x,floor-145,16,IVORY,'midbottom')

    def practice_guide(self,game):
        heading,hint=PRACTICE[game.practice]
        if game.practice in (1,2,6):
            heading+=f' · {min(2,game.practice_hits+1)}/2'
        if game.practice==6 and game.practice_hits:
            hint='Đã tập đá xoay. Xòe tay rồi vung lần nữa để lộn vai.'
        if game.practice_pending:
            hint='Đúng động tác · Thu đòn về thế thủ.'
        rect=pygame.Rect(260,605,760,100)
        self.panel(rect,246)
        self.text(f'{game.practice+1:02} / {len(PRACTICE):02}',282,618,19,GOLD)
        self.text(heading,373,615,22,IVORY)
        self.text(hint,282,650,19,IVORY)
        self.text('Bỏ qua · Giữ 1 ngón giữa khung 2 giây',995,677,16,MUTED,'topright')
        self.bar(283,687,212,6,(game.practice+1)/len(PRACTICE),(119,177,165))


    @staticmethod
    def boxing_pose(game,age):
        if game.boxing_move and game.action in ('light','heavy'):
            punch=game.boxing_move
            recovery=punch.duration-punch.contact
            # The fifth painted pose meets the actual damage event.
            if age<punch.contact:
                phase=age/punch.contact
                frame=sum(phase>=key for key in (.20,.45,.72))
            else:
                phase=(age-punch.contact)/recovery
                frame=4+sum(phase>=key for key in (.26,.50,.77))
            progress=age/punch.duration
            lean=game.facing*(1.6*math.sin(progress*math.tau)-1.2*math.sin(progress*math.pi))
            return f'boxing_{punch.sprite}_{frame}',lean
        if game.action=='dodge':
            phase=min(1.,age/game.action_total)
            frame=min(7,int(phase*8))
            return f'boxing_defense_{frame}',-game.dodge_direction*3.5*math.sin(math.pi*phase)
        if game.action=='hurt':
            return 'boxing_defense_2',10*game.facing
        if game.action=='switch_style' and age<.16 and not game.uses_dao:
            return f'man2_bach_{11-min(3,int(age/.04))}',0.
        if game.guarding:
            return 'boxing_defense_0',.95*math.sin(game.time*4.)
        if game.moving:
            step=game.walk_cycle/19.
            frame=(2,3,0,3)[int(step)%4]
            return f'boxing_step_{frame}',game.facing*1.75*math.sin(step*math.pi)
        frame=1 if math.sin(game.time*2.5)<-.45 else 0
        return f'boxing_step_{frame}',.85*math.sin(game.time*2.5)

    @staticmethod
    def tea_pose(game):
        age=game.time-game.tea_since
        if game.tea_leaving_at is not None:
            rise=min(1.,(game.time-game.tea_leaving_at)/TEA_STAND_TIME)
            step=max(0.,(rise-.55)/.45)
            depth=1.-step*step*(3-2*step)
            if rise>=.68:
                pose=('man2_bach_5','man2_bach_7','man2_bach_8')[min(2,int((rise-.68)/.32*3))]
                return pose,depth,1,2.2*math.sin(step*math.tau)
            frame=sum(rise>=key for key in (.16,.33,.48,.61))
            return f'tea_bach_{(4,3,2,1,0)[frame]}',depth,1,2.*math.sin(rise*math.tau)
        if age<TEA_APPROACH_TIME:
            approach=tea_approach(age)
            frame=(1,3,5,7)[min(3,int(age/TEA_APPROACH_TIME*4))]
            facing=-1 if game.tea_start_x>MARKET_TEA_X+10 else 1
            depth=.80*approach
            return f'man2_bach_{frame}',depth,facing,2.2*math.sin(approach*math.tau)
        if age<TEA_SIT_TIME:
            sit=(age-TEA_APPROACH_TIME)/(TEA_SIT_TIME-TEA_APPROACH_TIME)
            frame=0 if sit<.25 else 1 if sit<.76 else 2
            depth=.8+.2*sit*sit*(3-2*sit)
            return f'tea_bach_{frame}',depth,1,-3.5*math.sin(sit*math.pi)
        beat=(age-TEA_SIT_TIME)/(TEA_MIN_STAY-TEA_SIT_TIME)
        frame=sum(beat>=key for key in (.1,.25,.36,.5,.75,.89))
        return f'tea_bach_{(2,3,4,5,6,7,4)[frame]}',1.,1,1.2*math.sin(age*2.8)

    def draw_tea_stall(self,game,floor,tint):
        x=self.project_x(MARKET_TEA_X,game.camera)
        if not -250<x<SIZE[0]+250:
            return
        y=floor-52
        self.depth_base=y-90
        self.actor('tea_shelter',x+31,y+14,276,1,tint,shadow=False)
        self.depth_base=None
        sign=pygame.Rect(round(x-29),round(y-155),118,27)
        pygame.draw.line(self.frame,(66,46,31),(sign.left+13,sign.top-13),(sign.left+13,sign.top),2)
        pygame.draw.line(self.frame,(66,46,31),(sign.right-13,sign.top-13),(sign.right-13,sign.top),2)
        sign_art=pygame.Surface(sign.size,pygame.SRCALPHA)
        pygame.draw.rect(sign_art,(72,48,30),sign_art.get_rect(),border_radius=3)
        pygame.draw.rect(sign_art,(139,102,63),sign_art.get_rect(),1,border_radius=3)
        self.world_image(sign_art,sign.topleft,y+100)
        self.text('Quán nước',sign.centerx,sign.centery+1,16,GOLD,'center')
        age=game.time
        serving=age-game.tea_since if game.tea_since is not None else 5.
        seller_phase=serving if serving<2.3 else (age+1.3)%6.2
        seller_pose=(0,1,2,2,3,0)[min(5,int(seller_phase*2.6))]
        self.actor(f'tea_guest_{seller_pose}',x-100,y-9,134,1,tint,lean=.5*math.sin(age*1.6))
        self.actor('tea_table',x+93,y+6,104,1,tint,shadow=False)
        self.actor('tea_stool',x-3,y+4,51,1,tint,shadow=False)
        guest_one=(4,4,5,6,6,7,4,4)[int(age*1.9)%8]
        guest_two=(8,9,9,8,10,10,11,8)[int(age*1.8+3)%8]
        self.actor(f'tea_guest_{guest_one}',x+56,y-2,108,1,tint,lean=.85*math.sin(age*2.5))
        self.actor(f'tea_guest_{guest_two}',x+138,y+4,113,-1,tint,lean=.8*math.sin(age*2.6+1.3))
        steam=pygame.Rect(round(x+56),round(y-99),25,43)
        self.fx.fill((0,0,0,0),steam)
        for puff in range(3):
            life=(age*.67+puff/3)%1
            sx=x+67+4*math.sin(life*7+puff)
            sy=y-68-20*life
            points=[(sx+2.3*math.sin(j*.8+life*9),sy-j*1.7) for j in range(5)]
            pygame.draw.aalines(self.fx,(249,220,178,round(88*math.sin(life*math.pi))),False,points)
        self.frame.blit(self.fx,steam,steam)
        if 2.7<serving<4.8 and game.tea_leaving_at is None:
            bubble=pygame.Rect(round(x-73),round(y-231),307,34)
            self.panel(bubble,215)
            self.text('Khách: Để xe qua khỏi chợ đã.',bubble.centerx,bubble.centery,16,IVORY,'center')

    def route_guide(self,game,local_prompt=False):
        if game.index==4:return
        distance=game.goal_x()-game.x
        projected=self.project_x(game.goal_x(),game.camera)
        if (projected>1190 or projected<90) and abs(distance)>120:
            edge=1193 if projected>1190 else 87
            direction=1 if projected>1190 else -1
            pygame.draw.polygon(self.frame,GOLD,[(edge+direction*11,444),(edge-direction*8,434),(edge-direction*8,454)])
        if game.rescue_castoff is not None:
            return
        if local_prompt:
            return
        if game.escorting:
            if game.rescue_unloading:
                message='Giữ đường · dân chài đang xuống xe'
            elif game.rescue_blocked:
                message='Lính chặn đường · mở lối xuống đò'
            elif not game.rescue_nearby:
                message='Dân chài đang chờ · quay lại gần họ'
            else:
                return
        elif game.watching_camp:
            message='Xuống ngựa bên rặng tre' if game.dismounting else 'Hạ thấp người · quan sát trạm nghỉ'
        elif game.stalking:
            message='Giơ 2 ngón · Hai cánh xuất kiếm!' if game.cart_x-game.x<=245 else 'Giữ 1 ngón sang phải · áp sát đoàn xe'
        elif game.escort_blocks:
            message=f'Hạ hết lính hộ tống rồi mới lấy rương · còn {len(game.living)}'
        elif game.index==1 and game.bridge_reveal is not None and game.inspected:
            message='Giữ khoảng cách với hậu quân · theo sau xuống Hắc Lâm'
        elif game.tea_since is not None:
            message=('Ngồi uống trà · quan sát xe tù' if game.time-game.tea_since<TEA_MIN_STAY
                     else 'Giữ 1 ngón giữa khung hoặc sang bên để đứng dậy')
        elif game.tea_nearby:
            message='Quán nước · giữ 1 ngón ở giữa để ghé vào'
        elif game.index==3 and game.found<2 and game.market_alert==3 and game.market_cart_moving:
            message='Lính đang truy đuổi · lùi khỏi đoàn xe'
        elif game.index==3 and game.found<2 and game.market_alert in (1,2):
            if game.market_alert==2:
                message='Lính giơ giáo · lùi ra sau' if game.market_cart_moving else 'Xe đã dừng · coi chừng lính canh'
            else:
                message='Lính đã thấy Bách · giữ cách xe hơn nửa màn hình'
        elif game.index==3 and game.elapsed<4:
            message='Bám theo xe tù · giữ cách xe hơn nửa màn hình'
        elif game.wagon_braking and abs(game.x-game.interaction_x)<160:
            message='Xe đang dừng · giữ khoảng cách'
        elif game.rope_target is not None and abs(game.x-game.rope_target)<103 and not game.market_cart_moving:
            message='Nắm tay giữa khung để đổi sang vũ khí' if game.boxing else 'Giơ 2 ngón để chém dây'
        elif game.point_prompt:
            message='Giữ 1 ngón ở giữa · '+game.point_prompt
        elif game.stamina<29:
            message='Thả tay một nhịp để hồi thể lực'
        elif game.index==5 and 740<game.x<1120:
            message='Theo lối bãi cạn · cùng sư huynh tới trại quân'
        else:
            return
        boss_active=game.inspected and any(enemy.kind=='captain' for enemy in game.living)
        top=178 if game.index in (6,7) else 138 if boss_active or game.index in (1,2,3,4,5) else 568
        self.panel(pygame.Rect(371,top,538,39),247)
        size=19 if self.fonts[19].size(message)[0]<510 else 16
        self.text(message,640,top+18,size,GOLD,'center')

    def fade(self, opacity):
        f=min(1.,max(0.,opacity))
        self.black.set_alpha(round(255*f*f*(3.-2.*f)))
        self.frame.blit(self.black,(0,0))

    def draw_travel(self, travel):
        dest=SCENES[travel.destination]
        if dest.map_id not in self.travel_backdrops:
            art=self.world_backdrop(6,2800) if dest.map_id==6 else self.route_panel(dest.map_id)
            self.travel_backdrops[dest.map_id]=pygame.transform.smoothscale(art,(1388,780))
        art=self.travel_backdrops[dest.map_id]
        t=travel.elapsed-Travel.FADE_OUT
        span=Travel.TITLE_END-Travel.FADE_OUT
        self.frame.blit(art,(-43-round(14*t/span),-31))
        self.frame.blit(self.travel_shade,(0,0))
        pygame.draw.rect(self.frame,(12,13,20),(0,0,1280,46))
        pygame.draw.rect(self.frame,(12,13,20),(0,656,1280,64))
        self.text(f'MÀN {dest.chapter}/5   ·   {dest.name}',88,140,19,GOLD)
        heading=self.title_font.render(dest.name,True,IVORY)
        self.frame.blit(heading,(85,181))
        pygame.draw.line(self.frame,GOLD,(89,263),(149,263),2)
        words=TRAVEL_LINES[travel.destination].split()
        line=''
        y=292
        for word in words:
            attempt=f'{line} {word}'.strip()
            if self.fonts[22].size(attempt)[0]>625:
                self.text(line,88,y,22)
                y+=33
                line=word
            else:
                line=attempt
        self.text(line,88,y,22)
        self.text('MỤC TIÊU MỚI',88,433,16,GOLD)
        self.text(dest.objective,88,463,27,IVORY)
        if travel.destination%2==0 and travel.destination!=FINAL_SCENE:
            self.unlock_card(dest.chapter,85,503,385)
        for i in range(len(SCENES)):
            center=(95+i*31,684)
            if i==travel.destination:
                pygame.draw.circle(self.frame,GOLD,center,7)
            else:
                pygame.draw.circle(self.frame,(144,114,79) if i<travel.destination else (77,74,81),center,4)
        self.text('Tự tiếp tục',1192,675,19,MUTED,'topright')
        self.fade(max(1-t/.24,1-(span-t)/.27))

    def draw_tide(self, game):
        return  # No tide-timing objective on the new approach route.
        left = round(self.project_x(818,game.camera))
        right = round(self.project_x(1046,game.camera))
        floor = self.ground(game.floor)
        rect=pygame.Rect(left,round(floor)-14,right-left,58).clip(self.frame.get_rect())
        if rect.width <= 0:
            return
        self.fx.fill((0,0,0,0),rect)
        color=(115,180,189,124) if game.tide else (100,149,157,68)
        points=[(i,floor+math.sin((i-left)*.055-game.elapsed*7)*5-4) for i in range(left,right+1,10)]
        pygame.draw.polygon(self.fx,color,[*points,(right,floor+37),(left,floor+37)])
        pygame.draw.lines(self.fx,(178,223,221,140),False,points,2)
        self.frame.blit(self.fx,rect,rect)
        if game.tide or game.elapsed%4.8 > 3.08:
            self.text('NƯỚC DÂNG' if game.tide else 'SÓNG SẮP TỚI',(left+right)/2,floor-16,16,IVORY,'midbottom')

    def marker(self,x,y,t,exit_mark=False, fingers=1):
        if not 30<x<SIZE[0]-30:
            return
        y = y-35+math.sin(t*4)*5
        pygame.draw.polygon(self.frame,(34,24,19),[(x,y-15),(x+14,y),(x,y+15),(x-14,y)])
        pygame.draw.polygon(self.frame,GOLD,[(x,y-15),(x+14,y),(x,y+15),(x-14,y)],2)
        self.text(str(fingers),x,y-1,16,IVORY,'center')
        if exit_mark:
            self.text('Lối sang cảnh sau',x,y-21,16,IVORY,'midbottom')

    def pass_ally(self,game,i,foot):
        ally=game.mounted_allies[i]
        x=self.project_x(ally.x,game.camera)
        y=foot(ally.x)-PASS_RIDER_DEPTHS[i]
        if game.ambush_time is not None:
            blend=min(1.,max(0.,game.time-game.ambush_time)*2)
            y+=round((28,52)[i]*blend)
        tint=(250,248,244)
        name=('hai','lam')[i]
        if game.dismounting:
            frame=min(7,int((game.time-game.lookout_at)/PASS_DISMOUNT_TIME*8))
            wx=game.tether_x[i+1]
            self.actor(f'mount_descend_{name}_{frame}',self.project_x(wx,game.camera),foot(wx)-PASS_RIDER_DEPTHS[i],236,1,tint)
        elif game.found<2:
            pose=f'mount_{name}_{int(ally.stride/16)%12 if ally.moving else 0}'
            self.actor(pose,x,y,236,ally.facing,tint,
                       lift=1.6*max(0.,math.sin(ally.stride*math.tau/96)) if ally.moving else 0.,
                       lean=self.pass_pitch(ally.x))
        else:
            if game.bridge_reveal is not None and not ally.moving:
                pose=f'veteran_sneak_{name}_0'
            elif game.stalking:
                pose=f'veteran_sneak_{name}_{4+int(ally.stride/16)%4 if ally.moving else 3}'
            elif ally.swing:
                phase=1-ally.swing/ally.action_total
                pose=f'veteran_{name}_{ally.move_kind}_{min(7,int(phase*8))}'
            elif ally.moving:
                pose=f'veteran_{name}_walk_{int(ally.stride/11)%12}'
            else:
                pose=f'veteran_{name}_blade_0'
            slide,lean=self.contact_motion(ally,game.time)
            self.actor(pose,x+slide,y,171,ally.facing,tint,lean=lean,lift=0.)
            self.contact_particles(ally,game,y)

    def draw_enemy(self, enemy, game, tint, reflect):
        if game.index in (1,2,3,4,5,6,7,8,FINAL_SCENE) and enemy.kind in ('guard','spearman','elite','captain'):
            self.draw_trained_enemy(enemy,game,tint)
            return
        if game.index==1 and game.ambush_time is None and enemy.kind=='raider':
            return
        if enemy.health<=0 and not enemy.timer:
            return
        x=self.project_x(enemy.x,game.camera)
        if not -145 < x < 1425:
            return
        attacking=enemy.state in ('recover','combo') and enemy.timer>.28
        warning=enemy.state=='wind'
        escort_warning=enemy.state=='escort_warn'
        if enemy.kind=='captain':
            pose='captain_wind' if warning else 'captain_strike' if attacking else 'captain_ready'
        elif enemy.kind=='elite':
            pose='tank_attack' if warning or attacking else 'tank'
        else:
            pose='bandit_attack' if warning or attacking else 'bandit'
            if enemy.kind=='raider':
                tint=tint[0],round(tint[1]*.79),round(tint[2]*.76)
        if enemy.state=='stun':
            tint=(248,220,168)
        feet=self.ground(game.floor)
        if enemy.state=='walk' and game.index not in (1,2,3):
            feet+=3.5*math.sin(game.time*19+x*.032)
        if game.index==3:
            feet=self.market_foot(game,enemy.x,feet)
        if game.index==1:
            feet=self.pass_ground(enemy.x,feet)
        if enemy.kind=='spearman':
            if warning or (escort_warning and game.market_alert>=2):
                pose='man2_spear_4'
            elif attacking:
                pose='man2_spear_5' if enemy.timer>.49 else 'man2_spear_6'
            elif enemy.state in ('stun','dead'):
                pose='man2_spear_7'
            elif enemy.state in ('walk','escort'):
                step=enemy.walk_cycle/6
                pose=f'man2_spear_{SPEAR_STRIDE[int(step)%12]}'
                feet-=1.55*abs(math.sin(step*math.tau/12))
            else:
                pose='man2_spear_0'
        elif game.index==1:
            slot=next(i for i,e in enumerate(game.enemies) if e is enemy)
            if enemy.kind=='guard':
                depth=PASS_ESCORT[slot][1]
                if game.ambush_time is not None:
                    blend=min(1.,max(0.,game.time-game.ambush_time)/.8)
                    final=-16 if slot in (0,1,5) else -28 if slot in (3,4,9) else 0
                    depth+=(final-depth)*blend
                feet-=depth
                weapon='spear' if slot%3!=1 else 'dao'
                if warning:
                    frame=min(2,int(3*(1-enemy.timer/max(.01,enemy.wind))))
                elif attacking:
                    frame=min(5,3+int(max(0.,.64-enemy.timer)*12))
                else:
                    frame=0
                pose=f'{weapon}_strike_{frame}'
                if enemy.state in ('camp_rest','settling','camp_rise'):
                    frame=slot%3 if enemy.state=='camp_rest' else 3
                    pose=f'camp_rest_{frame}'
                if enemy.state=='walk':
                    pose=f'{weapon}_march_{int(enemy.walk_cycle/22+slot*1.7)%6}'
        elif game.index in (2,3):
            if warning:
                windup=1-enemy.timer/max(.01,enemy.wind)
                pose=f'road_bandit_attack_cut_{min(5,int(windup*6))}'
            elif attacking:
                pose=f'road_bandit_attack_cut_{min(11,6+int(max(0.,.64-enemy.timer)*21))}'
            elif enemy.state in ('walk','escort'):
                step=enemy.walk_cycle/6
                pose=f'road_bandit_walk_{int(step)%12}'
                feet-=1.45*abs(math.sin(step*math.tau/12))
            elif enemy.health>0:
                pose=f'road_bandit_idle_{int(game.time*5+enemy.walk_cycle/35)%12}'
        h={'captain':210,'elite':192,'spearman':204}.get(enemy.kind,168)
        if game.index==1 and enemy.kind=='guard':
            h=(122 if enemy.state=='camp_rest' else 158) if pose.startswith('camp_rest_') else 183 if pose.startswith('spear_') else 170
        if game.index==3 and any(member is enemy for member in game.market_escort):
            slot=next(i for i,member in enumerate(game.market_escort) if member is enemy)
            weapon='dao' if slot in (1,4) else 'spear'
            feet+=PRISON_ESCORT[slot][1]-16
            h=163
            if warning or attacking or escort_warning:
                frame=1 if warning or escort_warning else 3
                pose=f'{weapon}_strike_{frame}'
            elif enemy.state not in ('stun','dead'):
                step=enemy.walk_cycle/13+slot*1.7
                pose=f'{weapon}_march_{int(step)%6 if enemy.state in ("escort","walk") else 0}'
        alpha=round(min(1.,enemy.timer/.65)*255) if enemy.health<=0 else 255
        lean=0.
        if warning:
            load=max(0.,min(1.,1-enemy.timer/max(.01,enemy.wind)))
            lean=enemy.facing*5*load
            x-=enemy.facing*5*load
        elif attacking:
            thrust=max(0.,min(1.,(enemy.timer-.28)/.36))
            x+=enemy.facing*10*thrust
            lean=-enemy.facing*7*thrust
        elif enemy.state=='dead':
            lean=14*enemy.facing
        elif escort_warning:
            lean=enemy.facing*(2.+1.7*math.sin(game.time*9))
        if enemy.kind in ('guard','raider') and (warning or attacking):
            if enemy.overhead:
                lean+=enemy.facing*(11 if warning else -14)
            else:
                feet+=4
                if warning and game.index not in (1,2,3):
                    pose='bandit'
        slide,impact_lean=self.contact_motion(enemy,game.time)
        self.actor(pose,x+slide,feet,h,enemy.facing,tint,alpha,lean+impact_lean,reflect)
        self.contact_particles(enemy,game,feet)
        if escort_warning:
            cy=round(feet-h*WORLD_SCALE-8)
            color=GOLD if game.market_alert==1 else (230,144,94)
            pygame.draw.circle(self.frame,NIGHT,(round(x),cy),13)
            pygame.draw.circle(self.frame,color,(round(x),cy),13,1)
            self.text('!',x,cy,19,color,'center')
        if enemy is game.first_form_sentry and enemy.state=='wind' and enemy.timer<=.24:
            glint_x=x+enemy.facing*(61 if enemy.kind=='spearman' else 35)
            glint_y=feet-(81 if enemy.kind=='spearman' else 104)
            light=1.-enemy.timer/.24
            size=6+8*light
            pygame.draw.line(self.frame,(252,231,177),(glint_x-size,glint_y),(glint_x+size,glint_y),2)
            pygame.draw.line(self.frame,(252,231,177),(glint_x,glint_y-size),(glint_x,glint_y+size),2)
        if enemy.health<=0:
            return
        h=round(h*WORLD_SCALE)
        show_bar=abs(enemy.x-game.x)<384
        if game.index==1:
            show_bar=show_bar and (enemy.health<ENEMIES[enemy.kind][0] or (warning and enemy.targets_player))
        if show_bar or enemy.kind=='captain':
            self.bar(x-38,feet-h-12,76,9,enemy.health/ENEMIES[enemy.kind][0],RED)
        if warning or enemy.state=='combo':
            percent=1-enemy.timer/(enemy.wind if warning else .36)
            y=feet-h-37
            pygame.draw.polygon(self.frame,(55,29,21),[(x,y-10),(x+10,y),(x,y+10),(x-10,y)])
            pygame.draw.polygon(self.frame,GOLD,[(x,y-10),(x+10,y),(x,y+10),(x-10,y)],1)
            self.text('!',x,y-1,16,GOLD,'center')
            self.bar(x-27,feet-h-22,54,7,percent,GOLD)
        elif enemy.state=='stun' and enemy.timer>.52:
            self.text('Hở thế',x,feet-h-21,16,GOLD,'midbottom')

    def draw_trained_enemy(self,enemy,game,tint):
        if game.index==7 and enemy.state=='entry_wait':return
        if enemy.health<=0 and not enemy.timer:
            return
        x=self.project_x(enemy.x,game.camera)
        if not -180<x<1460:
            return
        slot=game.enemies.index(enemy)
        weapon='spear' if enemy.kind=='spearman' or game.index==1 and slot%3!=1 else 'blade'
        escort=game.index==3 and enemy in game.market_escort
        if escort:
            weapon='blade' if game.market_escort.index(enemy)%4==1 else 'spear'
        floor=self.ground(game.floor)
        feet=self.pass_ground(enemy.x,floor)-enemy.depth if game.index==1 else floor
        if game.index==5:feet=self.ford_ground(enemy.x,floor)
        if game.index in (4,5):feet+=(-5,5,0)[slot%3]
        if game.index==6:feet+=(-36,23,-13,42,-53,4)[slot%6]
        if game.index==7:feet-=enemy.depth
        if game.index==3:
            feet=self.market_foot(game,enemy.x,floor)+(PRISON_ESCORT[slot][1]*.4 if escort else 0)
        state=enemy.state
        alpha=255
        if enemy.rider:
            if enemy.health<=0:
                progress=min(1.,max(0.,1-enemy.timer/.88))
                x+=enemy.facing*110*progress
                pose=f'veteran_raid_horse_run_{int(progress*27)%12}'
                alpha=round(255*min(1.,enemy.timer/.35))
            elif state in ('wind','parry'):
                step=min(9,int(10*(1-enemy.timer/max(.34,enemy.wind))))
                pose=f'veteran_raid_horse_lower_{max(0,step)}'
            elif state=='ride_out' and enemy.timer>.54:
                pose=f'veteran_raid_horse_recover_{min(9,int((.94-enemy.timer)*25))}'
            elif state in ('walk','ride_out'):
                pose=f'veteran_raid_horse_run_{int(enemy.walk_cycle/6.3)%12}'
            else:
                pose='veteran_raid_horse_recover_9'
            slide,lean=self.contact_motion(enemy,game.time)
            self.actor(pose,x+slide,feet,228,enemy.facing,tint,alpha=alpha,lean=lean*.25)
            self.contact_particles(enemy,game,feet)
            if enemy.health>0 and (state=='wind' or enemy.health<enemy.max_health):
                self.bar(x-29,feet-195,58,6,enemy.health/max(1,enemy.max_health),RED)
                if state=='wind':
                    self.bar(x-21,feet-203,42,4,1-enemy.timer/max(.01,enemy.wind),GOLD)
            return
        if enemy.kind=='captain':
            if 'veteran_captain_walk_0' in self.sprites:
                lift=0.
                if enemy.health<=0:
                    progress=min(1.,max(0.,1-enemy.timer/.88))
                    pose=f'veteran_captain_fall_{min(5,int(progress*6))}'
                    alpha=round(255*min(1.,enemy.timer/.25))
                elif state=='dodge':
                    u=min(1.,max(0.,1-enemy.timer/.46))
                    pose=f'veteran_captain_dodge_{min(5,int(u*6))}'
                    lift=26.*math.sin(math.pi*u)
                elif state=='leap':
                    u=min(1.,max(0.,1-enemy.timer/.68))
                    pose=f'veteran_captain_aerial_{min(5,int(u*6))}'
                    lift=68.*math.sin(math.pi*u)
                elif state in ('walk','circle'):
                    pose=f'veteran_captain_walk_{int(enemy.walk_cycle/10)%12}'
                elif state=='parry':
                    u=min(1.,max(0.,1-enemy.timer/.38))
                    pose=f'veteran_captain_defend_{min(5,int(u*6))}'
                elif state=='wind':
                    u=min(1.,max(0.,1-enemy.timer/max(.01,enemy.wind)))
                    pose=f'veteran_captain_slash_{min(3,int(u*4))}'
                elif state=='combo':
                    u=min(1.,max(0.,1-enemy.timer/.36))
                    pose=f'veteran_captain_slash_{min(9,6+int(u*4))}'
                elif state=='recover':
                    if enemy.last_attack=='leap':
                        pose='veteran_captain_aerial_4' if enemy.timer>.32 else 'veteran_captain_aerial_5'
                    elif enemy.last_attack=='kick':
                        pose='veteran_captain_slash_9' if enemy.timer>.30 else 'veteran_captain_slash_11'
                    else:
                        pose='veteran_captain_slash_4' if enemy.timer>.35 else 'veteran_captain_slash_5'
                elif state=='stun':
                    pose='veteran_captain_fall_0' if enemy.timer>.28 else 'veteran_captain_fall_1'
                elif state=='ready':
                    pose=f'veteran_captain_defend_{int(game.time*2.2)%2}'
                else:
                    pose='veteran_captain_walk_0'
                slide,impact_lean=self.contact_motion(enemy,game.time)
                self.actor(pose,x+slide,feet,194,enemy.facing,tint,alpha=alpha,lean=impact_lean,lift=lift)
                self.contact_particles(enemy,game,feet)
                if enemy.health>0:
                    boss_max=enemy.max_health if getattr(enemy,'max_health',0) else ENEMIES['captain'][0]
                    by = feet - lift
                    self.bar(x-40,by-176,80,8,enemy.health/max(1,boss_max),RED)
                    if state in ('wind','leap'):
                        prog=1-enemy.timer/(enemy.wind if state=='wind' else .68)
                        self.text('!' if state=='wind' else 'NHẢY BỔ!',x,by-194,16,GOLD,'midbottom')
                        self.bar(x-28,by-186,56,5,prog,GOLD)
                    elif state=='stun' and enemy.timer>.48:
                        self.text('Hở thế',x,by-184,16,GOLD,'midbottom')
                return
        elite_tint = (min(255, round(tint[0]*1.02)), round(tint[1]*.84), round(tint[2]*.80)) if enemy.kind=='elite' else tint
        h_unit = 188 if enemy.kind=='elite' else 171
        dodge_lift = 0.
        if enemy.health<=0:
            progress=min(1.,max(0.,1-enemy.timer/.88))
            pose=f'veteran_{weapon}_fall_{min(11,int(progress*12))}'
            alpha=round(255*min(1.,enemy.timer/.23))
        elif state=='dodge':
            u=min(1.,max(0.,1-enemy.timer/.46))
            pose=f'veteran_{weapon}_defend_{min(6,2+int(u*4))}'
            dodge_lift=24.*math.sin(math.pi*u)
        elif state=='camp_rest':
            pose=f'veteran_camp_{4+(int(game.time*.8+slot)%2)}'
        elif state=='camp_rise':
            pose=f'veteran_camp_{min(11,7+int((1-enemy.timer/.72)*5))}'
        elif state in ('walk','circle','camp_walk','camp_leave','escort'):
            self.actor(f'veteran_{weapon}_walk_{int(enemy.walk_cycle/10+slot*1.7)%12}',x,feet,
                       h_unit,enemy.facing,elite_tint)
            return
        elif state=='parry':
            pose=f'veteran_{weapon}_defend_{min(11,4+int((1-enemy.timer/.34)*8))}'
        elif state=='escort_warn':
            pose=f'veteran_{weapon}_defend_{4 if game.market_alert>=2 else 2}'
        elif state=='ready':
            pose=f'veteran_{weapon}_defend_{2+int(game.time*1.8+slot)%2}'
        elif state=='wind':
            pose=f'veteran_{weapon}_counter_{min(5,int((1-enemy.timer/max(.01,enemy.wind))*6))}'
        elif state=='combo':
            pose=f'veteran_{weapon}_counter_{min(9,7+int((1-enemy.timer/.36)*3))}'
        elif state=='recover':
            frame=(9 if enemy.timer>.46 else 10 if enemy.timer>.23 else 11) if enemy.last_attack=='kick' else (6 if enemy.timer>.44 else 7 if enemy.timer>.20 else 11)
            pose=f'veteran_{weapon}_counter_{frame}'
        else:
            pose=f'veteran_{weapon}_defend_{1 if state=="stun" else 0}'
        if state=='stun' and enemy.contact is not None:
            age=game.time-enemy.contact.time
            frames=(1,2,3,2,1,0)
            frame=frames[min(5,int(max(0.,age)/.40*6))]
            pose=f'veteran_{weapon}_defend_{frame}'
        slide,impact_lean=self.contact_motion(enemy,game.time)
        self.actor(pose,x+slide,feet,h_unit,enemy.facing,elite_tint,alpha=alpha,lean=impact_lean,lift=dodge_lift)
        self.contact_particles(enemy,game,feet)
        if enemy.health<=0:
            return
        if state in ('wind','parry','combo') or enemy.health<enemy.max_health:
            self.bar(x-31,feet-151,62,7,enemy.health/max(1,enemy.max_health),RED)
        if state=='wind':
            self.text('Phản đòn' if enemy.countering else '!',x,feet-166,16,GOLD,'midbottom')
            self.bar(x-25,feet-161,50,4,1-enemy.timer/max(.01,enemy.wind),GOLD)
            if enemy is game.first_form_sentry and enemy.timer<.24:
                px=x+enemy.facing*64
                py=feet-97
                pygame.draw.line(self.frame,(250,225,170),(px-5,py),(px+5,py),1)
                pygame.draw.line(self.frame,(250,225,170),(px,py-5),(px,py+5),1)
        elif state=='stun' and enemy.timer>.48:
            self.text('Hở thế',x,feet-151,16,GOLD,'midbottom')

    @staticmethod
    def new_forms(level):
        return tuple(form for form in SWORD_FORMS if form.unlock==level)

    def skill_tile(self,index,rect,color,ready=False):
        draw=pygame.draw
        draw.rect(self.frame,(51,69,65) if ready else (37,47,50),rect,border_radius=6)
        draw.rect(self.frame,color if ready else (77,92,92),rect,1,border_radius=6)
        if ready:
            draw.line(self.frame,color,(rect.x+5,rect.y+1),(rect.right-5,rect.y+1),2)
        self.frame.blit(skill_glyph(index,color),(rect.centerx-16,rect.y+4))

    def martial_register(self,game):
        if game.mounted:
            self.modern.mounted_dock(game)
            return
        if not game.practicing and not game.stalking and (getattr(game,'free_training',False) or (game.index in (1,2,3,4,5,6,7,8,FINAL_SCENE) and (game.index!=3 or game.market_alert==3))):
            self.modern.kick_strip(game)
        if game.practicing and game.practice==6:
            self.modern.practice_dock(game)
            return
        if game.boxing:
            self.modern.boxing_dock(game)
            return
        self.modern.weapon_dock(game)

    def kick_register(self,game):
        self.modern.kick_strip(game)

    def boxing_register(self,game):
        self.modern.boxing_dock(game)

    def unlock_card(self,level,x,y,w):
        self.modern.unlock_card(level,x,y,w)

    def first_form_coach(self,game):
        self.modern.first_form_coach(game)

    def fitted_text(self,value,x,y,width,color=IVORY):
        size=next((size for size in (22,19,16) if self.fonts[size].size(value)[0]<=width),16)
        self.text(value,x,y,size,color)

    def hud(self,game,bot,confirmation=0.):
        siege_status(self,game)
        scene=game.scene
        self.modern.player_card(game)
        if game.river_pass and 3<=game.index<=4:
            self.modern.river_pass_badge()

        tag='Bến Tam Giang' if game.index==FINAL_SCENE else 'Về bến' if game.index==4 else 'Giữ võ đường' if game.index==7 else 'Trận giải cứu' if game.index==6 else f'Cảnh {game.index%2+1}/2'
        opponents=len(game.living)
        goal=game.objective if not game.inspected else f'Còn {opponents} đối thủ' if opponents else 'Đi tiếp'
        if game.index==0 and game.dojo_departing:
            goal=game.objective
        if game.pending_wave and game.inspected and not opponents:
            goal='Chờ đợt tiếp viện'
        if game.index==2 and game.inspected:
            goal='Đi xuống bến'
        if game.rescue_castoff is not None:
            goal=game.objective
        if game.index==1 and game.bridge_reveal is not None:
            goal='Theo xe xuống Hắc Lâm' if game.inspected else 'Giao lương tại ngã ba'
        if game.practicing:
            goal='Làm quen cử chỉ'
        if getattr(game, 'free_training', False):
            goal='Tập tự do · A/D/J/K/L/Space/E · F1 Cẩm nang'
        if game.mode in ('choice','ending'):
            goal='Chọn kết cục'
        if game.index in (6,7,FINAL_SCENE):goal=game.objective
        self.modern.quest_card(game,goal,tag)

        in_play=game.mode=='play' and game.dialogue<0 and not game.travel
        if in_play and not game.practicing and game.rescue_castoff is None:
            self.modern.bottom_backdrop()
            self.martial_register(game)
            self.modern.combo_widget(game)
            if not game.boxing:
                self.first_form_coach(game)
            if not game.boxing and (game.index%2==0 or game.index==7) and game.elapsed<5.8 and game.first_form_sentry is None and not game.first_form_practiced:
                top=170 if game.river_pass and 3<=game.index<=4 else 132
                self.unlock_card(game.level,20,top,326)
            self.modern.gesture_card(game,0. if game.mounted else confirmation)
        captain=next((e for e in game.enemies if e.kind=='captain' and e.health>0),None)
        if captain is not None and game.inspected and in_play:
            b_name = 'Thống Lĩnh Thủy Quân' if game.index == FINAL_SCENE else ENEMY_NAMES['captain']
            b_max = captain.max_health if getattr(captain, 'max_health', 0) else ENEMIES['captain'][0]
            self.modern.boss_bar(b_name, captain.health, b_max, phase2=bool(getattr(game, 'boss_phase2', False)))
        elif bot:
            self.modern.notice_banner(bot,16)
        if game.chapter_card and not game.practicing and in_play and game.index not in (6,7):
            self.modern.chapter_banner(scene.name)
        lesson_active=game.first_form_sentry is not None or game.time<game.first_form_until
        if game.notice_time and in_play and not (lesson_active and game.notice=='Gạt đòn! Phản công ngay'):
            top=146 if game.index in (6,7) else 86
            self.modern.notice_banner(game.notice,top)

    def prison_wagon(self,x,y,t,tint,occupied):
        if not -260<x<SIZE[0]+145:
            return
        draw=pygame.draw
        wood=(89,64,44)
        edge=(154,122,84)
        phase=t*8
        bed=y-24+math.sin(phase)*.9
        frame=int(t*4)%2
        self.actor(f'buffalo{frame}',x+119,y-2,111,1,tint)
        self.actor(f'porter{frame}',x+184,y-8,122,1,tint)
        draw.line(self.frame,wood,(x+40,bed),(x+123,y-38),4)
        for offset in (-31,32):
            hub=(round(x+offset),round(y-15))
            draw.circle(self.frame,(61,49,39),hub,15,4)
            draw.circle(self.frame,edge,hub,12,2)
            for i in range(4):
                angle=phase+i*math.pi/4
                dx,dy=12*math.cos(angle),12*math.sin(angle)
                draw.line(self.frame,wood,(hub[0]-dx,hub[1]-dy),(hub[0]+dx,hub[1]+dy),2)
        draw.polygon(self.frame,wood,[(x-53,bed-6),(x+46,bed-6),(x+40,bed+4),(x-45,bed+6)])
        if occupied:
            self.actor('fisher0',x-16,bed-3,86,1,tint)
            self.actor('vo_thay_ho_0',x+19,bed-3,88,1,tint,shadow=False)
        for offset in range(-44,46,15):
            draw.line(self.frame,wood,(x+offset,bed-61),(x+offset,bed-4),3)
        for height in (-61,-6):
            draw.line(self.frame,edge,(x-49,bed+height),(x+49,bed+height),5)
        draw.polygon(self.frame,(94,86,63),[(x-53,bed-62),(x-36,bed-72),(x+46,bed-72),(x+53,bed-62)])

    def loot_chest(self,x,y,tint):
        if 'veteran_chest_0' in self.sprites:
            self.actor('veteran_chest_0',x,y,171,1,tint)
            return
        self.actor('dispatch',x,y,65,1,tint)
        # The seal stays with the same chest on the cart, in Bách's arms and on the ground.
        pygame.draw.polygon(self.frame,(141,52,39),[(x-5,y-26),(x+6,y-26),(x+6,y-7),(x,y-11),(x-5,y-7)])
        pygame.draw.circle(self.frame,(205,159,77),(round(x),round(y-23)),3)

    def convoy(self,x,y,distance,tint,loaded,moving=True):
        if not -200<x<1480:
            return
        base=self.depth_base
        self.depth_base=y
        phase=distance/24 if moving else 0
        wheel=int(distance/15)%12
        bob=math.sin(phase)*.85
        self.actor(f'road_buffalo0_walk_{int(distance/14)%12}' if moving else 'buffalo0',x+185,y-3,142,1,tint)
        self.actor(f'pass_wagon_{wheel}',x+37,y+bob,158,1,tint)
        self.actor('pass_cargo',x+66,y-69+bob,61,1,tint)
        if loaded:
            self.loot_chest(x,y-69+bob,tint)
        self.actor(f'road_porter0_walk_{int(distance/15+4)%12}' if moving else 'porter0',x+240,y-5,163,1,tint)
        self.depth_base=base

    def interaction_hint(self,label,x,y,progress):
        caption = 'Giữ 1 ngón giữa khung · '+label
        width = self.fonts[16].size(caption)[0]+24
        box = pygame.Rect(0,0,width,34)
        box.midbottom = (round(x),round(y))
        box.clamp_ip(self.frame.get_rect().inflate(-24,-24))
        self.panel(box,242)
        self.text(caption,box.centerx,box.y+13,16,IVORY,'center')
        self.bar(box.x+9,box.bottom-9,width-18,7,progress,GOLD)

    def dialogue(self,game,progress=0.):
        hint = 'Giữ 1 ngón giữa khung để tiếp tục' if game.dialogue_ready else 'Đợi đoàn áp giải đi qua…'
        if game.index in (1,4,5):
            self.panel(pygame.Rect(90,591,1100,117),250)
            speaker='Trần Bách' if game.dialogue==0 else 'Hai Ngạnh'
            self.text(speaker,111,600,19,GOLD)
            lines=['']
            for word in game.lines[game.dialogue].split():
                candidate=f'{lines[-1]} {word}'.strip()
                if self.fonts[19].size(candidate)[0]>1054:
                    lines.append(word)
                else:
                    lines[-1]=candidate
            for i,line in enumerate(lines):
                self.text(line,111,629+i*23,19,IVORY)
            self.text(hint,1172,680,16,MUTED,'topright')
            if game.dialogue_ready:
                self.bar(957,700,215,6,progress,GOLD)
            return
        self.panel(pygame.Rect(123,526,1034,175),250)
        speaker=(('Đặng Hổ','Trần Bách')[game.dialogue] if game.siege_briefing or game.defense_briefing else ('Trần Bách','Đặng Hổ')[game.dialogue] if game.home_return else ('Đặng Hổ','Trần Bách','Đặng Hổ')[game.dialogue]) if game.index==0 else 'Trần Bách' if (game.index,game.dialogue)==(1,0) else game.scene.speaker
        self.text(speaker,146,543,22,GOLD)
        line=''
        y=583
        for word in game.lines[game.dialogue].split():
            upcoming=f'{line} {word}'.strip()
            if self.fonts[22].size(upcoming)[0]>980:
                self.text(line,146,y,22)
                y+=29
                line=word
            else:
                line=upcoming
        self.text(line,146,y,22)
        self.text(f'{hint}   {game.dialogue+1}/{len(game.lines)}',1133,663,19,MUTED,'topright')
        self.bar(918,690,215,6,progress,GOLD)

    def opening_film(self, target, seconds):
        if not hasattr(self,'opening_art'):
            self.opening_art={}
        shot=min(len(OPENING_SHOTS)-1,int(seconds/SHOT_SECONDS))
        stage,caption,line=OPENING_SHOTS[shot]
        local=min(SHOT_SECONDS,max(0.,seconds-shot*SHOT_SECONDS))
        progress=local/SHOT_SECONDS
        if stage not in self.opening_art:
            art=self.world_backdrop(6,2600) if stage==6 else self.route_panel(stage)
            self.opening_art[stage]=pygame.transform.smoothscale(art,(1456,819))
        # The last two shots share the same location and camera move.
        pan=(shot-4+progress)/2 if shot>=4 else progress
        self.frame.blit(self.opening_art[stage],(-round(138*pan),-64))
        if shot==0:
            self.frame.blit(self.travel_shade,(0,0))
            self.text('HUYẾT LỘ TAM GIANG',72,207,57,GOLD)
            self.text('Đèn cuối canh ba',78,291,27,IVORY)
        elif shot==1:
            self.actor('tu_offer',312-138*pan,528,149,1,(231,213,185))
        elif shot==3:
            self.actor('vo_thay_ho_0',760-138*pan,534,170,-1,(211,191,167))
            self.actor('vo_quyen_0',475-138*pan,551,185,1,(216,199,182))
        elif shot>=4:
            walk=min(1.,(seconds-4*SHOT_SECONDS)/7.)
            pose=f'stride_{int(walk*36)%8}' if walk<1 else 'bac_ready'
            self.actor(pose,185+walk*355,557-walk*12,166 if walk<1 else 188,1,(239,229,204))
            self.actor('hai_nganh',788,531,155,-1,(235,225,204))
        pygame.draw.rect(self.frame,(18,18,20),(0,0,1280,45))
        pygame.draw.rect(self.frame,(18,18,20),(0,608,1280,112))
        self.text(caption,640,620,27,GOLD,'midtop')
        self.text(line,640,671,22,IVORY,'midtop')
        opacity=max(0.,1-local/.55 if shot!=5 else 0.,(local-7.55)/.45 if shot!=4 else 0.)
        if opacity:
            self.fade(opacity)
        target.blit(self.frame,(0,0))

    def title_screen(self,game,checkpoint,camera,status,waiting,confirmation,lane,
                     menu_stage='main',stage_blend=1.0,pose=''):
        if not hasattr(self,'armory_menu'):
            from game.armory_menu import ArmoryMenuUI
            self.armory_menu=ArmoryMenuUI()
        cam_obj = camera if hasattr(camera, 'failures') else None
        self.armory_menu.draw(
            self,
            game,
            self.frame,
            checkpoint=checkpoint,
            cam=cam_obj,
            confirmation=confirmation,
            t_sec=game.time,
            mouse_pos=pygame.mouse.get_pos(),
        )

    def overlay(self,game):
        if game.mode=='ending':
            title,line1,line2=ENDINGS[game.ending]
            self.modern.ending_card(game,title,line1,line2)
            return
        self.fx.fill((8,9,14,177))
        self.frame.blit(self.fx,(0,0))
        self.panel(pygame.Rect(247,153,786,414),244)
        if game.mode=='chapter_complete':
            self.text('Qua màn 1',640,223,57,GOLD,'center')
            self.text('Đã lấy lại lương cho dân chài',640,325,27,IVORY,'center')
            self.text('Giữ 1 ngón ở giữa để về menu',640,445,22,MUTED,'center')
        elif game.mode=='market_choice':
            self.text('Lời người bán cá',640,228,36,GOLD,'center')
            self.text('Qua trạm Thuận Hóa có hai lối. Cậu đi đường nào?',640,300,22,IVORY,'center')
            self.text('1 ngón · Theo đường cái, đối mặt quân tiếp viện',640,387,22,IVORY,'center')
            self.text('2 ngón · Nhận thẻ cá để qua lối ven nước',640,451,22,GOLD,'center')
            self.text('Thả tay rồi giữ lựa chọn ở giữa khung webcam.',640,522,19,MUTED,'center')
        elif game.mode=='choice':
            self.text('Ngọn đèn cuối canh ba',640,226,36,GOLD,'center')
            self.text('Giữ mật đạo cho Đặng Hổ, hay mở đường cho dân chài?',640,288,22,IVORY,'center')
            self.panel(pygame.Rect(337,327,606,76))
            self.panel(pygame.Rect(337,419,606,76))
            self.text('Giữ 1 ngón  ·  Huyết Thệ Giang Hồ',640,351,27,GOLD,'center')
            self.text('Giữ mật đạo và đưa Đặng Hổ rời soái hạm',640,381,19,IVORY,'center')
            self.text('Giữ 2 ngón  ·  Lặng Sóng Tam Giang',640,443,27,GOLD,'center')
            self.text('Giao bản đồ để mở đường cho dân chài',640,473,19,IVORY,'center')
            self.text('Giữ tay ở giữa khung webcam',640,525,19,MUTED,'center')
        elif game.mode=='ending':
            title,line1,line2=ENDINGS[game.ending]
            self.modern.ending_card(game,title,line1,line2)
            return
        else:
            self.text('Thầy Đặng Hổ đã bị bắt' if game.index==7 and game.guild_health<=0 else 'Trần Bách đã gục',640,277,36,RED,'center')
            self.text(game.scene.name,640,338,22,IVORY,'center')
            self.text('Giữ 1 ngón ở giữa để thử lại từ đầu cảnh',640,397,22,GOLD,'center')
