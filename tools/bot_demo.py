"""
AI Bot tu choi thu toan bo game 'HUYET LO TAM GIANG' (Intro + Cutscene thoai + 4 Chuong chien dau + Lua chon 2 ket cuc)
va xuat video demo_ai_gameplay.mp4 (H.264) + 4 anh chup tung Chuong.
Chay:
  python tools/bot_demo.py
"""
import os
import random
import shutil
import subprocess
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import cv2
import numpy as np
import pygame

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from game.main import ARENA_H, ARENA_W, TUTORIAL_STEPS, ULTIMATES, WIN_H, WIN_W, GameApp, draw_hand_icon
from game.vfx import CYAN, GOLD, WHITE

OUT_VIDEO = os.path.join(ROOT, "demo_ai_gameplay.mp4")
SHOTS_DIR = os.path.join(ROOT, "demo_shots")
os.makedirs(SHOTS_DIR, exist_ok=True)


def bot_decide(app: GameApp, sim_t: float):
    """AI chon chieu thong minh theo tinh huong tren san dau."""
    if app.mode in ("CUTSCENE", "STAGE_CLEAR", "CHOICE"):
        return {"action": "Nhat Duong Chi", "fingers": 1, "quality": 95, "side": "R", "by_side": {}}
    if app.stage == 1:
        act = TUTORIAL_STEPS[app.tut_idx][0]
        return {"action": act, "fingers": 1, "quality": 92, "side": "R", "by_side": {}}

    if any(p.from_enemy and p.x < 340 for p in app.projectiles):
        return {"action": "Kim Cang Ho The", "fingers": 5, "quality": 95, "side": "R", "by_side": {}}
    if any(e.windup > 0 and e.windup < 0.45 for e in app.enemies):
        return {"action": "Kiem Quyet", "fingers": 2, "quality": 94, "side": "R", "by_side": {}}
    if any(e.shield > 0 for e in app.enemies):
        return {"action": "Truc Quyen", "fingers": 0, "quality": 91, "side": "R", "by_side": {}}

    if app.mana >= 50:
        recipe = ULTIMATES[app.cur_ult_idx]["combo"]
        act = recipe[app.combo_step]
        return {"action": act, "fingers": 2, "quality": 96, "side": "R", "by_side": {}}

    cycle = ["Nhat Duong Chi", "Kiem Quyet", "Truc Quyen", "Song Chuong"]
    act = cycle[int(sim_t * 2.2) % len(cycle)]
    return {"action": act, "fingers": 1, "quality": 90, "side": "R", "by_side": {}}


