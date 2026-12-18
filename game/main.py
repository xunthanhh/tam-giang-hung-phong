"""
VO LAM TRUYEN KY - THU PHAP DAI HOI (Ban Demo Day Du Bang Pygame)
Chay:
  python game/main.py
"""
import math
import os
import random
import sys
import time
from collections import deque

import cv2
import numpy as np
import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.campaign_data import GUILD_THEME
from game.anim import CharAnimator, DissolveFX
from game.env_fx import EnvironmentFX
from game.sound_fx import SoundFX
from game.story_data import CHAPTER_SCENES
from game.vfx import (
    CYAN, GOLD, GREEN, ORANGE, RED, SAKURA, WHITE,
    FloatingText, Particle, Projectile, Shockwave,
    draw_heart, draw_hero, draw_wuxia_bg,
)
from perception.gesture_classifier import RuleGestureClassifier
from perception.hand_tracker import HAND_CONN, TIPS, HandTracker

MODEL_PATH = os.path.join(ROOT, "models", "hand_landmarker.task")

WIN_W, WIN_H = 1280, 720
ARENA_W, ARENA_H = 780, 720

RANKS = ["Nhập Môn", "Cao Thủ", "Tông Sư", "Minh Chủ Võ Lâm"]

TUTORIAL_STEPS = [
    ("Nhat Duong Chi", "Giơ 1 NGÓN TRỎ", "Bắn tia kiếm khí tầm xa"),
    ("Kiem Quyet", "Giơ 2 NGÓN (chữ V)", "Phóng phi kiếm & Gạt đao địch"),
    ("Tu Khi", "Giơ 3 NGÓN (hoặc chụm cái+trỏ)", "Hồi nhanh Nội Lực để tung Tuyệt Kỹ"),
    ("Truc Quyen", "NẮM ĐẤM rồi lắc/vung nhẹ tay", "Đấm mạnh & Phá Giáp Vàng"),
    ("Song Chuong", "XÒE 5 NGÓN rồi vung nhẹ tay", "Đẩy lùi nhiều kẻ địch"),
    ("Kim Cang Ho The", "XÒE 5 NGÓN và GIỮ YÊN tay", "Bật khiên đỡ & Bật ngược mũi tên"),
]

ULTIMATES = [
    {"name": "La Hán Chưởng", "combo": ["Kim Cang Ho The", "Truc Quyen", "Song Chuong"], "color": ORANGE},
    {"name": "Vạn Kiếm Quy Tông", "combo": ["Kiem Quyet", "Nhat Duong Chi", "Song Chuong"], "color": CYAN},
    {"name": "Hàng Long Thập Bát Chưởng", "combo": ["Tu Khi", "Truc Quyen", "Song Chuong"], "color": GOLD},
]


