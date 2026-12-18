"""
Dung Phim Trailer day du 'HUYET LO TAM GIANG' (105s = 1p45s, 1280x720, 30fps, H.264 + 9 doan dan chuyen tieng Viet)
Day du tat ca nhan vat kich ban (Tran Bach, Dang Ho, Hai Nganh, Ba Tu Suong, Quan Noi Tan Nguyen Khoa Dang, Linh No, Linh Tuan, Doi Truong Ho Ve)
va du 8 Map lich su Viet Nam co xua.
"""
import math
import os
import random
import subprocess
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import cv2
import numpy as np
import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.anim import CharAnimator
from game.env_fx import EnvironmentFX
from game.vfx import CYAN, GOLD, ORANGE, RED, WHITE, Particle, Projectile, Shockwave
from tools.trailer_audio import build_trailer_audio

W, H = 1280, 720
FPS = 30
TOTAL_SEC = 105.0
OUT_MP4 = os.path.join(ROOT, "trailer_huyet_lo_tam_giang.mp4")


def draw_text_center(surf, font, text, y, col=WHITE, shadow=True, alpha=255):
    s = font.render(text, True, col)
    if alpha < 255:
        s.set_alpha(alpha)
    x = W // 2 - s.get_width() // 2
    if shadow:
        sh = font.render(text, True, (0, 0, 0))
        if alpha < 255:
            sh.set_alpha(alpha)
        surf.blit(sh, (x + 3, y + 3))
    surf.blit(s, (x, y))


def draw_subtitle(surf, font, text, y=612, col=(245, 232, 200)):
    bar = pygame.Surface((W, 50), pygame.SRCALPHA)
    bar.fill((8, 6, 5, 200))
    surf.blit(bar, (0, y - 9))
    draw_text_center(surf, font, text, y, col)


