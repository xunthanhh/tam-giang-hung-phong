"""Visual proposal for a mission reward screen; does not grant gameplay unlocks."""
import math
import pygame
from game.hud_icons import skill_glyph
from game.campaign_view import SIZE,GOLD,IVORY,MUTED,WORLD_SCALE


def ease(value):
    value=max(0.,min(1.,value))
    return value*value*(3-2*value)


class MissionResultPreview:
    def __init__(self,view):
        self.view=view
        self.background=view.world_backdrop(3,2496)
        self.layer=pygame.Surface(SIZE,pygame.SRCALPHA)
        self.shade=pygame.Surface(SIZE,pygame.SRCALPHA)
        self.preview=pygame.Rect(746,337,438,224)

    def move(self,time):
        # A timing illustration assembled from existing 24-pose animations.
        # This is not a newly trained class or a registered combat skill.
        phase=max(0.,time-3.15)%4.9
        if phase<.45:return 'back_kick',0,0.,0
        phase-=.45
        for part,duration,hop in (('back_kick',.95,0),('jump_front',1.10,36),('tornado',1.25,43)):
            if phase<duration:
                u=phase/duration
                return part,min(23,int(u*24)),hop*math.sin(math.pi*u),u
            phase-=duration
        return 'back_kick',0,0.,0

    def draw(self,time,target):
        v=self.view
        v.depth_queue=v.world_overlay_queue=None
        v.frame=target
        target.blit(self.background,(-800,0))
        # These world characters keep the normal game scale. The larger move
        # demonstration belongs to its own framed preview area.
        tint=(250,248,244)
        for name,x,y in (('hai',110,566),('lam',244,547)):
            v.actor(f'veteran_sneak_{name}_0',x,y,171,1,tint)
        frame=max(8,11-int(time/.22))
        pose=f'man2_bach_{frame}'
        v.actor(pose,424,554,v.hero_height(pose),1,tint)
        self.shade.fill((9,15,17,round(125*ease((time-.6)/1.1))))
        target.blit(self.shade,(0,0))

        self.layer.fill((0,0,0,0));v.frame=self.layer
        reveal=ease((time-.9)/.8)
        y=round(24*(1-reveal))
        v.text('AN NGHĨA ĐƯỜNG   /   NHIỆM VỤ 02',80,46+y,19,GOLD)
        title=v.title_font.render('Nhiệm vụ hoàn thành',True,IVORY)
        self.layer.blit(title,(76,84+y))
        pygame.draw.line(self.layer,GOLD,(80,158+y),(168,158+y),2)
        v.text('Đưa dân về an toàn',80,177+y,27,GOLD)
        v.text('Một chuyến đi trọn nghĩa.',80,215+y,19,MUTED)
        v.panel(pygame.Rect(80,599,530,68),235)
        v.text('ĐÃ HOÀN THÀNH',99,611,16,GOLD)
        v.text('Cứu dân chài · đưa mọi người tới bến',99,638,19,IVORY)
        # Quiet, tactile reward card, aligned to the existing native game UI.
        card=pygame.Rect(719,215,491,457)
        v.panel(card,248)
        pygame.draw.line(self.layer,GOLD,(card.x+22,card.y+1),(card.x+105,card.y+1),2)
        badge=pygame.Rect(742,239,57,57)
        pygame.draw.rect(self.layer,(54,48,34),badge,border_radius=5)
        pygame.draw.rect(self.layer,(142,119,77),badge,1,border_radius=5)
        icon=pygame.transform.smoothscale(skill_glyph(14,GOLD),(41,41))
        self.layer.blit(icon,(badge.x+8,badge.y+8))
        v.text('VÕ CÔNG MỚI',814,238,16,GOLD)
        v.text('Liên Hoàn Cước',811,262,36,IVORY)
        v.text('Tạo khoảng trống khi bị vây',743,310,19,MUTED)
        pygame.draw.rect(self.layer,(26,31,29),self.preview,border_radius=4)
        pygame.draw.rect(self.layer,(73,78,65),self.preview,1,border_radius=4)
        pygame.draw.line(self.layer,(92,89,67),(774,535),(1158,535),1)
        v.text('XEM CHIÊU',762,349,16,MUTED)
        v.text('Minh hoạ động tác',1167,349,16,MUTED,'topright')
        v.frame=self.layer
        old=self.layer.get_clip();self.layer.set_clip(self.preview)
        part,index,lift,u=self.move(time)
        v.actor(f'kungfu_{part}_{index}',960,535,220,1,tint,lift=lift)
        # Foot dust follows the planted foot / landing, never a luminous spell.
        pulse=max(0.,1-abs(u-.56)/.25) if part=='back_kick' else max(0.,(u-.76)/.24)
        if pulse>0:
            for i in range(10):
                spread=(i-4.5)*7*pulse
                cy=533-(i%3)*2*pulse
                pygame.draw.ellipse(self.layer,(126,111,88,round(70*pulse)),
                    (round(950+spread),round(cy),7+i%3*3,3+i%2))
        self.layer.set_clip(old)
        v.text('3 ngón  →  thả tay  →  3 ngón',963,576,19,GOLD,'midtop')
        button=pygame.Rect(743,614,443,40)
        pygame.draw.rect(self.layer,(64,57,38),button,border_radius=4)
        pygame.draw.rect(self.layer,(163,136,88),button,1,border_radius=4)
        v.text('1 ngón · Về An Nghĩa Đường',button.centerx,button.centery,19,IVORY,'center')
        progress=ease((time-10.0)/1.3)
        if progress:
            pygame.draw.rect(self.layer,GOLD,(button.x+2,button.bottom-4,round((button.width-4)*progress),2))
        self.layer.set_alpha(round(255*reveal))
        target.blit(self.layer,(0,0));self.layer.set_alpha(255)
        v.frame=target

