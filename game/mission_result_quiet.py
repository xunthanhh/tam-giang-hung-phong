"""Minimal reward proposal: intact scenery, restrained type, one real actor."""
import math
import pygame
from game.mission_result_preview import MissionResultPreview,ease
from game.campaign_view import SIZE,IVORY,MUTED


class QuietResultPreview(MissionResultPreview):
    def __init__(self,view):
        super().__init__(view)
        self.ui=pygame.Surface(SIZE,pygame.SRCALPHA)
        self.grading=pygame.Surface(SIZE,pygame.SRCALPHA)
        for y in range(235):
            pygame.draw.line(self.grading,(8,14,17,round(145*(1-y/235)**1.6)),(0,y),(1280,y))
        for y in range(620,720):
            pygame.draw.line(self.grading,(8,14,17,round(115*(y-620)/100)),(0,y),(1280,y))

    def draw(self,time,target):
        v=self.view
        v.frame=target;v.depth_queue=v.world_overlay_queue=None
        target.blit(self.background,(-800,0))
        tint=(250,248,244)
        for name,x,y in (('hai',310,562),('lam',432,548)):
            v.actor(f'veteran_sneak_{name}_0',x,y,171,1,tint)
        if time<1.:
            pose=f'man2_bach_{max(8,11-int(time/.23))}'
            height=v.hero_height(pose);lift=0.
        elif time<2.8:
            pose='man2_bach_8';height=v.hero_height(pose);lift=0.
        else:
            part,index,lift,u=self.move(min(time,7.5)+.35)
            pose=f'kungfu_{part}_{index}';height=171
        v.actor(pose,654,555,height,1,tint,lift=lift)
        target.blit(self.grading,(0,0))

        self.ui.fill((0,0,0,0));v.frame=self.ui
        reveal=ease((time-.9)/.65)
        v.text('Nhiệm vụ hoàn thành',64,57,36,IVORY)
        pygame.draw.line(self.ui,(154,144,116),(65,110),(126,110),1)
        v.text('Đưa dân về an toàn',64,129,22,MUTED)
        self.ui.set_alpha(round(255*reveal));target.blit(self.ui,(0,0));self.ui.set_alpha(255)

        self.ui.fill((0,0,0,0));v.frame=self.ui
        reward=ease((time-2.1)/.55)
        card=pygame.Rect(891,466,325,138)
        pygame.draw.rect(self.ui,(15,24,24,205),card,border_radius=3)
        pygame.draw.line(self.ui,(110,117,104),(card.x+18,card.y+1),(card.x+77,card.y+1),1)
        v.text('VÕ CÔNG MỚI',913,482,16,(178,178,159))
        v.text('Liên Hoàn Cước',911,510,27,IVORY)
        v.text('3 ngón → thả tay → 3 ngón',913,551,16,(200,196,173))
        v.text('Minh hoạ nhịp chiêu',913,579,16,(144,154,148))
        self.ui.set_alpha(round(255*reward));target.blit(self.ui,(0,0));self.ui.set_alpha(255)

        if time>7.8:
            self.ui.fill((0,0,0,0));v.frame=self.ui
            progress=ease((time-10.4)/1.15)
            pygame.draw.circle(self.ui,(154,157,141),(78,666),13,1)
            v.text('1',78,666,16,IVORY,'center')
            v.text('Giữ 1 ngón · Về võ đường',102,655,19,IVORY)
            if progress:pygame.draw.line(self.ui,(177,176,152),(102,688),(102+round(256*progress),688),1)
            self.ui.set_alpha(round(255*ease((time-7.8)/.5)))
            target.blit(self.ui,(0,0));self.ui.set_alpha(255)
        v.frame=target

