"""Chapter three through ordinary gesture-equivalent inputs, without a camera."""
import argparse
import json
from pathlib import Path
from tempfile import gettempdir
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_pass_v3 import MartialBot
from tools.demo_campaign import Campaign,Input,CampaignView,SIZE,STEP,pygame,cv2,mix_capture


class RiverBot(MartialBot):
    def decide(self,g):
        if g.index==5 and 753<g.x<821 and g.elapsed%4.8>2.8:
            self.label='Giữ bờ · chờ nhịp nước rút'
            return Input(guard=True)
        return super().decide(g)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--verify',action='store_true')
    parser.add_argument('--stills',action='store_true')
    args=parser.parse_args()
    pygame.init();pygame.display.set_mode((1,1))
    g=Campaign();g.resume(dict(scene=4,health=100,defeated=0,parries=0,retries=0))
    b=RiverBot();v=CampaignView() if not args.verify else None
    screen=pygame.Surface(SIZE) if v else None
    scratch=Path(gettempdir())
    writer=cv2.VideoWriter(str(scratch/'river_v7_picture.mp4'),cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*'H264'),30,SIZE) if v and not args.stills else None
    if writer:assert writer.isOpened()
    frames=0;captured=set();phases={};low=100
    for tick in range(180*60):
        g.step(STEP,b.decide(g));low=min(low,g.health)
        if g.mode=='lost':raise RuntimeError((g.scene.name,g.time,g.health))
        if g.index==6:break
        keys=[]
        if g.index==4:
            if 6<g.elapsed<6.2:keys.append('Thuyen_Vao_Ben')
            if 11<g.elapsed<11.2:keys.append('Len_Bo')
            if 1250<g.x<1300:keys.append('Ben_Moi')
            if g.living and g.dialogue<0:keys.append('Pha_Chot_Ben')
        if g.index==5:
            if 820<g.x<980:keys.append('Vuot_Da')
            if 1560<g.x<1600:keys.append('Lach_Moi')
            if g.channel_opened_at and 3<g.time-g.channel_opened_at<3.3:keys.append('Thao_Day_Thuyen_Qua')
        if g.action=='martial_form':keys.append(g.active_martial.sprite)
        for key in keys:
            if key not in phases:
                phases[key]=round(g.time,2);print(f'{g.time:.1f}s {key} HP {g.health}',flush=True)
        if v and tick%2==0 and (not args.stills or any(k not in captured for k in keys)):
            v.draw(g,screen,bot='DEMO BOT · '+b.label)
            if writer:
                writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR));frames+=1
            for key in keys:
                if key not in captured:
                    pygame.image.save(screen,Path.cwd()/f'Man3_V7_{key}.png');captured.add(key)
            if frames and frames%900==0:print(f'Captured {frames/30:.0f}s',flush=True)
    if writer:writer.release()
    assert g.index==6,(g.index,g.x,g.found)
    result=dict(seconds=round(g.time,2),video_seconds=frames/30,minimum_health=low,
        health=g.health,defeated=g.defeated,parries=g.parries,moves=sorted(b.used),phases=phases,
        ordinary_inputs_only=True,camera_opened=False)
    if writer:mix_capture(scratch/'river_v7_audio.wav',frames/30,g.events,lead=0,speed=1)
    suffix='VERIFY' if args.verify else 'STILLS' if args.stills else 'DEMO'
    Path(f'docs/MAN_3_V7_{suffix}.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result,flush=True)


if __name__=='__main__':main()
