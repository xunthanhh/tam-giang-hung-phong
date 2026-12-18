"""Play the campaign with ordinary inputs, or record highlights of the same run."""
import argparse
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from tools.demo_defense import DefenseBot
from tools.demo_market_v5 import MarketBot
from tools.demo_campaign import Campaign, Input, CampaignView, SIZE, STEP, mix_capture, pygame
from game.campaign_data import FINAL_SCENE
from game.play_campaign import GestureControl, SOUNDS
from game.sound_fx import SoundFX
from game.living_menu import SplashLoadingScreen, LoadingIntroPlayer
from game.versus_arena import VersusArena, render_versus_arena


class CampaignPilot:
    def __init__(self):
        self.field = DefenseBot()
        self.market = MarketBot()
        self.last_mode = None
        self.since = 0.
        self.label = ''

    def decide(self,g):
        if self.last_mode != g.mode:
            self.since=g.time
            self.last_mode=g.mode
        if g.mode=='prepare':
            self.label='Chọn trang bị · lên đường'
            return Input(choice=1 if g.time-self.since>2 else 0)
        if g.mode=='mission_reward':
            self.label='Nhận và mặc trang bị mới'
            return Input(choice=2 if g.reward_elapsed>3.2 else 0)
        if g.mode=='guild_rest':
            self.label='Nghe tin từ bến · nhận nhiệm vụ'
            return Input(choice=2 if g.time-self.since>2 else 0)
        if g.index==FINAL_SCENE and not g.travel and not g.living:
            self.label=g.objective
            delta=g.scene.waypoint-g.x
            return Input(move=(1 if delta>0 else -1) if abs(delta)>50 else 0,
                         interact=g.can_board_final_boat)
        bot=self.market if g.index==3 else self.field
        cmd=bot.decide(g)
        self.label=bot.label
        return cmd


def highlight(g):
    if g.travel:return None
    if g.mode=='guild_rest':return 'end' if g.finale_completed else None
    if g.mode=='prepare':return 'equipment'
    if g.index==0:
        if g.finale_completed:return 'epilogue'
        if g.practicing and g.practice==1:return 'boxing'
        if g.practicing and g.practice==4:return 'sword'
    if g.index==1 and g.mounted:return 'ride'
    if g.index==1 and g.ambush_time is not None and g.living:return 'ambush'
    if g.index==3 and g.found==2:return 'rescue'
    if g.index==6 and g.cell_opened_at is not None:return 'cell'
    if g.index==7 and g.defense_wave==3:return 'guild'
    if g.index==FINAL_SCENE:
        if g.rescue_castoff is not None:return 'depart'
        if g.final_wave==2 and g.living:return 'captain'
        if len(g.boat_departures)==1:return 'boat'
    return None


def opening_frames(screen):
    splash=SplashLoadingScreen()
    for i in range(45):
        age=i/30
        splash.draw(screen,progress=(i+1)/45,t_sec=age,message='Đang nạp thế giới & nhân vật…')
        yield
    intro=LoadingIntroPlayer()
    try:
        while not intro.done:
            intro.step_and_draw(screen,1/30)
            if not intro.done and (intro._elapsed<1.5 or intro._elapsed>7.6):
                yield
    finally:
        intro.close()


def side_mode_frames(view,screen):
    g=Campaign()
    g.enter_free_training()
    for tick in range(132):
        events=len(g.events)
        advance=bool(g.living) and abs(g.living[0].x-g.x)>86
        g.step(1/30,Input(move=1 if advance else 0,light=not advance and tick<88,heavy=not advance and tick>=88))
        view.draw(g,screen,bot='BOT · Tập luyện')
        yield [name for _,name in g.events[events:]]
    for size in (1,2):
        arena=VersusArena(team_size=size,difficulty=g.difficulty)
        for tick in range(150):
            arena.step(1/30,arena._ai_command(arena.p1,1/30),arena._ai_command(arena.p2,1/30))
            render_versus_arena(arena,view,g,screen)
            yield arena.events