class Enemy:
    def __init__(self, x, y, kind="bandit"):
        self.x, self.y = float(x), float(y)
        self.kind = kind
        self.shield = 0
        self.stun = 0.0
        self.charge_timer = 0.0
        if kind == "boss":
            self.max_hp, self.speed, self.radius = 360, 36, 46
            self.name, self.color = "Đội Trưởng Hộ Vệ (Trùm)", (190, 50, 70)
            self.shield = 60
            self.enraged = False
        elif kind == "tank":
            self.max_hp, self.speed, self.radius = 110, 32, 34
            self.shield = 50
            self.name, self.color = "Cận Vệ Giáp Vàng", (200, 140, 45)
        elif kind == "archer":
            self.max_hp, self.speed, self.radius = 55, 42, 26
            self.name, self.color = "Thủy Tặc Tam Giang", (155, 70, 195)
        else:
            self.max_hp, self.speed, self.radius = 65, random.uniform(50, 68), 28
            self.name, self.color = "Lính Tuần Triều Đình", (75, 110, 200)
        self.hp = self.max_hp
        self.atk_timer = random.uniform(1.6, 2.6)
        self.windup = 0.0
        self.hit_flash = 0.0
        self.anim = CharAnimator(kind, facing=-1, trail_col=(255, 110, 90) if kind == "boss" else (200, 210, 235))
        self.last_draw = None

    def update(self, dt, hero_x):
        if self.hit_flash > 0:
            self.hit_flash -= dt
        if self.stun > 0:
            self.stun -= dt
            self.anim.update(dt, stun=True)
            return None
        if self.charge_timer > 0:
            self.charge_timer -= dt
            self.anim.update(dt, charge=True)
            if self.charge_timer <= 0:
                self.anim.trigger("attack", 0.5)
                return "BOSS_ULT"
            return None

        if self.kind == "boss" and not getattr(self, "enraged", False) and self.hp <= self.max_hp * 0.5:
            self.enraged = True
            self.speed = 55
            self.shield = 40
            self.charge_timer = 4.0

        stop_dist = 440 if self.kind == "archer" else (185 if self.kind == "tank" else 135)
        walking = False
        ev = None
        if self.x - hero_x > stop_dist:
            self.x -= self.speed * dt
            walking = True
        else:
            if self.windup > 0:
                self.windup -= dt
                if self.windup <= 0:
                    if self.kind == "boss" and random.random() < 0.35:
                        self.charge_timer = 4.0
                    self.atk_timer = 2.5 if self.kind == "archer" else 2.2
                    self.anim.trigger("release" if self.kind == "archer" else "attack")
                    ev = "SHOOT" if self.kind == "archer" else "ATTACK"
            else:
                self.atk_timer -= dt
                if self.atk_timer <= 0:
                    self.windup = 1.05
        self.anim.update(dt, walk=walking, windup=self.windup)
        return ev

    def draw(self, surf, font_sm, t_now, tint=(255, 255, 255), wind=0.0):
        ix, iy = int(self.x), int(self.y)
        col = WHITE if self.hit_flash > 0 else self.color
        r = self.radius
        res = self.anim.draw(surf, self.x, iy + 78, tint=tint, wind=wind, flash=(self.hit_flash > 0))
        if res is not None:
            self.last_draw = res
            top_y = int(res[1])
        else:
            robe = [(ix, iy - r + 4), (ix - r + 6, iy + r + 8), (ix + r - 6, iy + r + 8)]
            pygame.draw.polygon(surf, col, robe)
            pygame.draw.polygon(surf, WHITE, robe, 2)
            pygame.draw.circle(surf, col, (ix, iy - r - 14), 16 if self.kind == "boss" else 13)
            pygame.draw.circle(surf, WHITE, (ix, iy - r - 14), 16 if self.kind == "boss" else 13, 2)

            if self.kind == "boss":
                pygame.draw.line(surf, GOLD, (ix - 12, iy - r - 26), (ix - 24, iy - r - 42), 3)
                pygame.draw.line(surf, GOLD, (ix + 12, iy - r - 26), (ix + 24, iy - r - 42), 3)
            elif self.kind == "archer":
                pygame.draw.arc(surf, WHITE, (ix - 28, iy - 32, 22, 46), 1.6, 4.7, 3)
            else:
                pygame.draw.line(surf, (220, 220, 235), (ix - 12, iy - 10), (ix - 42, iy - 32), 4)
            top_y = iy - r - 28

        if self.shield > 0:
            pygame.draw.arc(surf, GOLD, (ix - r - 16, top_y, (r + 16) * 2, (r + 30) * 2), 1.7, 4.6, 5)
        if self.stun > 0:
            pygame.draw.circle(surf, CYAN, (ix, top_y - 10), 10, 2)

        bw = 108 if self.kind == "boss" else 74
        bx, by = ix - bw // 2, top_y - 18
        pygame.draw.rect(surf, (15, 12, 10), (bx - 2, by - 2, bw + 4, 12), border_radius=4)
        pygame.draw.rect(surf, RED, (bx, by, int(bw * max(0, self.hp) / self.max_hp), 8), border_radius=3)
        if self.shield > 0:
            pygame.draw.rect(surf, GOLD, (bx, by - 6, int(bw * min(1.0, self.shield / 60.0)), 4), border_radius=2)
        lbl = font_sm.render(self.name, True, WHITE)
        pill = pygame.Surface((lbl.get_width() + 14, lbl.get_height() + 4), pygame.SRCALPHA)
        pill.fill((14, 10, 8, 175))
        surf.blit(pill, (ix - pill.get_width() // 2, by - 28))
        surf.blit(lbl, (ix - lbl.get_width() // 2, by - 26))

        if self.windup > 0:
            pr = int(16 + 5 * abs(math.sin(t_now * 14)))
            pygame.draw.circle(surf, RED, (ix, by - 38), pr, 3)
            exc = font_sm.render("!", True, GOLD)
            surf.blit(exc, (ix - exc.get_width() // 2, by - 48))
        if self.charge_timer > 0:
            pygame.draw.circle(surf, RED, (ix, iy), int(56 + 12 * math.sin(t_now * 12)), 4)
            ct = font_sm.render(f"TỤ LỰC: {self.charge_timer:.1f}s", True, RED)
            surf.blit(ct, (ix - ct.get_width() // 2, by - 46))


def draw_hand_icon(surf, cx, cy, action_name, scale=1.0):
    """Ve hinh minh hoa ban tay don gian ngay trong game de nguoi moi bat chuoc."""
    # ext: [cai, tro, giua, ap ut, ut] -> 1.0 duoi, 0.3 gap
    cfg = {
        "Nhat Duong Chi": [0.3, 1.0, 0.3, 0.3, 0.3],
        "Kiem Quyet": [0.3, 1.0, 1.0, 0.3, 0.3],
        "Truc Quyen": [0.3, 0.3, 0.3, 0.3, 0.3],
        "Song Chuong": [1.0, 1.0, 1.0, 1.0, 1.0],
        "Kim Cang Ho The": [1.0, 1.0, 1.0, 1.0, 1.0],
        "Tu Khi": [0.3, 1.0, 1.0, 1.0, 0.3],
    }.get(action_name, [1.0, 1.0, 1.0, 1.0, 1.0])

    s = scale
    palm_pts = [
        (cx - 18 * s, cy + 16 * s),
        (cx + 18 * s, cy + 16 * s),
        (cx + 22 * s, cy - 12 * s),
        (cx - 22 * s, cy - 12 * s),
    ]
    pygame.draw.polygon(surf, (45, 38, 32), palm_pts)
    pygame.draw.polygon(surf, GOLD, palm_pts, 2)

    bases = [(-22, 4), (-16, -12), (-5, -14), (6, -12), (17, -9)]
    angles = [-140, -100, -90, -80, -68]
    lens = [26, 36, 40, 36, 30]
    for i, ((bx, by), ang, fl) in enumerate(zip(bases, angles, lens)):
        rad = math.radians(ang)
        L = fl * cfg[i] * s
        x0, y0 = cx + bx * s, cy + by * s
        x1, y1 = x0 + math.cos(rad) * L, y0 + math.sin(rad) * L
        col = CYAN if cfg[i] > 0.8 else (160, 145, 130)
        pygame.draw.line(surf, col, (x0, y0), (x1, y1), max(2, int(5 * s)))
        pygame.draw.circle(surf, WHITE, (int(x1), int(y1)), max(2, int(4 * s)))

    if action_name in ("Truc Quyen", "Song Chuong"):
        pygame.draw.line(surf, GOLD, (cx + 26 * s, cy - 10 * s), (cx + 50 * s, cy - 10 * s), 3)
        pygame.draw.polygon(surf, GOLD, [(cx + 54 * s, cy - 10 * s), (cx + 46 * s, cy - 16 * s), (cx + 46 * s, cy - 4 * s)])


def cv_to_pygame(bgr_img, size):
    resized = cv2.resize(bgr_img, size)
    rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
    return pygame.image.frombuffer(rgb.tobytes(), size, "RGB")


def draw_skeleton_on_cam(cam, hands, pvp_mode=False):
    h, w = cam.shape[:2]
    if pvp_mode:
        cv2.line(cam, (w // 2, 0), (w // 2, h), (232, 177, 74), 2)
    for side, pts in hands.items():
        if pts is None:
            continue
        col = (255, 200, 60) if side == "L" else (60, 165, 255)
        px = [(int(p[0] * w), int(p[1] * h)) for p in pts]
        for a, b in HAND_CONN:
            cv2.line(cam, px[a], px[b], col, 2)
        for i, p in enumerate(px):
            cv2.circle(cam, p, 5 if i in TIPS else 3, (255, 255, 255), -1)


class GameApp:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Huyết Lộ Tam Giang — Võ Lâm Truyền Kỳ")
        self.screen = pygame.display.set_mode((WIN_W, WIN_H))
        self.clock = pygame.time.Clock()
        self.sound = SoundFX()

        self.font_xl = pygame.font.SysFont("segoeui", 42, bold=True)
        self.font_lg = pygame.font.SysFont("segoeui", 28, bold=True)
        self.font_md = pygame.font.SysFont("segoeui", 20, bold=True)
        self.font_sm = pygame.font.SysFont("segoeui", 16)

        self.mode = "INTRO"  # INTRO | MENU | STORY | PVP | SANDBOX | STAGE_CLEAR | CHOICE | VICTORY | GAMEOVER
        self.ending_choice = 0
        self.intro_t = 0.0
        self.show_help = False
        self.hold_choice = (None, 0.0)
        self.env = EnvironmentFX(ARENA_W, ARENA_H)
        self.hero_c = CharAnimator("hero", facing=1, trail_col=CYAN)
        self.hai_c = CharAnimator("hai_nganh", facing=1, trail_col=(140, 230, 140))
        self.p1_c = CharAnimator("hero", facing=1, trail_col=CYAN)
        self.p2_c = CharAnimator("hero", facing=-1, trail_col=ORANGE)
        self.intro_boss_c = CharAnimator("boss", facing=-1, trail_col=(255, 110, 90))
        self.intro_tank_c = CharAnimator("tank", facing=-1, trail_col=GOLD)
        self.scene_actors = {}
        self.cutscene_slides = []
        self.cutscene_idx = 0
        self.cutscene_next = "STORY"
        self.cutscene_cd = 0.0
        self.dissolves = []
        self.reset_story()

    def ground_y(self, stage=None):
        st = self.stage if stage is None else stage
        return {1: 545, 2: 545, 3: 545, 4: 550, 5: 550, 6: 550, 7: 545, 8: 550}.get(st, 545)

    def start_cutscene(self, key, next_mode="STORY"):
        self.cutscene_slides = CHAPTER_SCENES.get(key, [])
        self.cutscene_idx = 0
        self.cutscene_next = next_mode
        self.cutscene_cd = 0.6
        if self.cutscene_slides:
            self.mode = "CUTSCENE"
        else:
            self.mode = next_mode

    def advance_cutscene(self):
        if self.cutscene_cd > 0:
            return
        self.cutscene_idx += 1
        self.cutscene_cd = 0.45
        if self.cutscene_idx >= len(self.cutscene_slides):
            self.mode = self.cutscene_next

    def _get_scene_char(self, name, facing):
        key = (name, facing)
        if key not in self.scene_actors:
            self.scene_actors[key] = CharAnimator(name, facing=facing, trail_col=GOLD)
        return self.scene_actors[key]

    def reset_story(self, sandbox=False):
        self.sandbox = sandbox
        self.stage = 2 if sandbox else 1  # 1=BaiSu, 2=RungTruc, 3=NuiSuongMu, 4=DaiHoi
        self.hearts = 5
        self.max_hearts = 5
        self.mana = 50.0
        self.score = 0
        self.rank_idx = 0
        self.unlocked_ults = [0]  # mac dinh co La Han Chuong
        self.cur_ult_idx = 0
        self.tut_idx = 0
        self.tut_ok_count = 0
        self.tut_last_t = 0.0
        self.last_quality = 0
        self.combo_step = 0
        self.combo_timer = 0.0
        self.hero_anim = 0.0
        self.blocking = False
        self.parrying = False
        self.shake = 0.0
        self.ult_flash = 0.0
        self.scroll_x = 0.0
        self.travel_timer = 0.0
        self.leaves = [[random.randint(0, ARENA_W), random.randint(0, 420), random.uniform(25, 65), i] for i in range(28)]
        self.cooldowns = {}
        self.enemies = []
        self.projectiles = []
        self.particles = []
        self.waves = []
        self.texts = []
        self.dissolves = []
        self.hint_msg = "Trần Bách & Hai Ngạnh thoát khỏi Truông Nhà Hồ — Giơ tay để luyện chiêu!"
        if sandbox:
            self.enemies = [Enemy(600, 380, "tank"), Enemy(690, 410, "bandit")]
            self.unlocked_ults = [0, 1, 2]

    def start_pvp(self):
        self.mode = "PVP"
        self.p1 = {"hp": 100, "mana": 40, "x": 140, "y": 390, "anim": 0.0, "block": False, "cd": {}}
        self.p2 = {"hp": 100, "mana": 40, "x": 640, "y": 390, "anim": 0.0, "block": False, "cd": {}}
        self.projectiles = []
        self.particles = []
        self.waves = []
        self.texts = []
        self.dissolves = []
        self.pvp_winner = None

    def spawn_stage(self):
        self.enemies.clear()
        self.projectiles.clear()
        self.combo_step = 0
        self.travel_timer = 2.0
        gy = self.ground_y() - 78
        if self.stage == 2:
            self.enemies = [Enemy(740, gy - 6, "bandit"), Enemy(865, gy + 8, "bandit")]
            self.hint_msg = "Chương 1: Tro Tàn Truông Nhà Hồ — Gạt đao Lính Tuần tìm dấu thủy triều!"
        elif self.stage == 3:
            self.enemies = [Enemy(730, gy - 6, "bandit"), Enemy(860, gy + 10, "archer"), Enemy(930, gy + 4, "tank")]
            self.hint_msg = "Chương 3: Thuyền Thuốc Súng — 5 ngón BẬT TÊN, Đấm PHÁ GIÁP!"
        elif self.stage == 4:
            self.enemies = [Enemy(790, gy, "boss")]
            self.hint_msg = "Chương 4: Sóng Dữ Tam Giang — Hạ Đội Trưởng Hộ Vệ trên soái hạm!"

    def check_finger_hold(self, finger_cnt, dt, max_opt):
        if 1 <= finger_cnt <= max_opt:
            prev, held = self.hold_choice
            if prev == finger_cnt:
                held += dt
                if held >= 0.9:
                    self.hold_choice = (None, 0.0)
                    return finger_cnt
                self.hold_choice = (finger_cnt, held)
            else:
                self.hold_choice = (finger_cnt, 0.0)
        else:
            self.hold_choice = (None, 0.0)
        return None

    def burst(self, x, y, color, n=12):
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            s = random.uniform(70, 250)
            self.particles.append(Particle(x, y, math.cos(a) * s, math.sin(a) * s, color, random.uniform(0.25, 0.55)))

    def trigger_ultimate(self):
        ult = ULTIMATES[self.cur_ult_idx]
        self.mana -= 50
        self.ult_flash = 0.55
        self.shake = 0.45
        self.score += 200
        self.sound.play("ult")
        self.texts.append(FloatingText(160, 140, f"TUYỆT KỸ: {ult['name']}!", ult["color"]))
        cy = self.ground_y() - 82
        if self.cur_ult_idx == 2:
            self.projectiles.append(Projectile(170, cy, 620, 0, 145, GOLD, "dragon"))
        elif self.cur_ult_idx == 1:
            for y in range(cy - 135, cy + 95, 45):
                self.projectiles.append(Projectile(170, y, 760, 0, 75, CYAN, "sword"))
        else:
            for dy in (-35, 0, 35):
                self.projectiles.append(Projectile(170, cy + dy, 520, 0, 70, ORANGE, "wave"))
        for e in self.enemies:
            e.charge_timer = 0.0  # ngat chieu Boss

    def handle_story_action(self, pred, now):
        act = pred["action"]
        self.last_quality = pred["quality"]
        self.blocking = (act == "Kim Cang Ho The")
        self.parrying = (act == "Kiem Quyet")

        # Ai 1: Bai Su Hoc Nghe
        if self.stage == 1 and not self.sandbox:
            target_act, _, _ = TUTORIAL_STEPS[self.tut_idx]
            if act == target_act and now - self.tut_last_t > 0.75:
                self.tut_last_t = now
                self.tut_ok_count += 1
                self.sound.play("win")
                self.burst(400, 320, GOLD, 16)
                self.texts.append(FloatingText(300, 260, f"ĐẠT! Độ chuẩn {pred['quality']}%", GREEN))
                if self.tut_ok_count >= 1:
                    self.tut_ok_count = 0
                    self.tut_idx += 1
                    if self.tut_idx >= len(TUTORIAL_STEPS):
                        self.rank_idx = 1
                        self.stage = 2
                        self.spawn_stage()
                        self.start_cutscene(2, "STORY")
            return

        if act == "Tu Khi":
            self.mana = min(100.0, self.mana + 0.65)
            return
        if act in ("Thu The", "Kim Cang Ho The"):
            return

        cd = {"Truc Quyen": 0.38, "Nhat Duong Chi": 0.35, "Kiem Quyet": 0.45, "Song Chuong": 0.60}.get(act, 0.45)
        if now - self.cooldowns.get(act, 0) < cd:
            return
        self.cooldowns[act] = now
        self.hero_anim = 0.22
        self.hero_c.trigger("cast" if act in ("Nhat Duong Chi", "Kiem Quyet") else "attack")
        self.sound.play("shoot")

        # Combo Tuyet Ky
        recipe = ULTIMATES[self.cur_ult_idx]["combo"]
        if act == recipe[self.combo_step]:
            self.combo_step += 1
            self.combo_timer = 3.0
            if self.combo_step >= len(recipe):
                self.combo_step = 0
                if self.mana >= 50:
                    self.trigger_ultimate()
                    return
                self.texts.append(FloatingText(120, 290, "Thiếu Nội Lực (cần 50)!", CYAN))
        elif act == recipe[0]:
            self.combo_step = 1
            self.combo_timer = 3.0

        cy = self.ground_y() - 82
        if act == "Truc Quyen":
            self.projectiles.append(Projectile(175, cy, 540, 0, 38, ORANGE, "fist"))
        elif act == "Nhat Duong Chi":
            self.projectiles.append(Projectile(175, cy - 12, 760, 0, 24, CYAN, "beam"))
        elif act == "Kiem Quyet":
            self.projectiles.append(Projectile(175, cy - 20, 640, 0, 26, (255, 140, 220), "sword"))
            self.projectiles.append(Projectile(175, cy + 20, 640, 0, 26, (255, 140, 220), "sword"))
        elif act == "Song Chuong":
            self.projectiles.append(Projectile(180, cy, 460, 0, 45, GREEN, "wave"))

    def update_story(self, dt):
        # La bay & may troi
        for lf in self.leaves:
            lf[0] -= (lf[2] + (180 if self.travel_timer > 0 else 0)) * dt
            lf[1] += 22 * dt
            if lf[0] < -10 or lf[1] > 425:
                lf[0] = random.randint(ARENA_W, ARENA_W + 60)
                lf[1] = random.randint(0, 320)

        if self.travel_timer > 0:
            self.travel_timer -= dt
            self.scroll_x += 210 * dt
            self.hero_c.update(dt, run=True)
            for e in self.enemies:
                e.x -= 110 * dt
                e.anim.update(dt)
            if random.random() < 0.4:
                self.particles.append(Particle(130, 422, -120, random.uniform(-40, -10), (140, 120, 90), 0.35, 4))
            self.particles = [pt for pt in self.particles if pt.update(dt)]
            return

        self.hero_c.update(dt, run=False, block=self.blocking, cast_hold=self.parrying)
        self.hai_c.update(dt, run=(self.travel_timer > 0))
        self.dissolves = [d for d in self.dissolves if d.update(dt)]

        if self.combo_step > 0:
            self.combo_timer -= dt
            if self.combo_timer <= 0:
                self.combo_step = 0
        if self.hero_anim > 0:
            self.hero_anim -= dt
        if self.shake > 0:
            self.shake -= dt
        if self.ult_flash > 0:
            self.ult_flash -= dt
        self.mana = min(100.0, self.mana + 4.5 * dt)

        # Dan & va cham
        cy = self.ground_y() - 82
        for p in self.projectiles:
            p.update(dt, ARENA_W)
            if not p.alive:
                continue
            if p.from_enemy:
                if abs(p.x - 140) < 38 and abs(p.y - cy) < 62:
                    if self.blocking:
                        # Bat nguoc ten lai dich!
                        p.from_enemy = False
                        p.vx = 620
                        p.dmg = 35
                        p.color = CYAN
                        self.sound.play("parry")
                        self.waves.append(Shockwave(175, cy, CYAN, 75))
                        self.texts.append(FloatingText(140, cy - 85, "BẬT NGƯỢC TÊN!", CYAN))
                    else:
                        p.alive = False
                        self.hearts -= 1
                        self.hero_c.trigger("hurt")
                        self.shake = 0.2
                        self.sound.play("hurt")
                        self.texts.append(FloatingText(130, cy - 85, "-1 ❤️", RED))
                        if self.hearts <= 0 and not self.sandbox:
                            self.mode = "GAMEOVER"
                            return
                continue

            for e in self.enemies:
                if abs(p.x - e.x) < e.radius + 20 and abs(p.y - e.y) < e.radius + 45:
                    dmg = p.dmg
                    if e.shield > 0:
                        if p.kind in ("fist", "wave", "dragon"):
                            e.shield = max(0, e.shield - dmg)
                            self.texts.append(FloatingText(e.x - 35, e.y - 75, "VỠ GIÁP!", GOLD))
                        else:
                            dmg = max(6, dmg // 3)
                    e.hp -= dmg
                    e.hit_flash = 0.12
                    e.anim.trigger("hurt")
                    if e.charge_timer > 0 and p.kind in ("wave", "dragon"):
                        e.charge_timer = 0.0
                        self.texts.append(FloatingText(e.x - 30, e.y - 95, "NGẮT CHIÊU!", CYAN))
                    if p.kind == "wave":
                        e.x = min(ARENA_W - 40, e.x + 48)
                    elif p.kind != "dragon":
                        p.alive = False
                    self.score += dmg
                    self.mana = min(100.0, self.mana + 4)
                    self.sound.play("hit")
                    self.burst(e.x, e.y - 10, p.color, 10)
                    self.waves.append(Shockwave(e.x, e.y - 10, p.color, 55))
                    self.texts.append(FloatingText(e.x - 15, e.y - 50, f"-{dmg}", p.color))
                    break

        self.projectiles = [p for p in self.projectiles if p.alive]

        if self.stage >= 2:
            alive_e = []
            for e in self.enemies:
                if e.hp <= 0:
                    self.score += 120 if e.kind == "boss" else 50
                    self.burst(e.x, e.y, GOLD, 24)
                    self.waves.append(Shockwave(e.x, e.y, GOLD, 95))
                    if e.last_draw:
                        px, top, w, _, im = e.last_draw
                        self.dissolves.append(DissolveFX(im, px - w / 2, top))
                else:
                    alive_e.append(e)
            self.enemies = alive_e

            if not self.enemies:
                if self.sandbox:
                    self.spawn_stage()
                else:
                    self.sound.play("win")
                    if self.stage >= 4:
                        self.rank_idx = 3
                        self.unlocked_ults = [0, 1, 2]
                        if not self.sandbox:
                            self.start_cutscene("PRE_CHOICE", "CHOICE")
                        else:
                            self.mode = "VICTORY"
                    else:
                        if self.stage == 2 and 1 not in self.unlocked_ults:
                            self.unlocked_ults.append(1)
                            self.cur_ult_idx = 1
                            self.rank_idx = 1
                        elif self.stage == 3 and 2 not in self.unlocked_ults:
                            self.unlocked_ults.append(2)
                            self.cur_ult_idx = 2
                            self.rank_idx = 2
                        self.mode = "STAGE_CLEAR"
                    return

            # Cap nhat dong tac ke dich & goi y Khac Che
            any_arrow = any(p.from_enemy for p in self.projectiles)
            any_windup = any(e.windup > 0 for e in self.enemies)
            any_shield = any(e.shield > 0 for e in self.enemies)
            any_charge = any(e.charge_timer > 0 for e in self.enemies)
            if any_charge:
                self.hint_msg = "[!] TRÙM ĐANG TỤ LỰC! Đánh Combo 3 bước để NGẮT CHIÊU!"
            elif any_arrow:
                self.hint_msg = "[MŨI TÊN] CÓ TÊN BAY! Xòe 5 ngón giữ yên để BẬT NGƯỢC TÊN!"
            elif any_windup:
                self.hint_msg = "[KIẾM] ĐỊCH SẮP CHÉM (!)! Giơ 2 ngón (chữ V) để GẠT KIẾM!"
            elif any_shield:
                self.hint_msg = "[GIÁP VÀNG] Nắm đấm vung mạnh để PHÁ GIÁP!"

            for e in self.enemies:
                ev = e.update(dt, 140)
                if ev == "SHOOT":
                    self.projectiles.append(Projectile(e.x - 25, e.y - 15, -360, 0, 1, RED, "arrow", from_enemy=True))
                elif ev == "ATTACK":
                    if self.parrying:
                        e.stun = 2.2
                        e.hp -= 35
                        e.x += 55
                        self.mana = min(100.0, self.mana + 20)
                        self.sound.play("parry")
                        self.waves.append(Shockwave(175, cy, GOLD, 85))
                        self.texts.append(FloatingText(140, cy - 95, "GẠT KIẾM! CHOÁNG 2s!", GOLD))
                    elif self.blocking:
                        e.x += 45
                        self.mana = min(100.0, self.mana + 10)
                        self.sound.play("parry")
                        self.texts.append(FloatingText(140, cy - 95, "ĐỠ ĐÒN!", CYAN))
                    else:
                        self.hearts -= 1
                        self.hero_c.trigger("hurt")
                        self.shake = 0.22
                        self.sound.play("hurt")
                        self.texts.append(FloatingText(130, cy - 85, "-1 ❤️", RED))
                        if self.hearts <= 0:
                            self.mode = "GAMEOVER"
                            return
                elif ev == "BOSS_ULT":
                    if not self.blocking:
                        self.hearts = max(0, self.hearts - 2)
                        self.hero_c.trigger("hurt")
                        self.shake = 0.35
                        self.sound.play("hurt")
                        self.texts.append(FloatingText(120, cy - 95, "-2 ❤️ (KHÔNG NGẮT ĐƯỢC CHIÊU!)", RED))
                        if self.hearts <= 0:
                            self.mode = "GAMEOVER"
                            return

        self.particles = [pt for pt in self.particles if pt.update(dt)]
        self.waves = [wv for wv in self.waves if wv.update(dt)]
        self.texts = [tx for tx in self.texts if tx.update(dt)]

    def update_pvp(self, dt, hands, clf_l, clf_r, now):
        if self.pvp_winner:
            return
        # Tach tay nua trai (x < 0.5) cho P1, nua phai (x >= 0.5) cho P2
        h1 = {"L": None, "R": None}
        h2 = {"L": None, "R": None}
        for s in ("L", "R"):
            pts = hands.get(s)
            if pts is None:
                continue
            if pts[0][0] < 0.5:
                h1[s] = pts
            else:
                h2[s] = pts

        for p_obj, p_c, clf, h_map, facing, col, enemy_tag in [
            (self.p1, self.p1_c, clf_l, h1, 1, CYAN, "P2"),
            (self.p2, self.p2_c, clf_r, h2, -1, ORANGE, "P1"),
        ]:
            if p_obj["anim"] > 0:
                p_obj["anim"] -= dt
            p_obj["mana"] = min(100.0, p_obj["mana"] + 6 * dt)
            res = clf.predict(h_map)
            act = res["action"]
            p_obj["block"] = (act == "Kim Cang Ho The")
            p_c.update(dt, block=p_obj["block"], cast_hold=(act == "Kiem Quyet"))
            if act == "Tu Khi":
                p_obj["mana"] = min(100.0, p_obj["mana"] + 0.6)
            elif act not in ("Thu The", "Kim Cang Ho The"):
                if now - p_obj["cd"].get(act, 0) > 0.45:
                    p_obj["cd"][act] = now
                    p_obj["anim"] = 0.2
                    p_c.trigger("cast" if act in ("Nhat Duong Chi", "Kiem Quyet") else "attack")
                    self.sound.play("shoot")
                    kind = {"Truc Quyen": "fist", "Nhat Duong Chi": "beam", "Kiem Quyet": "sword", "Song Chuong": "wave"}.get(act, "beam")
                    dmg = {"Truc Quyen": 16, "Nhat Duong Chi": 11, "Kiem Quyet": 13, "Song Chuong": 18}.get(act, 10)
                    pr = Projectile(p_obj["x"] + 30 * facing, 385, 580 * facing, 0, dmg, col, kind)
                    pr.target = enemy_tag
                    self.projectiles.append(pr)

        for p in self.projectiles:
            p.update(dt, ARENA_W)
            if not p.alive:
                continue
            tgt = self.p2 if getattr(p, "target", "") == "P2" else self.p1
            if abs(p.x - tgt["x"]) < 34:
                p.alive = False
                if tgt["block"]:
                    self.sound.play("parry")
                    self.waves.append(Shockwave(tgt["x"], 385, GOLD, 65))
                    self.texts.append(FloatingText(tgt["x"] - 30, 300, "ĐỠ!", GOLD))
                else:
                    tgt["hp"] = max(0, tgt["hp"] - p.dmg)
                    (self.p2_c if tgt is self.p2 else self.p1_c).trigger("hurt")
                    self.sound.play("hit")
                    self.burst(tgt["x"], 385, p.color, 10)
                    self.texts.append(FloatingText(tgt["x"] - 15, 310, f"-{p.dmg}", p.color))

        self.projectiles = [p for p in self.projectiles if p.alive]
        if self.p1["hp"] <= 0:
            self.pvp_winner = "CAO THỦ CAM (BÊN PHẢI) THẮNG!"
            self.sound.play("win")
        elif self.p2["hp"] <= 0:
            self.pvp_winner = "CAO THỦ XANH (BÊN TRÁI) THẮNG!"
            self.sound.play("win")

        self.particles = [pt for pt in self.particles if pt.update(dt)]
        self.waves = [wv for wv in self.waves if wv.update(dt)]
        self.texts = [tx for tx in self.texts if tx.update(dt)]

    def draw_intro(self, arena, t_now):
        """Trailer mo dau game 6 giay (co the bam SPACE/ENTER hoac gio tay de bo qua)."""
        t = self.intro_t
        scene = 1 if t < 2.0 else (3 if t < 4.0 else 4)
        st_t = t % 2.0
        self.env.set_stage(scene)
        self.env.danger = 0.8 if scene == 4 else 0.0
        self.env.update(t_now, t * 240.0)
        self.env.draw_back(arena)

        atint = self.env.actor_tint()
        gy = self.ground_y(scene)
        if scene == 1:
            self.hero_c.update(1 / 30, run=True)
            self.hero_c.draw(arena, 120 + st_t * 140, gy, tint=atint, wind=self.env.wind)
            ttl, sub = "HUYẾT LỘ TAM GIANG", "ĐÀNG TRONG THẾ KỶ XVIII — TRẦN BÁCH & HẮC LÂM TRẠI"
        elif scene == 3:
            self.hero_c.update(1 / 30)
            if 0.65 < st_t < 0.72:
                self.hero_c.trigger("attack")
            self.intro_tank_c.update(1 / 30, windup=0.6 if st_t > 0.8 else 0.0)
            self.hero_c.draw(arena, 200, gy, tint=atint, wind=self.env.wind)
            self.intro_tank_c.draw(arena, 580, gy, tint=atint, wind=self.env.wind)
            ttl, sub = "TRO TÀN TRUÔNG NHÀ HỒ", "AI LÀ KẺ PHẢN BỘI ĐÃ BÁN ĐỨNG TRẠI?"
        else:
            self.hero_c.update(1 / 30, cast_hold=(st_t > 0.9))
            self.intro_boss_c.update(1 / 30, charge=True)
            self.hero_c.draw(arena, 195, gy, tint=atint, wind=self.env.wind)
            self.intro_boss_c.draw(arena, 575, gy, tint=atint, wind=self.env.wind)
            ttl, sub = "SÓNG DỮ TAM GIANG", "GIỮ NGHĨA GIANG HỒ... HAY BUÔNG ĐAO CHO SÓNG LẶNG?"

        self.env.draw_front(arena)
        # Dai dien anh (letterbox) + tieu de
        pygame.draw.rect(arena, (8, 6, 5), (0, 0, ARENA_W, 56))
        pygame.draw.rect(arena, (8, 6, 5), (0, ARENA_H - 64, ARENA_W, 64))
        pygame.draw.line(arena, GOLD, (0, 56), (ARENA_W, 56), 2)
        pygame.draw.line(arena, GOLD, (0, ARENA_H - 64), (ARENA_W, ARENA_H - 64), 2)

        t_surf = self.font_xl.render(ttl, True, GOLD)
        s_surf = self.font_md.render(sub, True, WHITE)
        t_sh = self.font_xl.render(ttl, True, (0, 0, 0))
        arena.blit(t_sh, (ARENA_W // 2 - t_surf.get_width() // 2 + 3, 98))
        arena.blit(t_surf, (ARENA_W // 2 - t_surf.get_width() // 2, 95))
        arena.blit(s_surf, (ARENA_W // 2 - s_surf.get_width() // 2, 152))

        sk = self.font_sm.render("Bấm SPACE / ENTER hoặc giơ tay để vào ngay", True, CYAN)
        arena.blit(sk, (ARENA_W // 2 - sk.get_width() // 2, ARENA_H - 42))

        # Fade giua cac canh
        fade = 0
        if st_t < 0.25:
            fade = int(255 * (1 - st_t / 0.25))
        elif st_t > 1.75:
            fade = int(255 * ((st_t - 1.75) / 0.25))
        if fade > 0:
            ov = pygame.Surface((ARENA_W, ARENA_H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, min(255, max(0, fade))))
            arena.blit(ov, (0, 0))

    def draw_cutscene(self, arena, t_now):
        if not self.cutscene_slides:
            return
        idx = min(self.cutscene_idx, len(self.cutscene_slides) - 1)
        bg_st, l_ch, r_ch, speaker, title, line1, line2 = self.cutscene_slides[idx]
        gy = self.ground_y(bg_st)
        self.env.set_stage(bg_st)
        self.env.danger = 0.7 if bg_st in (1, 4, 8) else 0.0
        self.env.update(t_now, idx * 140.0)
        self.env.draw_back(arena)

        atint = self.env.actor_tint()
        if l_ch:
            lc = self._get_scene_char(l_ch, 1)
            lc.update(1 / 30)
            lc.draw(arena, 190, gy, tint=atint, wind=self.env.wind)
        if r_ch:
            rc = self._get_scene_char(r_ch, -1)
            rc.update(1 / 30)
            rc.draw(arena, ARENA_W - 185, gy, tint=atint, wind=self.env.wind)
        self.env.draw_front(arena)

        # Hop thoai RPG co trang
        box = pygame.Rect(18, ARENA_H - 188, ARENA_W - 36, 170)
        ov = pygame.Surface((box.w, box.h), pygame.SRCALPHA)
        ov.fill((14, 10, 8, 228))
        arena.blit(ov, box.topleft)
        pygame.draw.rect(arena, GOLD, box, 2, border_radius=12)

        # Ten chuong & Nguoi noi
        arena.blit(self.font_sm.render(title, True, CYAN), (38, box.y + 12))
        spk = self.font_md.render(speaker, True, GOLD)
        pygame.draw.rect(arena, (38, 26, 18), (36, box.y + 36, spk.get_width() + 20, 30), border_radius=6)
        pygame.draw.rect(arena, GOLD, (36, box.y + 36, spk.get_width() + 20, 30), 1, border_radius=6)
        arena.blit(spk, (46, box.y + 38))

        arena.blit(self.font_sm.render(line1, True, WHITE), (38, box.y + 78))
        arena.blit(self.font_sm.render(line2, True, (230, 218, 195)), (38, box.y + 106))
        nxt = f"Giơ 1 ngón hoặc bấm SPACE để tiếp tục ({idx + 1}/{len(self.cutscene_slides)})"
        arena.blit(self.font_sm.render(nxt, True, GOLD), (box.right - 390, box.bottom - 28))

    def draw_arena(self, arena, pred, t_now):
        if self.mode == "INTRO":
            self.draw_intro(arena, t_now)
            return
        if self.mode == "CUTSCENE":
            self.draw_cutscene(arena, t_now)
            return
        st = (8 if self.stage == 3 else self.stage) if self.mode == "STORY" else 4
        gy = self.ground_y(st)
        self.env.set_stage(st)
        self.env.danger = 1.0 if any(e.charge_timer > 0 for e in self.enemies) else (
            0.45 if any(getattr(e, "enraged", False) for e in self.enemies) else 0.0)
        actors = [("hero", 145, gy - 135, 1, self.travel_timer > 0, gy)]
        for i, e in enumerate(self.enemies):
            actors.append((f"e{i}", e.x - 10, e.y - 55, -1, False, e.y + 78))
        self.env.set_actors(actors)
        self.env.update(t_now, self.scroll_x)
        has_env = self.env.draw_back(arena)
        if not has_env:
            draw_wuxia_bg(arena, ARENA_W, ARENA_H, st, t_now, self.scroll_x)
            for lx, ly, _, idx in self.leaves:
                ix, iy = int(lx), int(ly)
                if self.stage == 1:
                    pygame.draw.ellipse(arena, SAKURA, (ix, iy, 9, 5))
                elif self.stage == 2:
                    pygame.draw.ellipse(arena, (95, 165, 90), (ix, iy, 10, 4))
                elif self.stage == 3:
                    pygame.draw.circle(arena, WHITE, (ix, iy), 3 if idx % 2 == 0 else 2)
                else:
                    if idx % 2 == 0:
                        pygame.draw.ellipse(arena, (235, 90, 115), (ix, iy, 9, 5))
                    else:
                        pygame.draw.circle(arena, WHITE, (ix, iy), 2)

        if self.mode == "MENU":
            self.env.draw_front(arena)
            overlay = pygame.Surface((ARENA_W, ARENA_H), pygame.SRCALPHA)
            overlay.fill((12, 8, 6, 175))
            arena.blit(overlay, (0, 0))
            title = self.font_xl.render("HUYẾT LỘ TAM GIANG", True, GOLD)
            sub = self.font_md.render("Võ Lâm Truyền Kỳ (Thế kỷ XVIII) — Điều khiển bằng bàn tay", True, WHITE)
            arena.blit(title, (ARENA_W // 2 - title.get_width() // 2, 70))
            arena.blit(sub, (ARENA_W // 2 - sub.get_width() // 2, 125))

            opts = [
                ("1", "CỐT TRUYỆN: HUYẾT LỘ TAM GIANG (4 Chương)", "Truông Nhà Hồ → Bến Đò Ma → Sóng Dữ Tam Giang → 2 Kết Cục"),
                ("2", "SONG ĐẤU 2 NGƯỜI (1 Webcam)", "2 người ngồi cạnh nhau, mỗi người dùng 1 tay đấu trực tiếp!"),
                ("3", "LUYỆN TẬP TỰ DO", "Tập đánh thoải mái không mất máu, test toàn bộ Tuyệt Kỹ"),
            ]
            for idx, (num, ttl, desc) in enumerate(opts):
                y = 195 + idx * 135
                held = (self.hold_choice[0] == int(num))
                rect = pygame.Rect(70, y, ARENA_W - 140, 110)
                pygame.draw.rect(arena, (32, 22, 18), rect, border_radius=14)
                pygame.draw.rect(arena, CYAN if held else GOLD, rect, 3 if held else 1, border_radius=14)
                arena.blit(self.font_lg.render(f"[{num}] {ttl}", True, GOLD), (96, y + 18))
                arena.blit(self.font_sm.render(desc, True, (220, 210, 195)), (96, y + 60))
                if held:
                    pw = int((ARENA_W - 190) * min(1.0, self.hold_choice[1] / 0.9))
                    pygame.draw.rect(arena, CYAN, (96, y + 90, pw, 8), border_radius=4)

            tip = self.font_md.render("Giơ 1, 2 hoặc 3 ngón tay giữ 1 giây (hoặc bấm phím 1, 2, 3)", True, CYAN)
            arena.blit(tip, (ARENA_W // 2 - tip.get_width() // 2, 625))
            return

        if self.mode == "PVP":
            atint = self.env.actor_tint()
            if not self.p1_c.draw(arena, self.p1["x"], self.p1["y"] + 58, tint=atint, wind=self.env.wind):
                draw_hero(arena, self.p1["x"], self.p1["y"], CYAN, 1, self.p1["anim"], self.p1["block"])
            if not self.p2_c.draw(arena, self.p2["x"], self.p2["y"] + 58, tint=(255, 190, 130), wind=self.env.wind):
                draw_hero(arena, self.p2["x"], self.p2["y"], ORANGE, -1, self.p2["anim"], self.p2["block"])
            for p in self.projectiles:
                p.draw(arena, t_now)
            for wv in self.waves:
                wv.draw(arena)
            for pt in self.particles:
                pt.draw(arena)
            for tx in self.texts:
                tx.draw(arena, self.font_md)
            self.env.draw_front(arena)

            # Thanh mau P1 vs P2
            pygame.draw.rect(arena, (30, 30, 30), (30, 25, 280, 22), border_radius=6)
            pygame.draw.rect(arena, CYAN, (30, 25, int(280 * self.p1["hp"] / 100), 22), border_radius=6)
            arena.blit(self.font_sm.render(f"P1 (Trái): {self.p1['hp']} HP", True, WHITE), (32, 52))

            pygame.draw.rect(arena, (30, 30, 30), (ARENA_W - 310, 25, 280, 22), border_radius=6)
            pygame.draw.rect(arena, ORANGE, (ARENA_W - 310, 25, int(280 * self.p2["hp"] / 100), 22), border_radius=6)
            arena.blit(self.font_sm.render(f"P2 (Phải): {self.p2['hp']} HP", True, WHITE), (ARENA_W - 310, 52))

            arena.blit(self.font_md.render("Đứng 2 bên khung hình webcam — mỗi người 1 tay!", True, GOLD), (165, 650))
            if self.pvp_winner:
                box = pygame.Rect(110, 240, ARENA_W - 220, 160)
                pygame.draw.rect(arena, (18, 12, 10), box, border_radius=14)
                pygame.draw.rect(arena, GOLD, box, 2, border_radius=14)
                wt = self.font_lg.render(self.pvp_winner, True, GOLD)
                arena.blit(wt, (ARENA_W // 2 - wt.get_width() // 2, 275))
                rt = self.font_md.render("Bấm R về Menu | Phím 2 đấu lại", True, WHITE)
                arena.blit(rt, (ARENA_W // 2 - rt.get_width() // 2, 335))
            return

        # STORY / SANDBOX
        if self.ult_flash > 0:
            fl = pygame.Surface((ARENA_W, ARENA_H), pygame.SRCALPHA)
            fl.fill((255, 240, 190, int(110 * (self.ult_flash / 0.55))))
            arena.blit(fl, (0, 0))

        atint = self.env.actor_tint()
        if self.mode == "STORY" and self.stage in (1, 2, 3):
            self.hai_c.draw(arena, 66, gy, tint=atint, wind=self.env.wind)
        if not self.hero_c.draw(arena, 148, gy, tint=atint, wind=self.env.wind):
            draw_hero(arena, 140, gy - 58, CYAN, 1, self.hero_anim, self.blocking, self.parrying, t_now, walking=(self.travel_timer > 0))
        if self.blocking:
            pygame.draw.arc(arena, CYAN, pygame.Rect(140, gy - 148, 72, 135), -1.3, 1.3, 5)
        if self.parrying:
            pygame.draw.circle(arena, GOLD, (186, gy - 82), 26, 3)
        for e in self.enemies:
            e.draw(arena, self.font_sm, t_now, tint=atint, wind=self.env.wind)
        for d in self.dissolves:
            d.draw(arena)
        for p in self.projectiles:
            p.draw(arena, t_now)
        for wv in self.waves:
            wv.draw(arena)
        for pt in self.particles:
            pt.draw(arena)
        for tx in self.texts:
            tx.draw(arena, self.font_md)
        self.env.draw_front(arena)

        # Ai 1: Giao dien Bai Su (co hinh minh hoa ban tay mau)
        if self.stage == 1 and not self.sandbox:
            act_k, how, what = TUTORIAL_STEPS[self.tut_idx]
            card = pygame.Rect(228, 108, 530, 195)
            pygame.draw.rect(arena, (20, 14, 12), card, border_radius=14)
            pygame.draw.rect(arena, GOLD, card, 2, border_radius=14)
            draw_hand_icon(arena, 286, 208, act_k, scale=1.0)
            arena.blit(self.font_lg.render(f"Sư Phụ Dạy ({self.tut_idx+1}/6): {act_k}", True, GOLD), (350, 122))
            arena.blit(self.font_md.render(f"Làm theo: {how}", True, CYAN), (350, 168))
            arena.blit(self.font_sm.render(f"Tác dụng: {what}", True, WHITE), (350, 204))
            arena.blit(self.font_md.render("Làm đúng 1 lần là qua bước tiếp theo!", True, GREEN), (350, 244))

        # HUD tren
        pygame.draw.rect(arena, (18, 14, 12), (16, 14, 370, 92), border_radius=10)
        pygame.draw.rect(arena, GOLD, (16, 14, 370, 92), 1, border_radius=10)
        arena.blit(self.font_md.render(f"Cảnh giới: {RANKS[self.rank_idx]}  |  Ải {self.stage}/4", True, GOLD), (28, 22))
        for i in range(self.max_hearts):
            draw_heart(arena, 38 + i * 28, 56, i < self.hearts)
        pygame.draw.rect(arena, (40, 40, 40), (28, 80, 240, 14), border_radius=6)
        pygame.draw.rect(arena, CYAN, (28, 80, int(240 * self.mana / 100), 14), border_radius=6)
        arena.blit(self.font_sm.render(f"Nội lực {int(self.mana)}/100", True, WHITE), (276, 76))
        arena.blit(self.font_lg.render(f"Điểm: {self.score}", True, GOLD), (ARENA_W - 190, 22))

        # Thanh Combo & Goi y o day
        bot = pygame.Rect(16, ARENA_H - 125, ARENA_W - 32, 110)
        pygame.draw.rect(arena, (18, 14, 12), bot, border_radius=12)
        pygame.draw.rect(arena, (85, 65, 45), bot, 1, border_radius=12)
        arena.blit(self.font_md.render(self.hint_msg, True, GOLD), (30, ARENA_H - 115))

        ult = ULTIMATES[self.cur_ult_idx]
        ready_txt = "  * ĐỦ NỘI LỰC - ĐÁNH COMBO!" if self.mana >= 50 else " (cần 50 Nội lực)"
        arena.blit(self.font_sm.render(f"Tuyệt kỹ [{ult['name']}]{ready_txt}  |  Tab đổi | H hướng dẫn:", True, GOLD if self.mana >= 50 else (190, 180, 165)), (30, ARENA_H - 78))
        for i, step in enumerate(ult["combo"]):
            col = CYAN if i < self.combo_step else (180, 170, 160)
            arena.blit(self.font_md.render(f"{i+1}. {step}", True, col), (30 + i * 245, ARENA_H - 50))

        # Bang Huong Dan Chi Tiet (phim H)
        if self.show_help:
            ov = pygame.Surface((ARENA_W, ARENA_H), pygame.SRCALPHA)
            ov.fill((10, 6, 4, 228))
            arena.blit(ov, (0, 0))
            ht = self.font_lg.render("BẢNG HƯỚNG DẪN VÕ CÔNG (Bấm H để đóng)", True, GOLD)
            arena.blit(ht, (ARENA_W // 2 - ht.get_width() // 2, 28))
            for idx, (ak, how, what) in enumerate(TUTORIAL_STEPS):
                r, c = divmod(idx, 2)
                bx, by = 30 + c * 365, 85 + r * 175
                pygame.draw.rect(arena, (26, 20, 16), (bx, by, 350, 155), border_radius=12)
                pygame.draw.rect(arena, (90, 72, 50), (bx, by, 350, 155), 1, border_radius=12)
                draw_hand_icon(arena, bx + 52, by + 88, ak, scale=0.85)
                arena.blit(self.font_md.render(ak, True, GOLD), (bx + 108, by + 18))
                arena.blit(self.font_sm.render(how, True, CYAN), (bx + 108, by + 56))
                arena.blit(self.font_sm.render(what, True, WHITE), (bx + 108, by + 88))
            arena.blit(self.font_md.render("Mẹo: Ngồi cách webcam 40–70cm, đủ ánh sáng phía trước.", True, GREEN), (115, 630))
            return

        # Man hinh Lua chon ket cuc / Qua Ai / Thang / Thua
        if self.mode == "CHOICE":
            ov = pygame.Surface((ARENA_W, ARENA_H), pygame.SRCALPHA)
            ov.fill((10, 6, 4, 222))
            arena.blit(ov, (0, 0))
            arena.blit(self.font_lg.render("HỒ SƠ CỦA QUAN NỘI TÁN NGUYỄN KHOA ĐĂNG", True, GOLD), (78, 88))
            arena.blit(self.font_sm.render("Sự thật phơi bày: Đặng Hổ năm xưa từng tàn sát đoàn thuyền buôn vô tội.", True, WHITE), (86, 134))
            arena.blit(self.font_sm.render('"Ngươi giữ cái nghĩa cho một tên đồ tể, hay để anh em sống như con người?"', True, CYAN), (70, 164))
            choices = [
                ("1", "KẾT 1: HUYẾT THỆ GIANG HỒ", "Gạt tập hồ sơ, cứu Đặng Hổ, đốt soái hạm dong buồm ra biển Đông."),
                ("2", "KẾT 2: LẶNG SÓNG TAM GIANG", "Buông đao đổi lệnh ân xá cho Hai Ngạnh & anh em; tự do nhưng cô độc."),
            ]
            for idx, (num, ttl, desc) in enumerate(choices):
                y = 230 + idx * 145
                held = (self.hold_choice[0] == int(num))
                rect = pygame.Rect(65, y, ARENA_W - 130, 118)
                pygame.draw.rect(arena, (32, 22, 18), rect, border_radius=14)
                pygame.draw.rect(arena, CYAN if held else GOLD, rect, 3 if held else 1, border_radius=14)
                arena.blit(self.font_lg.render(f"[{num} NGÓN] {ttl}", True, GOLD), (88, y + 18))
                arena.blit(self.font_sm.render(desc, True, WHITE), (88, y + 62))
                if held:
                    pw = int((ARENA_W - 180) * min(1.0, self.hold_choice[1] / 0.9))
                    pygame.draw.rect(arena, CYAN, (88, y + 94, pw, 8), border_radius=4)
            arena.blit(self.font_md.render("Giơ 1 hoặc 2 ngón tay giữ 1 giây (hoặc bấm phím 1 / 2)", True, CYAN), (110, 560))
            return

        if self.mode in ("STAGE_CLEAR", "VICTORY", "GAMEOVER"):
            ov = pygame.Surface((ARENA_W, ARENA_H), pygame.SRCALPHA)
            ov.fill((10, 6, 4, 200))
            arena.blit(ov, (0, 0))
            if self.mode == "STAGE_CLEAR":
                twists = {
                    1: "Đặng Hổ chặn hậu bị bắt, ném lại lệnh bài: 'Tìm Tư Sương ở Phá Tam Giang!'",
                    2: "Nhặt được mũi tên khắc dấu THỦY TRIỀU — Thủy tặc Tam Giang đã nhúng tay!",
                    3: "Mật lệnh đóng ấn người đã chết nhưng nét chữ giống Đặng Hổ... Bến Đò Ma bốc cháy!",
                }
                ult_new = ULTIMATES[self.cur_ult_idx]["name"]
                t1 = self.font_xl.render(f"QUA CHƯƠNG {self.stage}!", True, GOLD)
                t2 = self.font_lg.render(f"Lĩnh ngộ Tuyệt Kỹ: {ult_new}", True, CYAN)
                t_tw = self.font_sm.render(twists.get(self.stage, ""), True, (245, 220, 180))
                t3 = self.font_md.render("Giơ 1 NGÓN TAY giữ 1 giây (hoặc bấm SPACE) để sang Chương tiếp!", True, WHITE)
                arena.blit(t_tw, (ARENA_W // 2 - t_tw.get_width() // 2, 178))
            elif self.mode == "VICTORY":
                if self.ending_choice == 1:
                    t1 = self.font_xl.render("KẾT 1: HUYẾT THỆ GIANG HỒ", True, ORANGE)
                    t2 = self.font_md.render("Trần Bách cứu Đặng Hổ giữa bão tố, dong buồm ra biển Đông không quay đầu.", True, WHITE)
                elif self.ending_choice == 2:
                    t1 = self.font_xl.render("KẾT 2: LẶNG SÓNG TAM GIANG", True, CYAN)
                    t2 = self.font_md.render("Hai Ngạnh & anh em được ân xá; Phá Tam Giang phẳng lặng sau nhiều năm.", True, WHITE)
                else:
                    t1 = self.font_xl.render("HOÀN THÀNH HUYẾT LỘ TAM GIANG!", True, GOLD)
                    t2 = self.font_lg.render(f"Tổng điểm: {self.score} — Đã mở khóa cả 3 Tuyệt Kỹ", True, CYAN)
                t3 = self.font_md.render(f"Điểm: {self.score}  |  Bấm R để về Menu chính", True, GOLD)
            else:
                t1 = self.font_xl.render("THẤT BẠI — ĐÃ HẾT TIM!", True, RED)
                t2 = self.font_lg.render(f"Điểm đạt được: {self.score}", True, WHITE)
                t3 = self.font_md.render("Bấm R để chơi lại từ đầu", True, CYAN)
            arena.blit(t1, (ARENA_W // 2 - t1.get_width() // 2, 230))
            arena.blit(t2, (ARENA_W // 2 - t2.get_width() // 2, 305))
            arena.blit(t3, (ARENA_W // 2 - t3.get_width() // 2, 375))

    def run(self):
        if not os.path.exists(MODEL_PATH):
            print("Khong thay model tai:", MODEL_PATH)
            return
        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("Khong mo duoc webcam!")
            return

        tracker = HandTracker(MODEL_PATH)
        clf = RuleGestureClassifier()
        clf_l, clf_r = RuleGestureClassifier(), RuleGestureClassifier()
        vote_buf = deque(maxlen=3)
        prev_t = time.time()

        try:
            while True:
                dt = min(self.clock.tick(30) / 1000.0, 0.08)
                now = time.time()

                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        return
                    if ev.type == pygame.KEYDOWN:
                        if ev.key in (pygame.K_q, pygame.K_ESCAPE):
                            return
                        if ev.key == pygame.K_m:
                            self.sound.toggle()
                        if ev.key == pygame.K_h:
                            self.show_help = not self.show_help
                        if ev.key == pygame.K_r:
                            self.show_help = False
                            self.mode = "MENU"
                            self.reset_story()
                        if ev.key == pygame.K_TAB and len(self.unlocked_ults) > 1:
                            idx = (self.unlocked_ults.index(self.cur_ult_idx) + 1) % len(self.unlocked_ults)
                            self.cur_ult_idx = self.unlocked_ults[idx]
                        elif self.mode == "INTRO" and ev.key in (pygame.K_SPACE, pygame.K_RETURN):
                            self.mode = "MENU"
                        elif self.mode == "CUTSCENE" and ev.key in (pygame.K_SPACE, pygame.K_RETURN):
                            self.advance_cutscene()
                        elif self.mode == "MENU":
                            if ev.key == pygame.K_1:
                                self.reset_story(False); self.start_cutscene(1, "STORY")
                            elif ev.key == pygame.K_2:
                                self.start_pvp()
                            elif ev.key == pygame.K_3:
                                self.reset_story(True); self.mode = "STORY"
                        elif self.mode == "CHOICE" and ev.key in (pygame.K_1, pygame.K_2):
                            self.ending_choice = 1 if ev.key == pygame.K_1 else 2
                            self.mode = "VICTORY"
                        elif self.mode == "STAGE_CLEAR" and ev.key == pygame.K_SPACE:
                            self.stage += 1; self.hearts = self.max_hearts; self.spawn_stage(); self.start_cutscene(self.stage, "STORY")
                        elif self.mode == "PVP" and ev.key == pygame.K_2:
                            self.start_pvp()

                ok, cam = cap.read()
                if not ok:
                    break
                cam = cv2.flip(cam, 1)
                hands = tracker.process(cam)
                draw_skeleton_on_cam(cam, hands, pvp_mode=(self.mode == "PVP"))
                pred = clf.predict(hands)

                self.sound.play_bgm(GUILD_THEME, .33 if self.mode in ("STORY", "PVP") else .42)

                if self.mode == "INTRO":
                    self.intro_t += dt
                    if self.intro_t >= 6.0:
                        self.mode = "MENU"
                elif self.mode == "CUTSCENE":
                    self.cutscene_cd = max(0.0, self.cutscene_cd - dt)
                    if self.check_finger_hold(pred["fingers"], dt, 1) == 1:
                        self.advance_cutscene()
                elif self.mode == "MENU":
                    pick = self.check_finger_hold(pred["fingers"], dt, 3)
                    if pick == 1:
                        self.reset_story(False); self.start_cutscene(1, "STORY")
                    elif pick == 2:
                        self.start_pvp()
                    elif pick == 3:
                        self.reset_story(True); self.mode = "STORY"
                elif self.mode == "CHOICE":
                    pick = self.check_finger_hold(pred["fingers"], dt, 2)
                    if pick in (1, 2):
                        self.ending_choice = pick
                        self.mode = "VICTORY"
                elif self.mode == "STAGE_CLEAR":
                    if self.check_finger_hold(pred["fingers"], dt, 1) == 1:
                        self.stage += 1; self.hearts = self.max_hearts; self.spawn_stage(); self.start_cutscene(self.stage, "STORY")
                elif self.mode == "STORY" and not self.show_help:
                    vote_buf.append(pred["action"])
                    if (len(vote_buf) >= 2 and vote_buf[-1] == vote_buf[-2]) or pred["action"] in ("Truc Quyen", "Song Chuong"):
                        self.handle_story_action(pred, now)
                    self.update_story(dt)
                elif self.mode == "PVP" and not self.show_help:
                    self.update_pvp(dt, hands, clf_l, clf_r, now)

                # Ve san dau + panel webcam
                arena = pygame.Surface((ARENA_W, ARENA_H))
                self.draw_arena(arena, pred, now)
                ox = random.randint(-7, 7) if self.shake > 0 else 0
                oy = random.randint(-7, 7) if self.shake > 0 else 0
                self.screen.fill((14, 10, 8))
                self.screen.blit(arena, (ox, oy))

                cam_surf = cv_to_pygame(cam, (WIN_W - ARENA_W, 375))
                self.screen.blit(cam_surf, (ARENA_W, 0))
                if pred["side"] is None:
                    warn = self.font_md.render("Đưa tay vào trước camera (40-70cm)!", True, GOLD)
                    pygame.draw.rect(self.screen, (20, 12, 10), (ARENA_W + 45, 326, warn.get_width() + 20, 34), border_radius=8)
                    self.screen.blit(warn, (ARENA_W + 55, 330))

                # Bang huong dan ben phai
                rx = ARENA_W + 18
                pygame.draw.rect(self.screen, (20, 15, 12), (ARENA_W, 375, WIN_W - ARENA_W, WIN_H - 375))
                self.screen.blit(self.font_lg.render(f"Chiêu: {pred['action']}", True, CYAN), (rx, 388))
                self.screen.blit(self.font_sm.render(f"Độ chuẩn: {pred['quality']}%   |   Số ngón: {pred['fingers']}", True, GOLD), (rx, 424))

                guide = [
                    "1 ngón trỏ       → Nhất Dương Chỉ (bắn tia)",
                    "2 ngón (chữ V)   → Kiếm Quyết & GẠT KIẾM",
                    "3 ngón           → Tụ Khí (hồi Nội Lực)",
                    "Nắm đấm + lắc    → Trực Quyền (PHÁ GIÁP)",
                    "5 ngón + vung    → Song Chưởng (đẩy lùi)",
                    "5 ngón giữ yên   → Hộ Thể & BẬT NGƯỢC TÊN",
                    f"H: Hướng dẫn | M: Tiếng ({'BẬT' if self.sound.enabled else 'TẮT'}) | R: Menu | Q: Thoát",
                ]
                for i, line_txt in enumerate(guide):
                    col = (170, 160, 145) if i == len(guide) - 1 else WHITE
                    self.screen.blit(self.font_sm.render(line_txt, True, col), (rx, 464 + i * 32))

                pygame.display.flip()
        finally:
            tracker.close()
            cap.release()
            pygame.quit()


if __name__ == "__main__":
    GameApp().run()
