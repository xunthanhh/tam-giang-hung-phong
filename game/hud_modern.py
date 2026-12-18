"""Giao diện HUD võ lâm kiếm hiệp hiện đại cho Tam Giang Hùng Phong.

Bố cục (1280x720):
  trên-trái  : Thẻ võ sĩ (chân dung, khí huyết, nội lực, thế võ)
  trên-phải  : Thẻ nhiệm vụ (màn, cảnh, mục tiêu)
  dưới-trái  : Thẻ cử chỉ (gợi ý ngắn theo kiểu điều khiển 1 tay / 2 tay) + F1 Cẩm nang
  dưới-giữa  : Võ công (ô chiêu thức có biểu tượng bàn tay, nhịp nối) + dải Cước pháp
  dưới-phải  : Khung Webcam trực tiếp + trạng thái cử chỉ
"""

import math
from functools import lru_cache
from pathlib import Path

import pygame

from game.hud_icons import skill_glyph

GOLD = (238, 199, 133)
GOLD_BRIGHT = (255, 226, 160)
GOLD_DIM = (168, 138, 88)
IVORY = (250, 245, 233)
MUTED = (188, 190, 186)
JADE = (116, 214, 172)
CRIMSON = (208, 74, 60)
STEEL = (130, 188, 232)
AMBER = (244, 162, 86)

DOCK_X, DOCK_W = 318, 688
SLOT_W, SLOT_H = 77, 68

_FONTS = {}
_TEXT = {}
_PANELS = {}
_ALPHA = {}


# ----------------------------------------------------------------- primitives
def font(size, serif=False, bold=True):
    key = (size, serif, bold)
    f = _FONTS.get(key)
    if f is None:
        base = Path(pygame.font.match_font("arial") or "").parent
        if serif:
            names = ("palab.ttf", "timesbd.ttf")
        elif bold:
            names = ("seguisb.ttf", "arialbd.ttf")
        else:
            names = ("segoeui.ttf", "arial.ttf")
        for n in names:
            p = base / n
            if p.is_file():
                f = pygame.font.Font(str(p), size)
                break
        if f is None:
            f = pygame.font.SysFont("arial", size, bold=bold)
        _FONTS[key] = f
    return f


def _text_img(s, size, color, serif, bold):
    key = (s, size, color, serif, bold)
    img = _TEXT.get(key)
    if img is None:
        if len(_TEXT) > 1100:
            _TEXT.clear()
        img = font(size, serif, bold).render(s, True, color)
        _TEXT[key] = img
    return img


def draw_text(surf, s, pos, size, color=IVORY, align="topleft", serif=False, bold=True, shadow=False):
    img = _text_img(s, size, color, serif, bold)
    rect = img.get_rect(**{align: (round(pos[0]), round(pos[1]))})
    if shadow:
        surf.blit(_text_img(s, size, (6, 8, 12), serif, bold), rect.move(1, 1))
    surf.blit(img, rect)
    return rect


def fit(s, size, max_w, serif=False, bold=True, min_size=11):
    while size > min_size and font(size, serif, bold).size(s)[0] > max_w:
        size -= 1
    if font(size, serif, bold).size(s)[0] > max_w:
        while len(s) > 1 and font(size, serif, bold).size(s + "…")[0] > max_w:
            s = s[:-1]
        s = s.rstrip() + "…"
    return s, size


def fill_alpha(surf, rect, rgba, radius=0):
    key = (rect.w, rect.h, rgba, radius)
    img = _ALPHA.get(key)
    if img is None:
        if len(_ALPHA) > 320:
            _ALPHA.clear()
        img = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(img, rgba, (0, 0, rect.w, rect.h), border_radius=radius)
        _ALPHA[key] = img
    surf.blit(img, rect.topleft)


def glass(surf, rect, alpha=216, accent=GOLD, radius=10, brackets=True):
    """Tấm kính tối có viền vàng mảnh và 4 góc khảm."""
    key = (rect.w, rect.h, alpha, accent, radius, brackets)
    img = _PANELS.get(key)
    if img is None:
        if len(_PANELS) > 160:
            _PANELS.clear()
        w, h = rect.size
        img = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            t = y / max(1, h - 1)
            c = (int(14 + 12 * (1 - t)), int(19 + 12 * (1 - t)), int(27 + 13 * (1 - t)), alpha)
            pygame.draw.line(img, c, (0, y), (w, y))
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=radius)
        img.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        pygame.draw.rect(img, (*accent, 120), (0, 0, w, h), 1, border_radius=radius)
        if brackets:
            col = (*accent, 210)
            ck = 9
            for cx, cy, sx, sy in ((3, 3, 1, 1), (w - 4, 3, -1, 1), (3, h - 4, 1, -1), (w - 4, h - 4, -1, -1)):
                pygame.draw.line(img, col, (cx, cy), (cx + ck * sx, cy), 2)
                pygame.draw.line(img, col, (cx, cy), (cx, cy + ck * sy), 2)
        _PANELS[key] = img
    surf.blit(img, rect.topleft)


