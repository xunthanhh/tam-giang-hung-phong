"""Webcam-only player controls for the 2D campaign."""

from pathlib import Path
import math
import sys
import threading
import time

import cv2
import pygame

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from game.armory_menu import ArmoryMenuUI, story_actions
from game.campaign import Campaign, Input, PRACTICE_POST, GEAR, DIFFICULTIES
from game.campaign_data import PRACTICE
from game.campaign_save import load_checkpoint, save_checkpoint
from game.campaign_view import CampaignView, SIZE
from game.dual_cam import DualCamPipeline
from game.sound_fx import SoundFX
from game.versus_arena import VersusArena, render_versus_arena
from perception.gesture_classifier import fingers_up


SOUNDS = {
    'knock':'knock','parry':'parry','hit':'hit','defeat':'defeat','hurt':'hurt','block':'block',
    'swing':'shoot','heavy_swing':'heavy_swing','draw':'draw','punch':'punch','dodge':'dodge',
    'ending':'win','heal':'win','travel':'ult','ult':'ult','learn':'win','chapter':'draw','lost':'hurt',
    'warning':'warning','interact':'interact','step':'step','splash':'splash',
    'hoof':'hoof','neigh':'horse_neigh','run':'run','blade_contact':'blade_contact',
    'shoot':'shoot','fist_swing':'fist_swing','win':'win',
}
GESTURES = {'Nhat Duong Chi':'point', 'Kiem Quyet':'light', 'Tu Khi':'heavy',
            'Kim Cang Ho The':'palm', 'Song Chuong':'swipe', 'Nam Dam':'fist'}
NAMES = {'rest':'Thả tay', 'point':'Một ngón', 'light':'Hai ngón', 'heavy':'Ba ngón',
         'palm':'Xòe tay', 'swipe':'Vung tay', 'fist':'Nắm tay · Đổi thế'}
STYLE_HOLD=.90


