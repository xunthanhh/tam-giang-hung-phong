"""
Hieu ung hinh anh (VFX) & ve 4 Map Nhat Ban / A Dong (uu tien nap asset PNG trong assets/, fallback ve vector).
"""
import math
import os
import random

import pygame

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ASSETS_DIR = os.path.join(_ROOT, "assets")
_BG_CACHE: dict[int, pygame.Surface | None] = {}
_SPRITE_CACHE: dict[tuple[str, bool], pygame.Surface | None] = {}


def _load_image(rel_path: str) -> pygame.Surface | None:
    full = os.path.join(_ASSETS_DIR, rel_path)
    if not os.path.exists(full):
        return None
    img = pygame.image.load(full)
    if pygame.display.get_surface() is not None:
        return img.convert_alpha()
    return img


def get_bg_surface(stage: int) -> pygame.Surface | None:
    if stage not in _BG_CACHE:
        _BG_CACHE[stage] = _load_image(os.path.join("bg", f"map_{stage}.png"))
    return _BG_CACHE[stage]


def get_sprite_surface(name: str, flip_x: bool = False) -> pygame.Surface | None:
    key = (name, flip_x)
    if key not in _SPRITE_CACHE:
        base = _load_image(os.path.join("sprites", f"{name}.png"))
        if base is None:
            _SPRITE_CACHE[key] = None
        else:
            _SPRITE_CACHE[key] = pygame.transform.flip(base, True, False) if flip_x else base
    return _SPRITE_CACHE[key]

GOLD = (232, 177, 74)
CYAN = (79, 209, 255)
RED = (220, 70, 70)
GREEN = (95, 211, 141)
ORANGE = (255, 154, 60)
WHITE = (245, 240, 230)
SAKURA = (255, 175, 200)


class Particle:
    def __init__(self, x, y, vx, vy, color, life=0.5, size=5):
        self.x, self.y = float(x), float(y)
        self.vx, self.vy = vx, vy
        self.color = color
        self.life = life
        self.max_life = life
        self.size = size

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        r = max(1, int(self.size * (self.life / self.max_life)))
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), r)


class Shockwave:
    def __init__(self, x, y, color, max_r=95):
        self.x, self.y = int(x), int(y)
        self.color = color
        self.r = 12.0
        self.max_r = max_r

    def update(self, dt):
        self.r += 340 * dt
        return self.r < self.max_r

    def draw(self, surf):
        w = max(1, int(5 * (1 - self.r / self.max_r)))
        pygame.draw.circle(surf, self.color, (self.x, self.y), int(self.r), w)


class FloatingText:
    def __init__(self, x, y, text, color=WHITE, size=24):
        self.x, self.y = float(x), float(y)
        self.text = text
        self.color = color
        self.size = size
        self.life = 0.9

    def update(self, dt):
        self.y -= 44 * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surf, font):
        shadow = font.render(self.text, True, (0, 0, 0))
        fg = font.render(self.text, True, self.color)
        surf.blit(shadow, (int(self.x) + 2, int(self.y) + 2))
        surf.blit(fg, (int(self.x), int(self.y)))


