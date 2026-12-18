"""Play the mountain/rest/ambush/branch/forest sequence through normal inputs."""

from pathlib import Path
from tempfile import gettempdir
import sys
import json
import argparse

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_campaign import Campaign,Input,Bot,CampaignView,SIZE,STEP,pygame,cv2,mix_capture
from game.campaign import MARTIAL_MOVES


class MartialBot(Bot):
    def __init__(self):
        super().__init__(2)
        self.combo=None
        self.combo_phase=''
        self.follow_at=0.
        self.next_combo=0.
        self.turn=0
        self.used=set()

    def decide(self,g):
        active=(g.index in (1,2,3,4,5,6,7) and not g.travel and g.dialogue<0
                and not g.mounted and not g.stalking and g.living
                and (g.index in (2,4,5,6,7) or g.index==1 and g.ambush_time is not None
                     or g.index==3 and (g.market_alert==3 or g.found>=2)))
        if not active:
            self.combo=None
            return super().decide(g)
        targets=[e for e in g.living if g.index!=7 or e.entry_at is None]
        if not targets:
            self.label='Giữ thế chặn cổng'
            return Input(guard=True)
        enemy=min(targets,key=lambda e:abs(e.x-g.x))
        direction=1 if enemy.x>=g.x else -1
        distance=abs(enemy.x-g.x)
        if g.action=='martial_form':
            self.used.add(g.active_martial.sprite)
            self.label=g.active_martial.name
            return Input()
        if g.action=='hurt':
            self.combo=None
            return Input()
        # Let the enemy wind-up remain readable, then use the same timing a
        # player can reproduce. This does not change health or enemy state.
        threat=next((e for e in g.living if e.state in ('wind','combo') and
                     abs(e.x-g.x)<125 and e.timer<.20),None)
        if threat is not None and not g.action:
            self.combo=None
            self.label='Gạt đòn · tìm nhịp phản công'
            return Input(guard=True,face=1 if threat.x>g.x else -1)
        if self.combo is not None:
            move=self.combo
            if move.source=='guard' and g.time<self.follow_at:
                self.label='Giữ thế đỡ'
                return Input(guard=True,face=direction)
            if g.time<self.follow_at or g.action:
                return Input()
            if g.link_source==move.source and g.time<=g.link_until and not g.dodge_cooldown and g.stamina>=move.cost:
                self.combo=None
                self.next_combo=g.time+move.duration+1.0
                self.label='Nối cước · '+move.name
                return Input(dodge=True,face=direction)
            self.combo=None
        if g.action:
            return Input()
        if distance>100:
            self.label='Đổi vị trí · áp sát đối thủ'
            return Input(move=direction)
        if g.time<self.next_combo or g.stamina<48:
            return super().decide(g)
        move=MARTIAL_MOVES[self.turn%len(MARTIAL_MOVES)]
        self.turn+=1
        self.combo=move
        if move.source=='guard':
            self.follow_at=g.time+.44
            return Input(guard=True,face=direction)
        if move.source=='dodge':
            self.follow_at=g.time+.86
            return Input(dodge=True,move=-direction,face=direction)
        duration=(.56 if move.source=='heavy' else .42) if g.boxing else (.67 if move.source=='heavy' else .39)
        self.follow_at=g.time+duration+.13
        return Input(light=move.source=='light',heavy=move.source=='heavy',face=direction)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    pygame.display.init()
    pygame.display.set_mode((1,1))
    pygame.font.init()
    g=Campaign()
    b=MartialBot()
    for _ in range(5000):
        g.step(STEP,b.decide(g))
        if g.travel and g.travel.destination==1:
            break
    assert g.travel is not None
    origin=g.time
    first=len(g.events)
    view=CampaignView() if not args.verify else None
    screen=pygame.Surface(SIZE) if view else None
    scratch=Path(gettempdir())
    writer=cv2.VideoWriter(str(scratch/'pass_v3_right_picture.mp4'),cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*'H264'),30,SIZE) if view else None
    if writer:
        assert writer.isOpened()
    rears=0
    frames=0
    captures=set()
    health_low=100
    for tick in range(230*60):
        cmd=b.decide(g)
        if g.index==1 and g.mounted and rears<2 and g.x>(1800,4200)[rears]:
            cmd=Input(heavy=True)
            rears+=1
        g.step(STEP,cmd)
        health_low=min(health_low,g.health)
        if g.mode=='lost':
            raise RuntimeError(f'Bot defeated: {g.time-origin:.1f}s, moves={b.used}')
        if tick%2==0 and view:
            view.draw(g,screen,bot='DEMO BOT · '+b.label)
            writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
            frames+=1
            keys=[]
            if g.index==1 and g.mounted and g.x>2200:keys.append('Duong_Doi')
            if g.index==1 and g.stalking and 6550<g.x<6650:keys.extend(('Rinh','Linh_Nghi'))
            if g.action=='martial_form':keys.append(g.active_martial.sprite)
            if g.index==1 and g.bridge_reveal and 4.5<g.time-g.bridge_reveal<4.7:keys.append('Doan_Xe_Tu')
            if g.carrying:keys.append('Mang_Ruong')
            if g.index==2 and 1150<g.x<1300:keys.append('Hac_Lam')
            for key in keys:
                if key not in captures:
                    pygame.image.save(screen,Path.cwd()/f'Deo_Hac_Lam_V3_{key}.png')
                    captures.add(key)
            if frames%900==0:print(f'Captured {frames/30:.0f}s',flush=True)
        if g.index==3:
            break
    if writer:
        writer.release()
    assert g.index==3 and len(b.used)==4,(g.index,b.used)
    result={'seconds':round(g.time-origin,2),'video_seconds':frames/30,'moves':sorted(b.used),
            'minimum_health':health_low,'health':g.health,'rears':rears,'next_scene':g.scene.name,
            'parry_events':sum(effect=='parry' for _,effect in g.events[first:]),
            'screenshots':sorted(captures),'ordinary_inputs_only':True}
    if view:
        events=[(time-origin,effect) for time,effect in g.events[first:]]
        mix_capture(scratch/'pass_v3_right_audio.wav',frames/30,events,lead=0,speed=1)
    Path('docs/DEO_HAC_LAM_V3_DEMO.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result,flush=True)


if __name__=='__main__':
    main()