def main():
    app = GameApp()
    app.sound.enabled = False
    app.reset_story(False)

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(OUT_VIDEO, fourcc, 30.0, (WIN_W, WIN_H))

    fps = 30
    dt = 1.0 / fps
    sim_t = 0.0
    saved_stages = set()
    wait_t = 0.0

    # 1) Intro 4.5s
    app.mode = "INTRO"
    for f_i in range(int(4.5 * fps)):
        sim_t += dt
        app.intro_t = f_i * dt * (6.0 / 4.5)
        arena = pygame.Surface((ARENA_W, ARENA_H))
        app.draw_arena(arena, {"action": "Thu The", "quality": 95, "fingers": 5, "side": "R"}, sim_t)
        app.screen.fill((14, 10, 8))
        app.screen.blit(arena, (0, 0))
        rx = ARENA_W + 24
        pygame.draw.rect(app.screen, (18, 13, 10), (ARENA_W, 0, WIN_W - ARENA_W, WIN_H))
        pygame.draw.line(app.screen, GOLD, (ARENA_W, 0), (ARENA_W, WIN_H), 2)
        app.screen.blit(app.font_xl.render("HUYẾT LỘ", True, GOLD), (rx + 125, 95))
        app.screen.blit(app.font_xl.render("TAM GIANG", True, CYAN), (rx + 108, 150))
        feats = [
            "• Đàng Trong thế kỷ XVIII (1721–1725)",
            "• Điều khiển 100% bằng BÀN TAY",
            "• 8 Bối cảnh lịch sử Việt Nam xưa",
            "• Đầy đủ cốt truyện & hội thoại",
            "• 2 Kết cục do người chơi chọn",
        ]
        for k, line in enumerate(feats):
            app.screen.blit(app.font_md.render(line, True, WHITE), (rx, 265 + k * 56))
        arr = pygame.surfarray.array3d(app.screen)
        writer.write(cv2.cvtColor(np.transpose(arr, (1, 0, 2)), cv2.COLOR_RGB2BGR))

    # 2) Bat dau Cot truyen tu Cutscene Chuong 1 -> choi het 4 Chuong -> Lua chon ket cuc -> Victory
    app.start_cutscene(1, "STORY")

    for frame_idx in range(95 * fps):
        sim_t += dt
        pred = bot_decide(app, sim_t)

        if app.mode == "CUTSCENE":
            app.cutscene_cd = max(0.0, app.cutscene_cd - dt)
            wait_t += dt
            if wait_t >= 2.6:
                wait_t = 0.0
                app.cutscene_cd = 0.0
                app.advance_cutscene()
        elif app.mode == "STAGE_CLEAR":
            wait_t += dt
            if wait_t >= 2.2:
                wait_t = 0.0
                app.stage += 1
                app.hearts = app.max_hearts
                app.spawn_stage()
                app.start_cutscene(app.stage, "STORY")
        elif app.mode == "CHOICE":
            wait_t += dt
            if wait_t >= 2.8:
                wait_t = 0.0
                app.ending_choice = 2  # Chon Ket 2: Lang Song Tam Giang
                app.mode = "VICTORY"
        elif app.mode == "STORY":
            app.handle_story_action(pred, sim_t)
            app.update_story(dt)

        arena = pygame.Surface((ARENA_W, ARENA_H))
        app.draw_arena(arena, pred, sim_t)
        ox = random.randint(-6, 6) if app.shake > 0 else 0
        oy = random.randint(-6, 6) if app.shake > 0 else 0
        app.screen.fill((14, 10, 8))
        app.screen.blit(arena, (ox, oy))

        # Panel ben phai
        rx = ARENA_W + 22
        pygame.draw.rect(app.screen, (20, 15, 12), (ARENA_W, 0, WIN_W - ARENA_W, WIN_H))
        pygame.draw.rect(app.screen, (30, 22, 18), (ARENA_W + 16, 16, WIN_W - ARENA_W - 32, 340), border_radius=12)
        app.screen.blit(app.font_lg.render("AI BOT ĐANG CHƠI THỬ", True, GOLD), (rx + 55, 34))
        draw_hand_icon(app.screen, ARENA_W + (WIN_W - ARENA_W) // 2, 200, pred["action"], scale=1.9)
        app.screen.blit(app.font_lg.render(f"Chiêu: {pred['action']}", True, CYAN), (rx, 388))
        app.screen.blit(app.font_sm.render(f"Độ chuẩn: {pred['quality']}%   |   Chương {app.stage}/4", True, GOLD), (rx, 426))

        info = [
            "Ch.1: Bẫy Xe Lúa Truông Nhà Hồ",
            "Ch.2: Tro Tàn Hắc Lâm Trại",
            "Ch.3: Bến Đò Ma & Thuyền Thuốc Súng",
            "Ch.4: Sóng Dữ Trên Soái Hạm",
        ]
        for i, txt in enumerate(info):
            col = CYAN if (i + 1 == app.stage) else WHITE
            app.screen.blit(app.font_sm.render(txt, True, col), (rx, 480 + i * 36))

        if app.mode == "STORY" and app.travel_timer <= 0 and app.stage not in saved_stages:
            if (app.stage == 1 and app.tut_idx == 1) or (app.stage >= 2 and frame_idx % 10 == 0):
                saved_stages.add(app.stage)
                pygame.image.save(app.screen, os.path.join(SHOTS_DIR, f"map_{app.stage}.png"))

        arr = pygame.surfarray.array3d(app.screen)
        writer.write(cv2.cvtColor(np.transpose(arr, (1, 0, 2)), cv2.COLOR_RGB2BGR))

        if app.mode == "VICTORY":
            wait_t += dt
            if wait_t >= 2.8:
                break

    writer.release()
    pygame.quit()
    if shutil.which("ffmpeg"):
        tmp = OUT_VIDEO + ".h264.mp4"
        r = subprocess.run(["ffmpeg", "-y", "-i", OUT_VIDEO, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                            "-crf", "21", "-movflags", "+faststart", tmp], capture_output=True)
        if r.returncode == 0 and os.path.exists(tmp):
            os.replace(tmp, OUT_VIDEO)
    print("DONE_VIDEO", OUT_VIDEO, "stages_captured:", sorted(saved_stages))


if __name__ == "__main__":
    main()