def run(video=None,verify=False):
    offline=verify or video is not None
    if offline:
        os.environ['SDL_VIDEODRIVER']='dummy'
        os.environ['SDL_AUDIODRIVER']='dummy'
    pygame.init()
    screen=pygame.display.set_mode((1,1) if verify else SIZE)
    pygame.display.set_caption('Tam Giang Hùng Phong · Bot chơi thử')
    view=None if verify else CampaignView()
    sound=SoundFX() if not offline else None
    clock=pygame.time.Clock()
    g=Campaign()
    pilot=CampaignPilot()
    hand=GestureControl()
    menu='armory'
    entered=0.
    seen=set()
    counts={}
    effects=[]
    frame_count=0
    end_since=None
    with TemporaryDirectory() as folder:
        picture=Path(folder)/'picture.mp4'
        writer=None
        try:
            if video:
                writer=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24',
                    '-video_size','1280x720','-framerate','30','-i','-','-an','-c:v','libx264',
                    '-preset','veryfast','-crf','20','-pix_fmt','yuv420p',str(picture)],stdin=subprocess.PIPE)
                for _ in opening_frames(screen):
                    writer.stdin.write(pygame.image.tobytes(screen,'RGB'))
                    frame_count+=1
            for tick in range(60*1800):
                if not offline:
                    for event in pygame.event.get():
                        if event.type==pygame.QUIT or event.type==pygame.KEYDOWN and event.key==pygame.K_ESCAPE:return
                before=len(g.events)
                progress=0.
                if menu:
                    g.time+=STEP
                    pointing=g.time-entered>1.4
                    hand.observe('Nhat Duong Chi' if pointing else 'Thu The',.5,STEP)
                    progress=min(1.,hand.center_held/.78) if pointing and hand.pose=='point' else 0.
                    if hand.confirm(limit=.72):
                        menu=''
                        entered=g.time
                        g.emit('learn')
                else:
                    g.step(STEP,pilot.decide(g))
                if g.mode=='lost':
                    if g.retries>=5:raise RuntimeError(f'Bot repeatedly lost at scene {g.index}')
                    if pilot.last_mode=='lost' and g.time-pilot.since>1.5:
                        g.retry()
                        pilot=CampaignPilot()
                if g.index not in seen:
                    seen.add(g.index)
                    print(f'Scene {g.index} at {g.time:.1f}s',flush=True)
                beat=menu or highlight(g)
                recording=bool(video and beat and counts.get(beat,0)<(150 if beat in ('guild','ambush','captain','depart') else 105))
                if sound:
                    sound.play_bgm(*g.music_cue(bool(menu)))
                    for _,event in g.events[before:]:
                        if event in SOUNDS:sound.play(SOUNDS[event])
                if recording:
                    effects.extend((frame_count/30,event) for _,event in g.events[before:])
                if (recording or not offline) and tick%2==0:
                    view.draw(g,screen,bot='BOT · '+pilot.label,menu=bool(menu),menu_stage=menu,
                              stage_blend=min(1.,(g.time-entered)/.42),confirmation=progress,
                              pose=hand.pose if menu else '',
                              camera_status='Bot mô phỏng cử chỉ' if menu else '')
                    if video:
                        writer.stdin.write(pygame.image.tobytes(screen,'RGB'))
                        counts[beat]=counts.get(beat,0)+1
                        frame_count+=1
                    else:pygame.display.flip()
                if not offline:clock.tick(60)
                if g.finale_completed and g.mode=='guild_rest':
                    if end_since is None:end_since=g.time
                    if g.time-end_since>=2:break
            else:raise RuntimeError(f'Bot stopped progressing: scene={g.index}, mode={g.mode}, x={g.x}, practice={g.practice}, hp={g.health}, label={pilot.label}')
            assert {0,1,2,3,4,5,6,7,FINAL_SCENE}<=seen
            print(f'Finished all five missions in {g.time:.1f}s, HP {g.health}, defeated {g.defeated}',flush=True)
            if video:
                for sounds in side_mode_frames(view,screen):
                    effects.extend((frame_count/30,name) for name in sounds)
                    writer.stdin.write(pygame.image.tobytes(screen,'RGB'))
                    frame_count+=1
        finally:
            if writer:
                writer.stdin.close()
                result=writer.wait()
                if result:raise RuntimeError(f'Video encoder exited with {result}')
            if hasattr(view,'living_menu'):view.living_menu.close()
            pygame.quit()
        if video:
            audio=Path(folder)/'mix.wav'
            mix_capture(audio,frame_count/30,effects,lead=0,speed=1)
            subprocess.run(['ffmpeg','-loglevel','error','-y','-i',str(picture),'-i',str(audio),'-c:v','copy',
                            '-c:a','aac','-b:a','160k','-movflags','+faststart','-shortest',str(video)],check=True)
            print(f'Video: {frame_count/30:.1f}s, {counts}')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video',type=Path)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    run(args.video,args.verify)
