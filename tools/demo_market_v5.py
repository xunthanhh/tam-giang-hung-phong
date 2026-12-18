"""Record chapter two using ordinary game inputs; never opens the camera."""
import argparse
import json
from pathlib import Path
from tempfile import gettempdir
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_pass_v3 import MartialBot
from tools.demo_campaign import Campaign,Input,CampaignView,SIZE,STEP,pygame,cv2,mix_capture


class MarketBot(MartialBot):
    def __init__(self):
        super().__init__()
        self.warning_holds={}

    def decide(self,g):
        if g.index==3 and g.found==1 and not g.market_cart_moving and g.market_alert<3:
            alert=g.market_alert
            if alert:
                self.warning_holds.setdefault(alert,g.time)
                if g.time-self.warning_holds[alert]<1.3:
                    self.label='Quan sát hộ vệ cảnh cáo'
                    return Input()
            self.label='Tiếp cận xe áp giải'
            return Input(move=1)
        return super().decide(g)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--stills',action='store_true')
    args=parser.parse_args()
    pygame.init()
    pygame.display.set_mode((1,1))
    g=Campaign()
    g.resume(dict(scene=2,health=100,defeated=0,parries=0,retries=0))
    b=MarketBot()
    v=CampaignView() if not args.verify else None
    screen=pygame.Surface(SIZE) if v else None
    scratch=Path(gettempdir())
    writer=cv2.VideoWriter(str(scratch/'market_v5_final_picture.mp4'),cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*'H264'),30,SIZE) if v and not args.stills else None
    if writer:assert writer.isOpened()
    frames=0
    captures=set()
    phases={}
    health_low=100
    release=None
    complete=False
    for tick in range(240*60):
        cmd=b.decide(g)
        g.step(STEP,cmd)
        health_low=min(health_low,g.health)
        if g.mode=='lost':
            raise RuntimeError(f'Bot defeated at {g.scene.name} {g.time:.1f}s')
        if g.index==4:
            complete=True
            break
        keys=[]
        if g.index==2 and 1150<g.x<1300:keys.append('Hac_Lam')
        if g.index==3:
            if g.elapsed<.1:keys.append('Vao_Cho')
            if g.tea_since and 1.8<g.time-g.tea_since<2.1:keys.append('Uong_Tra')
            if g.market_alert==2:keys.append('Canh_Cao')
            if g.market_alert==3 and g.found<2:keys.append('Hon_Chien')
            if g.rescue_released_at is not None:
                release=g.time-g.rescue_released_at
                if .95<release<1.1:keys.append('Xuong_Xe')
            if g.found==2 and 3460<g.rescue_x<3485:keys.append('Ho_Tong')
            if g.rescue_boarded==3:keys.append('Len_Do')
            if g.rescue_castoff and 3.8<g.time-g.rescue_castoff<4.1:keys.append('Roi_Ben')
        if g.action=='martial_form' and .35<1-g.action_time/g.action_total<.65:
            keys.append(g.active_martial.sprite)
        for key in keys:
            if key not in phases:
                phases[key]=round(g.time,2)
                print(f'{g.time:.1f}s {key} HP {g.health}',flush=True)
        if v and tick%2==0 and (not args.stills or any(k not in captures for k in keys)):
            v.draw(g,screen,bot='DEMO BOT · '+b.label)
            if writer:
                writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
                frames+=1
            for key in keys:
                if key not in captures:
                    pygame.image.save(screen,Path.cwd()/f'Man2_V5_{key}.png')
                    captures.add(key)
            if frames and frames%900==0:print(f'Captured {frames/30:.0f}s',flush=True)
    if writer:writer.release()
    assert complete,(g.index,g.x,g.found,g.rescue_x,g.health)
    required={'Uong_Tra','Canh_Cao','Hon_Chien','Xuong_Xe','Ho_Tong','Len_Do','Roi_Ben'}
    assert required<=phases.keys(),required-phases.keys()
    result=dict(seconds=round(g.time,2),video_seconds=frames/30,minimum_health=health_low,
        health=g.health,parries=g.parries,defeated=g.defeated,moves=sorted(b.used),
        escort_count=12,phases=phases,ordinary_inputs_only=True,camera_opened=False)
    if writer:
        mix_capture(scratch/'market_v5_final_audio.wav',frames/30,g.events,lead=0,speed=1)
    suffix='_STILLS' if args.stills else '_DEMO' if v else '_VERIFY'
    Path(f'docs/MAN_2_V5{suffix}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result,flush=True)


if __name__=='__main__':
    main()