class GestureControl:
    """Turn stable, mirrored hand poses into the same inputs used by the game bot."""

    def __init__(self):
        self.candidate = self.pose = 'rest'
        self.held = self.center_held = 0.
        self.lane = 0
        self.hand_x = None
        self.tracking = False
        self.confirmed_pose = None
        self.dodge_wait = 0.
        self.release_required = False
        self.point_target = None

    def observe(self, raw, hand_x, dt):
        self.tracking = hand_x is not None
        candidate = GESTURES.get(raw,'rest') if self.tracking else 'rest'
        if candidate != self.candidate:
            self.candidate, self.held = candidate, 0.
        else:
            self.held += dt
        if self.held >= .075 or candidate=='swipe' or not self.tracking:
            if self.pose != candidate:
                self.center_held = 0.
            self.pose = candidate
        if self.confirmed_pose != candidate and self.held >= .13:
            self.confirmed_pose = None
        self.dodge_wait = max(0.,self.dodge_wait-dt)
        # A small return margin keeps a fingertip near either guide from
        # alternating between walking and holding to confirm every frame.
        left = .42 if self.lane==-1 else .39
        right = .58 if self.lane==1 else .61
        if hand_x is None:
            self.hand_x=None
        elif self.hand_x is None:
            self.hand_x=hand_x
        else:
            self.hand_x+=(hand_x-self.hand_x)*(1.-math.exp(-dt/.044))
        lane = 0 if self.hand_x is None else -1 if self.hand_x < left else 1 if self.hand_x > right else 0
        self.lane = lane
        if lane or self.pose!=self.candidate:
            self.center_held = 0.
        else:
            self.center_held += dt

    @property
    def status(self):
        if self.release_required and self.tracking:
            return 'Thả tay để tiếp tục'
        return NAMES[self.pose] if self.tracking else 'Đưa bàn tay vào khung'

    def confirm(self, allowed=('point',), limit=.66):
        if (self.tracking and self.confirmed_pose is None and self.center_held >= limit
                and self.pose in allowed):
            self.confirmed_pose = self.pose
            return self.pose
        return None

    def sync_point_target(self, game, menu=False):
        target = None
        if not menu and game.mode == 'play' and not game.travel and not game.practicing:
            if game.dialogue_ready:
                target = (game.index, game.dialogue)
            else:
                prompt = game.point_prompt
                if prompt:
                    target = (game.index, prompt)
        if target != self.point_target:
            if self.pose == 'point':
                self.center_held = 0.
            self.point_target = target

    def confirmation(self, game, menu, has_checkpoint):
        self.sync_point_target(game, menu)
        if not self.tracking or self.confirmed_pose is not None or self.release_required or game.travel:
            return 0.
        if game.mode=='prepare':
            return min(1.,self.center_held/.78) if self.pose in ('point','light','heavy','palm') else 0.
        if game.mode in ('guild_rest','mission_reward'):
            return min(1.,self.center_held/.84) if self.pose in ('point','light','heavy') else 0.
        if menu or game.mode in ('choice','market_choice'):
            valid=(('point','light','heavy') if has_checkpoint else ('point','heavy')) if menu else ('point','light')
            limit=.78 if menu else .84
            return min(1.,self.center_held/limit) if self.pose in valid else 0.
        if self.pose=='fist' and game.can_switch_style:
            return min(1.,self.center_held/STYLE_HOLD)
        if self.pose!='point':
            return 0.
        if game.practicing:
            return min(1.,self.center_held/1.9)
        if game.mode in ('lost','ending','chapter_complete','guild_rest','mission_reward'):
            return min(1.,self.center_held/.84)
        if game.dialogue>=0:
            return min(1.,self.center_held/.42) if game.dialogue_ready else 0.
        return min(1.,self.center_held/.49) if self.point_target else 0.

    def command(self, game):
        self.sync_point_target(game)
        if game.travel is not None:
            self.release_required = True
            return Input()
        if self.release_required:
            if self.candidate=='rest' and self.held>=.13:
                self.release_required=False
            return Input()
        if not self.tracking:
            return Input()
        if game.mode=='mission_reward':
            if game.reward_elapsed<2.5:return Input()
            pick=self.confirm(('point','light'),.84)
            return Input(interact=pick=='point',choice=2 if pick=='light' else 0)
        if game.mode in ('choice','market_choice'):
            pose = self.confirm(('point','light'),.84)
            return Input(choice=1 if pose=='point' else 2 if pose=='light' else 0)
        if game.dialogue>=0:
            return Input(interact=game.dialogue_ready and self.confirm(limit=.42) is not None)
        if self.pose=='fist':
            switch=game.can_switch_style and self.confirm(('fist',),STYLE_HOLD) is not None
            return Input(switch_style=switch)
        if self.pose=='point':
            if game.practicing and not self.lane:
                return Input(skip_practice=self.confirm(limit=1.9) is not None)
            if not self.lane and self.point_target:
                return Input(interact=self.confirm(limit=.49) is not None)
            return Input(move=self.lane)
        nearest = min(game.living,key=lambda enemy:abs(enemy.x-game.x),default=None)
        face = 0
        if game.practicing and self.pose in ('light','heavy'):
            face = 1 if PRACTICE_POST>=game.x else -1
        elif game.rope_target is not None and abs(game.rope_target-game.x)<100:
            face = 1 if game.rope_target>=game.x else -1
        elif nearest and abs(nearest.x-game.x)<161:
            face = 1 if nearest.x>game.x else -1
        if self.pose=='swipe' and not self.dodge_wait:
            self.dodge_wait = .79
            return Input(move=self.lane or -(face or game.facing),dodge=True,face=face)
        stable=self.pose==self.candidate
        return Input(light=stable and self.pose=='light',heavy=stable and self.pose=='heavy',
                     guard=self.pose=='palm',face=face)


