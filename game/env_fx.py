"""
HE THONG HIEU UNG MOI TRUONG DONG (Environment FX) cho 4 Map.

Muc tieu: bien anh nen tinh (anh AI) thanh khung canh "song":
  - Cay / truc dung dua theo gio (warp tung dai ngang cua anh nen, manh dan len ngon)
  - Gio giat (gust) theo chu ky: hat bay nhanh hon, cay nghieng nhieu hon, bao tuyet
  - Hat 3 lop chieu sau (xa / giua / gan - lop gan bay TRUOC nhan vat, to & mo nhoe)
  - Tia nang (god rays) lung linh, bui sang bay trong nang
  - Suong mu nhieu lop troi ngang (texture noise lien mach)
  - Den long / mat troi / mat trang phat sang nhap nhay
  - Chim bay, doi bay, dom dom, tan lua bay len, set do, cuc quang (aurora), long lanh tuyet
  - Mau sac dien anh (color grade) + vignette rieng tung map
Toan bo texture duoc tao san luc doi map (nap 1 lan) de giu FPS cao.
"""
import math
import os
import random

import cv2
import numpy as np
import pygame

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_BG_DIR = os.path.join(_ROOT, "assets", "bg")

# Toa do trong anh nen 1280x720 (theo 4 chuong Huyet Lo Tam Giang)
MAP_CFG = {
    1: {  # Dem Phuc Kich Truong Nha Ho (rung chay & suong mu)
        "ground_y": 485,
        "sun": (820, 320), "sun_col": (255, 115, 35), "sun_r": 290,
        "lanterns": [], "lantern_col": (255, 130, 40),
        "sway": [(0, 80, 240, 480), (1040, 20, 1280, 480)], "sway_amp": 3.0,
        "tint": (255, 224, 204), "vig": (35, 10, 5), "grade_alpha": 16,
        "actor_tint": (255, 224, 204),
        "fog": [((165, 175, 195), 390, 140, 18, 0.35, 70), ((210, 150, 110), 470, 110, 28, 0.3, 55)],
        "wind": -45.0,
    },
    2: {  # Tro Tan Truong Nha Ho (khoi am i & tram gac)
        "ground_y": 485,
        "lanterns": [(255, 465), (440, 465)], "lantern_col": (255, 110, 30),
        "sway": [(0, 0, 180, 460), (1120, 0, 1280, 460)], "sway_amp": 1.8,
        "tint": (225, 225, 228), "vig": (18, 16, 16), "grade_alpha": 20,
        "actor_tint": (222, 224, 228),
        "fog": [((165, 170, 178), 340, 180, -12, 0.5, 85), ((190, 188, 185), 475, 130, 16, 0.45, 75)],
        "wind": -28.0,
    },
    3: {  # Ben Do Ma - Pha Tam Giang (trang do, den long, suong dam pha)
        "ground_y": 495,
        "moon": (348, 128), "moon_r": 76,
        "lanterns": [(525, 285), (625, 268), (955, 258), (1045, 275), (1170, 282)],
        "lantern_col": (255, 155, 55),
        "sway": [(1080, 250, 1280, 490)], "sway_amp": 2.4,
        "tint": (218, 222, 240), "vig": (12, 8, 22), "grade_alpha": 18,
        "actor_tint": (218, 222, 238),
        "fog": [((135, 155, 185), 390, 130, -10, 0.45, 85)],
        "wind": -20.0,
    },
    4: {  # Song Du Tam Giang - Boong soai ham trong bao to
        "ground_y": 495,
        "lanterns": [(675, 322), (1088, 336)], "lantern_col": (255, 170, 65),
        "sway": [], "sway_amp": 0.0,
        "tint": (205, 220, 245), "vig": (8, 12, 26), "grade_alpha": 22,
        "actor_tint": (208, 222, 245),
        "fog": [((165, 185, 210), 430, 130, -55, 0.4, 75)],
        "rain": True,
        "wind": -95.0,
    },
    5: {  # Shaded martial school courtyard
        "ground_y": 500,
        "sun": (240, 90), "sun_col": (220, 232, 223), "sun_r": 120,
        "lanterns": [], "lantern_col": (220, 202, 164),
        "sway": [(0, 0, 180, 240)], "sway_amp": 1.5,
        "tint": (226, 237, 232), "vig": (20, 31, 29), "grade_alpha": 7,
        "actor_tint": (250, 248, 241),
        "fog": [], "wind": -20.0,
    },
    6: {  # Lang Chai Ven Pha Tam Giang - Binh minh binh yen
        "ground_y": 510,
        "sun": (640, 235), "sun_col": (255, 195, 140), "sun_r": 250,
        "lanterns": [], "lantern_col": (0, 0, 0),
        "sway": [(1080, 160, 1280, 460)], "sway_amp": 2.2,
        "tint": (255, 238, 226), "vig": (30, 16, 18), "grade_alpha": 14,
        "actor_tint": (255, 235, 222),
        "fog": [((245, 225, 215), 340, 110, 10, 0.4, 60)],
        "wind": -16.0,
    },
    7: {  # Dinh Phu Quan Noi Tan Thuan Hoa (Hue)
        "ground_y": 495,
        "lanterns": [(134, 210), (294, 210), (496, 210), (792, 210), (998, 210), (1162, 210)],
        "lantern_col": (255, 175, 75),
        "sway": [], "sway_amp": 0.0,
        "tint": (245, 225, 200), "vig": (24, 14, 8), "grade_alpha": 20,
        "actor_tint": (245, 222, 195),
        "fog": [],
        "wind": -6.0,
    },
    8: {  # Khoang Thuyen Thuoc Sung (dem bao ben ngoai)
        "ground_y": 495,
        "lanterns": [(675, 322), (1088, 336)], "lantern_col": (255, 160, 55),
        "sway": [], "sway_amp": 0.0,
        "tint": (215, 220, 238), "vig": (10, 12, 22), "grade_alpha": 22,
        "actor_tint": (212, 220, 236),
        "fog": [((160, 180, 205), 440, 120, -40, 0.4, 70)],
        "rain": True,
        "wind": -75.0,
    },
    9: {
        "ground_y": 552, "wind": -18., "sway": [], "sway_amp": 0.,
        "tint": (232,225,207), "vig": (27,26,23), "grade_alpha": 8,
        "actor_tint": (241,234,215), "fog": [],
    },
    10: {
        "ground_y": 552, "wind": -16., "sway": [], "sway_amp": 0.,
        "tint": (218,225,217), "vig": (22,27,25), "grade_alpha": 8,
        "actor_tint": (224,232,224), "fog": [],
    },
    11: {
        "ground_y": 525, "wind": -12., "sway": [], "sway_amp": 0.,
        "tint": (221,217,212), "vig": (25,27,35), "grade_alpha": 9,
        "actor_tint": (232,224,220), "fog": [],
    },
}


