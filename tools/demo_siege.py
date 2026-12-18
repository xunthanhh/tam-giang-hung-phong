"""Play mission three using ordinary inputs. No webcam or learned-AI claims."""
import argparse
import json
from pathlib import Path
from tempfile import gettempdir
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_pass_v3 import MartialBot
from tools.demo_campaign import Campaign,Input,CampaignView,SIZE,STEP,pygame,cv2,mix_capture
from game.campaign_siege import CELL_X


class SiegeBot(MartialBot):
    def __init__(self):
        super().__init__()
        self.rest_since=None

    def decide(self,g):
        if g.mode=='guild_rest':
            if self.rest_since is None:self.rest_since=g.time
            self.label='Nhận nhiệm vụ từ thầy Đặng Hổ'
            return Input(choice=2 if g.time-self.rest_since>2 else 0)
        if g.index==6 and g.dialogue<0 and not g.travel:
            if g.cell_opened_at is None and abs(g.x-CELL_X)<85 and not any(abs(e.x-CELL_X)<195 for e in g.living):
                self.label='Mở cửa giam cho hai huynh đệ'
                return Input(interact=True)
            # Escort movement takes priority over distant opponents. Nearby
            # soldiers are still fought through the normal combat controller.
            if g.cell_opened_at is not None and not any(abs(e.x-g.x)<290 for e in g.living):
                delta=g.goal_x()-g.x
                self.label='Giữ đường cho huynh đệ rút lui'
                return Input(move=(1 if delta>0 else -1) if abs(delta)>30 else 0,
                             interact=g.clear and g.x>g.scene.length-128)
        return super().decide(g)


def run(args):
    pygame.init();pygame.display.set_mode((1,1))
    g=Campaign()
    checkpoint=dict(scene=0,health=100,defeated=0,parries=0,retries=0,
                    home_return=True,return_reported=True,lien_hoan_unlocked=True)
    g.resume(checkpoint)
    if args.battle:g.enter(6)
    b=SiegeBot();v=None if args.verify else CampaignView()
    screen=pygame.Surface(SIZE) if v else None
    scratch=Path(gettempdir());writer=None
    if v:
        writer=cv2.VideoWriter(str(scratch/'siege_v1_picture.mp4'),cv2.CAP_MSMF,
            cv2.VideoWriter_fourcc(*'H264'),30,SIZE)
        assert writer.isOpened()
    frames=0;visited=[];milestones={};health_low=100;finished_at=None;complete=False
    captures=set()
    try:
        for tick in range(420*60):
            if g.index not in visited:visited.append(g.index)
            cmd=b.decide(g)
            g.step(STEP,cmd)
            health_low=min(health_low,g.health)
            if g.mode=='lost':raise RuntimeError(f'Bot defeated at {g.index}, {g.x:.1f}, {g.time:.1f}s')
            keys=[]
            if g.index==0 and g.siege_briefing and g.dialogue==0:keys.append('Nhan_Nhiem_Vu')
            if g.mode=='prepare':keys.append('Trang_Bi')
            if g.index==5 and g.x>900:keys.append('Duong_Vao_Trai')
            if g.index==6:
                if g.x>650 and any(a.swing for a in g.mounted_allies):keys.append('Dai_Chien')
                if g.x>2700 and g.cell_opened_at is None:keys.append('Nha_Giam')
                if g.cell_opened_at is not None:
                    age=g.time-g.cell_opened_at
                    if age>1.8:keys.append('Mo_Cua_Giam')
                    if age>7.0:keys.append('Ho_Tong_Vien_Binh')
                if g.inspected:keys.append('Cuu_Du_Hai_Nguoi')
            if g.mode=='guild_rest' and g.siege_completed:
                complete=True
                if finished_at is None:finished_at=g.time
                keys.append('Ve_Vo_Duong')
            for key in keys:
                if key not in milestones:
                    milestones[key]=round(g.time,2)
                    print(f'{g.time:.1f}s {key} HP {g.health} enemies {len(g.living)}',flush=True)
            if writer and tick%2==0:
                v.draw(g,screen,bot='DEMO BOT · '+b.label)
                writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR));frames+=1
                for key in keys:
                    if key not in captures:
                        pygame.image.save(screen,f'Man3_{key}.png');captures.add(key)
            if finished_at is not None and g.time-finished_at>3:break
        assert complete,(g.index,g.x,g.health,g.mode,g.goal_x(),len(g.living),g.siege_rescued_x)
    finally:
        if writer:writer.release()
    report=dict(visited=visited,complete=complete,seconds=round(g.time,2),minimum_health=health_low,
                final_health=g.health,allies=6,camp_guards=24,rescued=2,milestones=milestones,
                camera_opened=False,controller='scripted bot, ordinary Input; not a trained AI model')
    if writer:mix_capture(scratch/'siege_v1_audio.wav',frames/30,g.events,lead=0,speed=1,start_scene=6 if args.battle else 0)
    Path('docs/KIEM_TRA_MAN_3.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False),flush=True)
    pygame.quit()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--verify',action='store_true');parser.add_argument('--battle',action='store_true')
    run(parser.parse_args())
