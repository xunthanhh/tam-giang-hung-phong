"""Capture the approved landing -> return -> report flow without a camera."""
import json
from pathlib import Path
from tempfile import gettempdir
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_campaign import Campaign,Input,Bot,CampaignView,SIZE,STEP,pygame,cv2,mix_capture


def main():
    pygame.init();pygame.display.set_mode((1,1))
    g=Campaign();g.resume(dict(scene=4,health=100,defeated=0,parries=0,retries=0))
    b=Bot(2);v=CampaignView();screen=pygame.Surface(SIZE)
    scratch=Path(gettempdir());frames=0;rest_at=None;visited=[]
    writer=cv2.VideoWriter(str(scratch/'homecoming_picture.mp4'),cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*'H264'),30,SIZE);assert writer.isOpened()
    for tick in range(50*60):
        if g.index not in visited:visited.append(g.index)
        g.step(STEP,b.decide(g) if g.mode!='guild_rest' else Input())
        if g.mode=='guild_rest' and rest_at is None:rest_at=g.time
        if tick%2==0:
            v.draw(g,screen,bot='DEMO BOT · '+b.label)
            writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR));frames+=1
            if rest_at is not None and g.time-rest_at<.04:
                pygame.image.save(screen,'Ve_An_Nghia_Duong.png')
        if rest_at is not None and g.time-rest_at>=2.5:break
    writer.release()
    assert g.mode=='guild_rest' and visited==[4,0],(g.mode,visited)
    mix_capture(scratch/'homecoming_audio.wav',frames/30,g.events,lead=0,speed=1)
    result=dict(seconds=frames/30,visited=visited,ended_at='An Nghĩa Đường',
        mode=g.mode,no_tally_quest=True,no_pier_battle=True,next_mission_implemented=False,camera_opened=False)
    Path('docs/VE_VO_DUONG_DEMO.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result,flush=True)


if __name__=='__main__':main()