# =============================================================================
# Tien ich tao texture
# =============================================================================
def _np_to_surface_rgb(arr):
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    surface = pygame.image.frombuffer(np.ascontiguousarray(arr).tobytes(), (arr.shape[1], arr.shape[0]), "RGB")
    return surface.convert() if pygame.display.get_surface() else surface


def _np_to_surface_rgba(rgb, alpha):
    rgba = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha, 0, 255)]).astype(np.uint8)
    surf = pygame.image.frombuffer(np.ascontiguousarray(rgba).tobytes(), (rgba.shape[1], rgba.shape[0]), "RGBA")
    return surf.convert_alpha() if pygame.display.get_surface() else surf.copy()


_GLOW_CACHE = {}


def glow(radius, color, power=2.2, level=1.0):
    """Hinh tron phat sang (RGB) de blit voi BLEND_RGB_ADD."""
    key = (int(radius), tuple(color), power, round(level, 2))
    if key not in _GLOW_CACHE:
        r = max(2, int(radius))
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        d = np.sqrt(xx ** 2 + yy ** 2) / r
        a = np.clip(1.0 - d, 0, 1) ** power * level
        rgb = a[..., None] * np.array(color, np.float32)[None, None, :]
        _GLOW_CACHE[key] = _np_to_surface_rgb(rgb)
    return _GLOW_CACHE[key]


def soft_dot(radius, color, alpha=255, hard=0.35):
    """Cham tron mem co alpha (bong tuyet, bui)."""
    key = ("dot", radius, tuple(color), alpha, hard)
    if key not in _GLOW_CACHE:
        r = max(1, int(math.ceil(radius)))
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
        d = np.sqrt(xx ** 2 + yy ** 2) / max(radius, 0.5)
        a = np.clip((1.0 - d) / max(1e-3, 1.0 - hard), 0, 1) ** 1.2 * alpha
        rgb = np.ones((2 * r + 1, 2 * r + 1, 3), np.float32) * np.array(color, np.float32)
        _GLOW_CACHE[key] = _np_to_surface_rgba(rgb, a)
    return _GLOW_CACHE[key]


def _tileable_noise(w, h, cells_x, cells_y, rng, octaves=3):
    acc = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cx, cy = cells_x * (2 ** o), max(2, cells_y * (2 ** o))
        base = rng.random((cy, cx)).astype(np.float32)
        pad = np.concatenate([base, base[:, :3]], axis=1)
        big = cv2.resize(pad, (int(w * (cx + 3) / cx), h), interpolation=cv2.INTER_CUBIC)
        acc += big[:, :w] * amp
        tot += amp
        amp *= 0.5
    acc /= tot
    return (acc - acc.min()) / (acc.max() - acc.min() + 1e-6)


def make_fog(width, height, color, density, max_alpha, seed):
    rng = np.random.default_rng(seed)
    n = _tileable_noise(width, height, 7, 3, rng)
    n = np.clip((n - (1.0 - density)) / max(density, 1e-3), 0, 1)
    n = n * n * (3 - 2 * n)
    yy = np.linspace(0, 1, height, dtype=np.float32)[:, None]
    vert = np.maximum(0.0, np.sin(np.pi * yy)) ** 1.2  # mo 2 mep tren/duoi
    alpha = n * vert * max_alpha
    rgb = np.ones((height, width, 3), np.float32) * np.array(color, np.float32)
    return _np_to_surface_rgba(rgb, alpha)


