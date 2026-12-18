"""Capture the actual fourth mission through game inputs, without webcam."""
import argparse
import json
import sys
from pathlib import Path
from tempfile import gettempdir

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_siege import SiegeBot
from tools.demo_campaign import Campaign,Input,CampaignView,SIZE,pygame,cv2,mix_capture
from game.campaign_defense import GUILD_LINE


class DefenseBot(SiegeBot):
    def decide(self,g):
        if g.index==7 and g.master_capture>12 and abs(g.x-g.mounted_allies[5].x)>200:
            self.label='Quay lại cứu thầy khỏi vòng vây'
            return Input(move=1 if g.mounted_allies[5].x>g.x else -1)
        if g.mode=='guild_rest' and not g.defense_completed:
            self.label='Nhận lệnh giữ võ đường'
            return Input(choice=2)
        if g.index==7 and g.defense_won and not g.travel:
            self.label='Báo tin giữ được võ đường'
            delta=GUILD_LINE-g.x
            return Input(move=(1 if delta>0 else -1) if abs(delta)>65 else 0,interact=abs(delta)<100)
        return super().decide(g)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    pygame.init();pygame.display.set_mode((1,1))
    g=Campaign()
    g.resume(dict(scene=0,health=100,defeated=0,parries=0,retries=0,home_return=True,
                  return_reported=True,lien_hoan_unlocked=True,siege_completed=True))
    b=DefenseBot();view=None if args.verify else CampaignView()
    screen=pygame.Surface(SIZE)
    writer=None
    scratch=Path(gettempdir())
    if view:
        writer=cv2.VideoWriter(str(scratch/'defense_raid_picture.mp4'),cv2.CAP_MSMF,
                               cv2.VideoWriter_fourcc(*'H264'),30,SIZE)
        assert writer.isOpened()
    frames=0;waves=set();finished_at=None;min_health=100;min_gate=100;contacts=0
    captured=set()
    techniques=set();fighting_posts=set();riders=set();mounted_strikes=0
    try:
        for tick in range(360*60):
            g.step(1/60,b.decide(g))
            min_health=min(min_health,g.health)
            min_gate=min(min_gate,g.guild_health)
            if g.mode=='lost':raise RuntimeError((g.x,g.time,g.health,g.guild_health,g.defense_wave))
            if g.index==7:
                riders.update(id(e) for e in g.enemies if e.rider)
                mounted_strikes=max(mounted_strikes,sum(e.strikes for e in g.enemies if e.rider))
                for i,ally in enumerate(g.mounted_allies):
                    if ally.swing:
                        techniques.add(ally.move_kind)
                        fighting_posts.add(i)
                contacts+=sum(e.contact is not None for e in g.enemies)
                if g.defense_wave not in waves:
                    waves.add(g.defense_wave)
                    print(f'Wave {g.defense_wave} at {g.time:.1f}s, HP {g.health}, gate {g.guild_health:.0f}',flush=True)
            if g.defense_completed and g.mode=='guild_rest' and finished_at is None:finished_at=g.time
            if writer and tick%2==0:
                view.draw(g,screen,bot='DEMO BOT · '+b.label)
                writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
                frames+=1
                if g.index==7 and not g.travel and 'rider' not in captured and any(
                        e.rider and e.state=='wind' and e.timer<.30 and
                        240<view.project_x(e.x,g.camera)<1020 for e in g.living):
                    pygame.image.save(screen,'Man4_Ky_Binh.png')
                    captured.add('rider')
            if finished_at is not None and g.time-finished_at>2:break
        assert g.defense_completed and waves=={1,2,3} and contacts>0,(g.index,g.x,g.time,len(g.living))
    finally:
        if writer:writer.release()
    if writer:mix_capture(scratch/'defense_raid_audio.wav',frames/30,g.events,lead=0,speed=1)
    result=dict(completed=True,waves=sorted(waves),guards=30,minimum_health=min_health,
                maximum_master_capture=round(100-min_gate,1),seconds=round(g.time,2),
                fighting_posts=len(fighting_posts),allied_moves=sorted(techniques),
                cavalry=len(riders),mounted_strikes=mounted_strikes,input_controller='scripted bot',camera_opened=False)
    Path('docs/KIEM_TRA_MAN_4.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result,flush=True)
    pygame.quit()


if __name__=='__main__':main()