def chip(surf, rect, label, color, size=11):
    fill_alpha(surf, rect, (*color, 46), rect.h // 2)
    pygame.draw.rect(surf, color, rect, 1, border_radius=rect.h // 2)
    draw_text(surf, label, rect.center, size, color, "center")


def seal(surf, rect, label, bg=(166, 36, 32), border=(240, 196, 126)):
    """Ấn triện son đỏ kiểu võ hiệp cổ."""
    fill_alpha(surf, rect, (*bg, 232), 4)
    pygame.draw.rect(surf, border, rect, 1, border_radius=4)
    pygame.draw.rect(surf, (238, 124, 108), rect.inflate(-4, -4), 1, border_radius=2)
    draw_text(surf, label, rect.center, 11, IVORY, "center", serif=True, shadow=True)


def pill_seq(surf, x, y, steps, color=GOLD):
    """Vẽ chuỗi cử chỉ dạng thẻ bước [A] → [B] cực dễ nhìn."""
    cx = x
    for idx, step in enumerate(steps):
        if idx > 0:
            draw_text(surf, "→", (cx + 2, y + 10), 12, GOLD_DIM, "midleft")
            cx += 15
        w = max(36, font(11).size(step)[0] + 12)
        r = pygame.Rect(cx, y, w, 20)
        fill_alpha(surf, r, (*color, 36), 5)
        pygame.draw.rect(surf, color, r, 1, border_radius=5)
        draw_text(surf, step, r.center, 11, IVORY, "center")
        cx += w + 3
    return cx


@lru_cache(maxsize=160)
def hand_icon(kind, size, color):
    """Biểu tượng bàn tay vẽ vector: 1/2/3 ngón, 'palm' xòe tay, 'swipe' vung tay, 'fist' nắm tay."""
    S = size * 4
    art = pygame.Surface((S, S), pygame.SRCALPHA)

    def R(x, y, w, h, r):
        pygame.draw.rect(art, color, (round(x * S), round(y * S), round(w * S), round(h * S)),
                         border_radius=max(1, round(r * S)))

    def C(x, y, r):
        pygame.draw.circle(art, color, (round(x * S), round(y * S)), max(1, round(r * S)))

    def carve(p, q, w):
        pygame.draw.line(art, (0, 0, 0, 0), (round(p[0] * S), round(p[1] * S)),
                         (round(q[0] * S), round(q[1] * S)), max(1, round(w * S)))

    fw = .105
    xs = (.27, .395, .52, .645)
    tops = (.14, .06, .12, .22)
    if kind in (1, 2, 3, "palm", "swipe"):
        up = {1: (0,), 2: (0, 1), 3: (0, 1, 2), "palm": (0, 1, 2, 3), "swipe": (0, 1, 2, 3)}[kind]
        R(.24, .50, .52, .38, .12)
        for i, x in enumerate(xs):
            if i in up:
                R(x, tops[i], fw, .58 - tops[i], fw / 2)
            else:
                R(x, .42, fw, .17, fw / 2)
        if kind == "palm":
            pygame.draw.line(art, color, (round(.27 * S), round(.74 * S)), (round(.09 * S), round(.54 * S)),
                             round(.10 * S))
            C(.09, .54, .05)
        if kind == "swipe":
            for y, ln in ((.40, .20), (.56, .15), (.72, .19)):
                R(.01, y, ln, .045, .02)
                R(.99 - ln, y, ln, .045, .02)
    elif kind == "fist":
        R(.22, .36, .56, .50, .14)
        for cx in (.315, .445, .575, .705):
            C(cx, .37, .072)
        for x in (.38, .51, .64):
            carve((x, .30), (x, .52), .022)
        carve((.25, .66), (.66, .66), .028)
    else:
        C(.5, .5, .22)
    return pygame.transform.smoothscale(art, (size, size))


@lru_cache(maxsize=160)
def glyph(idx, color, size=32):
    g = skill_glyph(idx, color)
    return g if size == 32 else pygame.transform.smoothscale(g, (size, size))


def pose_icon(pose):
    return {"point": 1, "light": 2, "heavy": 3, "palm": "palm", "swipe": "swipe", "fist": "fist"}.get(pose)


# ----------------------------------------------------------------- HUD
class ModernHUD:
    def __init__(self, view):
        self.view = view
        self.control = "1hand"
        self._trail = 100.0
        self._last_time = None
        self.f1_rect = pygame.Rect(32, 684, 165, 18)
        self._evt_idx = 0
        self.combo_count = 0
        self.max_combo = 0
        self.combo_until = 0.0
        self.combo_pop = 0.0
        self.callout = None
        self.callout_until = 0.0
        self._last_action = None
        self._ink_band = None

    @property
    def f(self):
        return self.view.frame

    # ------------------------------------------------------------ helpers
    def bottom_backdrop(self):
        """Lớp mực loang siêu mượt ở mép dưới giúp HUD nổi bật trên mọi địa hình."""
        if self._ink_band is None:
            h = 168
            band = pygame.Surface((1280, h), pygame.SRCALPHA)
            for y in range(h):
                t = (y / max(1, h - 1)) ** 1.6
                pygame.draw.line(band, (8, 11, 16, round(132 * t)), (0, y), (1280, y))
            self._ink_band = band
        self.f.blit(self._ink_band, (0, 720 - self._ink_band.get_height()))

    def _tick(self, game):
        t = game.time
        dt = 0.0 if self._last_time is None else max(0.0, min(0.1, t - self._last_time))
        self._last_time = t
        hp = float(game.health)
        self._trail = hp if hp >= self._trail else max(hp, self._trail - 38.0 * dt)
        if self.combo_pop > 0.0:
            self.combo_pop = max(0.0, self.combo_pop - dt * 3.8)
        if self.combo_count and t > self.combo_until:
            self.combo_count = 0
        evts = getattr(game, "events", ())
        if len(evts) < self._evt_idx:
            self._evt_idx = 0
        for _, eff in evts[self._evt_idx:]:
            if eff in ("hit", "knock", "parry", "defeat"):
                self.combo_count += 1
                if self.combo_count > self.max_combo:
                    self.max_combo = self.combo_count
                self.combo_until = t + 3.6
                self.combo_pop = 1.0
                if eff == "parry":
                    self.callout = ("✦ GẠT CHUẨN · PHẢN CÔNG!", JADE)
                    self.callout_until = t + 1.4
            elif eff == "hurt":
                self.combo_count = 0
        self._evt_idx = len(evts)
        act = (game.action, game.active_form, game.active_martial)
        if act != self._last_action:
            self._last_action = act
            if game.action == "sword_form" and game.active_form:
                self.callout = (f"✦ {game.active_form.name.upper()}", game.active_form.color)
                self.callout_until = t + 1.5
            elif game.action == "martial_form" and game.active_martial:
                self.callout = (f"✦ {game.active_martial.name.upper()}", AMBER)
                self.callout_until = t + 1.5
            elif game.action == "lien_hoan":
                self.callout = ("✦ TUYỆT KỸ · LIÊN HOÀN CƯỚC", CRIMSON)
                self.callout_until = t + 2.0

    def _sword_bar(self, rect, portion, trail, top, bottom, marks=(), pulse=False, label=None, value=None, label_size=11):
        """Thanh Khí Huyết / Nội Lực vát chéo lưỡi kiếm kèm ánh kim lướt nhẹ."""
        f = self.f
        slant = min(9, rect.h // 2 + 2)
        outer = [
            (rect.x + slant, rect.y),
            (rect.right, rect.y),
            (rect.right - slant, rect.bottom),
            (rect.x, rect.bottom),
        ]
        pygame.draw.polygon(f, (16, 18, 24), outer)
        portion = max(0.0, min(1.0, portion))
        trail = max(0.0, min(1.0, trail))
        ix, iy, iw, ih = rect.x + 2, rect.y + 2, rect.w - 4, rect.h - 4
        isl = max(2, slant - 1)

        def poly(frac):
            w = max(0, round((iw - isl) * frac))
            if w <= 0:
                return None
            return [(ix + isl, iy), (ix + isl + w, iy), (ix + w, iy + ih), (ix, iy + ih)]

        if trail > portion + 0.004:
            tp = poly(trail)
            if tp:
                pygame.draw.polygon(f, (242, 224, 192), tp)
        fp = poly(portion)
        if fp:
            pygame.draw.polygon(f, bottom, fp)
            mid_h = max(2, ih // 2)
            w = round((iw - isl) * portion)
            hi = [(ix + isl, iy), (ix + isl + w, iy), (ix + isl // 2 + w, iy + mid_h), (ix + isl // 2, iy + mid_h)]
            pygame.draw.polygon(f, top, hi)
            # Animated metallic sheen
            if w > 26:
                phase = (pygame.time.get_ticks() * 0.00055) % 1.4
                if phase < 1.0:
                    sx = ix + isl + round(phase * (w - 18))
                    sh = pygame.Surface((20, ih), pygame.SRCALPHA)
                    pygame.draw.polygon(sh, (255, 250, 232, 62), [(6, 0), (18, 0), (12, ih), (0, ih)])
                    f.blit(sh, (sx, iy))
        for m in marks:
            mx = ix + round((iw - isl) * m) + isl // 2
            pygame.draw.line(f, (12, 14, 18), (mx + 2, iy + 1), (mx - 2, iy + ih - 1), 1)
        edge = (176, 146, 96)
        if pulse:
            k = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.012)
            edge = (round(176 + 75 * k), round(146 - 76 * k), round(96 - 46 * k))
        pygame.draw.polygon(f, edge, outer, 1)
        if label:
            draw_text(f, label, (rect.x + slant + 5, rect.centery), label_size, (238, 228, 210), "midleft", shadow=True)
        if value is not None:
            draw_text(f, value, (rect.right - slant - 4, rect.centery), label_size + 1, IVORY, "midright", shadow=True)

    # ------------------------------------------------------------ top-left
    def player_card(self, game):
        f = self.f
        self._tick(game)
        r = pygame.Rect(20, 16, 336, 112)
        glass(f, r)
        cx, cy = 67, 72
        # Rotating antique brass compass ring around portrait
        ang = pygame.time.get_ticks() * 0.0007
        pygame.draw.circle(f, (26, 24, 22), (cx, cy), 34)
        for i in range(8):
            a = ang + i * (math.tau / 8)
            p1 = (cx + round(36 * math.cos(a)), cy + round(36 * math.sin(a)))
            p2 = (cx + round(40 * math.cos(a)), cy + round(40 * math.sin(a)))
            pygame.draw.line(f, GOLD_DIM if i % 2 else GOLD, p1, p2, 2 if i % 2 == 0 else 1)
        portrait = self.view.status_portrait(game)
        f.blit(portrait, portrait.get_rect(center=(cx, cy)))
        pygame.draw.circle(f, GOLD, (cx, cy), 33, 2)
        pygame.draw.circle(f, (118, 90, 52), (cx, cy), 37, 1)

        draw_text(f, "Trần Bách", (116, 20), 22, IVORY, serif=True, shadow=True)
        if game.mounted:
            st_lbl, st_bg = "MÃ", (168, 96, 34)
        elif game.boxing:
            st_lbl, st_bg = "QUYỀN", (44, 96, 138)
        else:
            st_lbl, st_bg = "KIẾM", (166, 36, 32)
        seal(f, pygame.Rect(r.right - 68, 21, 56, 23), st_lbl, bg=st_bg)

        low = game.health <= 30
        self._sword_bar(pygame.Rect(114, 50, 228, 18), game.health / 100.0, self._trail / 100.0,
                        (236, 102, 82), (176, 46, 40), marks=[i / 10 for i in range(1, 10)], pulse=low,
                        label="KHÍ HUYẾT", value=str(max(0, int(game.health))))
        sta_low = game.stamina < 29
        self._sword_bar(pygame.Rect(114, 72, 228, 15), game.stamina / 100.0, 0.0,
                        (254, 224, 146) if not sta_low else (255, 192, 112),
                        (212, 160, 74) if not sta_low else (226, 118, 54),
                        marks=(0.18, 0.44), label="NỘI LỰC", label_size=10)

        if game.practicing:
            draw_text(f, "Tập sự · An Nghĩa Đường", (116, 94), 12, MUTED, bold=False)
        else:
            from game.campaign import GEAR, WEAPONS
            from game.wardrobe import COATS
            pygame.draw.circle(f, COATS[game.outfit], (122, 101), 5)
            pygame.draw.circle(f, (188, 178, 156), (122, 101), 5, 1)
            name, size = fit(GEAR[0][2][game.outfit], 12, 104, bold=False)
            draw_text(f, name, (132, 93), size, MUTED, bold=False)
            wname, wsize = fit(WEAPONS[game.weapon], 12, 102, bold=False)
            draw_text(f, wname, (r.right - 14, 93), wsize, GOLD, "topright", bold=False)

    # ------------------------------------------------------------ combo & callout
    def combo_widget(self, game):
        """Bộ đếm Liên Kích + Danh hiệu thư pháp & Tên tuyệt chiêu khi ra đòn."""
        f = self.f
        t = game.time
        if self.combo_count >= 2 and t <= self.combo_until:
            r = pygame.Rect(1046, 142, 214, 82)
            if self.combo_count >= 8:
                rank, col = "TUYỆT ĐỈNH", CRIMSON
            elif self.combo_count >= 5:
                rank, col = "PHÁ TRẬN", GOLD_BRIGHT
            elif self.combo_count >= 3:
                rank, col = "NHƯ PHONG", JADE
            else:
                rank, col = "NHẬP THẾ", IVORY
            glass(f, r, alpha=216, accent=col, radius=10, brackets=True)
            pop = round(self.combo_pop * 6)
            draw_text(f, str(self.combo_count), (r.x + 22, r.y + 8 - pop // 2), 40 + pop, col, serif=True, shadow=True)
            draw_text(f, "LIÊN KÍCH", (r.x + 76, r.y + 15), 12, MUTED)
            draw_text(f, rank, (r.x + 76, r.y + 32), 17, col, serif=True, shadow=True)
            rem = max(0.0, min(1.0, (self.combo_until - t) / 3.6))
            pygame.draw.rect(f, (30, 32, 38), (r.x + 14, r.bottom - 12, r.w - 28, 4), border_radius=2)
            pygame.draw.rect(f, col, (r.x + 14, r.bottom - 12, round((r.w - 28) * rem), 4), border_radius=2)
        if self.callout and t <= self.callout_until:
            txt, col = self.callout
            w = max(210, font(16, serif=True).size(txt)[0] + 44)
            cr = pygame.Rect(640 - w // 2, 134, w, 34)
            glass(f, cr, alpha=228, accent=col, radius=17, brackets=False)
            draw_text(f, txt, cr.center, 16, col, "center", serif=True, shadow=True)

    # ------------------------------------------------------------ top-right
    def quest_card(self, game, goal, tag):
        f = self.f
        r = pygame.Rect(906, 16, 354, 110)
        glass(f, r)
        draw_text(f, f"MÀN {game.level}/5", (924, 24), 12, GOLD)
        for i in range(5):
            x = 1004 + i * 15
            pts = [(x, 27), (x + 5, 32), (x, 37), (x - 5, 32)]
            if i < game.level:
                pygame.draw.polygon(f, GOLD, pts)
            else:
                pygame.draw.polygon(f, (84, 86, 88), pts, 1)
        draw_text(f, tag, (r.right - 16, 24), 12, MUTED, "topright", bold=False)
        name, size = fit(game.scene.name, 22, 318, serif=True)
        draw_text(f, name, (924, 43), size, IVORY, serif=True, shadow=True)
        pygame.draw.line(f, (104, 86, 58), (924, 78), (r.right - 16, 78))
        pygame.draw.polygon(f, GOLD, [(931, 90), (937, 96), (931, 102), (925, 96)])
        g, gs = fit(goal, 15, 292)
        draw_text(f, g, (946, 96), gs, GOLD, "midleft")

    # ------------------------------------------------------------ bottom-left
    def gesture_card(self, game, confirmation):
        f = self.f
        r = pygame.Rect(20, 584, 286, 122)
        glass(f, r)
        if game.mounted:
            rows = ((1, "1 ngón", "Điều khiển ngựa"), ("palm", "Thả tay", "Dừng cả đội"),
                    (3, "3 ngón", "Chồm hai chân trước"))
        elif self.control == "2hand":
            rows = ((1, "Tay TRÁI", "Lệch trái/phải đi · Xòe đỡ"), (3, "Tay PHẢI", "2 ngón nhẹ · 3 ngón nặng"),
                    ("fist", "Nắm tay phải", "Đổi Quyền ↔ Kiếm"))
        else:
            rows = ((1, "1 ngón", "Đi · Tương tác"), ("palm", "Xòe tay giữ yên", "Đỡ đòn"),
                    ("fist", "Nắm tay giữa khung", "Đổi Quyền ↔ Kiếm"))
        for i, (icon, title, desc) in enumerate(rows):
            y = r.y + 8 + i * 30
            f.blit(hand_icon(icon, 22, GOLD), (r.x + 12, y + 2))
            draw_text(f, title, (r.x + 44, y), 13, IVORY)
            d, ds = fit(desc, 12, r.w - 56, bold=False)
            draw_text(f, d, (r.x + 44, y + 14), ds, MUTED, bold=False)
        pygame.draw.line(f, (72, 62, 46), (r.x + 12, r.bottom - 26), (r.right - 12, r.bottom - 26))
        chip(f, pygame.Rect(r.x + 12, r.bottom - 21, 26, 15), "F1", GOLD, 10)
        draw_text(f, "Cẩm nang chiêu thức", (r.x + 46, r.bottom - 14), 11, GOLD, "midleft", bold=False)
        self.f1_rect = pygame.Rect(r.x + 10, r.bottom - 24, 175, 20)
        if confirmation > 0.01:
            pygame.draw.rect(f, (36, 38, 42), (r.x + 12, r.bottom - 4, r.w - 24, 3))
            pygame.draw.rect(f, GOLD, (r.x + 12, r.bottom - 4, round((r.w - 24) * min(1.0, confirmation)), 3))

    # ------------------------------------------------------------ docks
    def _dock(self, label):
        r = pygame.Rect(DOCK_X, 612, DOCK_W, 94)
        glass(self.f, r, alpha=224)
        draw_text(self.f, label, (r.x + 18, r.y + 6), 10, GOLD_DIM)
        return r

    def _link_timer(self, game, r):
        if game.link_source and game.time <= game.link_until and game.link_duration:
            remain = max(0.0, min(1.0, (game.link_until - game.time) / game.link_duration))
            draw_text(self.f, "NHỊP NỐI", (r.right - 128, r.y + 5), 10, GOLD, "topright")
            pygame.draw.rect(self.f, (40, 40, 44), (r.right - 120, r.y + 9, 104, 4), border_radius=2)
            pygame.draw.rect(self.f, GOLD, (r.right - 120, r.y + 9, round(104 * remain), 4), border_radius=2)

    def _slot(self, rect, glyph_idx, hand, name, hint, state, color, lock=None, remain=None, wide=False):
        f = self.f
        ready, active, locked = state == "ready", state == "active", state == "locked"
        edge_col = GOLD_BRIGHT if active else color if ready else (74, 92, 98)
        if ready or active:
            fill_alpha(f, rect.inflate(8, 8), (*edge_col, 38), 10)
        bg = (62, 54, 34, 236) if active else (40, 58, 56, 236) if ready else (23, 31, 38, 226)
        fill_alpha(f, rect, bg, 8)
        pygame.draw.rect(f, edge_col, rect, 2 if (ready or active) else 1, border_radius=8)
        ic = GOLD_BRIGHT if active else color if ready else (206, 204, 194)
        if wide:
            if hand is not None:
                f.blit(hand_icon(hand, 24, ic), (rect.x + 8, rect.y + 20))
            tx = rect.x + (37 if hand is not None else 12)
            max_tw = rect.w - (72 if glyph_idx is not None else 44)
            n, ns = fit(name, 13, max_tw, min_size=10)
            draw_text(f, n, (tx, rect.y + 13), ns, IVORY if not locked else MUTED)
            h, hs = fit(hint, 11, max_tw, bold=False, min_size=10)
            draw_text(f, h, (tx, rect.y + 34), hs, GOLD if (ready or active) else MUTED, bold=False)
            if glyph_idx is not None:
                f.blit(glyph(glyph_idx, ic, 26), (rect.right - 32, rect.y + 20))
        else:
            if hand is not None:
                f.blit(hand_icon(hand, 22, ic), (rect.x + 7, rect.y + 6))
            if glyph_idx is not None:
                f.blit(glyph(glyph_idx, ic, 29), (rect.right - 36, rect.y + 4))
            n, ns = fit(name, 12, rect.w - 6)
            draw_text(f, n, (rect.centerx, rect.y + 36), ns, IVORY if not locked else MUTED, "midtop")
            h, hs = fit(hint, 11, rect.w - 6, bold=False)
            draw_text(f, h, (rect.centerx, rect.y + 49), hs, GOLD if (ready or active) else MUTED, "midtop", bold=False)
        if remain is not None and ready:
            pygame.draw.rect(f, color, (rect.x + 6, rect.bottom - 5, round((rect.w - 12) * max(0, min(1, remain))), 3),
                             border_radius=1)
        if locked:
            fill_alpha(f, rect, (8, 10, 14, 168), 8)
            draw_text(f, f"Màn {lock}", rect.center, 13, GOLD_DIM, "center")

    def weapon_dock(self, game):
        from game.campaign import SWORD_FORMS
        r = self._dock("KIẾM PHÁP  ·  CỬ CHỈ → CHIÊU")
        self._link_timer(game, r)
        near = any(abs(e.x - game.x) < 260 for e in game.living)
        available = game.available_forms
        y = r.y + 22
        basics = (("Kiếm chớp", "2 ngón", 2, 0, "light"),
                  ("Phá sơn", "3 ngón", 3, 1, "heavy"),
                  ("Hồi phong", "Xòe → Vung", "swipe", 2, "dodge"))
        x = r.x + 14
        for name, hint, hand, gi, action in basics:
            st = "active" if game.action == action else "idle"
            self._slot(pygame.Rect(x, y, SLOT_W, SLOT_H), gi, hand, name, hint, st, GOLD)
            x += SLOT_W + 5
        x += 9
        starts = {"parry": "Gạt", "dodge": "Né", "light": "2", "heavy": "3"}
        for i, form in enumerate(SWORD_FORMS):
            known = game.level >= form.unlock
            if game.action == "sword_form" and game.active_form is form:
                st = "active"
            elif known and form in available and near:
                st = "ready"
            else:
                st = "idle" if known else "locked"
            remain = (game.link_until - game.time) / game.link_duration if st == "ready" and game.link_duration else None
            self._slot(pygame.Rect(x, y, SLOT_W, SLOT_H), 3 + i, 2 if form.follow == "light" else 3, form.name,
                       f"{starts[form.source]} → {2 if form.follow == 'light' else 3}", st, form.color,
                       lock=form.unlock, remain=remain)
            x += SLOT_W + 5

    def boxing_dock(self, game):
        r = self._dock("QUYỀN PHÁP  ·  TAY KHÔNG")
        self._link_timer(game, r)
        y = r.y + 22
        moves = (("Jab / Cross", "2 ngón luân phiên", 2, 8, game.action == "light"),
                 ("Hook / Upper", "3 ngón luân phiên", 3, 9, game.action == "heavy"),
                 ("Thủ kín", "Xòe tay giữ yên", "palm", 10, game.guarding),
                 ("Lách né", "Vung tay ngang", "swipe", 11, game.action == "dodge"))
        for i, (name, hint, hand, gi, active) in enumerate(moves):
            if active and gi in (8, 9) and game.boxing_move:
                name = game.boxing_move.name
            self._slot(pygame.Rect(r.x + 16 + i * 166, y, 156, SLOT_H), gi, hand, name, hint,
                       "active" if active else "idle", GOLD, wide=True)

    def mounted_dock(self, game):
        r = self._dock("CƯỠI NGỰA")
        y = r.y + 22
        acts = (("Đi / Dừng", "1 ngón lệch trái/phải", 1, game.moving),
                ("Chồm ngựa", "3 ngón", 3, bool(game.horse_rear_time)),
                ("Xuống ngựa", "1 ngón tại cọc", 1, abs(game.x - self.view_lookout()) < 96))
        for i, (name, hint, hand, active) in enumerate(acts):
            self._slot(pygame.Rect(r.x + 16 + i * 222, y, 212, SLOT_H), None, hand, name, hint,
                       "active" if active else "idle", GOLD, wide=True)

    @staticmethod
    def view_lookout():
        from game.campaign_data import PASS_LOOKOUT
        return PASS_LOOKOUT

    def practice_dock(self, game):
        r = self._dock("LUYỆN CỬ CHỈ")
        y = r.y + 22
        for i, name in enumerate(("Đá xoay", "Lộn vai")):
            self._slot(pygame.Rect(r.x + 16 + i * 336, y, 326, SLOT_H), 2, "swipe", name, "Xòe tay rồi vung",
                       "active" if game.practice_hits == i else "idle", GOLD, wide=True)

    def kick_strip(self, game):
        from game.campaign import MARTIAL_MOVES
        f = self.f
        r = pygame.Rect(DOCK_X, 574, DOCK_W, 33)
        glass(f, r, alpha=212, radius=8, brackets=False)
        names = ("Đá hậu xoay", "Đá thẳng", "Đá vòng", "Lộn ngang")
        hints = ("3 → Vung", "2 → Vung", "Đỡ → Vung", "Né → Vung")
        icons = (13, 12, 14, 15)
        cw = r.w // 5
        prompt = None
        for i, (move, nm, ht, ic) in enumerate(zip(MARTIAL_MOVES, names, hints, icons)):
            x = r.x + i * cw
            active = game.action == "martial_form" and game.active_martial is move
            ready = game.link_source == move.source and game.time <= game.link_until
            col = GOLD_BRIGHT if active else GOLD if ready else (170, 172, 168)
            if ready or active:
                fill_alpha(f, pygame.Rect(x + 3, r.y + 3, cw - 6, r.h - 6), (*GOLD, 44), 6)
                pygame.draw.rect(f, GOLD, (x + 3, r.y + 3, cw - 6, r.h - 6), 1, border_radius=6)
            f.blit(glyph(ic, col, 22), (x + 9, r.y + 5))
            draw_text(f, nm, (x + 36, r.y + 3), 12, IVORY if (ready or active) else (206, 206, 200))
            draw_text(f, ht, (x + 36, r.y + 17), 11, col, bold=False)
            if ready and game.action not in ("martial_form", "lien_hoan"):
                prompt = f"Vung tay · {move.name}"
        x = r.x + 4 * cw
        unlocked = game.lien_hoan_unlocked
        active = game.action == "lien_hoan"
        col = GOLD_BRIGHT if active else (170, 172, 168) if unlocked else (96, 98, 100)
        f.blit(glyph(14, col, 22), (x + 9, r.y + 5))
        draw_text(f, "Liên Hoàn Cước", (x + 36, r.y + 3), 12, IVORY if unlocked else MUTED)
        draw_text(f, "3 → Thả → 3" if unlocked else "Chưa mở", (x + 36, r.y + 17), 11, col, bold=False)
        if prompt:
            draw_text(f, prompt, (DOCK_X + DOCK_W // 2, r.y - 5), 15, GOLD, "midbottom", shadow=True)

    # ------------------------------------------------------------ webcam
    def webcam(self, camera, status, waiting, confirmation, lane, dialogue=False, pose=""):
        f = self.f
        live = camera is not None and not waiting
        r = pygame.Rect(1046, 366 if dialogue else 548, 214, 158)
        # Reactive aura color by live hand gesture
        if not live:
            accent = AMBER
        elif pose in ("swipe",):
            accent = CRIMSON
        elif pose in ("light", "heavy"):
            accent = GOLD_BRIGHT
        elif pose == "palm":
            accent = JADE
        else:
            accent = (128, 198, 168)
        if live and pose in ("light", "heavy", "swipe", "palm"):
            fill_alpha(f, r.inflate(8, 8), (*accent, 34), 12)
        glass(f, r, alpha=228, accent=accent)
        k = 0.5 + 0.5 * math.sin(pygame.time.get_ticks() * 0.006)
        dot = tuple(round(c * (0.55 + 0.45 * k)) for c in accent)
        pygame.draw.circle(f, dot, (r.x + 15, r.y + 12), 4)
        draw_text(f, "WEBCAM", (r.x + 26, r.y + 5), 11, MUTED)
        tag = {"2hand": "2 TAY", "1hand": "1 TAY"}.get(self.control, "")
        if tag:
            draw_text(f, tag, (r.right - 12, r.y + 5), 11, GOLD, "topright")
        feed = pygame.Rect(r.x + 11, r.y + 22, 192, 108)
        if live:
            f.blit(pygame.transform.smoothscale(camera, feed.size), feed)
            if self.control == "2hand":
                x = feed.centerx
                for yy in range(feed.y + 4, feed.bottom - 4, 8):
                    pygame.draw.line(f, (210, 200, 170), (x, yy), (x, yy + 3))
                draw_text(f, "TRÁI · ĐI/ĐỠ", (feed.x + 6, feed.y + 4), 10, JADE, shadow=True)
                draw_text(f, "PHẢI · ĐÁNH", (feed.right - 6, feed.y + 4), 10, GOLD, "topright", shadow=True)
            else:
                xa, xb = feed.x + round(.39 * feed.w), feed.x + round(.61 * feed.w)
                zone = (feed.x, xa, xb, feed.right)
                i = max(-1, min(1, lane)) + 1
                fill_alpha(f, pygame.Rect(zone[i], feed.y, zone[i + 1] - zone[i], feed.h), (*GOLD, 34))
                for x in (xa, xb):
                    pygame.draw.line(f, (221, 206, 171), (x, feed.y), (x, feed.bottom - 1))
            if confirmation > 0.01:
                pygame.draw.rect(f, (30, 30, 34), (feed.x, feed.bottom - 5, feed.w, 5))
                pygame.draw.rect(f, GOLD, (feed.x, feed.bottom - 5, round(feed.w * min(1.0, confirmation)), 5))
            pygame.draw.rect(f, (122, 168, 148), feed, 1)
        else:
            pygame.draw.rect(f, (16, 20, 26), feed)
            pygame.draw.rect(f, (110, 86, 54), feed, 1)
            rr = 8 + round(6 * k)
            pygame.draw.circle(f, (108, 72, 40), feed.center, rr, 2)
            pygame.draw.circle(f, AMBER, feed.center, 4)
            draw_text(f, "Đang tìm webcam…", (feed.centerx, feed.y + 22), 13, AMBER, "center")
            draw_text(f, "Cắm cam · tắt app khác đang dùng cam", (feed.centerx, feed.bottom - 18), 10, MUTED, "center",
                      bold=False)
        chip_rect = pygame.Rect(r.x + 11, r.y + 134, 192, 18)
        label = status.replace("Đưa bàn tay vào khung", "Đưa tay vào khung")
        for pre in ("LSTM giả lập · ", "LSTM · "):
            label = label.replace(pre, "")
        if not live:
            label = "Chờ webcam"
        fill_alpha(f, chip_rect, (22, 30, 36, 220), 9)
        pygame.draw.rect(f, (JADE if live else AMBER), chip_rect, 1, border_radius=9)
        icon = pose_icon(pose) if live else None
        tx = chip_rect.centerx
        if icon is not None:
            f.blit(hand_icon(icon, 14, GOLD), (chip_rect.x + 8, chip_rect.y + 2))
            tx = chip_rect.centerx + 8
        label, ls = fit(label, 12, chip_rect.w - 36, min_size=10)
        draw_text(f, label, (tx, chip_rect.centery), ls, IVORY if live else AMBER, "center")

    # ------------------------------------------------------------ secondary HUD
    def river_pass_badge(self):
        r = pygame.Rect(20, 132, 172, 32)
        glass(self.f, r, alpha=216, accent=JADE, radius=8, brackets=False)
        self.view.actor("fish_pass", 39, 158, 24, 1, (255, 255, 255))
        draw_text(self.f, "Thẻ cá ven phá", (58, 148), 13, IVORY, "midleft")

    def storm_atmosphere(self, game):
        """Hiệu ứng Bão Đêm, Mưa Gió, Sấm Chớp và Tàn Lửa siêu nhẹ (60+ FPS) cho Màn 4 & Màn 5."""
        f = self.f
        t = game.time
        phase2 = bool(getattr(game, "boss_phase2", False))
        # Pre-allocated non-SRCALPHA storm tint (fast surface-alpha blit, zero horizontal seam)
        if not hasattr(self, "_storm_veil"):
            self._storm_veil = pygame.Surface((1280, 720))
            self._storm_veil.fill((14, 20, 34))
            self._flash_veil = pygame.Surface((1280, 720))
            self._flash_veil.fill((212, 228, 250))
            self._rage_edge = pygame.Surface((1280, 12))
            self._rage_edge.fill((208, 48, 40))
        self._storm_veil.set_alpha(44 if not phase2 else 58)
        f.blit(self._storm_veil, (0, 0))
        # Periodic lightning flash across sky
        cycle = t % 6.4
        if cycle < 0.14 or (0.20 < cycle < 0.27):
            self._flash_veil.set_alpha(42 if cycle < 0.14 else 22)
            f.blit(self._flash_veil, (0, 0))
            if cycle < 0.10:
                bx = 260 + round(((int(t // 6.4) * 317) % 760))
                pts = [(bx, 0), (bx - 22, 74), (bx + 14, 142), (bx - 18, 228), (bx + 8, 295)]
                pygame.draw.lines(f, (236, 246, 255), False, pts, 2)
        # Fast slanted rain streaks
        rain_col = (176, 198, 218) if not phase2 else (196, 186, 204)
        for i in range(44):
            rx = ((i * 97 + int(t * (540 + (i % 3) * 90))) % 1360) - 40
            ry = ((i * 73 + int(t * (780 + (i % 4) * 85))) % 760) - 20
            ln = 18 + (i % 3) * 7
            pygame.draw.line(f, rain_col, (rx, ry), (rx - ln // 2, ry + ln), 1)
        # Glowing battle embers drifting across the pier/deck
        ember_n = 22 if phase2 else 14
        for i in range(ember_n):
            ex = ((i * 131 + int(t * (115 + (i % 5) * 28))) % 1320) - 20
            ey = 650 - ((i * 59 + int(t * (42 + (i % 4) * 14))) % 430) + round(8 * math.sin(t * 3.2 + i))
            ec = (255, 168, 72) if i % 2 == 0 else (246, 94, 54)
            pygame.draw.circle(f, ec, (ex, ey), 2 if i % 3 else 3)
        if phase2:
            k = 0.5 + 0.5 * math.sin(t * 7.5)
            self._rage_edge.set_alpha(round(32 + 34 * k))
            f.blit(self._rage_edge, (0, 0))
            f.blit(self._rage_edge, (0, 708))

    def boss_bar(self, name, health, max_health, phase2=False):
        r = pygame.Rect(392, 16, 496, 62)
        accent = (244, 72, 58) if phase2 else CRIMSON
        if phase2:
            fill_alpha(self.f, r.inflate(8, 8), (220, 48, 40, 42), 12)
        glass(self.f, r, alpha=232, accent=accent)
        draw_text(self.f, name, (r.x + 16, r.y + 6), 19, IVORY, "topleft", serif=True, shadow=True)
        if phase2:
            chip(self.f, pygame.Rect(r.right - 134, r.y + 8, 118, 20), "PHA II · BÃO NỘ", GOLD_BRIGHT, 10)
        else:
            chip(self.f, pygame.Rect(r.right - 102, r.y + 8, 86, 20), "ĐẠI TƯỚNG", CRIMSON, 10)
        pct = max(0.0, min(1.0, health / max(1, max_health)))
        self._sword_bar(pygame.Rect(r.x + 16, r.y + 35, r.w - 32, 16), pct, 0.0,
                        (255, 118, 82) if phase2 else (236, 98, 78),
                        (196, 36, 34) if phase2 else (176, 44, 38),
                        marks=(0.25, 0.5, 0.75), pulse=phase2,
                        value=f"{max(0, int(health))}/{int(max_health)}", label_size=10)

    def ending_card(self, game, title, line1, line2):
        """Bảng Kết Thúc & Chiến Tích Giang Hồ (Xếp hạng S / A / B) chuẩn ModernHUD."""
        f = self.f
        fill_alpha(f, pygame.Rect(0, 0, 1280, 720), (6, 8, 12, 198))
        panel = pygame.Rect(172, 118, 848, 484)
        glass(f, panel, alpha=244, accent=GOLD, radius=14, brackets=True)
        # Compute rank S / A / B
        score = game.defeated * 3 + game.parries * 15 + self.max_combo * 8 - game.retries * 18
        if score >= 85 or (game.parries >= 3 and game.retries == 0):
            rk, rk_title, rk_bg = "S", "ĐẠI HIỆP TAM GIANG", (176, 36, 32)
        elif score >= 45 or game.retries <= 1:
            rk, rk_title, rk_bg = "A", "HẢO HÁN GIANG HỒ", (168, 112, 34)
        else:
            rk, rk_title, rk_bg = "B", "NGHĨA SĨ AN NGHĨA", (44, 96, 138)

        seal(f, pygame.Rect(panel.x + 28, panel.y + 24, 64, 52), f"HẠNG {rk}", bg=rk_bg)
        draw_text(f, "HOÀN THÀNH CHIẾN DỊCH  ·  TAM GIANG HÙNG PHONG", (panel.x + 106, panel.y + 24), 12, GOLD)
        draw_text(f, title, (panel.x + 106, panel.y + 42), 30, GOLD_BRIGHT, serif=True, shadow=True)
        chip(f, pygame.Rect(panel.right - 208, panel.y + 34, 180, 26), rk_title, GOLD_BRIGHT, 11)
        pygame.draw.line(f, (112, 92, 60), (panel.x + 28, panel.y + 92), (panel.right - 28, panel.y + 92))

        draw_text(f, line1, (panel.centerx, panel.y + 124), 18, IVORY, "center", bold=False)
        draw_text(f, line2, (panel.centerx, panel.y + 156), 18, MUTED, "center", bold=False)

        # 4 stat tiles
        stats = (
            ("ĐỐI THỦ ĐÃ HẠ", str(game.defeated), GOLD_BRIGHT),
            ("LẦN GẠT CHUẨN", str(game.parries), JADE),
            ("LIÊN KÍCH CAO NHẤT", str(max(self.max_combo, 1)), AMBER),
            ("SỐ LẦN THỬ LẠI", str(game.retries), STEEL),
        )
        sw = 186
        sx0 = panel.x + 32
        for i, (lbl, val, col) in enumerate(stats):
            sr = pygame.Rect(sx0 + i * (sw + 14), panel.y + 214, sw, 98)
            glass(f, sr, alpha=224, accent=col, radius=10, brackets=False)
            draw_text(f, lbl, (sr.centerx, sr.y + 16), 11, MUTED, "midtop")
            draw_text(f, val, (sr.centerx, sr.y + 42), 34, col, "midtop", serif=True, shadow=True)

        # Footer action
        fill_alpha(f, pygame.Rect(panel.x + 120, panel.bottom - 88, panel.w - 240, 44), (36, 44, 52, 224), 10)
        pygame.draw.rect(f, GOLD, (panel.x + 120, panel.bottom - 88, panel.w - 240, 44), 1, border_radius=10)
        draw_text(f, "Thả tay rồi giữ 1 ngón ở giữa khung để về Võ Đường Chính",
                  (panel.centerx, panel.bottom - 66), 15, GOLD_BRIGHT, "center")

    def notice_banner(self, message, top):
        msg, sz = fit(message, 17, 560)
        w = max(220, font(sz).size(msg)[0] + 44)
        r = pygame.Rect(640 - w // 2, top, w, 38)
        glass(self.f, r, alpha=228, accent=GOLD, radius=10, brackets=True)
        draw_text(self.f, msg, r.center, sz, IVORY, "center", shadow=True)

    def chapter_banner(self, title):
        r = pygame.Rect(406, 130, 468, 66)
        glass(self.f, r, alpha=226, accent=GOLD, radius=10, brackets=True)
        draw_text(self.f, title, r.center, 26, GOLD_BRIGHT, "center", serif=True, shadow=True)

    def unlock_card(self, level, x, y, w):
        from game.campaign import SWORD_FORMS
        forms = self.view.new_forms(level)
        if not forms:
            return
        h = 46 + 52 * len(forms)
        r = pygame.Rect(x, y, w, h)
        glass(self.f, r, alpha=228, accent=GOLD)
        draw_text(self.f, "VỪA MỞ VÕ CÔNG", (r.x + 14, r.y + 10), 13, GOLD)
        for i, form in enumerate(forms):
            row = r.y + 36 + i * 52
            box = pygame.Rect(r.x + 12, row + 2, 40, 40)
            fill_alpha(self.f, box, (*form.color, 36), 8)
            pygame.draw.rect(self.f, form.color, box, 1, border_radius=8)
            self.f.blit(glyph(3 + SWORD_FORMS.index(form), form.color, 28), (box.x + 6, box.y + 6))
            draw_text(self.f, form.name, (r.x + 62, row + 1), 16, IVORY, serif=True)
            h_txt, hs = fit(form.hint, 12, r.w - 74, bold=False)
            draw_text(self.f, h_txt, (r.x + 62, row + 24), hs, MUTED, bold=False)

    def first_form_coach(self, game):
        from game.campaign import SWORD_FORMS
        sentry = game.first_form_sentry
        if game.time < game.first_form_until:
            title, tip, color = "Phản Nguyệt", "Đã nối chiêu · tiếp tục đón xe tù", JADE
            progress = 0.0
        elif sentry is None:
            return
        elif SWORD_FORMS[0] in game.available_forms:
            title, tip, color = "GIƠ 3 NGÓN", "Gạt thành công · nối Phản Nguyệt", GOLD_BRIGHT
            progress = (game.link_until - game.time) / max(0.01, game.link_duration)
        elif game.action == "sword_form":
            return
        elif sentry.state == "wind" and sentry.timer <= 0.24:
            title, tip, color = "XÒE TAY", "Gạt ngay lúc lưỡi kiếm lóe", GOLD_BRIGHT
            progress = sentry.timer / 0.24
        elif game.guarding and game.guard_age > 0.24:
            title, tip, color = "Thả tay", "Xòe lại ở nhịp kiếm lóe", IVORY
            progress = 0.0
        else:
            title, tip, color = "Tập Phản Nguyệt", "Chờ lính ra đòn, rồi xòe tay", IVORY
            progress = 0.0
        r = pygame.Rect(436, 138, 408, 82)
        glass(self.f, r, alpha=232, accent=color)
        box = pygame.Rect(r.x + 12, r.y + 13, 52, 54)
        fill_alpha(self.f, box, (*color, 40), 8)
        pygame.draw.rect(self.f, color, box, 2 if progress > 0 else 1, border_radius=8)
        self.f.blit(glyph(3, color, 34), (box.x + 9, box.y + 10))
        draw_text(self.f, title, (r.x + 76, r.y + 12), 19, color, serif=True)
        draw_text(self.f, tip, (r.x + 76, r.y + 40), 14, IVORY, bold=False)
        if progress > 0:
            self._sword_bar(pygame.Rect(r.x + 76, r.bottom - 16, r.w - 92, 8), progress, 0.0, color, GOLD_DIM)

    # ------------------------------------------------------------ F1 Guide Modal
    def guide_overlay(self, game):
        """Bảng Cẩm Nang Võ Công toàn màn hình (nhấn F1 để bật/tắt, tự tạm dừng trận)."""
        from game.campaign import SWORD_FORMS
        f = self.f
        fill_alpha(f, pygame.Rect(0, 0, 1280, 720), (6, 8, 12, 212))
        panel = pygame.Rect(58, 22, 1164, 676)
        glass(f, panel, alpha=246, accent=GOLD, radius=14, brackets=True)

        # Header
        seal(f, pygame.Rect(panel.x + 22, panel.y + 15, 36, 28), "VÕ")
        draw_text(f, "CẨM NANG VÕ CÔNG  ·  TAM GIANG HÙNG PHONG", (panel.x + 68, panel.y + 16), 22, GOLD_BRIGHT, serif=True, shadow=True)
        mode_str = "Đang dùng: 2 TAY KẾT HỢP" if self.control == "2hand" else "Đang dùng: 1 TAY CỔ ĐIỂN"
        chip(f, pygame.Rect(panel.right - 368, panel.y + 17, 188, 24), mode_str, JADE if self.control == "2hand" else GOLD, 11)
        chip(f, pygame.Rect(panel.right - 168, panel.y + 17, 144, 24), "F1 / ESC · ĐÓNG", GOLD, 11)
        pygame.draw.line(f, (112, 92, 60), (panel.x + 22, panel.y + 52), (panel.right - 22, panel.y + 52))

        # Quick-start top ribbon: 3 Easiest & Flashiest Combos
        qbar = pygame.Rect(panel.x + 22, panel.y + 60, panel.w - 44, 38)
        fill_alpha(f, qbar, (52, 40, 22, 226), 8)
        pygame.draw.rect(f, GOLD, qbar, 1, border_radius=8)
        pygame.draw.polygon(f, GOLD_BRIGHT, [(qbar.x + 17, qbar.centery - 5), (qbar.x + 22, qbar.centery),
                                             (qbar.x + 17, qbar.centery + 5), (qbar.x + 12, qbar.centery)])
        draw_text(f, "3 COMBO ĐẸP & DỄ NHẤT:", (qbar.x + 29, qbar.centery), 12, GOLD_BRIGHT, "midleft")
        qx = qbar.x + 196
        for steps, title, col in (
            (("2 ngón", "Vung"), "Đá thẳng", AMBER),
            (("2 ngón", "3 ngón"), "Liên Vân", GOLD),
            (("Xòe đỡ", "3 ngón"), "Phản Nguyệt", JADE),
        ):
            qx = pill_seq(f, qx, qbar.y + 9, steps, col)
            draw_text(f, title, (qx + 4, qbar.centery), 12, IVORY, "midleft")
            qx += font(12).size(title)[0] + 24

        # 2x2 Grid of cards
        c1 = pygame.Rect(panel.x + 22, panel.y + 108, 552, 266)
        c2 = pygame.Rect(panel.x + 590, panel.y + 108, 552, 266)
        c3 = pygame.Rect(panel.x + 22, panel.y + 384, 552, 268)
        c4 = pygame.Rect(panel.x + 590, panel.y + 384, 552, 268)

        # Card 1: Controls
        glass(f, c1, alpha=222, accent=JADE, radius=10, brackets=False)
        draw_text(f, "1. ĐIỀU KHIỂN WEBCAM & PHÍM TẮT", (c1.x + 16, c1.y + 11), 14, JADE)
        ctrl_rows = (
            (1, "Chế độ 1 Tay", "1 ngón trái/phải: Đi · Giữa: Tương tác · 2/3 ngón: Đánh"),
            (2, "Chế độ 2 Tay", "Tay TRÁI: Đi & Xòe đỡ · Tay PHẢI: 2/3/Vung/Nắm ra chiêu"),
            ("palm", "Xòe tay giữ yên", "Đỡ đòn · Gạt đúng lúc kiếm địch lóe sáng → Gạt chuẩn"),
            ("swipe", "Vung tay ngang", "Hồi phong / Lộn né · Hoặc nối Cước pháp khi sáng nhịp"),
            ("fist", "Nắm tay (giữa khung)", "Đổi nhanh giữa Kiếm pháp ↔ Quyền pháp (Tay không)"),
        )
        for i, (ic, t, d) in enumerate(ctrl_rows):
            ry = c1.y + 40 + i * 37
            f.blit(hand_icon(ic, 22, GOLD), (c1.x + 16, ry + 2))
            draw_text(f, t, (c1.x + 48, ry), 13, IVORY)
            dt_s, dsz = fit(d, 12, c1.w - 64, bold=False)
            draw_text(f, dt_s, (c1.x + 48, ry + 16), dsz, MUTED, bold=False)
        fill_alpha(f, pygame.Rect(c1.x + 14, c1.bottom - 33, c1.w - 28, 24), (24, 34, 42, 224), 6)
        draw_text(f, "Phím Tập luyện: A/D Đi · J Nhẹ · K Nặng · L Đỡ · Space Né · E Đổi thế · F11 Toàn màn",
                  (c1.centerx, c1.bottom - 21), 11, GOLD, "center", bold=False)

        # Card 2: Sword Forms with pill step badges
        glass(f, c2, alpha=222, accent=GOLD, radius=10, brackets=False)
        draw_text(f, "2. KIẾM PHÁP & 5 TUYỆT CHIÊU NỐI NHỊP", (c2.x + 16, c2.y + 11), 14, GOLD)
        draw_text(f, "Cơ bản:  2 ngón = Kiếm chớp  ·  3 ngón = Phá sơn  ·  Vung = Hồi phong",
                  (c2.x + 16, c2.y + 34), 12, IVORY, bold=False)
        starts = {"parry": "Gạt", "dodge": "Né", "light": "2 ngón", "heavy": "3 ngón"}
        for i, form in enumerate(SWORD_FORMS):
            ry = c2.y + 60 + i * 40
            known = game.level >= form.unlock
            col = form.color if known else MUTED
            f.blit(glyph(3 + i, col, 24), (c2.x + 14, ry + 4))
            draw_text(f, form.name, (c2.x + 44, ry + 5), 14, IVORY if known else MUTED)
            steps = (starts[form.source], "2 ngón" if form.follow == "light" else "3 ngón")
            pill_seq(f, c2.x + 146, ry + 5, steps, col if known else GOLD_DIM)
            info = f"ST {form.damage} · NL {form.cost}" + (f" · {form.targets} địch" if form.targets > 1 else "")
            draw_text(f, info, (c2.x + 310, ry + 7), 12, MUTED, bold=False)
            badge_r = pygame.Rect(c2.right - 74, ry + 5, 60, 20)
            chip(f, badge_r, "Đã mở" if known else f"Màn {form.unlock}", JADE if known else GOLD_DIM, 10)

        # Card 3: Boxing
        glass(f, c3, alpha=222, accent=STEEL, radius=10, brackets=False)
        draw_text(f, "3. QUYỀN PHÁP · TAY KHÔNG (Nắm tay / E để đổi)", (c3.x + 16, c3.y + 11), 14, STEEL)
        box_rows = (
            (8, 2, "Jab trái / Cross phải", "Giơ 2 ngón liên tiếp (tự luân phiên tay)", "NL 10-13 · Nhanh, mở nhịp nối"),
            (9, 3, "Hook trái / Uppercut phải", "Giơ 3 ngón liên tiếp (tự luân phiên đòn)", "NL 22-25 · Móc ngang & móc hàm"),
            (10, "palm", "Thủ kín & Gạt phản", "Xòe tay giữ yên để che mặt, căn chuẩn để phản", "Mở nhịp nối sang Cước pháp"),
            (11, "swipe", "Lách né thân trên", "Vung tay để hạ trọng tâm tránh đòn tầm cao", "NL 18 · Miễn sát thương khi né"),
        )
        for i, (gi, ic, nm, how, note) in enumerate(box_rows):
            ry = c3.y + 42 + i * 54
            box = pygame.Rect(c3.x + 14, ry, c3.w - 28, 46)
            fill_alpha(f, box, (26, 36, 46, 214), 8)
            pygame.draw.rect(f, (72, 102, 128), box, 1, border_radius=8)
            f.blit(hand_icon(ic, 24, STEEL), (box.x + 10, box.y + 11))
            f.blit(glyph(gi, GOLD, 26), (box.right - 36, box.y + 10))
            draw_text(f, nm, (box.x + 44, box.y + 5), 14, IVORY)
            draw_text(f, how, (box.x + 44, box.y + 24), 12, MUTED, bold=False)
            draw_text(f, note, (box.right - 46, box.y + 6), 11, STEEL, "topright", bold=False)

        # Card 4: Kicks & Lien Hoan with pill step badges
        glass(f, c4, alpha=222, accent=AMBER, radius=10, brackets=False)
        draw_text(f, "4. CƯỚC PHÁP & TUYỆT KỸ LIÊN HOÀN CƯỚC", (c4.x + 16, c4.y + 11), 14, AMBER)
        kick_rows = (
            (13, "Đá hậu xoay", ("3 ngón", "Vung"), "NL 24 · ST 34 · Xoay gót đẩy lùi mạnh"),
            (12, "Bật nhảy đá thẳng", ("2 ngón", "Vung"), "NL 25 · ST 30 · Lao tới đạp trung tuyến"),
            (14, "Bật nhảy đá vòng", ("Đỡ", "Vung"), "NL 32 · ST 32 · Quét trên không 2 mục tiêu"),
            (15, "Nhào lộn ngang", ("Né", "Vung"), "NL 24 · Lướt né tầm xa, vượt vòng vây"),
        )
        for i, (gi, nm, steps, desc) in enumerate(kick_rows):
            ry = c4.y + 39 + i * 42
            f.blit(glyph(gi, AMBER, 24), (c4.x + 14, ry + 6))
            draw_text(f, nm, (c4.x + 44, ry + 2), 14, IVORY)
            pill_seq(f, c4.x + 216, ry + 1, steps, AMBER)
            d_s, d_sz = fit(desc, 12, c4.w - 60, bold=False)
            draw_text(f, d_s, (c4.x + 44, ry + 22), d_sz, MUTED, bold=False)

        # Ultimate box
        ult = pygame.Rect(c4.x + 14, c4.bottom - 56, c4.w - 28, 48)
        unlocked = game.lien_hoan_unlocked
        fill_alpha(f, ult, (72, 46, 20, 232) if unlocked else (24, 28, 34, 210), 8)
        pygame.draw.rect(f, GOLD_BRIGHT if unlocked else GOLD_DIM, ult, 2 if unlocked else 1, border_radius=8)
        f.blit(glyph(14, GOLD_BRIGHT if unlocked else MUTED, 28), (ult.x + 10, ult.y + 10))
        draw_text(f, "TUYỆT KỸ: LIÊN HOÀN CƯỚC (3 đòn trên không · Tổng 65 ST)", (ult.x + 46, ult.y + 4), 13, GOLD_BRIGHT if unlocked else MUTED)
        pill_seq(f, ult.x + 46, ult.y + 23, ("3 ngón", "Thả tay", "3 ngón"), GOLD_BRIGHT if unlocked else MUTED)
        draw_text(f, "NL 44", (ult.x + 278, ult.y + 26), 12, IVORY if unlocked else MUTED, bold=False)
        chip(f, pygame.Rect(ult.right - 74, ult.y + 14, 64, 20), "Sẵn sàng" if unlocked else "Chưa mở", JADE if unlocked else MUTED, 10)

        # Footer tip
        draw_text(f, "Bấm F1 hoặc click bất kỳ đâu để quay lại trận đấu  ·  Trận đấu đang tự tạm dừng an toàn",
                  (panel.centerx, panel.bottom - 13), 12, GOLD_DIM, "center", bold=False)
