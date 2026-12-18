"""Armory-based reward-screen proposal, matching the existing equipment room."""
import pygame
import math
from copy import copy
from game.campaign import OUTFITS, WEAPONS, REWARD_TITLES, SWORD_FORMS, lien_hoan_phase, LIEN_HOAN_DURATION
from game.mission_result_preview import MissionResultPreview,ease
from game.campaign_view import SIZE,IVORY,MUTED
from game.hud_icons import skill_glyph


class ArmoryResultPreview(MissionResultPreview):
    def __init__(self,view,proposal=True):
        super().__init__(view)
        self.proposal=proposal
        self.ui=pygame.Surface(SIZE,pygame.SRCALPHA)

    def draw(self,time,target,confirmation=0.,game=None):
        v=self.view
        v.frame=target;v.depth_queue=v.world_overlay_queue=None
        target.blit(v.prep_art,(0,0))
        bronze=(191,173,134)
        v.text('AN NGHĨA ĐƯỜNG',228,94,27,bronze,'center')
        # One close-up actor, same type of presentation as the equipment menu.
        if time<2.8:
            part,index,lift='back_kick',0,0.
        elif self.proposal:
            part,index,lift,u=self.move(min(time,7.5)+.35)
            lift*=1.35
        else:
            phase=(time-2.8)%(LIEN_HOAN_DURATION+1.2)
            _,move,local=lien_hoan_phase(min(phase,LIEN_HOAN_DURATION-.001))
            part=move.sprite
            index=min(23,int(local/move.duration*24))
            flight=max(0.,local-move.takeoff)
            lift=max(0.,1000*move.flight*flight-1000*flight*flight)*1.7 if move.flight else 0.
            if phase>LIEN_HOAN_DURATION:part,index,lift='back_kick',0,0.
        old=target.get_clip();target.set_clip(pygame.Rect(35,168,615,491))
        rank=(game.pending_reward or 2) if game else 2
        pose=f'kungfu_{part}_{index}'
        height=407
        if game:
            preview=copy(game)
            preview.outfit,preview.weapon=rank+2,rank+3
            form=SWORD_FORMS[(0,1,3,4)[rank-1]]
            beat=time%3.15
            if rank!=2 or time%8>4.8:
                phase=max(0.,min(1.,(beat-.47)/1.24))
                if .47<=beat<=1.71:
                    prefix='form_dao' if preview.uses_dao else 'form_cut'
                    pose=f'{prefix}_{SWORD_FORMS.index(form)}_{min(5,int(phase*6))}'
                else:
                    pose='dao_guard' if preview.uses_dao else 'bac_ready'
                height=v.hero_height(pose)*2.15
                lift=24*math.sin(math.pi*phase)
            pose=v.equipped_pose(preview,pose)
        v.actor(pose,365,626,height,1,(250,248,244),lift=lift)
        target.set_clip(old)
        v.text('Trần Bách',358,665,27,IVORY,'center')

        self.ui.fill((0,0,0,0));v.frame=self.ui
        reveal=ease((time-.55)/.65)
        y=round(8*(1-reveal))
        pygame.draw.rect(self.ui,(21,29,32,223),(669,65,548,610),border_radius=9)
        v.text('Hoàn thành nhiệm vụ',704,92+y,36,IVORY)
        v.text(REWARD_TITLES[rank],706,148+y,27,bronze)
        pygame.draw.line(self.ui,(109,111,97),(706,207),(1184,207),1)
        v.text('PHẦN THƯỞNG',706,236,16,MUTED)
        icon=pygame.transform.smoothscale(skill_glyph(14,bronze),(38,38))
        self.ui.blit(icon,(703,279))
        v.text(OUTFITS[rank+2] if game else 'Liên Hoàn Cước',757,278,36,IVORY)
        v.text('Trang phục mới' if game else 'Võ công mới',759,325,16,bronze)
        v.text(WEAPONS[rank+3] if game else 'Đá liên tiếp để phá thế vây.',706,379,27,IVORY)
        v.text('Binh khí mới' if game else '3 ngón  →  thả tay  →  3 ngón',706,421,16,bronze)
        demo=('Liên Hoàn Cước' if rank==2 else form.name) if game else 'Liên Hoàn Cước'
        v.text(f'Biểu diễn · {demo}',706,476,19,MUTED)
        button=pygame.Rect(706,552,479,51)
        pygame.draw.rect(self.ui,(37,43,40,215),button,border_radius=3)
        pygame.draw.rect(self.ui,(118,121,102),button,1,border_radius=3)
        v.text('2 ngón · Mặc áo và dùng binh khí mới' if game else '1 ngón · Trở lại võ đường',button.centerx,button.centery,19,IVORY,'center')
        progress=ease((time-10.4)/1.15) if self.proposal else confirmation
        if progress:
            pygame.draw.line(self.ui,bronze,(button.x+2,button.bottom-3),
                (button.x+2+round((button.width-4)*progress),button.bottom-3),2)
        v.text('Bản xem trước' if self.proposal else '1 ngón · Cất vào võ khố, giữ bộ đang mặc',706,629,19,MUTED)
        self.ui.set_alpha(round(255*reveal));target.blit(self.ui,(0,0));self.ui.set_alpha(255)
        v.frame=target