def draw_badge(surf, font, text, y=68, col=GOLD):
    s = font.render(text, True, col)
    pw, ph = s.get_width() + 36, s.get_height() + 14
    box = pygame.Surface((pw, ph), pygame.SRCALPHA)
    box.fill((10, 8, 6, 190))
    pygame.draw.rect(box, col, (0, 0, pw, ph), 1, border_radius=6)
    surf.blit(box, (W // 2 - pw // 2, y))
    surf.blit(s, (W // 2 - s.get_width() // 2, y + 7))


def draw_nameplate(surf, font, name, role, x, y, col=GOLD):
    t1 = font.render(name, True, col)
    t2 = font.render(role, True, WHITE)
    pw = max(t1.get_width(), t2.get_width()) + 20
    box = pygame.Surface((pw, 44), pygame.SRCALPHA)
    box.fill((12, 9, 7, 190))
    pygame.draw.rect(box, col, (0, 0, pw, 44), 1, border_radius=5)
    surf.blit(box, (int(x - pw // 2), int(y)))
    surf.blit(t1, (int(x - t1.get_width() // 2), int(y + 3)))
    surf.blit(t2, (int(x - t2.get_width() // 2), int(y + 22)))


def draw_cart(surf, x, y, broken=0.0):
    for wx in (x - 48, x + 48):
        pygame.draw.circle(surf, (78, 52, 34), (int(wx), int(y)), 28, 5)
        for a in range(0, 180, 45):
            r = math.radians(a + x * 2)
            pygame.draw.line(surf, (78, 52, 34),
                             (int(wx - 24 * math.cos(r)), int(y - 24 * math.sin(r))),
                             (int(wx + 24 * math.cos(r)), int(y + 24 * math.sin(r))), 3)
    if broken <= 0.0:
        pygame.draw.rect(surf, (92, 60, 38), (int(x - 75), int(y - 68), 150, 56), border_radius=4)
        pygame.draw.rect(surf, (52, 32, 20), (int(x - 75), int(y - 68), 150, 56), 3)
    else:
        d = min(1.0, broken) * 45
        pygame.draw.polygon(surf, (82, 52, 32), [(x - 75 - d, y - 65), (x - 10 - d, y - 55), (x - 75, y - 12)])
        pygame.draw.polygon(surf, (82, 52, 32), [(x + 75 + d, y - 65), (x + 10 + d, y - 55), (x + 75, y - 12)])


def draw_rain(surf, t, n=100, wind=-180):
    rng = random.Random(int(t * 30))
    for _ in range(n):
        rx = rng.randint(0, W + 120)
        ry = rng.randint(0, H)
        pygame.draw.line(surf, (165, 185, 210), (rx, ry), (rx + int(wind * 0.07), ry + 26), 1)


def main():
    pygame.init()
    surf = pygame.Surface((W, H))
    f_xl = pygame.font.SysFont("segoeui", 54, bold=True)
    f_lg = pygame.font.SysFont("segoeui", 32, bold=True)
    f_md = pygame.font.SysFont("segoeui", 21, bold=True)
    f_sm = pygame.font.SysFont("segoeui", 16, bold=True)

    env = EnvironmentFX(W, H)
    hero = CharAnimator("hero", facing=1, trail_col=CYAN)
    hai = CharAnimator("hai_nganh", facing=1, trail_col=(140, 230, 140))
    dang_ho = CharAnimator("dang_ho", facing=1, trail_col=ORANGE)
    tu_suong = CharAnimator("tu_suong", facing=-1, trail_col=(210, 150, 255))
    khoa_dang = CharAnimator("khoa_dang", facing=-1, trail_col=GOLD)
    bandit = CharAnimator("bandit", facing=-1, trail_col=(180, 200, 230))
    archer1 = CharAnimator("archer", facing=-1, trail_col=(200, 120, 255))
    archer2 = CharAnimator("archer", facing=-1, trail_col=(200, 120, 255))
    boss = CharAnimator("boss", facing=-1, trail_col=(255, 90, 70))

    wav_path = os.path.join(ROOT, "trailer_audio_tmp.wav")
    raw_mp4 = os.path.join(ROOT, "trailer_video_tmp.mp4")
    print("[1/3] Dang tron 9 doan dan chuyen + nhac nen...")
    build_trailer_audio(wav_path, TOTAL_SEC)

    writer = cv2.VideoWriter(raw_mp4, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
    print(f"[2/3] Dang ket xuat {int(TOTAL_SEC * FPS)} khung hinh ({TOTAL_SEC}s)...")

    dt = 1.0 / FPS
    projs, sparks, waves = [], [], []
    cart_broken = 0.0
    rng = random.Random(7)

    for fi in range(int(TOTAL_SEC * FPS)):
        t = fi * dt
        surf.fill((6, 5, 5))

        # 1) 0.0 - 9.6s: MAP 5 — BOI CANH LICH SU DANG TRONG
        if t < 9.6:
            env.set_stage(5)
            env.danger = 0.0
            env.update(t, t * 75)
            env.draw_back(surf)
            hero.update(dt, walk=(t < 6.0))
            hero.draw(surf, 200 + min(6.0, t) * 45, 550, tint=env.actor_tint(), wind=env.wind)
            env.draw_front(surf)
            draw_badge(surf, f_md, "ĐÀNG TRONG THẾ KỶ XVIII (1721–1725)  |  ĐƯỜNG THIÊN LÝ QUẢNG TRỊ — THUẬN HÓA", 68, GOLD)
            draw_subtitle(surf, f_md, '"Thương em anh cũng muốn vô — Sợ truông nhà Hồ, sợ phá Tam Giang..."')

        # 2) 9.6 - 20.4s: MAP 6 — GIOI THIEU 3 NHAN VAT HAC LAM TRAI
        elif t < 20.4:
            st = t - 9.6
            env.set_stage(6)
            env.update(t, st * 70)
            env.draw_back(surf)
            hero.update(dt)
            hai.update(dt)
            dang_ho.update(dt)
            hero.draw(surf, 310, 550, tint=env.actor_tint(), wind=env.wind)
            hai.draw(surf, 580, 550, tint=env.actor_tint(), wind=env.wind)
            dang_ho.draw(surf, 900, 550, tint=env.actor_tint(), wind=env.wind)
            draw_nameplate(surf, f_sm, "TRẦN BÁCH", "Nhị Đương Gia Hắc Lâm Trại", 310, 290, CYAN)
            draw_nameplate(surf, f_sm, "HAI NGẠNH", "Trinh Sát Rừng Truông", 580, 290, (140, 230, 140))
            draw_nameplate(surf, f_sm, "ĐẶNG HỔ", "Lão Đại Thảo Khấu", 900, 275, ORANGE)
            env.draw_front(surf)
            draw_badge(surf, f_md, "NHỮNG KẺ LƯU LẠC GIỮA THỜI LOẠN", 68, GOLD)
            draw_subtitle(surf, f_md, "Hắc Lâm Trại: Trần Bách · Hai Ngạnh · Thủ lĩnh Đặng Hổ")

        # 3) 20.4 - 32.0s: MAP 1 — BAY XE LUA TRUONG NHA HO
        elif t < 32.0:
            st = t - 20.4
            env.set_stage(1)
            env.danger = 0.8 if st > 5.5 else 0.0
            env.update(t, st * 90)
            env.draw_back(surf)
            dark = pygame.Surface((W, H), pygame.SRCALPHA)
            dark.fill((6, 10, 14, 125))
            surf.blit(dark, (0, 0))
            cx = 740 - min(4.2, st) * 28
            if st > 4.4:
                cart_broken = (st - 4.4) * 2.0
            draw_cart(surf, cx, 520, cart_broken)
            if st >= 3.2:
                u = min(1.0, (st - 3.2) / 0.8)
                hx = 260 + u * 260
                hy = 240 + u * 305 if st < 4.0 else 545
                if 4.2 < st < 4.28:
                    hero.trigger("attack")
                    waves.append(Shockwave(cx, 490, ORANGE, 110))
                    for _ in range(24):
                        sparks.append(Particle(cx, 480, rng.uniform(-220, 220), rng.uniform(-220, 40), ORANGE, 0.6, 5))
                hero.update(dt, run=(3.2 <= st < 4.0), block=(6.8 <= st < 9.5))
                hero.draw(surf, hx, hy, tint=(215, 222, 235), wind=env.wind)
            if st >= 5.0:
                if 6.3 < st < 6.36:
                    archer1.trigger("release")
                    archer2.trigger("release")
                    projs.append(Projectile(860, 455, -520, 0, 1, RED, "arrow", True))
                archer1.update(dt)
                archer2.update(dt)
                archer1.draw(surf, 890, 545, tint=(255, 190, 140) if st > 5.5 else (180, 195, 220))
                archer2.draw(surf, 1045, 550, tint=(255, 190, 140) if st > 5.5 else (180, 195, 220))
            for p in projs:
                p.update(dt, W)
                p.draw(surf, t)
            projs = [p for p in projs if p.alive]
            for wv in waves:
                wv.update(dt)
                wv.draw(surf)
            waves = [wv for wv in waves if wv.r < wv.max_r]
            for sp in sparks:
                sp.update(dt)
                sp.draw(surf)
            sparks = [sp for sp in sparks if sp.life > 0]
            env.draw_front(surf)
            draw_badge(surf, f_md, "MỞ MÀN: BẪY XE LÚA TRUÔNG NHÀ HỒ", 68, ORANGE)
            draw_subtitle(surf, f_md, "Không có thóc — toàn tinh binh giương nỏ của Quan Nội Tán Nguyễn Khoa Đăng!")

        # 4) 32.0 - 42.8s: MAP 1 — DANG HO CHAN HAU & BI BAT
        elif t < 42.8:
            st = t - 32.0
            env.set_stage(1)
            env.danger = 0.85
            env.update(t, st * 110)
            env.draw_back(surf)
            fire = pygame.Surface((W, H), pygame.SRCALPHA)
            fire.fill((160, 45, 12, int(65 + 20 * math.sin(t * 10))))
            surf.blit(fire, (0, 0))
            if 2.2 < st < 2.26 or 5.0 < st < 5.06:
                dang_ho.trigger("attack")
            dang_ho.update(dt)
            hero.update(dt, run=(st > 4.0))
            hai.update(dt, run=(st > 4.0))
            bandit.update(dt, walk=(st < 4.5))
            dang_ho.draw(surf, 540, 545, tint=(255, 210, 180), wind=env.wind)
            hero.draw(surf, 310 - max(0.0, st - 4.0) * 65, 545, tint=(255, 210, 180))
            hai.draw(surf, 180 - max(0.0, st - 4.0) * 65, 545, tint=(255, 210, 180))
            bandit.draw(surf, 880 - min(3.0, st) * 50, 545, tint=(255, 200, 180))
            env.draw_front(surf)
            draw_badge(surf, f_md, "ĐẶNG HỔ CHẶN HẬU — LỆNH BÀI ĐỒNG ĐEN", 68, RED)
            draw_subtitle(surf, f_md, '"Về Phá Tam Giang, tìm Bà Tư Sương... Tìm ra kẻ đã bán đứng trại!"')

        # 5) 42.8 - 53.6s: MAP 2 — TRO TAN TRUONG NHA HO & MUI TEN DAU THUY TRIEU
        elif t < 53.6:
            st = t - 42.8
            env.set_stage(2)
            env.danger = 0.0
            env.update(t, st * 170)
            env.draw_back(surf)
            if 2.5 < st < 2.56 or 6.0 < st < 6.06:
                hero.trigger("attack")
                projs.append(Projectile(390, 460, 740, 0, 35, CYAN, "sword"))
                bandit.trigger("hurt")
            hero.update(dt, run=(st < 2.2))
            hai.update(dt, walk=(st < 2.2))
            bandit.update(dt, walk=(st < 3.5))
            hai.draw(surf, 180, 545, tint=env.actor_tint(), wind=env.wind)
            hero.draw(surf, 330, 545, tint=env.actor_tint(), wind=env.wind)
            bandit.draw(surf, 870 - min(3.5, st) * 55, 545, tint=env.actor_tint(), wind=env.wind)
            for p in projs:
                p.update(dt, W)
                p.draw(surf, t)
            projs = [p for p in projs if p.alive]
            env.draw_front(surf)
            draw_badge(surf, f_md, "CHƯƠNG 1: TRO TÀN TRUÔNG NHÀ HỒ", 68, GOLD)
            draw_subtitle(surf, f_md, "Nhặt được mũi tên sắt khắc dấu thủy triều — dấu tích thủy tặc Phá Tam Giang!")

        # 6) 53.6 - 63.6s: MAP 3 — BEN DO MA & BA TU SUONG
        elif t < 63.6:
            st = t - 53.6
            env.set_stage(3)
            env.update(t, st * 80)
            env.draw_back(surf)
            hero.update(dt, walk=(st < 3.0))
            hai.update(dt)
            tu_suong.update(dt)
            hai.draw(surf, 210, 545, tint=env.actor_tint(), wind=env.wind)
            hero.draw(surf, 360 + min(3.0, st) * 25, 545, tint=env.actor_tint(), wind=env.wind)
            tu_suong.draw(surf, 840, 545, tint=env.actor_tint(), wind=env.wind)
            draw_nameplate(surf, f_sm, "BÀ TƯ SƯƠNG", "Chủ Tửu Quán Bến Đò Ma", 840, 290, (210, 150, 255))
            env.draw_front(surf)
            draw_badge(surf, f_md, "CHƯƠNG 2: BẾN ĐÒ MA GIỮA PHÁ TAM GIANG", 68, CYAN)
            draw_subtitle(surf, f_md, "Đổi tin giam giữ Đặng Hổ lấy phi vụ cướp thuyền thuốc súng trong đêm bão.")

        # 7) 63.6 - 77.0s: MAP 8 (KHOANG THUYEN THUOC SUNG) -> MAP 3 CHAY BEN DO MA
        elif t < 77.0:
            st = t - 63.6
            if st < 7.2:
                env.set_stage(8)
                env.danger = 0.6
                env.update(t, st * 180)
                env.draw_back(surf)
                if 2.0 < st < 2.06:
                    hero.trigger("cast")
                    projs.append(Projectile(360, 460, 740, 0, 35, CYAN, "beam"))
                hero.update(dt)
                hai.update(dt)
                archer1.update(dt)
                hai.draw(surf, 220, 550, tint=env.actor_tint(), wind=env.wind)
                hero.draw(surf, 360, 550, tint=env.actor_tint(), wind=env.wind)
                archer1.draw(surf, 840, 550, tint=env.actor_tint(), wind=env.wind)
                for p in projs:
                    p.update(dt, W)
                    p.draw(surf, t)
                projs = [p for p in projs if p.alive]
                env.draw_front(surf)
                draw_badge(surf, f_md, "CHƯƠNG 3: MẬT LỆNH NÉT CHỮ ĐẶNG HỔ", 68, ORANGE)
            else:
                env.set_stage(3)
                env.danger = 0.95
                env.update(t, st * 140)
                env.draw_back(surf)
                fire = pygame.Surface((W, H), pygame.SRCALPHA)
                fire.fill((175, 40, 10, 85))
                surf.blit(fire, (0, 0))
                hero.update(dt, run=True)
                hai.update(dt, run=True)
                hero.draw(surf, 380, 545, tint=(255, 200, 175))
                hai.draw(surf, 240, 545, tint=(255, 200, 175))
                env.draw_front(surf)
                draw_badge(surf, f_md, "BẾN ĐÒ MA BỐC CHÁY — CÚ LỪA CỦA NGUYỄN KHOA ĐĂNG!", 68, RED)
            draw_subtitle(surf, f_md, "Tư Sương bán tin, còn Nguyễn Khoa Đăng đóng cửa Phá Tam Giang hốt trọn hai phe!")

        # 8) 77.0 - 92.2s: MAP 7 (DINH PHU) -> MAP 4 (SOAI HAM TRONG BAO & SU THAT)
        elif t < 92.2:
            st = t - 77.0
            if st < 4.5:
                env.set_stage(7)
                env.danger = 0.0
                env.update(t, st * 30)
                env.draw_back(surf)
                khoa_dang.update(dt)
                khoa_dang.draw(surf, 760, 545, tint=env.actor_tint(), wind=env.wind)
                draw_nameplate(surf, f_sm, "NGUYỄN KHOA ĐĂNG", "Quan Nội Tán Đàng Trong", 760, 285, GOLD)
                env.draw_front(surf)
                draw_badge(surf, f_md, "DINH PHỦ QUAN NỘI TÁN THUẬN HÓA (HUẾ)", 68, GOLD)
                draw_subtitle(surf, f_md, "Không cần tự vung kiếm — vũ khí của ông là mưu kế và đòn tâm lý!")
            else:
                st2 = st - 4.5
                env.set_stage(4)
                env.danger = 0.85
                env.update(t, st2 * 220)
                env.draw_back(surf)
                draw_rain(surf, t, n=120)
                if 1.8 < st2 < 1.86 or 4.5 < st2 < 4.56:
                    hero.trigger("attack")
                    boss.trigger("attack")
                    projs.append(Projectile(320, 465, 720, 0, 50, ORANGE, "wave"))
                hero.update(dt, run=(st2 < 1.2), cast_hold=(st2 > 6.5))
                boss.update(dt, charge=(3.5 < st2 < 6.0))
                khoa_dang.update(dt)
                hero.draw(surf, 290 + min(1.2, st2) * 85, 550, tint=env.actor_tint(), wind=env.wind)
                if st2 < 6.5:
                    boss.draw(surf, 800, 550, tint=env.actor_tint(), wind=env.wind)
                else:
                    khoa_dang.draw(surf, 760, 550, tint=env.actor_tint(), wind=env.wind)
                for p in projs:
                    p.update(dt, W)
                    p.draw(surf, t)
                projs = [p for p in projs if p.alive]
                env.draw_front(surf)
                draw_badge(surf, f_md, "CHƯƠNG 4: SÓNG ÔNG · SÓNG BÀ · SÓNG CON — SỰ THẬT PHƠI BÀY", 68, RED)
                draw_subtitle(surf, f_md, "Hồ sơ bí mật: Đặng Hổ năm xưa từng tàn sát cả đoàn thuyền buôn vô tội để cướp vàng!")

        # 9) 92.2 - 105.0s: LUA CHON 2 KET CUC & LOGO
        else:
            st = t - 92.2
            if st < 5.4:
                env.set_stage(4)
                env.danger = 0.2
                env.update(t, 0)
                env.draw_back(surf)
                dark = pygame.Surface((W, H), pygame.SRCALPHA)
                dark.fill((4, 3, 6, 175))
                surf.blit(dark, (0, 0))
                draw_rain(surf, t, n=110)
                hero.update(dt, cast_hold=True)
                khoa_dang.update(dt)
                hero.draw(surf, 480, 550, tint=(210, 175, 145))
                khoa_dang.draw(surf, 720, 550, tint=(200, 185, 175))
                draw_subtitle(surf, f_md, '"Giữ nghĩa cho một tên đồ tể... hay buông đao cho Hai Ngạnh và anh em được sống?"')
            else:
                u = min(1.0, (st - 5.4) / 0.22)
                if st < 5.75:
                    pygame.draw.line(surf, WHITE, (0, 390), (int(W * u), 330), 10)
                    pygame.draw.line(surf, RED, (0, 395), (int(W * u), 335), 4)
                if st >= 5.65:
                    a = min(255, int(255 * (st - 5.65) / 0.8))
                    draw_text_center(surf, f_xl, "HUYẾT LỘ TAM GIANG", 225, GOLD, alpha=a)
                    draw_text_center(surf, f_md, "ĐÀNG TRONG THẾ KỶ XVIII · 8 BỐI CẢNH LỊCH SỬ · ĐIỀU KHIỂN BẰNG BÀN TAY", 308, CYAN, alpha=a)
                    draw_text_center(surf, f_sm, '"Thương em anh cũng muốn vô — Sợ truông nhà Hồ, sợ phá Tam Giang"', 368, (230, 215, 195), alpha=a)
                    draw_text_center(surf, f_md, "2 KẾT CỤC:   [1 NGÓN] Huyết Thệ Giang Hồ   |   [2 NGÓN] Lặng Sóng Tam Giang", 430, ORANGE, alpha=a)

        pygame.draw.rect(surf, (0, 0, 0), (0, 0, W, 52))
        pygame.draw.rect(surf, (0, 0, 0), (0, H - 52, W, 52))

        arr = pygame.surfarray.array3d(surf)
        writer.write(cv2.cvtColor(np.transpose(arr, (1, 0, 2)), cv2.COLOR_RGB2BGR))

    writer.release()
    pygame.quit()

    print("[3/3] Dang ghep am thanh & xuat H.264...")
    cmd = ["ffmpeg", "-y", "-i", raw_mp4, "-i", wav_path,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", OUT_MP4]
    r = subprocess.run(cmd, capture_output=True, text=True)
    for tmp in (raw_mp4, wav_path):
        if os.path.exists(tmp):
            os.remove(tmp)
    if r.returncode != 0:
        print("FFmpeg loi:", r.stderr[-500:])
    else:
        print("DONE_TRAILER", OUT_MP4)


if __name__ == "__main__":
    main()