class Projectile:
    def __init__(self, x, y, vx, vy, dmg, color, kind="beam", from_enemy=False):
        self.x, self.y = float(x), float(y)
        self.vx, self.vy = vx, vy
        self.dmg = dmg
        self.color = color
        self.kind = kind
        self.from_enemy = from_enemy
        self.alive = True
        self.life = 2.2

    def update(self, dt, arena_w):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        if self.x > arena_w + 80 or self.x < -80 or self.life <= 0:
            self.alive = False

    def draw(self, surf, t_now):
        ix, iy = int(self.x), int(self.y)
        d = 1 if self.vx >= 0 else -1
        if self.kind == "arrow":
            pygame.draw.line(surf, (255, 110, 90), (ix - 24 * d, iy), (ix + 18 * d, iy), 4)
            pygame.draw.line(surf, WHITE, (ix - 18 * d, iy), (ix + 14 * d, iy), 2)
            tip = [(ix + 24 * d, iy), (ix + 12 * d, iy - 6), (ix + 12 * d, iy + 6)]
            pygame.draw.polygon(surf, GOLD, tip)
            pygame.draw.line(surf, WHITE, (ix - 24 * d, iy - 5), (ix - 17 * d, iy), 2)
            pygame.draw.line(surf, WHITE, (ix - 24 * d, iy + 5), (ix - 17 * d, iy), 2)
        elif self.kind == "beam":
            for k in range(3):
                alpha_r = max(2, 8 - k * 2)
                pygame.draw.line(surf, self.color, (ix - (42 - k * 8) * d, iy), (ix + 18 * d, iy), alpha_r)
            pygame.draw.line(surf, WHITE, (ix - 22 * d, iy), (ix + 18 * d, iy), 3)
            pygame.draw.circle(surf, self.color, (ix + 18 * d, iy), 11, 2)
            pygame.draw.circle(surf, WHITE, (ix + 18 * d, iy), 6)
        elif self.kind == "sword":
            for t_i in range(1, 4):
                tx = ix - t_i * 14 * d
                pygame.draw.line(surf, self.color, (tx - 10 * d, iy), (tx + 10 * d, iy), max(1, 4 - t_i))
            pts = [(ix + 28 * d, iy), (ix - 14 * d, iy - 8), (ix - 6 * d, iy), (ix - 14 * d, iy + 8)]
            pygame.draw.polygon(surf, self.color, pts)
            pygame.draw.polygon(surf, WHITE, pts, 2)
        elif self.kind == "wave":
            rect = pygame.Rect(ix - 22, iy - 62, 44, 124)
            start_a, end_a = (-1.25, 1.25) if d > 0 else (math.pi - 1.25, math.pi + 1.25)
            pygame.draw.arc(surf, self.color, rect.inflate(8, 10), start_a, end_a, 9)
            pygame.draw.arc(surf, self.color, rect, start_a, end_a, 6)
            pygame.draw.arc(surf, WHITE, rect.inflate(-10, -14), start_a, end_a, 3)
        elif self.kind == "dragon":
            for k in range(7):
                ox = ix - k * 22 * d
                oy = iy + int(16 * math.sin(t_now * 14 + k))
                pygame.draw.circle(surf, GOLD, (ox, oy), max(8, 28 - k * 3))
                if k % 2 == 0:
                    pygame.draw.circle(surf, ORANGE, (ox, oy), max(4, 16 - k * 2))
            pygame.draw.circle(surf, WHITE, (ix + 14 * d, iy), 22)
        else:  # "fist" — quyen kinh khi boc lua
            for t_i in range(1, 4):
                tx = ix - t_i * 15 * d
                pygame.draw.circle(surf, ORANGE, (tx, iy), max(5, 16 - t_i * 3), 2)
            pygame.draw.circle(surf, self.color, (ix, iy), 19)
            pygame.draw.circle(surf, (255, 225, 130), (ix + 4 * d, iy), 13)
            pygame.draw.circle(surf, WHITE, (ix + 6 * d, iy), 7)
            rect = pygame.Rect(ix - 14, iy - 26, 28, 52)
            start_a, end_a = (-1.1, 1.1) if d > 0 else (math.pi - 1.1, math.pi + 1.1)
            pygame.draw.arc(surf, WHITE, rect, start_a, end_a, 3)


def _draw_gradient_sky(surf, w, top_col, bot_col, horizon=420):
    band = 12
    for y in range(0, horizon, band):
        t = y / horizon
        c = tuple(int(top_col[i] * (1 - t) + bot_col[i] * t) for i in range(3))
        pygame.draw.rect(surf, c, (0, y, w, band))


def _draw_torii(surf, x, base_y):
    """Ve cong den Torii Nhat Ban."""
    red = (185, 42, 38)
    dark = (110, 22, 20)
    pygame.draw.rect(surf, red, (x - 52, base_y - 160, 14, 160))
    pygame.draw.rect(surf, red, (x + 38, base_y - 160, 14, 160))
    pygame.draw.rect(surf, red, (x - 76, base_y - 166, 152, 14), border_radius=4)
    pygame.draw.rect(surf, dark, (x - 82, base_y - 174, 164, 10), border_radius=4)
    pygame.draw.rect(surf, red, (x - 60, base_y - 128, 120, 10))
    pygame.draw.rect(surf, GOLD, (x - 8, base_y - 156, 16, 28))