class CameraControl:
    def __init__(self, sequence_model=None):
        from perception.gesture_classifier import RuleGestureClassifier
        from perception.hand_tracker import HandTracker

        self.cap = cv2.VideoCapture(0)
        try:
            if not self.cap.isOpened():
                raise OSError('Không tìm thấy webcam')
            self.tracker = HandTracker(str(ROOT/'models'/'hand_landmarker.task'),num_hands=1)
        except Exception:
            self.cap.release()
            raise
        self.classifier = RuleGestureClassifier()
        self.sequence_model=sequence_model
        self.gestures = GestureControl()
        self.frame = None
        self.failures = 1
        self._stop = threading.Event()
        self._sample = None
        self._last_image = None
        self._reader = threading.Thread(target=self._capture,daemon=True)
        self._reader.start()

    def close(self):
        self._stop.set()
        self._reader.join(timeout=1.)

    def _capture(self):
        from perception.hand_tracker import draw_hands

        failures = 0
        try:
            while not self._stop.is_set():
                ok, image = self.cap.read()
                if not ok:
                    failures += 1
                    self._sample = (time.monotonic(),failures,'Thu The',None,None)
                    self._stop.wait(.045)
                    continue
                failures = 0
                image = cv2.flip(cv2.resize(image,(320,240)),1)
                hands = self.tracker.process(image)
                prediction = self.classifier.predict(hands)
                hand = hands.get(prediction['side'])
                action = prediction['action']
                closed_fist=hand is not None and not any(fingers_up(hand)[1:])
                if self.sequence_model is not None:
                    if hand is None:
                        self.sequence_model.reset()
                        action='Thu The'
                    else:
                        action=self.sequence_model.push(hands)['action']
                # Use the same held fist in Rule and LSTM without adding a model class.
                if closed_fist:
                    tip=math.dist(hand[0,:2],hand[8,:2])
                    knuckle=math.dist(hand[0,:2],hand[5,:2])
                    if prediction['action'] in ('Thu The','Truc Quyen') or tip<.89*knuckle:
                        action='Nam Dam'
                landmark = 8 if action=='Nhat Duong Chi' else 9
                x = float(hand[landmark,0]) if hand is not None else None
                draw_hands(image,hands)
                rgb = cv2.cvtColor(cv2.resize(image,(200,112)),cv2.COLOR_BGR2RGB)
                self._sample = (time.monotonic(),0,action,x,rgb)
        except (cv2.error,RuntimeError,ValueError,OSError):
            self._sample = (time.monotonic(),18,'Thu The',None,None)
        finally:
            self.tracker.close()
            self.cap.release()

    def read(self, dt):
        sample = self._sample
        if sample is None:
            return
        captured,self.failures,action,x,rgb = sample
        if time.monotonic()-captured>.35:
            self.failures = max(1,self.failures)
        if self.failures:
            self.gestures.observe('Thu The',None,dt)
            return
        if rgb is not self._last_image:
            self._last_image = rgb
            self.frame = pygame.image.frombuffer(rgb,(200,112),'RGB').copy()
        self.gestures.observe(action,x,dt)


def _set_display(fullscreen: bool):
    flags = (pygame.FULLSCREEN | pygame.SCALED) if fullscreen else (pygame.RESIZABLE | pygame.SCALED)
    try:
        return pygame.display.set_mode(SIZE, flags)
    except pygame.error:
        return pygame.display.set_mode(SIZE)


