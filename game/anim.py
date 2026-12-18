"""
HE THONG HOAT HINH NHAN VAT (Character Animator).

Ket hop 2 ky thuat:
  1) Khung hinh tu the (pose keyframes) ve san: idle / attack / cast / block / hurt / run / charge / release
  2) Hoat hinh thu tuc (procedural) chong len tren:
     - Tho (co gian nhe), buoc di nhun nhay, nghieng nguoi khi chay
     - Ao choang / vat ao bay theo gio (warp tung dai ngang cua sprite)
     - Don danh: lay da (anticipation) -> lao toi + keo gian (squash & stretch) -> du anh (afterimage) -> thu ve
     - Trung don: nhay trang + giat lui + rung; Choang: lac lu + sao xoay tren dau
     - Gong don (windup): nga nguoi lay da + loe sang vu khi; Tu luc: hao quang do + hat nang luong
     - Chet: tan bien thanh hat bui (dissolve) bay len
Nhan vat duoc nhuom anh sang moi truong (actor tint) de hoa vao khung canh tung map.
"""
import math
import os
import random

import numpy as np
import pygame

from game.env_fx import glow, soft_dot

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SPR_DIR = os.path.join(_ROOT, "assets", "sprites")

POSES = ("idle", "attack", "cast", "block", "hurt", "run", "charge", "release")
_POSE_CACHE = {}


def _load(name):
    if name in _POSE_CACHE:
        return _POSE_CACHE[name]
    path = os.path.join(_SPR_DIR, f"{name}.png")
    res = None
    if os.path.exists(path):
        img = pygame.image.load(path)
        img = img.convert_alpha() if pygame.display.get_surface() else img
        a = pygame.surfarray.array_alpha(img).T.astype(np.float32)  # (h, w)
        h, w = a.shape
        band = a[int(h * 0.12):int(h * 0.55)]
        cols = band.sum(axis=0)
        ax = float((cols * np.arange(w)).sum() / max(cols.sum(), 1.0))
        rows = np.where(a.max(axis=1) > 20)[0]
        foot_pad = int(h - 1 - rows[-1]) if len(rows) else 0
        res = (img, ax, foot_pad)
    _POSE_CACHE[name] = res
    return res


def _ease_out(u):
    return 1 - (1 - u) ** 3


def _smooth(a, b, x):
    u = min(1.0, max(0.0, (x - a) / (b - a))) if b != a else 0.0
    return u * u * (3 - 2 * u)


