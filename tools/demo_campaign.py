"""Play the real campaign through ordinary inputs and capture an AI-bot run."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys
import wave

import cv2
import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from game.campaign import Campaign, Input, PRACTICE_POST, MARKET_WARNING_DISTANCE, TEA_MIN_STAY
from game.campaign_data import GUILD_THEME, SCENES
from game.campaign_view import CampaignView, SIZE, OPENING_SECONDS
from game.sound_fx import SoundFX
from game.play_campaign import SOUNDS
from tools.trailer_audio import SR, _dan_tranh_note, _drum, _gong, _mix, _slash


FPS = 30
SPEED = 1.25
STEP = 1/60
MAX_SECONDS = 430


class Bot:
    def __init__(self, ending):
        self.ending=ending
        self.last_line=None
        self.read_until=0.
        self.next_use=0.
        self.last_choice=0.
        self.prep_step=0
        self.label='Quan sát'

    def decide(self, game):
        if game.mode=='mission_reward':
            self.label='Nhận phần thưởng trong võ khố'
            return Input(interact=game.reward_elapsed>7.)
        if game.travel is not None:
            self.label='Đang sang cảnh'
            return Input()
        if game.mode=='prepare':
            self.label='Sửa soạn lên đường'
            if game.time<self.next_use:
                return Input()
            self.next_use=game.time+1.4
            choice=(3,2,3,2,3,2,3,2,3,1)[self.prep_step]
            self.prep_step+=1
            return Input(choice=choice)
        if game.practicing:
            self.label='Tập cử chỉ'
            if game.practice==0:
                return Input(move=1)
            if game.practice in (1,2,3,4):
                face=1 if PRACTICE_POST>=game.x else -1
                return Input(light=game.practice in (1,3),heavy=game.practice in (2,4),face=face)
            return Input(guard=game.practice==5,dodge=game.practice==6,move=-1 if game.practice==6 else 0)
        if game.mode=='market_choice':
            if self.last_line!='market':
                self.last_line='market'
                self.read_until=game.time+2.5
            self.label='Nhận thẻ cá' if self.ending==2 else 'Chọn đường cái'
            return Input(choice=self.ending if game.time>=self.read_until else 0)
        if game.mode=='choice':
            if not self.last_choice:
                self.last_choice=game.time
            self.label='Chọn kết cục'
            return Input(choice=self.ending if game.time-self.last_choice>2.6 else 0)
        if game.dialogue>=0:
            line=(game.index,game.dialogue)
            if self.last_line!=line:
                self.last_line=line
                self.read_until=game.time+max(2.10,len(game.lines[game.dialogue])*.032)
            self.label='Nghe đối thoại'
            return Input(interact=game.time>=self.read_until)
        if game.index==2:
            self.label='Vượt chốt xuống chợ'
            return Input(move=1,interact=game.clear and game.x>game.scene.length-128)
        if game.index==3 and game.found<2:
            if game.tea_since is not None:
                self.label='Uống trà · quan sát xe tù'
                return Input(interact=game.time-game.tea_since>TEA_MIN_STAY+.22)
            if game.tea_nearby and not game.tea_visited:
                self.label='Ghé quán nước'
                return Input(interact=True)
            if game.market_cart_moving:
                self.label='Giữ khoảng cách với xe tù'
                if game.found==0:
                    return Input(move=1,interact=abs(game.interaction_x-game.x)<74)
                return Input(move=int(game.market_cart_x-game.x>MARKET_WARNING_DISTANCE+65))
        if game.index==3 and game.found==2 and game.rescue_x<game.scene.waypoint:
            if not any(abs(e.x-game.x)<240 or abs(e.x-game.rescue_x)<160 for e in game.living):
                self.label='Hộ tống dân chài'
                delta=game.rescue_x+270-game.x
                return Input(move=(1 if delta>0 else -1) if abs(delta)>28 else 0)
        if game.stalking:
            strike=game.cart_x-game.x<155
            self.label='2 ngón · xung trận' if strike else 'Ép sát đoàn xe'
            return Input(move=1,light=strike)
        if game.index==1 and game.found<2:
            self.label='Cưỡi ngựa bám theo' if game.mounted else 'Tới chỗ buộc ngựa'
            return Input(interact=True) if abs(game.x-game.interaction_x)<70 else Input(move=1)
        if game.index == 1 and game.found == 2:
            target = game.goal_x()
            threat=any(abs(e.x-game.x)<185 for e in game.living)
            if game.clear or game.carrying or (game.chest_owner is None and not threat and not game.escort_blocks):
                if abs(target-game.x) < (30 if game.clear else 60):
                    self.label='Nhấc hòm' if not game.carrying else 'Giao hòm'
                    return Input(interact=True)
                self.label='Chạy tới cầu' if game.carrying else 'Đoạt hòm'
                return Input(move=1 if target>game.x else -1)
        active = [e for e in game.living if e.kind!='captain' or game.inspected]
        enemy=min(active,key=lambda e:abs(e.x-game.x)) if active else None
        dist=abs(enemy.x-game.x) if enemy else 999.
        # The bot may walk past a distant enemy to inspect a nearby marker. It never edits the game state.
        if not game.inspected and abs(game.interaction_x-game.x)<80 and dist>112 and not game.escort_blocks and game.time>=self.next_use:
            if game.rope_target is not None:
                self.label='Cắt dây trói' if game.index==3 else 'Chém dây chắn lạch'
                return Input(light=True,face=1 if game.rope_target>=game.x else -1)
            self.next_use=game.time+.6
            self.label='Tương tác'
            return Input(interact=True)
        if enemy and (dist<273 or game.inspected or game.escort_blocks and game.ambush_time is not None):
            direction=1 if enemy.x>game.x else -1
            if game.facing!=direction and not game.action:
                self.label='Xoay về phía đối thủ'
                return Input(move=direction)
            if enemy.state in ('wind','combo') and dist<129:
                if enemy.timer<.18:
                    if game.stamina<17:
                        self.label='Né đòn'
                        return Input(move=-direction,dodge=True)
                    self.label='Gạt đòn'
                    return Input(guard=True)
                self.label='Chờ đối thủ ra đòn'
                return Input()
            if dist>101:
                self.label='Áp sát'
                return Input(move=direction)
            if enemy.state in ('stun','recover') and game.stamina>=35:
                self.label='Phản công bằng đòn nặng'
                return Input(move=direction,heavy=True)
            if enemy.kind in ('elite','captain') and enemy.state not in ('stun','recover'):
                self.label='Chờ hở thế'
                return Input()
            if game.index==1 and enemy.kind=='guard' and enemy.state=='walk' and dist<105:
                self.label='Chờ gạt kiếm'
                return Input()
            if game.stamina>=18:
                self.label='Chém nhanh'
                return Input(move=direction,light=True)
            self.label='Hồi thể lực'
            return Input()
        goal=game.goal_x()
        if game.clear and game.x>game.scene.length-128:
            self.label='Qua cảnh tiếp theo'
            return Input(interact=True)
        direction=1 if goal>game.x else -1
        if game.index==5 and 753<game.x<821 and direction>0 and game.elapsed%4.8>2.9:
            self.label='Chờ nước rút'
            return Input()
        self.label='Tìm đường'
        return Input(move=direction)


def simulation(ending):
    game,bot=Campaign(),Bot(ending)
    last=-1
    reached=[]
    for _ in range(round(MAX_SECONDS/STEP)):
        if game.index!=last:
            last=game.index
            reached.append(SCENES[last].name)
            print(f'{game.time:5.1f} s | {last+1:02d} {SCENES[last].name} | HP {game.health}',flush=True)
        if game.mode=='ending':
            return game,bot,reached
        if game.mode=='lost':
            raise RuntimeError(f'Bot lost in {game.scene.name} after {game.time:.2f} s')
        game.step(STEP,bot.decide(game))
        yield game,bot
    raise RuntimeError(f'Bot stuck in {game.scene.name}; x={game.x:.0f}; enemies={game.living}; action={game.action}; dialogue={game.dialogue}')


def demo_music(samples, gain):
    theme = pygame.mixer.Sound(str(ROOT/'assets'/'audio'/(GUILD_THEME+'.mp3')))
    pcm = pygame.sndarray.samples(theme)[:samples].mean(axis=1,dtype=np.float32)
    return np.resize(pcm,samples) * (gain/32768)


def mix_capture(path,total,events, *, start_scene=0, lead=1.95, speed=SPEED, opening=False):
    n=round(total*SR)
    music=np.zeros(n,dtype=np.float32)
    pygame.mixer.init(frequency=SR,size=-16,channels=2,buffer=512)
    sound=SoundFX()
    tones={key:pygame.sndarray.array(value).astype(np.float32).mean(axis=1)/32768
           for key,value in sound.sounds.items()}
    music[:] = demo_music(n, .38)
    extras={'chapter':(_drum(.52,58),.33),'warning':(_dan_tranh_note(349.23,.28),.10),
            'interact':(_dan_tranh_note(440,.76),.19),'swing':(_slash(.22),.25),
            'ending':(_gong(4.4),.50),'dodge':(_slash(.16),.12)}
    for cue,effect in events:
        where=lead+cue/speed
        if effect in extras:
            fragment,level=extras[effect]
            _mix(music,where,fragment,level)
        elif effect in SOUNDS and SOUNDS[effect] in tones:
            _mix(music,where,tones[SOUNDS[effect]],.42 if effect=='neigh' else .60 if effect=='hoof' else .86)
    tail=min(n,SR)
    music[-tail:]*=np.linspace(1,0,tail)
    music*=.94/max(.94,float(np.abs(music).max()))
    stereo=np.column_stack([music,music*.96])
    with wave.open(str(path),'wb') as out:
        out.setparams((2,2,SR,0,'NONE','not compressed'))
        out.writeframes((stereo*32767).astype(np.int16).tobytes())
    pygame.mixer.quit()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scratch',type=Path,required=True)
    parser.add_argument('--ending',type=int,choices=(1,2),default=2)
    parser.add_argument('--verify',action='store_true',help='Exercise the campaign without video capture')
    args=parser.parse_args()
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except AttributeError:
        pass
    args.scratch.mkdir(parents=True,exist_ok=True)
    walk=simulation(args.ending)
    writer=None
    video_frames=0
    lead=round(1.95*FPS)/FPS
    if not args.verify:
        pygame.font.init()
        view=CampaignView()
        surface=pygame.Surface(SIZE)
        writer=cv2.VideoWriter(str(args.scratch/'picture.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),FPS,SIZE)
        if not writer.isOpened():
            raise RuntimeError('Cannot open the capture video writer')

    def capture(game,bot,menu=False):
        view.draw(game,surface,bot=bot.label,menu=menu)
        store_frame()

    def store_frame():
        nonlocal video_frames
        rgb=np.frombuffer(pygame.image.tobytes(surface,'RGB'),np.uint8).reshape(SIZE[1],SIZE[0],3)
        writer.write(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
        video_frames+=1

    try:
        game,bot=next(walk)
        if writer:
            for _ in range(round(1.95*FPS)):
                capture(game,bot,menu=True)
            lead=video_frames/FPS
        next_capture=0.
        while True:
            try:
                game,bot=next(walk)
            except StopIteration as done:
                game,bot,reached=done.value
                break
            if writer and game.time>=next_capture:
                capture(game,bot)
                next_capture+=SPEED/FPS
        if writer:
            for _ in range(4*FPS):
                capture(game,bot)
    finally:
        if writer:
            writer.release()
    effects=Counter(effect for _,effect in game.events)
    result={'scenes':reached,'ending':game.ending,'simulated_seconds':round(game.time,2),
            'video_seconds':round(video_frames/FPS,3),'defeated':game.defeated,'parries':game.parries,
            'health':game.health,'effects':dict(effects)}
    assert reached==[scene.name for scene in SCENES] and game.ending==args.ending
    assert game.defeated>=12 and game.parries>=2
    (args.scratch/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result,flush=True)
    if writer:
        mix_capture(args.scratch/'gameplay.wav',video_frames/FPS,game.events,lead=lead)


if __name__=='__main__':
    main()