def main():
    sequence_model=None
    if '--lstm' in sys.argv or '--lstm-demo' in sys.argv:
        from perception.ai_classifier import LSTMActionClassifier
        folder=ROOT/'models'/'synthetic' if '--lstm-demo' in sys.argv else ROOT/'models'
        weights=folder/'lstm_actions.pt'
        if not weights.is_file():
            raise SystemExit(f'Chua co {weights}. Hay thu mau va chay train.bat.')
        sequence_model=LSTMActionClassifier(str(weights))
    pygame.mixer.pre_init(44100,-16,2,512)
    pygame.init()
    is_fullscreen = '--windowed' not in sys.argv
    screen = _set_display(is_fullscreen)
    pygame.display.set_caption('Tam Giang Hùng Phong')
    clock = pygame.time.Clock()
    preview_scene = next((scene for flag,scene in (("--rescue",2),("--pass",1),("--market",3),("--pier",4),("--siege",6),("--mission-three",5),("--defense",7)) if flag in sys.argv),None)
    pier_preview = preview_scene is not None
    from game.living_menu import LoadingIntroPlayer, SplashLoadingScreen
    game, sound = Campaign(), SoundFX()
    splash = None
    if not pier_preview:
        splash = SplashLoadingScreen()
        sound.play_bgm(*game.music_cue(menu=True))
        splash.draw(screen, progress=0.14, message='Đang nạp thế giới & nhân vật…', t_sec=0.0)
        pygame.display.flip()
        pygame.event.pump()
    view = CampaignView()
    camera = None
    if splash is not None:
        splash_elapsed, splash_min = 0.0, 4.2
        while splash_elapsed < splash_min:
            sound.play_bgm(*game.music_cue(menu=True))
            dt = min(clock.tick(60) / 1000.0, 0.05)
            splash_elapsed += dt
            skip_splash = False
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_F11 or (ev.key == pygame.K_RETURN and (ev.mod & pygame.KMOD_ALT)):
                        is_fullscreen = not is_fullscreen
                        screen = _set_display(is_fullscreen)
                    elif ev.key == pygame.K_ESCAPE:
                        pygame.quit(); sys.exit()
                    elif ev.key in (pygame.K_SPACE, pygame.K_RETURN):
                        skip_splash = True
                if ev.type == pygame.MOUSEBUTTONDOWN:
                    skip_splash = True
            if skip_splash:
                splash_elapsed = max(splash_elapsed, splash_min - 0.30)
            prog = min(1.0, 0.25 + 0.75 * (splash_elapsed / max(0.1, splash_min - 0.45)))
            msg = ('Đang nạp võ đường An Nghĩa Đường…' if prog < 0.65
                   else 'Đang đồng bộ hiệu ứng & mô hình cử chỉ…' if prog < 0.96
                   else 'Sẵn sàng khai mở giang hồ…')
            fade_alpha = int(255 * max(0.0, (splash_elapsed - (splash_min - 0.40)) / 0.40))
            splash.draw(screen, progress=prog, message=msg, fade_alpha=fade_alpha, t_sec=splash_elapsed)
            pygame.display.flip()
    menu = not pier_preview
    menu_stage = 'gesture_guide'
    stage_blend = 1.0
    loading_intro = None if pier_preview else LoadingIntroPlayer()
    if loading_intro is not None and loading_intro.done:
        loading_intro = None
    if pier_preview:
        game.enter(preview_scene)
        game.reward_rank=3 if preview_scene==7 else 2 if preview_scene in (5,6) else int(preview_scene>=2)
        if preview_scene in (5,6,7):
            game.practice=len(PRACTICE)
            game.lien_hoan_unlocked=True
            if preview_scene==7:game.siege_completed=True
    event_cursor = 0
    first_chapter='--chapter-one' in sys.argv
    recording = '--recording' in sys.argv
    use_checkpoint = not (first_chapter or recording)
    checkpoint = load_checkpoint() if use_checkpoint else None
    if checkpoint:
        for field, _, _ in GEAR:
            setattr(game, field, checkpoint.get(field, 0))
        game.difficulty = checkpoint.get('difficulty', 1)
    saved_revision = game.checkpoint_revision
    retry_at = 0.
    camera_status = 'Đang kết nối webcam…'
    view.armory_menu = ArmoryMenuUI()
    armory = view.armory_menu
    versus = None
    prev_keys = pygame.key.get_pressed()

    def _merge(a: Input, b: Input) -> Input:
        return Input(
            move=b.move if b.move else a.move,
            light=a.light or b.light,
            heavy=a.heavy or b.heavy,
            guard=a.guard or b.guard,
            dodge=a.dodge or b.dodge,
            interact=a.interact or b.interact,
            choice=a.choice or b.choice,
            face=a.face or b.face,
            skip_practice=a.skip_practice or b.skip_practice,
            switch_style=a.switch_style or b.switch_style,
        )

    def _kb_training(k, pk):
        mv = (-1 if k[pygame.K_a] else 0) + (1 if k[pygame.K_d] else 0)
        return Input(
            move=mv,
            light=bool(k[pygame.K_j] and not pk[pygame.K_j]),
            heavy=bool(k[pygame.K_k] and not pk[pygame.K_k]),
            guard=bool(k[pygame.K_l]),
            dodge=bool(k[pygame.K_SPACE] and not pk[pygame.K_SPACE]),
            switch_style=bool(k[pygame.K_e] and not pk[pygame.K_e]),
        )

    def _kb_versus(k, pk):
        p1_mv = (-1 if k[pygame.K_a] else 0) + (1 if k[pygame.K_d] else 0)
        p1 = Input(
            move=p1_mv,
            light=bool(k[pygame.K_j] and not pk[pygame.K_j]),
            heavy=bool(k[pygame.K_k] and not pk[pygame.K_k]),
            guard=bool(k[pygame.K_l]),
            dodge=bool(k[pygame.K_u] and not pk[pygame.K_u]),
            switch_style=bool(k[pygame.K_e] and not pk[pygame.K_e]),
        )
        p2_mv = (-1 if k[pygame.K_LEFT] else 0) + (1 if k[pygame.K_RIGHT] else 0)
        p2 = Input(
            move=p2_mv,
            light=bool((k[pygame.K_1] and not pk[pygame.K_1]) or (k[pygame.K_KP1] and not pk[pygame.K_KP1])),
            heavy=bool((k[pygame.K_2] and not pk[pygame.K_2]) or (k[pygame.K_KP2] and not pk[pygame.K_KP2])),
            guard=bool(k[pygame.K_3] or k[pygame.K_KP3]),
            dodge=bool((k[pygame.K_0] and not pk[pygame.K_0]) or (k[pygame.K_KP0] and not pk[pygame.K_KP0])),
            switch_style=bool(k[pygame.K_RETURN] and not pk[pygame.K_RETURN]),
        )
        return p1, p2

    def _launch_mode(mode_key):
        nonlocal game, menu, versus, event_cursor, saved_revision
        sound.play('win')
        if mode_key == 'story':
            mode_key = story_actions(checkpoint)[0]
        if mode_key in ('story_new', 'story_resume'):
            if mode_key == 'story_resume' and checkpoint:
                kit = {field: getattr(game, field) for field, _, _ in GEAR}
                game.resume({**checkpoint, **kit, 'difficulty': game.difficulty})
            else:
                kit = (game.outfit, game.trousers, game.shoes, game.hat, game.weapon, game.difficulty)
                game = Campaign()
                game.outfit, game.trousers, game.shoes, game.hat, game.weapon, game.difficulty = kit
                game.mode = 'play'
            versus = None
            menu = False
        elif mode_key == 'training':
            game.enter_free_training()
            versus = None
            menu = False
        elif mode_key == 'versus_1v1':
            versus = VersusArena(team_size=1, difficulty=game.difficulty)
            menu = False
        elif mode_key == 'versus_2v2':
            versus = VersusArena(team_size=2, difficulty=game.difficulty)
            menu = False
        event_cursor = len(game.events)
        saved_revision = game.checkpoint_revision
        if camera is not None and hasattr(camera, 'gestures'):
            camera.gestures.release_required = True

    guide_open = False
    try:
        while True:
            dt = min(clock.tick(60)/1000,.09)
            confirmation = 0.
            point_progress = 0.
            lane = 0
            pose = ''
            waiting = camera is None or bool(camera.failures)
            keys = pygame.key.get_pressed()
            for event in pygame.event.get():
                if event.type==pygame.QUIT:
                    return
                if event.type==pygame.KEYDOWN:
                    if event.key == pygame.K_F1 and not menu and loading_intro is None and versus is None:
                        guide_open = not guide_open
                        sound.play('parry')
                        continue
                    if event.key == pygame.K_F11 or (event.key == pygame.K_RETURN and (event.mod & pygame.KMOD_ALT)):
                        is_fullscreen = not is_fullscreen
                        screen = _set_display(is_fullscreen)
                        continue
                    if event.key==pygame.K_ESCAPE:
                        if guide_open:
                            guide_open = False
                            sound.play('parry')
                            continue
                        if loading_intro is not None:
                            return
                        if versus is not None or getattr(game, 'free_training', False):
                            versus = None
                            kit = (game.outfit, game.trousers, game.shoes, game.hat, game.weapon, game.difficulty)
                            game = Campaign()
                            game.outfit, game.trousers, game.shoes, game.hat, game.weapon, game.difficulty = kit
                            event_cursor = 0
                            saved_revision = game.checkpoint_revision
                            menu = True
                            sound.play('parry')
                            continue
                        return
                    if loading_intro is not None and event.key in (pygame.K_SPACE,pygame.K_RETURN):
                        loading_intro.skip()
                        loading_intro = None
                        continue
                    if versus is not None and versus.round_state == 'match_end' and event.key in (pygame.K_SPACE, pygame.K_RETURN):
                        versus = VersusArena(team_size=versus.team_size, difficulty=game.difficulty)
                        sound.play('win')
                        continue
                    if menu:
                        if event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                            armory.mode_idx = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4).index(event.key)
                            armory.trigger_showcase(game.time, game)
                            sound.play('parry')
                        elif event.key == pygame.K_UP:
                            game.gear_slot = (game.gear_slot - 1) % len(GEAR)
                            sound.play('parry')
                        elif event.key == pygame.K_DOWN:
                            game.gear_slot = (game.gear_slot + 1) % len(GEAR)
                            sound.play('parry')
                        elif event.key == pygame.K_LEFT:
                            armory.cycle_gear(game, -1, game.time)
                            sound.play('hit')
                        elif event.key == pygame.K_RIGHT:
                            armory.cycle_gear(game, +1, game.time)
                            sound.play('hit')
                        elif event.key in (pygame.K_SPACE, pygame.K_RETURN):
                            _launch_mode(armory.selected_mode)
                if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
                    if event.type == pygame.MOUSEBUTTONDOWN and loading_intro is not None:
                        loading_intro.skip()
                        loading_intro = None
                        continue
                    if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and not menu and loading_intro is None and versus is None:
                        if guide_open:
                            guide_open = False
                            sound.play('parry')
                            continue
                        if view.modern.f1_rect.collidepoint(event.pos):
                            guide_open = True
                            sound.play('parry')
                            continue
                    if menu and (event.type == pygame.MOUSEMOTION or event.button == 1):
                        act = armory.handle_mouse(event.pos, event.type == pygame.MOUSEBUTTONDOWN, game, checkpoint, game.time)
                        if act == 'ui_click':
                            sound.play('parry')
                        elif act == 'ui_tick':
                            sound.play('hit')
                        elif act == 'quit':
                            return
                        elif act and act.startswith('launch:'):
                            _launch_mode(act.split(':', 1)[1])

            now = time.monotonic()
            if camera is None and now >= retry_at:
                try:
                    camera = DualCamPipeline(armory.desired_cam_pipeline_mode) if sequence_model is None else CameraControl(sequence_model)
                    if sequence_model is not None:
                        sequence_model.reset()
                except (OSError,RuntimeError,ValueError,ImportError,cv2.error):
                    camera_status = 'Chưa có hình ảnh webcam · Đang thử kết nối lại'
                    retry_at = time.monotonic()+2.5
            if camera and hasattr(camera, 'set_mode'):
                desired_cam = armory.desired_cam_pipeline_mode if menu else ('split' if versus is not None else armory.cam_control_mode)
                if camera.mode != desired_cam:
                    camera.set_mode(desired_cam)
            if menu:
                game.time += dt
                if stage_blend < 1.0:
                    stage_blend = min(1.0, stage_blend + dt / 0.42)

            p1_cam_cmd = Input()
            p2_cam_cmd = Input()
            if camera:
                camera.read(dt)
                if camera.failures:
                    camera_status = 'Webcam mất hình · Đang tự kết nối lại…'
                    if camera.failures >= 30:
                        camera.close()
                        camera = None
                        retry_at = time.monotonic()+1.2
                else:
                    controller = camera.gestures
                    camera_status = ('LSTM giả lập · ' if '--lstm-demo' in sys.argv else 'LSTM · ' if sequence_model else '')+controller.status
                    lane = controller.lane
                    pose = controller.pose if controller.tracking else ''
                    if loading_intro is not None:
                        skip_p = min(1., controller.center_held / .60) if (controller.tracking and not lane and controller.pose == 'point') else 0.
                        if controller.confirm(('point',), .60):
                            loading_intro.skip()
                            loading_intro = None
                            controller.release_required = True
                        else:
                            loading_intro.step_and_draw(screen, dt, skip_p)
                            if loading_intro.done:
                                loading_intro.close()
                                loading_intro = None
                                controller.release_required = True
                            prev_keys = keys
                            pygame.display.flip()
                            continue
                    if menu:
                        if controller.release_required:
                            if controller.candidate=='rest' and controller.held>=.13:
                                controller.release_required=False
                        else:
                            confirmation = controller.confirmation(game, True, checkpoint is not None)
                            alternate = story_actions(checkpoint)[1] if armory.selected_mode == 'story' else None
                            allowed = ('point', 'light', 'heavy', 'palm') if alternate else ('point', 'light', 'heavy')
                            selected = controller.confirm(allowed, .72)
                            if selected == 'light':
                                armory.cycle_gear(game, +1, game.time)
                                sound.play('hit')
                                controller.release_required = True
                            elif selected == 'heavy':
                                game.difficulty = (game.difficulty + 1) % len(DIFFICULTIES)
                                sound.play('parry')
                                controller.release_required = True
                            elif selected == 'point':
                                _launch_mode(armory.selected_mode)
                            elif selected == 'palm':
                                _launch_mode(alternate)
                    elif versus is not None:
                        if hasattr(camera, 'p1') and hasattr(camera, 'p2'):
                            p1_cam_cmd = camera.state_to_versus_input(camera.p1)
                            p2_cam_cmd = camera.state_to_versus_input(camera.p2)
                    else:
                        confirmation = controller.confirmation(game,menu,checkpoint is not None)
                        if game.mode=='prepare':
                            pick=controller.confirm(('point','light','heavy','palm'),.78)
                            if pick:
                                game.prepare(pick)
                                sound.play('win' if pick=='point' else 'parry' if pick=='heavy' else 'hit')
                                controller.release_required=game.mode!='prepare'
                        elif game.mode=='guild_rest':
                            pick=controller.confirm(('point','light','heavy'),.84)
                            choice=2 if pick=='light' else 3 if pick=='heavy' and game.defense_completed and not game.finale_completed else 0
                            game.step(dt,Input(choice=choice))
                            if choice:
                                controller.release_required=True
                            elif pick=='point':
                                game=Campaign();event_cursor=0
                                saved_revision=game.checkpoint_revision
                                menu=True;menu_stage='main';stage_blend=1.0
                        elif game.mode in ('lost','ending','chapter_complete'):
                            if controller.confirm(limit=.84):
                                if game.mode=='lost':
                                    game.retry()
                                else:
                                    game = Campaign()
                                    event_cursor = 0
                                    saved_revision = game.checkpoint_revision
                                    menu = True;menu_stage='main';stage_blend=1.0
                        elif not guide_open:
                            if armory.cam_control_mode == '2hand' and hasattr(camera, 'command_two_hands'):
                                cam_cmd = camera.command_two_hands(game)
                            else:
                                cam_cmd = controller.command(game)
                            if getattr(game, 'free_training', False):
                                cam_cmd = _merge(cam_cmd, _kb_training(keys, prev_keys))
                            game.step(dt, cam_cmd)
                            if first_chapter and game.index==2 and game.mode=='play' and not game.travel and game.reward_rank:
                                game.mode='chapter_complete'
                                controller.release_required=False
                                sound.play('win')
                            if pier_preview and game.travel and not game.travel.homecoming and not (
                                    (preview_scene,game.travel.destination) in ((1,2),(2,3),(5,6))):
                                return
                    if use_checkpoint and not pier_preview and not game.free_training and game.checkpoint_revision!=saved_revision:
                        saved_revision = game.checkpoint_revision
                        try:
                            checkpoint = save_checkpoint(game)
                        except OSError:
                            game.request('Chưa lưu được tiến độ trong thư mục game')
                    for _,effect in game.events[event_cursor:]:
                        if effect in SOUNDS:
                            sound.play(SOUNDS[effect])
                    event_cursor = len(game.events)
                    if controller.pose == 'point':
                        point_progress = controller.confirmation(game,menu,checkpoint is not None)
            elif not menu and loading_intro is None and not guide_open:
                # Keyboard fallback when running without webcam in Free Training or Versus Arena!
                if versus is None and getattr(game, 'free_training', False):
                    game.step(dt, _kb_training(keys, prev_keys))
                    for _,effect in game.events[event_cursor:]:
                        if effect in SOUNDS:
                            sound.play(SOUNDS[effect])
                    event_cursor = len(game.events)

            if loading_intro is not None:
                loading_intro.step_and_draw(screen, dt, 0.0)
                if loading_intro.done:
                    loading_intro.close()
                    loading_intro = None
                prev_keys = keys
                pygame.display.flip()
                continue

            if versus is not None:
                p1_kb, p2_kb = _kb_versus(keys, prev_keys)
                versus.step(dt, _merge(p1_cam_cmd, p1_kb), _merge(p2_cam_cmd, p2_kb))
                for eff in versus.events:
                    if eff in SOUNDS:
                        sound.play(SOUNDS[eff])
                sound.play_bgm(*game.music_cue(False, versus=True))
                sound.update_ambient(game, active=True, versus_active=True)
                render_versus_arena(versus, view, game, screen, camera)
                prev_keys = keys
                pygame.display.flip()
                continue

            sound.play_bgm(*game.music_cue(menu))
            sound.update_ambient(game, active=(not menu and loading_intro is None and not guide_open))
            view.draw(game,screen,camera=camera.frame if camera else None,cam_ctrl=camera,menu=menu,
                      camera_status=camera_status,waiting=camera is None or bool(camera.failures),
                      checkpoint=checkpoint,confirmation=confirmation,lane=lane,point_progress=point_progress,
                      menu_stage=menu_stage,stage_blend=stage_blend,pose=pose,
                      guide_open=guide_open,control_mode=armory.cam_control_mode)
            prev_keys = keys
            pygame.display.flip()
    finally:
        if loading_intro is not None:
            loading_intro.close()
        if camera:
            camera.close()
        if hasattr(view,'living_menu'):
            view.living_menu.close()
        pygame.quit()


if __name__=='__main__':
    main()
