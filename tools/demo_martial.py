"""Capture the playable hand-to-hand combinations, without opening a camera."""

from pathlib import Path
import sys
from tempfile import gettempdir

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
        if game.dojo_departing:
            break
    assert game.dojo_departing, 'The normal tutorial must finish before the demonstration.'
    for _ in range(55):
        game.step(STEP,Input(move=1))
    game.step(STEP,Input(switch_style=True))
    for _ in range(25):
        game.step(STEP,Input())
    view=CampaignView()
    screen=pygame.Surface(SIZE)
    scratch=Path(gettempdir())
    writer=cv2.VideoWriter(str(scratch/'martial_picture.mp4'),cv2.CAP_MSMF,
                           cv2.VideoWriter_fourcc(*'H264'),30,SIZE)
    assert writer.isOpened()
    origin=game.time
    first_event=len(game.events)
    frame_count=0
    ticks=0
    seen=set()

    def play(seconds,command=Input(),label='Tay không · Trang phục đang trang bị'):
        nonlocal ticks,frame_count
        for _ in range(round(seconds/STEP)):
            game.step(STEP,command)
            if game.action=='martial_form':
                seen.add(game.active_martial.sprite)
            ticks+=1
            if ticks%2:
                continue
            view.draw(game,screen,bot=label)
            writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
            frame_count+=1
            if game.action=='martial_form':
                age=game.action_total-game.action_time
                if abs(age-game.active_martial.contact)<STEP:
                    pygame.image.save(screen,Path(__file__).resolve().parents[1]/f'Vo_Moi_{game.active_martial.sprite}.png')

    play(1.1)
    for facing in (1,-1):
        for source,name in (('heavy','Đá hậu xoay'),('light','Bật nhảy đá thẳng'),
                            ('guard','Bật nhảy đá vòng'),('dodge','Nhào lộn ngang')):
            label=f'DEMO BOT · {name}'
            if source=='guard':
                play(.55,Input(guard=True,face=facing),label)
            elif source=='dodge':
                play(STEP,Input(dodge=True,move=-facing,face=facing),label)
                play(.84,label=label)
            else:
                play(STEP,Input(light=source=='light',heavy=source=='heavy',face=facing),label)
                play(.70,label=label)
            play(STEP,Input(dodge=True,face=facing),label)
            assert game.action=='martial_form',(source,game.action,game.link_source)
            play(1.45,label=label)
            play(.85,label=label)
    play(1.)
    writer.release()
    assert len(seen)==4,seen
    events=[(time-origin,effect) for time,effect in game.events[first_event:]]
    mix_capture(scratch/'martial_audio.wav',frame_count/30,events,lead=0,speed=1)
    print({'frames':frame_count,'seconds':frame_count/30,'moves':sorted(seen),'outfit':game.outfit})


if __name__=='__main__':
    main()