def _draw_sakura_tree(surf, x, base_y, sway):
    pygame.draw.line(surf, (68, 44, 34), (x, base_y), (x + 12, base_y - 120), 14)
    pygame.draw.line(surf, (68, 44, 34), (x + 8, base_y - 80), (x - 36, base_y - 140), 8)
    pygame.draw.line(surf, (68, 44, 34), (x + 10, base_y - 95), (x + 48, base_y - 145), 8)
    for ox, oy, r, c in [
        (-36, -150, 44, (235, 130, 165)), (15, -172, 52, (245, 150, 180)),
        (52, -148, 40, (230, 125, 160)), (-6, -145, 38, (255, 180, 205)),
    ]:
        pygame.draw.circle(surf, c, (x + ox + sway // 2, base_y + oy), r)


def draw_wuxia_bg(surf, w, h, stage, t_now, scroll_x=0.0):
    """Ve 4 Map Nhat Ban / A Dong: 1=Den Hoa Dao, 2=Rung Truc, 3=Nui Tuyet, 4=Vo Dai Trang Do."""
    bg = get_bg_surface(stage)
    if bg is not None:
        bw, bh = bg.get_size()
        if bh != h:
            bg = pygame.transform.smoothscale(bg, (int(bw * h / bh), h))
            bw = bg.get_width()
        max_pan = max(0, bw - w)
        pan = int(max_pan * 0.5 * (1.0 - math.cos(scroll_x * 0.004))) if max_pan > 0 else 0
        surf.blit(bg, (0, 0), area=pygame.Rect(pan, 0, min(w, bw), h))
        return

    palettes = {
        1: ((48, 36, 68), (185, 110, 130), (54, 46, 38)),   # Hoang hon Hoa Dao
        2: ((20, 42, 36), (52, 92, 70), (36, 44, 30)),      # Rung Truc Suong Mu
        3: ((28, 44, 72), (110, 145, 180), (205, 215, 228)),# Dinh Nui Tuyet
        4: ((18, 12, 28), (64, 22, 36), (48, 32, 26)),      # Vo Dai Trang Do
    }
    sky_top, sky_bot, ground = palettes.get(stage, palettes[1])
    _draw_gradient_sky(surf, w, sky_top, sky_bot, 420)

    # Mat troi / Trang
    if stage == 4:
        # Trang do khong lo + ho nuoc phan chieu
        pygame.draw.circle(surf, (215, 58, 52), (w // 2 + 80, 155), 88)
        pygame.draw.circle(surf, (235, 95, 75), (w // 2 + 80, 155), 74)
    elif stage == 1:
        pygame.draw.circle(surf, (255, 210, 160), (w - 150, 120), 46)
    else:
        pygame.draw.circle(surf, (240, 244, 250), (w - 150, 115), 42)

    # May troi
    for i in range(4):
        cx = int(((i * 250 - scroll_x * 0.1 - t_now * 12) % (w + 220)) - 110)
        cy = 72 + (i % 2) * 44
        c_col = (sky_bot[0] + 16, sky_bot[1] + 16, min(255, sky_bot[2] + 20))
        pygame.draw.ellipse(surf, c_col, (cx, cy, 135, 30))

    # Nui Phu Si / Nui xa cuon parallax
    m_off = int(scroll_x * 0.25) % 440
    m_col = (68, 52, 74) if stage == 1 else ((32, 62, 46) if stage == 2 else ((70, 90, 120) if stage == 3 else (36, 20, 34)))
    for k in range(-1, 4):
        mx = k * 440 - m_off
        pygame.draw.polygon(surf, m_col, [(mx, 420), (mx + 190, 185), (mx + 410, 420)])
        if stage == 3:
            # Dinh nui phu tuyet trang
            pygame.draw.polygon(surf, (240, 245, 252), [(mx + 135, 253), (mx + 190, 185), (mx + 250, 253), (mx + 215, 238), (mx + 185, 252), (mx + 160, 236)])

    # Tien canh theo tung Map
    sway = int(4 * math.sin(t_now * 1.6))
    b_off = int(scroll_x * 0.65) % 240
    for k in range(-1, 5):
        bx = k * 240 - b_off + 60
        if stage == 1:
            if k % 2 == 0:
                _draw_torii(surf, bx + 40, 420)
            else:
                _draw_sakura_tree(surf, bx + 30, 420, sway)
        elif stage == 2:
            for dx in (0, 42, 95):
                pygame.draw.line(surf, (38, 76, 42), (bx + dx, 420), (bx + dx + sway, 40), 10)
                for ky in range(90, 410, 68):
                    pygame.draw.line(surf, (22, 46, 25), (bx + dx - 6, ky), (bx + dx + 6, ky), 2)
        elif stage == 3:
            # Cay thong tuyet & den da co
            pygame.draw.polygon(surf, (44, 68, 62), [(bx, 310), (bx - 36, 420), (bx + 36, 420)])
            pygame.draw.polygon(surf, (238, 244, 252), [(bx, 310), (bx - 16, 360), (bx + 16, 360)])
        else:
            # Cot vo dai & long den do lung linh
            pygame.draw.line(surf, (95, 62, 42), (bx, 420), (bx, 115), 7)
            pygame.draw.polygon(surf, (175, 36, 36), [(bx + 4, 122), (bx + 54 + sway, 140), (bx + 4, 174)])
            pygame.draw.circle(surf, (235, 70, 45), (bx + 26, 200 + sway // 2), 15)
            pygame.draw.circle(surf, GOLD, (bx + 26, 200 + sway // 2), 15, 2)

    # Mat dat & da cuoi / san go
    pygame.draw.rect(surf, ground, (0, 420, w, h - 420))
    pygame.draw.line(surf, GOLD if stage == 4 else (120, 105, 85), (0, 420), (w, 420), 3)
    g_off = int(scroll_x * 1.0) % 160
    for k in range(-1, 7):
        gx = k * 160 - g_off + 20
        if stage == 4:
            pygame.draw.line(surf, (70, 48, 36), (gx, 420), (gx - 35, h), 2)
        elif stage == 3:
            pygame.draw.ellipse(surf, (235, 242, 250), (gx, 444 + (k % 2) * 18, 42, 12))
        else:
            pygame.draw.ellipse(surf, (ground[0] + 16, ground[1] + 14, ground[2] + 12), (gx, 444 + (k % 2) * 18, 36, 12))


def draw_hero(surf, x, y, color, facing=1, anim=0.0, blocking=False, parry_mode=False, t_now=0.0, walking=False):
    bob = int(5 * abs(math.sin(t_now * 10))) if walking else int(2 * math.sin(t_now * 4))
    lean = 8 * facing if walking else 0
    hx = int(x + (18 * facing if anim > 0 else 0))
    hy = int(y - bob)

    spr = get_sprite_surface("hero", flip_x=(facing < 0))
    if spr is not None:
        sw, sh = spr.get_size()
        foot_y = int(y + 58)
        # Bong do tren mat dat
        sh_surf = pygame.Surface((int(sw * 0.65), 18), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_surf, (0, 0, 0, 95), (0, 0, int(sw * 0.65), 18))
        surf.blit(sh_surf, (hx - int(sw * 0.32), foot_y - 9))

        draw_spr = spr
        # Trong che do PVP, to mau ao cam nhat cho P2
        if color == ORANGE:
            draw_spr = spr.copy()
            draw_spr.fill((255, 195, 130, 255), special_flags=pygame.BLEND_RGBA_MULT)

        if anim > 0.08:
            ghost = draw_spr.copy()
            ghost.set_alpha(95)
            surf.blit(ghost, (hx - 24 * facing - sw // 2, foot_y - sh - bob))

        surf.blit(draw_spr, (hx + lean // 2 - sw // 2, foot_y - sh - bob))

        if blocking:
            r = pygame.Rect(hx + 22 * facing - 36, foot_y - sh // 2 - 64, 72, 128)
            arc_s, arc_e = (-1.3, 1.3) if facing > 0 else (math.pi - 1.3, math.pi + 1.3)
            pygame.draw.arc(surf, CYAN, r, arc_s, arc_e, 5)
        if parry_mode:
            pygame.draw.circle(surf, GOLD, (hx + 34 * facing, foot_y - sh // 2 - 12), 26, 3)
        return

    if anim > 0.08:
        ghost = [(hx - 18 * facing, hy - 32), (hx - 42 * facing, hy + 42), (hx + 8 * facing, hy + 42)]
        pygame.draw.polygon(surf, (color[0] // 2, color[1] // 2, color[2] // 2), ghost)

    robe = [(hx + lean, hy - 34), (hx - 26, hy + 42), (hx + 26, hy + 42)]
    pygame.draw.polygon(surf, color, robe)
    pygame.draw.polygon(surf, WHITE, robe, 2)
    pygame.draw.circle(surf, (240, 220, 195), (hx + lean, hy - 50), 14)
    hat = [(hx + lean, hy - 74), (hx + lean - 28, hy - 54), (hx + lean + 28, hy - 54)]
    pygame.draw.polygon(surf, (140, 105, 65), hat)
    pygame.draw.polygon(surf, GOLD, hat, 2)
    arm_x = hx + lean + (46 if anim > 0 else 22) * facing
    pygame.draw.line(surf, color, (hx + lean, hy - 18), (arm_x, hy - 18), 6)
    if blocking:
        r = pygame.Rect(hx + 14 * facing - 36, hy - 68, 72, 128)
        arc_s, arc_e = (-1.3, 1.3) if facing > 0 else (math.pi - 1.3, math.pi + 1.3)
        pygame.draw.arc(surf, CYAN, r, arc_s, arc_e, 5)
    if parry_mode:
        pygame.draw.circle(surf, GOLD, (hx + 24 * facing, hy - 18), 26, 3)


def draw_heart(surf, x, y, filled=True):
    col = RED if filled else (60, 45, 45)
    pygame.draw.circle(surf, col, (x - 5, y), 6)
    pygame.draw.circle(surf, col, (x + 5, y), 6)
    pygame.draw.polygon(surf, col, [(x - 11, y + 2), (x + 11, y + 2), (x, y + 13)])