def make_cloud(w, h, color, alpha_max, seed):
    rng = np.random.default_rng(seed)
    n = _tileable_noise(w, h, 5, 3, rng)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ell = 1.0 - (((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    a = np.clip(ell * 1.4, 0, 1) * np.clip(n * 1.6 - 0.3, 0, 1) * alpha_max
    a = cv2.GaussianBlur(a, (0, 0), 3)
    rgb = np.ones((h, w, 3), np.float32) * np.array(color, np.float32)
    return _np_to_surface_rgba(rgb, a)


def make_rays(size, origin, angles_deg, count, length, color, strength, seed):
    """Tao lop tia nang (RGB additive). Tra ve list cac muc sang (de nhap nhay re)."""
    W, H = size
    rng = np.random.default_rng(seed)
    acc = np.zeros((H, W), np.float32)
    ox, oy = origin
    a0, a1 = angles_deg
    for _ in range(count):
        ang = math.radians(rng.uniform(a0, a1))
        width = math.radians(rng.uniform(1.2, 3.8))
        inten = rng.uniform(0.35, 1.0)
        p1 = (ox + math.cos(ang - width) * length, oy + math.sin(ang - width) * length)
        p2 = (ox + math.cos(ang + width) * length, oy + math.sin(ang + width) * length)
        layer = np.zeros_like(acc)
        cv2.fillPoly(layer, [np.array([(ox, oy), p1, p2], np.int32)], inten)
        acc += layer
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    dist = np.sqrt((xx - ox) ** 2 + (yy - oy) ** 2) / length
    acc *= np.clip(1.0 - dist, 0, 1) ** 1.3
    acc = cv2.GaussianBlur(acc, (0, 0), 9)
    acc = acc / (acc.max() + 1e-6)
    levels = []
    for lv in np.linspace(0.25, 1.0, 6):
        rgb = acc[..., None] * np.array(color, np.float32)[None, None, :] * (strength / 255.0) * lv
        levels.append(_np_to_surface_rgb(rgb))
    return levels


def make_overlay(w, h, tint, tint_alpha, vig_col, strength=0.85):
    """Vignette + loc mau gop thanh 1 lop (1 lan blit / khung)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.sqrt(((xx - w / 2) / (w * 0.62)) ** 2 + ((yy - h * 0.45) / (h * 0.72)) ** 2)
    v = np.clip((d - 0.55) / 0.6, 0, 1) ** 1.6 * 255 * strength
    tint_a = np.full_like(v, tint_alpha)
    alpha = np.maximum(v, tint_a)
    wv = (v / np.maximum(alpha, 1e-3))[..., None]
    rgb = wv * np.array(vig_col, np.float32) + (1 - wv) * np.array(tint, np.float32)
    return _np_to_surface_rgba(rgb, alpha)


def _shape_frames(kind, size, color, blur=0):
    """Khung hinh hat co hinh dang (canh hoa / la truc) o 12 goc xoay x 4 muc lat 3D."""
    S = 4  # ve to roi thu nho cho min (anti-alias)
    w, h = (int(size * 1.0), int(size * 0.75)) if kind == "petal" else (int(size * 1.9), int(size * 0.5))
    base = pygame.Surface((w * S, h * S), pygame.SRCALPHA)
    c = color
    dark = tuple(max(0, int(v * 0.72)) for v in c)
    if kind == "petal":
        W, Hh = w * S, h * S
        pts = [(0.05 * W, 0.5 * Hh), (0.35 * W, 0.05 * Hh), (0.8 * W, 0.12 * Hh), (W * 0.98, 0.32 * Hh),
               (0.86 * W, 0.5 * Hh), (W * 0.98, 0.68 * Hh), (0.8 * W, 0.88 * Hh), (0.35 * W, 0.95 * Hh)]
        pygame.draw.polygon(base, c, pts)
        pygame.draw.line(base, dark, (0.08 * W, 0.5 * Hh), (0.6 * W, 0.5 * Hh), max(1, S // 2))
    else:
        W, Hh = w * S, h * S
        pts = [(0, 0.5 * Hh), (0.25 * W, 0.12 * Hh), (0.7 * W, 0.2 * Hh), (W, 0.5 * Hh), (0.7 * W, 0.8 * Hh),
               (0.25 * W, 0.88 * Hh)]
        pygame.draw.polygon(base, c, pts)
        pygame.draw.line(base, dark, (0.02 * W, 0.5 * Hh), (0.95 * W, 0.5 * Hh), max(1, S // 2))
    small = pygame.transform.smoothscale(base, (max(2, w), max(2, h)))
    if blur:
        k = max(2, int(w / blur))
        small = pygame.transform.smoothscale(pygame.transform.smoothscale(small, (k, max(2, int(k * h / w)))),
                                             (w, h))
    frames = []
    for flip in (1.0, 0.72, 0.45, 0.18):
        fw = max(1, int(w * flip))
        fl = pygame.transform.smoothscale(small, (fw, h))
        row = [pygame.transform.rotate(fl, a) for a in range(0, 360, 30)]
        frames.append(row)
    return frames


# =============================================================================
# Hat (particles)
# =============================================================================
class P:
    __slots__ = ("x", "y", "z", "vx", "vy", "rot", "vr", "ph", "life", "max_life", "kind", "s", "settled")

    def __init__(self, **kw):
        self.settled = 0.0
        for k, v in kw.items():
            setattr(self, k, v)


class EnvironmentFX:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.stage = None
        self.quality = 2  # 2 = cao, 1 = thap
        self.bg = None
        self.pan = 0
        self.prev_pan = 0
        self.t = 0.0
        self.last_t = None
        self.wind = 0.0
        self.gust = 0.0
        self.gust_timer = 4.0
        self.gust_len = 0.0
        self.gust_t = 0.0
        self.danger = 0.0  # Boss cuong no -> tang hieu ung do
        self.cam_speed = 0.0
        self.actors = []
        self.breath_timer = {}

    # ------------------------------------------------------------------ setup
    def set_stage(self, stage, *, lighting=None, background=None):
        base = MAP_CFG.get(stage, MAP_CFG[1])
        config = base if lighting is None else {**base, **lighting}
        if stage == self.stage and config == self.cfg:
            if background is not None:
                self.bg=background
            return
        self.stage = stage
        self.cfg = config
        path = os.path.join(_BG_DIR, f"map_{stage}.png")
        self.bg = background
        if background is None and os.path.exists(path):
            img = pygame.image.load(path)
            img = img.convert() if pygame.display.get_surface() else img
            if img.get_height() != self.h:
                img = pygame.transform.smoothscale(img, (int(img.get_width() * self.h / img.get_height()), self.h))
            self.bg = img
        rnd = random.Random(stage * 97)
        seed = stage * 1000
        W, H = self.w, self.h
        # Suong mu
        self.fogs = []
        for i, (col, y, hh, speed, dens, amax) in enumerate(self.cfg.get("fog", [])):
            self.fogs.append({"surf": make_fog(W * 2, hh, col, dens, amax, seed + i), "y": y - hh // 2,
                              "speed": speed, "off": rnd.uniform(0, W)})
        # Tia nang
        self.rays = None
        if "rays" in self.cfg:
            rc = self.cfg["rays"]
            bw = self.bg.get_width() if self.bg else W
            self.rays = [make_rays((bw, H), rc["origin"], rc["angles"], rc["count"], rc["length"], rc["col"],
                                   rc["strength"], seed + 50 + k) for k in range(2)]
        # Lop mau + vignette
        self.overlay = make_overlay(W, H, self.cfg["tint"], self.cfg["grade_alpha"], self.cfg["vig"])
        self.damage_layers = {}
        if not hasattr(self,'danger_edge'):
            self.danger_edge = make_overlay(W, H, (0, 0, 0), 0, (190, 10, 20), strength=0.55)
        # Den long: pha nhap nhay rieng
        self.lantern_ph = [rnd.uniform(0, 100) for _ in self.cfg.get("lanterns", [])]
        # Texture hat
        self._make_particle_art()
        self._spawn_particles()
        # Su kien
        self.flocks = []
        self.flock_timer = rnd.uniform(3, 7)
        self.bolt = None
        self.bolt_timer = rnd.uniform(6, 10)
        self.flash = 0.0
        self.puffs = []
        self.puff_timer = 2.0
        self.moon_clouds = []
        if stage == 3:
            self.cloud_art = [make_cloud(300 + 60 * k, 90 + 15 * k, (35, 22, 38), 160, seed + 300 + k) for k in range(3)]
            for k in range(3):
                self.moon_clouds.append([rnd.uniform(-300, W), 80 + k * 45, 9 + 5 * k, k])
            self.reflect = self._make_moon_reflection()
        self.gust_timer = rnd.uniform(3, 6)

    def _make_particle_art(self):
        s = self.stage
        self.art = {}
        if s == 1:
            pink = (255, 182, 205)
            self.art["far"] = _shape_frames("petal", 7, (238, 160, 190))
            self.art["mid"] = _shape_frames("petal", 11, pink)
            self.art["near"] = _shape_frames("petal", 22, (255, 196, 215), blur=6)
        elif s == 2:
            self.art["far"] = _shape_frames("leaf", 7, (80, 135, 70))
            self.art["mid"] = _shape_frames("leaf", 11, (110, 170, 85))
            self.art["near"] = _shape_frames("leaf", 22, (95, 160, 80), blur=6)
        elif s == 4:
            self.art["mid"] = _shape_frames("petal", 10, (230, 70, 95))
            self.art["near"] = _shape_frames("petal", 20, (240, 90, 110), blur=6)

    def _spawn_particles(self):
        s = self.stage
        W, H = self.w, self.h
        self.parts = []
        rnd = random.random
        q = 1.0 if self.quality == 2 else 0.5

        def add(kind, n, z0, z1, **kw):
            for _ in range(int(n * q)):
                z = random.uniform(z0, z1)
                p = P(x=rnd() * (W + 100) - 50, y=rnd() * H, z=z, vx=0.0, vy=0.0, rot=rnd() * 360,
                      vr=random.uniform(-160, 160), ph=rnd() * 10, life=1.0, max_life=1.0, kind=kind,
                      s=random.randint(0, 3))
                for k, v in kw.items():
                    setattr(p, k, v)
                self.parts.append(p)

        if s == 1:
            add("ember", 65, 0.25, 0.98)
            add("leaf_far", 18, 0.15, 0.45)
            add("mote", 30, 0.4, 0.8)
        elif s == 2:
            add("ember", 28, 0.3, 0.85)
            add("snow", 55, 0.15, 0.7)  # tro tan bay lo lung
            add("mote", 25, 0.4, 0.7)
        elif s == 3:
            add("firefly", 28, 0.35, 0.85)
            add("mote", 35, 0.4, 0.8)
        elif s == 4:
            add("snow", 65, 0.2, 0.9)  # hat mua / bui nuoc bien
            add("ember", 18, 0.3, 0.9)
        elif s == 5:
            add("mote", 10, 0.35, 0.8)
            add("leaf_far", 6, 0.15, 0.45)
        elif s == 6:
            add("mote", 38, 0.35, 0.8)
            add("leaf_far", 14, 0.15, 0.45)
        elif s == 7:
            add("mote", 32, 0.3, 0.85)
        for p in self.parts:
            if p.kind == "sparkle":
                p.y = random.uniform(self.cfg["ground_y"] + 10, H - 10)
            if p.kind == "ember":
                p.y = random.uniform(H * 0.3, H)
                p.max_life = p.life = random.uniform(2.0, 4.5)

    def _make_moon_reflection(self):
        h, w = 220, 120
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        fall = np.clip(1 - yy / h, 0, 1) ** 1.5
        across = np.exp(-((xx - w / 2) / (w * (0.18 + 0.25 * yy / h))) ** 2)
        a = fall * across
        rgb = a[..., None] * np.array((150, 30, 30), np.float32)
        return _np_to_surface_rgb(rgb)

    # ----------------------------------------------------------------- update
    def set_actors(self, actors):
        """actors: list (id, x_head, y_head, facing, running, foot_y)"""
        self.actors = actors

    def update(self, t_now, scroll_x, *, travel_fraction=None):
        if self.last_t is None:
            self.last_t = t_now
        dt = max(0.0, min(0.1, t_now - self.last_t))
        self.last_t = t_now
        self.t += dt
        t = self.t
        # Pan anh nen theo hanh trinh
        if self.bg is not None:
            max_pan = max(0, self.bg.get_width() - self.w)
            fraction = 0.5*(1.0-math.cos(scroll_x*.004)) if travel_fraction is None else travel_fraction
            self.pan = round(max_pan*min(1.,max(0.,fraction)))
        dpan = self.pan - self.prev_pan
        self.prev_pan = self.pan
        self.cam_speed = dpan / dt if dt > 0 else 0.0

        # Gio giat
        self.gust_timer -= dt
        if self.gust_timer <= 0 and self.gust_len <= 0:
            self.gust_len = random.uniform(2.0, 3.6)
            self.gust_t = 0.0
            self.gust_timer = random.uniform(6, 11)
        if self.gust_len > 0:
            self.gust_t += dt
            u = self.gust_t / self.gust_len
            self.gust = math.sin(math.pi * min(1, u)) ** 2
            if u >= 1:
                self.gust_len = 0
                self.gust = 0.0
        base = self.cfg["wind"]
        self.wind = base * (1 + 0.25 * math.sin(t * 0.7)) * (1 + 2.2 * self.gust)

        self._update_particles(dt, dpan)
        self._update_events(dt)

    def _update_particles(self, dt, dpan):
        W, H = self.w, self.h
        t = self.t
        g = self.cfg["ground_y"]
        for p in self.parts:
            k = p.kind
            depth_spd = 0.35 + 0.9 * p.z
            p.x -= dpan * (0.25 + 0.75 * p.z)
            if p.settled > 0:
                p.settled -= dt
                if p.settled <= 0:
                    self._respawn(p, top=True)
                continue
            if k.startswith("petal") or k.startswith("leaf"):
                sway = math.sin(t * 1.6 + p.ph) * 26
                p.x += (self.wind * depth_spd * 1.3 + sway * depth_spd) * dt
                fall = (26 if k.startswith("petal") else 38) * depth_spd
                p.y += (fall + 10 * math.sin(t * 2.3 + p.ph * 1.7)) * dt
                p.rot = (p.rot + p.vr * dt * (1 + self.gust)) % 360
                p.ph += dt * (0.6 + 0.8 * self.gust)
                ground = g + 12 + p.z * 200
                if p.y > ground:
                    if k.endswith("mid") and random.random() < 0.55 and p.y < H - 40:
                        p.settled = random.uniform(2.5, 5.0)  # canh hoa dau tren mat dat
                    else:
                        self._respawn(p, top=True)
            elif k.startswith("snow"):
                p.x += (self.wind * depth_spd * 1.6 + math.sin(t * 1.3 + p.ph) * 12 * depth_spd) * dt
                p.y += (35 + 70 * p.z) * (1 + 0.4 * self.gust) * dt
                if p.y > H + 10 or (p.z < 0.5 and p.y > g + 30 + p.z * 160):
                    self._respawn(p, top=True)
            elif k == "ember":
                p.life -= dt
                p.x += (self.wind * 0.6 + math.sin(t * 2 + p.ph) * 18) * dt
                p.y -= (30 + 50 * p.z) * dt
                if p.life <= 0 or p.y < -10:
                    self._respawn(p, top=False)
            elif k == "firefly":
                p.x += math.sin(t * 0.8 + p.ph) * 16 * dt + self.wind * 0.15 * dt
                p.y += math.cos(t * 0.6 + p.ph * 1.3) * 12 * dt
                if p.y < g - 260:
                    p.y = g - 260
                if p.y > g + 120:
                    p.y = g + 120
            elif k == "mote":
                p.x += (math.sin(t * 0.5 + p.ph) * 8 + self.wind * 0.12) * dt
                p.y += math.cos(t * 0.4 + p.ph) * 6 * dt
            # vong lai ngang man hinh
            if p.x < -60:
                p.x += W + 120
                if k in ("mote", "firefly"):
                    p.y = self._rand_y(k)
            elif p.x > W + 60:
                p.x -= W + 120

    def _rand_y(self, k):
        g = self.cfg["ground_y"]
        if k == "firefly":
            return random.uniform(g - 250, g + 100)
        if k == "mote":
            if self.stage == 1:
                return random.uniform(120, 460)
            return random.uniform(60, 480)
        return random.uniform(0, self.h)

    def _respawn(self, p, top=True):
        W = self.w
        p.settled = 0.0
        if top:
            p.y = random.uniform(-40, -5)
            p.x = random.uniform(0, W + 260) if self.wind < 0 else random.uniform(-260, W)
        else:  # tan lua bay len tu duoi
            p.y = random.uniform(self.h * 0.75, self.h + 10)
            p.x = random.uniform(0, W)
            p.max_life = p.life = random.uniform(2.0, 4.5)

    def _update_events(self, dt):
        W = self.w
        s = self.stage
        # Dan chim (Map 1, 2) / doi (Map 3)
        self.flock_timer -= dt
        if self.flock_timer <= 0 and s in (1, 2, 3):
            self.flock_timer = random.uniform(9, 16)
            n = random.randint(5, 9) if s != 3 else random.randint(4, 7)
            y0 = random.uniform(60, 190)
            fl = {"x": W + 40, "y": y0, "vx": -random.uniform(70, 110), "birds": [], "bat": s == 3}
            for i in range(n):
                row = (i + 1) // 2
                side = 1 if i % 2 else -1
                fl["birds"].append([row * 22 + random.uniform(-4, 4), side * row * 11 + random.uniform(-4, 4),
                                    random.uniform(0, 6), random.uniform(0.8, 1.15)])
            self.flocks.append(fl)
        for fl in self.flocks:
            fl["x"] += fl["vx"] * dt
            fl["y"] += math.sin(self.t * (3.0 if fl["bat"] else 0.7)) * (14 if fl["bat"] else 6) * dt
        self.flocks = [f for f in self.flocks if f["x"] > -250]

        # Set bao to (Map 4) & may trang do (Map 3)
        if s == 3:
            for c in self.moon_clouds:
                c[0] += c[2] * dt * (1 + self.gust)
                if c[0] > W + 50:
                    c[0] = -400
        if s == 4:
            self.bolt_timer -= dt
            if self.bolt_timer <= 0:
                self.bolt_timer = random.uniform(3.5, 7.0)
                x = random.uniform(100, W - 100)
                pts = [(x, 0)]
                y = 0
                while y < 320:
                    y += random.uniform(18, 42)
                    x += random.uniform(-30, 30)
                    pts.append((x, y))
                self.bolt = [pts, 0.24]
                self.flash = 0.28
            if self.bolt:
                self.bolt[1] -= dt
                if self.bolt[1] <= 0:
                    self.bolt = None
            self.flash = max(0.0, self.flash - dt)
        if False:  # disabled old snow puff
            self.puff_timer -= dt
            if self.puff_timer <= 0:
                self.puff_timer = random.uniform(1.8, 4.0)
                bx = random.choice([random.uniform(60, 420), random.uniform(1130, 1270)])
                by = random.uniform(150, 330)
                sx = bx - self.pan
                if -20 < sx < W + 20:
                    for _ in range(18):
                        self.puffs.append([sx + random.uniform(-14, 14), by + random.uniform(-6, 6),
                                           random.uniform(-20, 20), random.uniform(10, 50), 1.6, random.uniform(1.5, 3.2)])
        # Hoi tho trong gia lanh (Map 3) & bui chan khi chay
        for aid, hx, hy, facing, running, foot_y in self.actors:
            if s == 3:
                tmr = self.breath_timer.get(aid, random.uniform(0.5, 2.5)) - dt
                if tmr <= 0:
                    tmr = random.uniform(2.2, 3.4)
                    for _ in range(7):
                        self.puffs.append([hx + facing * random.uniform(6, 14), hy + random.uniform(-3, 3),
                                           facing * random.uniform(15, 35) + self.wind * 0.3,
                                           random.uniform(-14, -2), 1.1, random.uniform(2.5, 5.0)])
                self.breath_timer[aid] = tmr
            if running and random.random() < 0.6:
                col = 1 if s != 3 else 2
                self.puffs.append([hx + random.uniform(-20, 20), foot_y - 2, random.uniform(-90, -40),
                                   random.uniform(-40, -10), 0.6, random.uniform(3, 6), col])
        for pf in self.puffs:
            pf[0] += pf[2] * dt
            pf[1] += pf[3] * dt
            pf[3] += 25 * dt if len(pf) == 6 and s == 3 and pf[4] > 1.2 else 0
            pf[4] -= dt
            pf[5] += 3.5 * dt
        self.puffs = [pf for pf in self.puffs if pf[4] > 0]

    # ------------------------------------------------------------------- draw
    def draw_back(self, surf):
        """Ve nen + moi thu NAM SAU nhan vat."""
        W, H = self.w, self.h
        t = self.t
        cfg = self.cfg
        if self.bg is None:
            return False
        bw = self.bg.get_width()
        pan = self.pan
        surf.blit(self.bg, (0, 0), area=pygame.Rect(pan, 0, W, H))

        # 1) Cay / truc dung dua theo gio
        amp = cfg.get("sway_amp", 0) * (1.0 + 1.6 * self.gust)
        if amp > 0 and self.quality >= 1:
            strip = 6 if self.quality == 2 else 10
            lean = self.wind * 0.03
            for (x0, y0, x1, y1) in cfg["sway"]:
                sx0, sx1 = max(0, x0 - pan), min(W, x1 - pan)
                if sx1 <= sx0:
                    continue
                for y in range(y0, y1, strip):
                    wgt = ((y1 - y) / max(1, y1 - y0)) ** 1.6
                    off = (amp * math.sin(t * 1.5 + y * 0.011) + amp * 0.5 * math.sin(t * 2.7 + y * 0.03) + lean) * wgt
                    src_x = int(round(sx0 + pan - off))
                    src_x = max(0, min(bw - (sx1 - sx0), src_x))
                    surf.blit(self.bg, (sx0, y), area=pygame.Rect(src_x, y, sx1 - sx0, strip))

        # 2) Bau troi: cuc quang, mat troi, mat trang, may, set
        if cfg.get("aurora"):
            self._draw_aurora(surf)
        if cfg.get("sun"):
            sx, sy = cfg["sun"][0] - pan, cfg["sun"][1]
            pulse = 0.85 + 0.15 * math.sin(t * 0.9)
            surf.blit(glow(cfg["sun_r"], cfg["sun_col"], 2.4, round(0.55 * pulse, 2)),
                      (sx - cfg["sun_r"], sy - cfg["sun_r"]), special_flags=pygame.BLEND_RGB_ADD)
        if "moon" in cfg:
            mx, my = cfg["moon"][0] - pan, cfg["moon"][1]
            r = cfg["moon_r"]
            pulse = 0.8 + 0.2 * math.sin(t * 1.1) + 0.25 * self.danger
            surf.blit(glow(int(r * 2.3), (200, 40, 40), 2.0, round(min(1.0, 0.45 * pulse), 2)),
                      (mx - int(r * 2.3), my - int(r * 2.3)), special_flags=pygame.BLEND_RGB_ADD)
            for cx, cy, _, k in self.moon_clouds:
                surf.blit(self.cloud_art[k], (int(cx), int(cy)))
            if self.flash > 0:
                surf.fill((int(90 * self.flash / 0.25), 10, 20), special_flags=pygame.BLEND_RGB_ADD)
            if self.bolt:
                pts, life = self.bolt
                c = (255, int(120 + 100 * life / 0.22), 140)
                pygame.draw.lines(surf, c, False, [(int(x), int(y)) for x, y in pts], 2)
                for x, y in pts[::2]:
                    surf.blit(glow(26, (120, 30, 50), 2.0, 0.8), (int(x) - 26, int(y) - 26),
                              special_flags=pygame.BLEND_RGB_ADD)
            # Phan chieu mat trang tren san go (lung linh)
            fy = cfg["ground_y"]
            for i in range(0, 220, 4):
                off = int(6 * math.sin(t * 3 + i * 0.12) * (i / 220 + 0.2))
                surf.blit(self.reflect, (mx - 60 + off, fy + i), area=pygame.Rect(0, i, 120, 4),
                          special_flags=pygame.BLEND_RGB_ADD)

        # 3) Chim / doi
        for fl in self.flocks:
            for dx, dy, ph, sc in fl["birds"]:
                bx, by = fl["x"] + dx, fl["y"] + dy
                flap = math.sin(self.t * (16 if fl["bat"] else 9) + ph)
                wsp = 9 * sc
                if fl["bat"]:
                    col = (12, 4, 8)
                    pts = [(bx - wsp, by - 3 * flap - 2), (bx - wsp * 0.5, by + 2), (bx, by - 1),
                           (bx + wsp * 0.5, by + 2), (bx + wsp, by - 3 * flap - 2)]
                else:
                    col = (55, 35, 55) if self.stage == 1 else (25, 45, 30)
                    pts = [(bx - wsp, by - 5 * flap), (bx, by), (bx + wsp, by - 5 * flap)]
                pygame.draw.lines(surf, col, False, [(int(x), int(y)) for x, y in pts], 2)

        # 4) Tia nang lung linh
        if self.rays and self.quality == 2:
            a = 0.5 + 0.5 * math.sin(t * 0.35)
            b = 1.0 - a
            drift = int(5 * math.sin(t * 0.21))
            for lv_set, w8 in ((self.rays[0], a), (self.rays[1], b)):
                idx = int(min(5, max(0, w8 * (1 + 0.6 * self.gust) * 5.99)))
                surf.blit(lv_set[idx], (-pan + drift, 0), special_flags=pygame.BLEND_RGB_ADD)

        # 5) Den long nhap nhay
        lc = cfg.get("lantern_col")
        for (lx, ly), ph in zip(cfg.get("lanterns", []), self.lantern_ph):
            sx = lx - pan
            if -80 < sx < W + 80:
                fl = 0.72 + 0.16 * math.sin(t * 7.3 + ph) + 0.12 * math.sin(t * 13.1 + ph * 2.3)
                fl = round(min(1.0, fl + 0.2 * self.danger) * 10) / 10
                r = 46 if self.stage != 4 else 40
                surf.blit(glow(r, lc, 1.8, fl), (sx - r, ly - r), special_flags=pygame.BLEND_RGB_ADD)
                surf.blit(glow(r * 3, lc, 2.6, round(fl * 0.45, 2)), (sx - r * 3, ly - r * 3),
                          special_flags=pygame.BLEND_RGB_ADD)

        # 6) Suong mu xa (lop dau)
        for i, f in enumerate(self.fogs[:1]):
            self._blit_fog(surf, f)

        # 7) Hat lop xa / giua
        self._draw_particles(surf, front=False)
        return True

    def draw_front(self, surf):
        """Ve moi thu NAM TRUOC nhan vat + loc mau dien anh."""
        if self.bg is None:
            return
        for f in self.fogs[1:]:
            self._blit_fog(surf, f)
        self._draw_particles(surf, front=True)
        # Bui tuyet / hoi tho / bui chan
        for pf in self.puffs:
            life, r = pf[4], pf[5]
            if len(pf) == 7:
                col = (230, 235, 245) if pf[6] == 2 else (170, 150, 120)
                a = int(150 * min(1, life / 0.6))
            else:
                col = (240, 245, 255)
                a = int(140 * min(1.0, life / 1.0))
            surf.blit(soft_dot(int(r), col, max(10, (a // 20) * 20), 0.0), (int(pf[0] - r), int(pf[1] - r)))
        # Mua bao xoi xa (Map 4)
        if self.cfg.get("rain"):
            n = 75 + int(55 * self.gust)
            for _ in range(n):
                rx = random.randint(0, self.w + 100)
                ry = random.randint(0, self.h)
                pygame.draw.line(surf, (175, 198, 225), (rx, ry), (rx - 14 - int(10 * self.gust), ry + 26), 1)
            if self.flash > 0:
                surf.fill((int(70 * self.flash / 0.28), int(80 * self.flash / 0.28), int(110 * self.flash / 0.28)),
                          special_flags=pygame.BLEND_RGB_ADD)
            if self.bolt:
                pts, life = self.bolt
                pygame.draw.lines(surf, (220, 235, 255), False, [(int(x), int(y)) for x, y in pts], 2)
            n = int(28 * self.gust)
            for _ in range(n):
                x = random.uniform(0, self.w)
                y = random.uniform(0, self.h)
                ln = random.uniform(30, 90) * self.gust
                c = int(170 + 60 * random.random())
                pygame.draw.line(surf, (c, c, min(255, c + 15)), (int(x), int(y)), (int(x + ln * (-1)), int(y + ln * 0.18)), 1)
            wo = int(55 * self.gust)
            surf.fill((wo, wo, int(wo * 1.1)), special_flags=pygame.BLEND_RGB_ADD)
        # Loc mau + vignette
        surf.blit(self.overlay, (0, 0))
        if self.danger > 0.05:
            pulse = 0.5 + 0.5 * math.sin(self.t * 6)
            opacity = round(150*self.danger*pulse/12)*12
            if opacity:
                if opacity not in self.damage_layers:
                    layer=self.danger_edge.copy()
                    layer.fill((255,255,255,opacity),special_flags=pygame.BLEND_RGBA_MULT)
                    self.damage_layers[opacity]=layer
                surf.blit(self.damage_layers[opacity],(0,0),special_flags=pygame.BLEND_ALPHA_SDL2)

    # ------------------------------------------------------------- helpers
    def _blit_fog(self, surf, f):
        fs = f["surf"]
        fw = fs.get_width()
        off = (f["off"] + self.t * f["speed"] * (1 + 1.5 * self.gust) - self.pan * 0.6) % fw
        x = -int(off)
        while x < self.w:
            surf.blit(fs, (x, f["y"]))
            x += fw

    def _draw_aurora(self, surf):
        t = self.t
        step = 6 if self.quality == 2 else 12
        for x in range(0, self.w, step):
            wx = x + self.pan * 0.2
            y = 70 + 26 * math.sin(wx * 0.006 + t * 0.35) + 14 * math.sin(wx * 0.017 - t * 0.6)
            inten = 0.5 + 0.5 * math.sin(wx * 0.011 + t * 0.8)
            inten *= 0.6 + 0.4 * math.sin(t * 0.25 + wx * 0.002)
            lv = round(max(0.05, inten) * 5) / 5
            if lv <= 0.05:
                continue
            col = (40, 150, 120) if (x // 90) % 2 == 0 else (60, 120, 170)
            surf.blit(_aurora_strip(step, col, lv), (x, int(y)), special_flags=pygame.BLEND_RGB_ADD)

    def _draw_particles(self, surf, front):
        art = self.art
        t = self.t
        for p in self.parts:
            near = p.z >= 0.85
            if near != front:
                continue
            k = p.kind
            x, y = int(p.x), int(p.y)
            if k.startswith("petal") or k.startswith("leaf"):
                layer = "near" if k.endswith("near") else ("mid" if k.endswith("mid") else "far")
                frames = art.get(layer)
                if not frames:
                    continue
                flip = abs(math.cos(p.ph * 2.2))
                fi = 0 if flip > 0.85 else (1 if flip > 0.6 else (2 if flip > 0.32 else 3))
                if p.settled > 0:
                    fi = 0
                img = frames[fi][int(p.rot // 30) % 12]
                if p.settled > 0 and p.settled < 1.0:
                    img = img.copy()
                    img.set_alpha(int(255 * p.settled))
                surf.blit(img, (x - img.get_width() // 2, y - img.get_height() // 2))
            elif k == "snow":
                r = 1.0 + 2.2 * p.z
                surf.blit(soft_dot(round(r * 2) / 2, (245, 248, 255), int(150 + 100 * p.z), 0.35), (x, y))
            elif k == "snow_near":
                surf.blit(soft_dot(7, (240, 245, 255), 170, 0.0), (x, y))
            elif k == "sparkle":
                tw = math.sin(t * 3.0 + p.ph * 7)
                if tw > 0.75:
                    lv = round((tw - 0.75) * 4, 1)
                    surf.blit(glow(6, (220, 235, 255), 1.5, max(0.1, lv)), (x - 6, y - 6),
                              special_flags=pygame.BLEND_RGB_ADD)
            elif k == "ember":
                f = max(0.0, p.life / p.max_life)
                lv = round(min(1.0, f * (0.7 + 0.3 * math.sin(t * 9 + p.ph))) * 5) / 5
                if lv > 0:
                    r = 4 + int(4 * p.z)
                    surf.blit(glow(r, (255, 120, 40), 1.6, lv), (x - r, y - r), special_flags=pygame.BLEND_RGB_ADD)
            elif k == "firefly":
                bl = 0.5 + 0.5 * math.sin(t * 2.2 + p.ph * 3)
                lv = round(bl ** 2 * 5) / 5
                if lv > 0:
                    surf.blit(glow(12, (190, 255, 110), 1.8, lv), (x - 12, y - 12), special_flags=pygame.BLEND_RGB_ADD)
            elif k == "mote":
                lv = round((0.5 + 0.5 * math.sin(t * 1.5 + p.ph * 2)) * 4) / 4
                if lv > 0:
                    col = (255, 210, 160) if self.stage == 1 else (230, 255, 200)
                    surf.blit(glow(3, col, 1.2, lv), (x - 3, y - 3), special_flags=pygame.BLEND_RGB_ADD)

    def actor_tint(self):
        return self.cfg.get("actor_tint", (255, 255, 255))


_AURORA_CACHE = {}


def _aurora_strip(w, col, lv):
    key = (w, col, lv)
    if key not in _AURORA_CACHE:
        h = 120
        yy = np.linspace(0, 1, h, dtype=np.float32)
        prof = (np.exp(-((yy - 0.25) / 0.12) ** 2) * 0.9 + np.clip(1 - yy, 0, 1) ** 2 * 0.35) * lv * 0.55
        arr = np.repeat(prof[:, None], w, axis=1)[..., None] * np.array(col, np.float32)[None, None, :]
        _AURORA_CACHE[key] = _np_to_surface_rgb(arr)
    return _AURORA_CACHE[key]
