"""Restrained wuxia reward-screen proposal; native art, no gameplay mutations."""
import math
import random
from pathlib import Path
import pygame
from game.mission_result_preview import MissionResultPreview,ease
from game.campaign_view import SIZE,GOLD,IVORY,MUTED
from game.hud_icons import skill_glyph


class WuxiaResultPreview(MissionResultPreview):
    def __init__(self,view):
        super().__init__(view)
        fonts=Path('C:/Windows/Fonts')
        self.display=pygame.font.Font(str(fonts/'timesbi.ttf'),94)
        self.scroll_font=pygame.font.Font(str(fonts/'timesbd.ttf'),36)
        self.title=self.gold_text('Hiệp Nghĩa')
        self.brush=self.make_brush()
        self.paper=self.make_paper()
        self.seal=self.make_seal()
        self.fx=pygame.Surface(SIZE,pygame.SRCALPHA)
        self.stage=pygame.Rect(804,329,373,263)

    def gold_text(self,text):
        mask=self.display.render(text,True,(255,255,255))
        art=pygame.Surface(mask.get_size(),pygame.SRCALPHA)
        for y in range(art.get_height()):
            u=y/art.get_height()
            c=tuple(round(a+(b-a)*u) for a,b in zip((246,223,171),(176,132,68)))
            pygame.draw.line(art,c,(0,y),(art.get_width(),y))
        art.blit(mask,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
        return art

    @staticmethod
    def make_brush():
        art=pygame.Surface((720,112),pygame.SRCALPHA)
        rng=random.Random(182)
        top=[(x,18+rng.randrange(-7,8)) for x in range(0,710,22)]
        bottom=[(x,88+rng.randrange(-8,8)) for x in range(0,710,22)]
        pygame.draw.polygon(art,(51,22,20,214),top+bottom[::-1])
        for i in range(25):
            y=rng.randrange(14,99)
            pygame.draw.line(art,(108,52,36,rng.randrange(16,55)),
                (rng.randrange(0,40),y),(rng.randrange(620,720),y+rng.randrange(-4,5)),1)
        return art

    @staticmethod
    def make_paper():
        art=pygame.Surface((429,430),pygame.SRCALPHA)
        rng=random.Random(716)
        edge=[(10+rng.randrange(-3,3),y) for y in range(18,412,17)]
        other=[(416+rng.randrange(-3,3),y) for y in range(18,412,17)]
        pygame.draw.polygon(art,(222,203,163,255),edge+other[::-1])
        for y in range(21,410):
            d=round(7*math.sin(math.pi*(y-21)/389))
            pygame.draw.line(art,(224+d,206+d,168+d,255),(14,y),(413,y))
        for _ in range(190):
            x,y=rng.randrange(17,412),rng.randrange(22,409)
            pygame.draw.line(art,(213,195,156,255),(x,y),(x+rng.randrange(1,4),y),1)
        pygame.draw.rect(art,(157,129,88,255),(27,37,376,356),1)
        for y in (15,411):
            pygame.draw.rect(art,(66,45,31),(0,y,429,10),border_radius=4)
            pygame.draw.line(art,(156,119,70),(5,y+2),(423,y+2),1)
            for x in (7,421):pygame.draw.circle(art,(165,127,73),(x,y+5),7)
        return art

    def make_seal(self):
        v=self.view
        art=pygame.Surface((96,96),pygame.SRCALPHA)
        pygame.draw.rect(art,(112,35,28,235),(6,6,84,84),border_radius=5)
        pygame.draw.rect(art,(202,131,92),(11,11,74,74),2,border_radius=2)
        for i,line in enumerate(('AN','NGHĨA','ĐƯỜNG')):
            label=v.fonts[19].render(line,True,(229,188,139))
            art.blit(label,label.get_rect(center=(48,26+i*23)))
        return pygame.transform.rotate(art,-9)

    def draw(self,time,target):
        v=self.view
        v.depth_queue=v.world_overlay_queue=None
        v.frame=target
        target.blit(self.background,(-800,0))
        tint=(250,248,244)
        for name,x,y in (('hai',127,568),('lam',261,550)):
            v.actor(f'veteran_sneak_{name}_0',x,y,171,1,tint)
        pose=f'man2_bach_{max(8,11-int(time/.23))}'
        v.actor(pose,444,558,v.hero_height(pose),1,tint)
        # The scenery stays visible; the treatment is matte, not luminous.
        self.shade.fill((11,17,19,round(137*ease((time-.6)/1.1))))
        target.blit(self.shade,(0,0))
        self.fx.fill((0,0,0,0))
        # One short blade-like wipe introduces the result without camera shake.
        if .95<time<1.45:
            u=(time-.95)/.5
            x=-220+1720*ease(u)
            alpha=round(95*math.sin(math.pi*u))
            pygame.draw.polygon(self.fx,(220,214,190,alpha),
                [(x-290,180),(x+150,106),(x+230,104),(x-272,188)])
        target.blit(self.fx,(0,0))

        self.layer.fill((0,0,0,0));v.frame=self.layer
        header=ease((time-1.1)/.65)
        dy=round((1-header)*13)
        v.text('HUYẾT LỘ TAM GIANG',80,40+dy,19,MUTED)
        width=round(self.brush.get_width()*header)
        if width:self.layer.blit(self.brush,(52,84+dy),(0,0,width,self.brush.get_height()))
        # Matte gold lettering retains sharp Vietnamese accents.
        shadow=self.title.copy();shadow.fill((25,18,14,255),special_flags=pygame.BLEND_RGBA_MULT)
        self.layer.blit(shadow,(82,82+dy))
        self.layer.blit(self.title,(79,78+dy))
        v.text('NHIỆM VỤ HOÀN THÀNH',85,204+dy,22,IVORY)
        v.text('Đưa dân về an toàn',84,244+dy,27,GOLD)
        if time>2.0:
            u=ease((time-2.0)/.3)
            stamp=pygame.transform.rotozoom(self.seal,0,1+.14*(1-u))
            stamp.set_alpha(round(240*u))
            self.layer.blit(stamp,stamp.get_rect(center=(657,254)))
        pygame.draw.line(self.layer,(151,129,89),(84,596),(552,596),1)
        v.text('AN NGHĨA ĐƯỜNG GHI NHẬN',84,613,16,GOLD)
        v.text('Cả ba huynh đệ trở về võ đường.',84,642,19,IVORY)

        # The skill is presented as a scroll, with only one reward and one action.
        unfold=ease((time-2.6)/.85)
        old=self.layer.get_clip()
        self.layer.set_clip(pygame.Rect(780,224,429,round(430*unfold)))
        self.layer.blit(self.paper,(780,224))
        ink=(63,47,31)
        v.text('BÍ KÍP VÕ CÔNG',994,264,19,(117,72,41),'center')
        title=self.scroll_font.render('Liên Hoàn Cước',True,ink)
        self.layer.blit(title,title.get_rect(midtop=(994,282)))
        v.text('Phá thế vây · mở đường phản công',994,326,16,ink,'midtop')
        if time>3.5:
            part,index,lift,u=self.move(time-1.05)
            v.actor(f'kungfu_{part}_{index}',994,568,234,1,tint,lift=lift)
            pulse=max(0.,1-abs(u-.56)/.24) if part=='back_kick' else max(0.,(u-.76)/.24)
            if pulse:
                for i in range(12):
                    xx=986+(i-5.5)*6*pulse
                    pygame.draw.ellipse(self.layer,(127,100,66,round(65*pulse)),
                        (round(xx),565-i%3,7+i%3*2,3+i%2))
        v.text('3 ngón  →  thả tay  →  3 ngón',994,589,19,ink,'midtop')
        v.text('Minh hoạ nhịp chiêu',994,617,16,(132,112,81),'midtop')
        self.layer.set_clip(old)
        # Continue appears only after the move has had time to be read.
        if time>9.2:
            button=pygame.Rect(84,675,520,31)
            pygame.draw.line(self.layer,(151,129,89),(button.x,button.y-8),(button.right,button.y-8),1)
            v.text('Giữ 1 ngón · Trở về An Nghĩa Đường',button.x,button.y,19,GOLD)
            progress=ease((time-14.3)/1.2)
            if progress:pygame.draw.line(self.layer,GOLD,(84,711),(84+round(520*progress),711),2)
        self.layer.set_alpha(round(255*header))
        target.blit(self.layer,(0,0));self.layer.set_alpha(255)
        v.frame=target