class CharAnimator:
    """name: 'hero' | 'bandit' | 'archer' | 'tank' | 'boss'. facing: +1 nhin phai, -1 nhin trai."""

    NATIVE_FACING = {"hero": 1, "hai_nganh": 1, "dang_ho": 1}

    def __init__(self, name, facing=1, trail_col=(120, 220, 255)):
        self.name = name
        self.facing = facing
        self.trail_col = trail_col
        self.t = random.uniform(0, 10)
        self.act = None
        self.act_t = 0.0
        self.act_dur = 0.0
        self.hurt_t = 0.0
        self.flags = {}
        self.aura = []
        self._tint_cache = {}
        self._cur_pose = "idle"
        self._prev_pose = "idle"
        self._blend_t = 1.0
        native = self.NATIVE_FACING.get(name, -1)
        self.flip = native != facing
        self.base = _load(name)

    @property
    def ok(self):
        return self.base is not None

    # ------------------------------------------------------------- control
    def trigger(self, act, dur=None):
        d = {"attack": 0.42, "cast": 0.40, "release": 0.38}.get(act, 0.4)
        if act == "hurt":
            self.hurt_t = 0.38
            return
        self.act, self.act_t, self.act_dur = act, 0.0, dur or d

    def update(self, dt, **flags):
        self.t += dt
        self.flags = flags
        if self.act:
            self.act_t += dt
            if self.act_t >= self.act_dur:
                self.act = None
        if self.hurt_t > 0:
            self.hurt_t -= dt
        new_pose = self._pose_name()
        if new_pose != self._cur_pose:
            self._prev_pose = self._cur_pose
            self._cur_pose = new_pose
            self._blend_t = 0.0
        else:
            self._blend_t = min(1.0, self._blend_t + dt / 0.08)
        # Hat nang luong khi tu luc
        if flags.get("charge"):
            for _ in range(2):
                self.aura.append([random.uniform(-45, 45), 0.0, random.uniform(60, 140), random.uniform(0.5, 0.9)])
        for a in self.aura:
            a[1] -= a[2] * dt
            a[3] -= dt
        self.aura = [a for a in self.aura if a[3] > 0]

    # ---------------------------------------------------------------- pose
    def _pose_name(self):
        f = self.flags
        if self.hurt_t > 0.12 and _load(f"{self.name}_hurt"):
            return "hurt"
        if self.act in ("attack", "cast", "release"):
            u = self.act_t / self.act_dur
            # Lay da -> ra don -> thu ve muot nhieu frame
            if self.act == "attack" and u < 0.14 and _load(f"{self.name}_cast"):
                return "cast"
            if u < 0.86:
                if _load(f"{self.name}_{self.act}"):
                    return self.act
                if self.act == "cast" and _load(f"{self.name}_attack"):
                    return "attack"
        if f.get("charge") and _load(f"{self.name}_charge"):
            return "charge"
        if f.get("block") and _load(f"{self.name}_block"):
            return "block"
        if f.get("cast_hold") and _load(f"{self.name}_cast"):
            return "cast"
        if f.get("run") and _load(f"{self.name}_run"):
            # Luan phien buoc chay 2 pha (run <-> idle)
            return "run" if int(self.t * 8.0) % 3 != 2 else "idle"
        if f.get("walk") and _load(f"{self.name}_run"):
            return "run" if int(self.t * 5.0) % 2 == 0 else "idle"
        return "idle"

    def _get_img(self, pose, tint):
        key = (pose, tint, self.flip)
        if key not in self._tint_cache:
            data = _load(self.name if pose == "idle" else f"{self.name}_{pose}") or self.base
            img, ax, foot_pad = data
            if self.flip:
                img = pygame.transform.flip(img, True, False)
                ax = img.get_width() - ax
            if tint != (255, 255, 255):
                img = img.copy()
                img.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self._tint_cache[key] = (img, ax, foot_pad)
        return self._tint_cache[key]

    @staticmethod
    def _cloth_wave(img, t, amp, bias, facing):
        """Lam vat ao / khan bay: lech ngang tung dai, manh o nua duoi (vat ao) va dinh dau."""
        w, h = img.get_size()
        pad = int(abs(amp) + abs(bias) + 3)
        out = pygame.Surface((w + 2 * pad, h), pygame.SRCALPHA)
        strip = 4
        for y in range(0, h, strip):
            yn = y / h
            wgt = _smooth(0.5, 1.0, yn) + 0.35 * _smooth(0.22, 0.0, yn)
            off = (amp * math.sin(t * 4.2 + yn * 8.0) + bias) * wgt
            out.blit(img, (pad + int(round(off)), y), area=pygame.Rect(0, y, w, strip))
        return out, pad

    # ---------------------------------------------------------------- draw
    def draw(self, surf, x, foot_y, tint=(255, 255, 255), wind=0.0, flash=False, alpha=255, show_shadow=True):
        if not self.ok:
            return None
        f = self.flags
        fc = self.facing
        t = self.t
        pose = self._pose_name()
        img, ax, foot_pad = self._get_img(pose, tint)

        sx = sy = 1.0
        rot = 0.0
        dx = 0.0
        bob = 0.0
        trail = 0
        cloth_amp = 1.6
        # --- tho ---
        br = math.sin(t * 2.4)
        sy += 0.016 * br
        sx -= 0.008 * br
        # --- di bo (dich tien vao) ---
        if f.get("walk"):
            st = math.sin(t * 9.0)
            bob = abs(st) * 5
            rot += st * 2.6
            cloth_amp = 2.6
        if f.get("run"):
            bob = abs(math.sin(t * 12.0)) * 6
            rot += -fc * 5.0
            cloth_amp = 3.4
        # --- gong don ---
        wu = f.get("windup", 0.0)
        if wu > 0:
            k = min(1.0, wu)
            rot += fc * 6.0 * k + math.sin(t * 40) * 0.6 * k
            sy *= 1.0 - 0.04 * k
            dx -= fc * 6 * k
        # --- don danh / thi phap ---
        if self.act:
            u = self.act_t / self.act_dur
            reach = {"attack": 26, "cast": 12, "release": -8}[self.act]
            if u < 0.15:
                k = u / 0.15
                dx += -fc * 7 * k
                sx *= 1 - 0.05 * k
                sy *= 1 + 0.04 * k
            elif u < 0.35:
                k = _ease_out((u - 0.15) / 0.2)
                dx += -fc * 7 * (1 - k) + fc * reach * k
                sx *= 1 + 0.07 * k
                sy *= 1 - 0.05 * k
                trail = 3 if self.act == "attack" else 2
            else:
                k = _ease_out((u - 0.35) / 0.65)
                dx += fc * reach * (1 - k)
                trail = 1 if u < 0.5 else 0
            cloth_amp = 3.0
        # --- trung don ---
        if self.hurt_t > 0:
            k = self.hurt_t / 0.38
            dx += -fc * 16 * k * k + random.uniform(-2, 2) * k
            rot += fc * 8 * k
        # --- choang ---
        if f.get("stun"):
            rot += 5 * math.sin(t * 5.5)
        # --- tu luc ---
        if f.get("charge"):
            sx *= 1 + 0.02 * math.sin(t * 18)

        # Vat ao bay theo gio
        bias = max(-6.0, min(6.0, wind * 0.06))
        if self.act or f.get("run"):
            bias += -fc * 2.5
        work, pad = self._cloth_wave(img, t, cloth_amp, bias, fc)
        ax += pad

        W0, H0 = work.get_size()
        W2, H2 = max(2, int(W0 * sx)), max(2, int(H0 * sy))
        img2 = pygame.transform.smoothscale(work, (W2, H2))
        ax2 = ax * sx
        if abs(rot) > 0.3:
            img3 = pygame.transform.rotozoom(img2, rot, 1.0)
            th = math.radians(rot)
            vx, vy = ax2 - W2 / 2, H2 / 2
            rx = vx * math.cos(th) + vy * math.sin(th)
            ry = -vx * math.sin(th) + vy * math.cos(th)
            W3, H3 = img3.get_size()
            anc = (W3 / 2 + rx, H3 / 2 + ry)
        else:
            img3 = img2
            anc = (ax2, H2)

        px = x + dx
        py = foot_y + foot_pad * sy - bob
        top = py - H2

        # Bong do
        if show_shadow:
            sw = int(W0 * 0.62 * (1 - bob / 40))
            sh_s = pygame.Surface((sw, 18), pygame.SRCALPHA)
            pygame.draw.ellipse(sh_s, (0, 0, 0, int(110 * alpha / 255)), (0, 0, sw, 18))
            surf.blit(sh_s, (int(x + dx * 0.5 - sw / 2), int(foot_y - 9)))

        # Hao quang tu luc (sau nhan vat)
        if f.get("charge"):
            lv = round((0.6 + 0.4 * math.sin(t * 9)) * 5) / 5
            r = int(H2 * 0.7)
            surf.blit(glow(r, (255, 40, 30), 1.8, lv), (int(px - r), int(py - H2 * 0.55 - r)),
                      special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.ellipse(surf, (255, 60, 40), (int(px - 70), int(foot_y - 12), 140, 24), 2)

        # Du anh
        if trail:
            ghost = img3.copy()
            ghost.fill((*self.trail_col, 255), special_flags=pygame.BLEND_RGBA_MULT)
            for i in range(trail, 0, -1):
                ghost.set_alpha(int(110 * (1 - i / (trail + 1)) * alpha / 255))
                surf.blit(ghost, (int(px - anc[0] - fc * i * 16), int(py - anc[1])))

        out = img3
        if flash or (self.hurt_t > 0.26):
            out = img3.copy()
            out.fill((170, 170, 170, 0), special_flags=pygame.BLEND_RGBA_ADD)
        if wu > 0 and int(t * 12) % 2 == 0:
            out = out.copy() if out is img3 else out
            out.fill((60, 0, 0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        if alpha < 255:
            out = out.copy() if out is img3 else out
            out.set_alpha(alpha)
        surf.blit(out, (int(px - anc[0]), int(py - anc[1])))

        # Loe sang vu khi khi gong don
        if wu > 0:
            gx = px + fc * W2 * 0.38
            gy = top + H2 * 0.3
            lv = round(min(1.0, 0.4 + 0.6 * abs(math.sin(t * 14))) * 5) / 5
            surf.blit(glow(26, (255, 230, 160), 1.6, lv), (int(gx - 26), int(gy - 26)), special_flags=pygame.BLEND_RGB_ADD)
            L = 14 + 6 * math.sin(t * 20)
            pygame.draw.line(surf, (255, 250, 220), (int(gx - L), int(gy)), (int(gx + L), int(gy)), 2)
            pygame.draw.line(surf, (255, 250, 220), (int(gx), int(gy - L)), (int(gx), int(gy + L)), 2)
        # Nang luong ban tay khi thi phap
        if pose == "cast" or (self.act == "cast"):
            hx = px + fc * W2 * 0.42
            hy = top + H2 * 0.36
            lv = round((0.6 + 0.4 * math.sin(t * 16)) * 5) / 5
            surf.blit(glow(22, (120, 220, 255), 1.6, lv), (int(hx - 22), int(hy - 22)), special_flags=pygame.BLEND_RGB_ADD)
        # Hat nang luong tu luc
        for ox, oy, _, life in self.aura:
            surf.blit(glow(5, (255, 90, 50), 1.4, round(min(1, life) * 5) / 5), (int(px + ox - 5), int(py + oy - 5)),
                      special_flags=pygame.BLEND_RGB_ADD)
        # Sao choang
        if f.get("stun"):
            for i in range(3):
                a = t * 4 + i * 2.094
                stx = px + math.cos(a) * 28
                sty = top - 4 + math.sin(a) * 8
                _draw_star(surf, stx, sty, 6, (255, 230, 90))
        return (px, top, W2, H2, out)


def _draw_star(surf, x, y, r, col):
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.45
        a = -math.pi / 2 + k * math.pi / 5
        pts.append((x + math.cos(a) * rr, y + math.sin(a) * rr))
    pygame.draw.polygon(surf, col, pts)


class DissolveFX:
    """Ke dich bi ha guc: tan bien thanh hang tram hat mau lay tu chinh sprite, bay len & mo dan."""

    def __init__(self, img, x, y):
        self.img = img
        self.x, self.y = x, y
        self.t = 0.0
        self.dur = 1.1
        arr = pygame.surfarray.pixels3d(img)
        al = pygame.surfarray.pixels_alpha(img)
        xs, ys = np.where(al > 160)
        n = min(260, len(xs))
        idx = np.random.choice(len(xs), n, replace=False) if len(xs) else []
        self.parts = []
        for i in idx:
            px, py = int(xs[i]), int(ys[i])
            col = tuple(int(c) for c in arr[px, py])
            self.parts.append([x + px, y + py, random.uniform(-40, 70), random.uniform(-150, -30),
                               col, random.uniform(0.6, 1.1), py / max(1, img.get_height())])
        del arr, al

    def update(self, dt):
        self.t += dt
        for p in self.parts:
            if self.t > p[6] * 0.35:  # tan tu dau xuong chan
                p[0] += p[2] * dt
                p[1] += p[3] * dt
                p[3] -= 30 * dt
                p[5] -= dt
        return self.t < self.dur + 0.4

    def draw(self, surf):
        k = max(0.0, 1.0 - self.t / (self.dur * 0.6))
        if k > 0:
            im = self.img.copy()
            im.fill((255, 230, 180, 0), special_flags=pygame.BLEND_RGBA_ADD)
            im.set_alpha(int(220 * k))
            surf.blit(im, (int(self.x), int(self.y - 20 * (1 - k))))
        for p in self.parts:
            if p[5] > 0 and self.t > p[6] * 0.35:
                s = 3 if p[5] > 0.5 else 2
                pygame.draw.rect(surf, p[4], (int(p[0]), int(p[1]), s, s))
                if p[5] > 0.75:
                    surf.blit(soft_dot(2, (255, 220, 160), 120, 0.0), (int(p[0]) - 2, int(p[1]) - 2))
