"""Capture the upgraded pass using ordinary game inputs; never opens a webcam."""

from pathlib import Path
from tempfile import gettempdir
import sys
import json

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_campaign import (
    Campaign, Input, Bot, CampaignView, SIZE, STEP, pygame, cv2, mix_capture,
)


def main():
    pygame.display.init()
    pygame.display.set_mode((1,1))
    pygame.font.init()
    game=Campaign()
    bot=Bot(2)
    for _ in range(5000):
        game.step(STEP,bot.decide(game))
        if game.travel is not None and game.travel.destination==1:
            break
    assert game.travel is not None and game.travel.mounted
    view=CampaignView()
    surface=pygame.Surface(SIZE)
    scratch=Path(gettempdir())
    root=Path(__file__).resolve().parents[1]
    writer=cv2.VideoWriter(str(scratch/'pass_v2_picture.mp4'),cv2.CAP_MSMF,
                           cv2.VideoWriter_fourcc(*'H264'),30,SIZE)
    assert writer.isOpened()
    origin=game.time
    first_event=len(game.events)
    frames=0
    rears=0
    paused=False
    pause_until=0.
    shots=set()
    for tick in range(140*60):
        command=bot.decide(game)
        if game.index==1 and game.mounted:
            if rears<2 and game.x>(1800,4200)[rears]:
                command=Input(heavy=True)
                rears+=1
            elif not paused and game.x>3000:
                paused=True
                pause_until=game.time+2.2
            if game.time<pause_until:
                command=Input()
            bot.label='3 ngón · Ngựa chồm' if game.horse_rear_time else 'Dừng ngựa · cả đội chờ' if game.time<pause_until else 'Cưỡi ngựa qua đèo núi'
        game.step(STEP,command)
        if tick%2:
            continue
        view.draw(game,surface,bot='DEMO BOT · '+bot.label)
        writer.write(cv2.cvtColor(pygame.surfarray.array3d(surface).transpose(1,0,2),cv2.COLOR_RGB2BGR))
        frames+=1
        key='Chom_Ngua' if game.mounted and .65<game.horse_rear_time<.70 else (
            'Qua_Deo' if game.index==1 and game.mounted and game.x>3400 else (
            'Bui_Mong' if game.index==1 and game.mounted and game.x>1600 and any(.10<game.time-t<.18 for t,*_ in game.hoof_dust) else (
            'Tram_Nghi' if game.index==1 and game.watching_camp and not game.dismounting else (
            'Giao_Chien' if game.index==1 and game.ambush_time is not None and len(game.living)>5 and game.time-game.ambush_time>1.3 else ''))))
        if key and key not in shots:
            pygame.image.save(surface,root/f'Deo_Thien_Ly_V2_{key}.png')
            shots.add(key)
        if frames%450==0:
            print(f'Captured {frames/30:.0f}s',flush=True)
        if game.index>=2 and game.travel is None:
            break
    writer.release()
    assert game.index==2 and rears==2 and len(shots)==5,(game.index,rears,shots)
    events=[(time-origin,effect) for time,effect in game.events[first_event:]]
    mix_capture(scratch/'pass_v2_audio.wav',frames/30,events,lead=0,speed=1)
    result={'video_seconds':frames/30,'ordinary_inputs':True,'horse_rears':rears,
            'captured':sorted(shots),'health':game.health,'next_scene_reached':game.scene.name}
    (root/'docs'/'DEO_THIEN_LY_V2_DEMO.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result,flush=True)


if __name__=='__main__':
    main()
