"""Headless AI gameplay recorder for the real integrated game:
  0.0s -  5.2s : Step 1 — Webcam Hand-Tracking Calibration & Gesture Tutorial (real LivingMenuRenderer)
  5.2s -  9.6s : Step 2 — Modern Main Menu (tests 3-finger difficulty toggle, confirms 1-finger Nhap Mon)
  9.6s - 25.5s : Live Gameplay — An Nghia Duong Dojo training with real Campaign, CampaignView & GestureControl
Outputs 1280x720 30fps H.264+AAC MP4 at Tam_Giang_Hung_Phong_AI_Demo_720p.mp4 without modifying save files.
"""

import math
import os
import subprocess
import sys
import wave
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import numpy as np
import pygame

PROJ_ROOT = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\vo-lam-truyen-ky")
ART_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\brain\410e5dc6-c3a1-4db0-a46e-580d1e65a130")
SCRATCH = ART_DIR / "scratch"
SCRATCH.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJ_ROOT))
from game.campaign import Campaign, Input, PRACTICE_LINE, PRACTICE_POST
from game.campaign_view import CampaignView, SIZE
from game.play_campaign import GestureControl
from tools.demo_hand import sim_hand_surface
from tools.trailer_audio import SR, _dan_tranh_note, _mix

FPS = 30
DT = 1.0 / FPS
W, H = SIZE


def _chime(freq=660.0, dur=0.55):
    t = np.arange(int(SR * dur), dtype=np.float32) / SR
    sig = np.sin(2 * math.pi * freq * t) * 0.65 + np.sin(2 * math.pi * freq * 1.5 * t) * 0.25
    env = np.exp(-t * 6.5) * np.minimum(1.0, t / 0.012)
    return sig * env


def _bag_thud():
    t = np.arange(int(SR * 0.22), dtype=np.float32) / SR
    boom = np.sin(2 * math.pi * (115.0 * np.exp(-t * 14.0)) * t) * np.exp(-t * 18.0)
    snap = np.random.default_rng(7).normal(0, 0.3, len(t)).astype(np.float32) * np.exp(-t * 45.0)
    return (boom * 0.8 + snap * 0.4).astype(np.float32)


def _sword_slash_sfx():
    t = np.arange(int(SR * 0.26), dtype=np.float32) / SR
    whoosh = np.random.default_rng(19).normal(0, 0.4, len(t)).astype(np.float32)
    whoosh = np.convolve(whoosh, np.ones(11, np.float32) / 11.0, mode="same")
    env = np.sin(np.pi * np.minimum(1.0, t / 0.24)) ** 1.4
    ring = np.sin(2 * math.pi * 1420.0 * t) * 0.14 * np.exp(-t * 16.0)
    return (whoosh * env + ring).astype(np.float32)


def _ai_gesture_policy(t, menu, menu_stage, stage_t, game, controller, ai_state):
    """Return (raw_action, hand_x) driving the real GestureControl & Campaign hero heroically."""
    # Phase A: Menu Step 1 (Webcam + Gesture Tutorial) -> enter hand, test 2 fingers, hold 1 finger
    if menu and menu_stage == "gesture_guide":
        if t < 1.3:
            u = t / 1.2
            return "Kim Cang Ho The", 0.78 - 0.28 * (u * u * (3 - 2 * u))
        if t < 2.6:
            return "Kiem Quyet", 0.50
        return "Nhat Duong Chi", 0.50

    # Phase B: Menu Step 2 (Modern Main Menu) -> release, test 3-finger difficulty switch, then hold 1-finger Nhap Mon
    if menu and menu_stage == "main":
        if stage_t < 0.65:
            return "Thu The", 0.50
        if stage_t < 1.85 and ai_state["diff_switched"] == 0:
            return "Tu Khi", 0.50
        if stage_t < 2.55:
            return "Thu The", 0.50
        return "Nhat Duong Chi", 0.50

    # Phase C: Gameplay in An Nghia Duong (real Campaign)
    if game.mode == "prepare":
        if ai_state.get("prep_t", 0.0) < 1.0:
            return "Kiem Quyet", 0.50
        if ai_state.get("prep_t", 0.0) < 2.1:
            return "Tu Khi", 0.50
        if ai_state.get("prep_t", 0.0) < 2.55:
            return "Thu The", 0.50
        return "Nhat Duong Chi", 0.50

    if game.dialogue >= 0:
        if game.dialogue_ready:
            return ("Thu The", 0.50) if controller.release_required else ("Nhat Duong Chi", 0.50)
        return "Thu The", 0.50

    if controller.release_required:
        return "Thu The", 0.50

    # Practice drills in An Nghia Duong dojo
    if game.practicing:
        step = game.practice
        # Step 0: walk to practice line
        if step == 0:
            if game.x < PRACTICE_LINE:
                return "Nhat Duong Chi", 0.78
            return "Thu The", 0.50
        # Walk into combat reach of heavy bag at PRACTICE_POST (bag collides at ~64px)
        if abs(game.x - PRACTICE_POST) > 92:
            return "Nhat Duong Chi", 0.78 if game.x < PRACTICE_POST else 0.22
        if step in (1, 3):  # light strikes (Jab/Cross or Sword Cut)
            if ai_state["pulse"] % 22 < 14:
                return "Kiem Quyet", 0.50
            return "Thu The", 0.50
        if step in (2, 4):  # heavy strikes (Hook/Uppercut or Sword Chop)
            if ai_state["pulse"] % 22 < 14:
                return "Tu Khi", 0.50
            return "Thu The", 0.50
        if step == 5:  # hold guard
            return "Kim Cang Ho The", 0.50
        if step == 6:  # spin kick + shoulder roll via swipe ('Song Chuong')
            if ai_state["pulse"] % 28 < 6:
                return "Song Chuong", 0.50
            return "Kim Cang Ho The", 0.50
        return "Thu The", 0.50

    # After practice (or once ready to meet Dang Ho): walk toward Dang Ho (waypoint=1450)
    if game.point_prompt:
        return "Nhat Duong Chi", 0.50
    return "Nhat Duong Chi", 0.79


def main():
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode(SIZE)
    view, game = CampaignView(), Campaign()
    controller = GestureControl()

    menu = True
    menu_stage = "gesture_guide"
    stage_blend = 1.0
    stage_entered_t = 0.0
    ai_state = {"diff_switched": 0, "pulse": 0, "prep_t": 0.0}
    sfx_events = []

    raw_mp4 = SCRATCH / "ai_demo_raw.mp4"
    final_mp4 = PROJ_ROOT / "Tam_Giang_Hung_Phong_AI_Demo_720p.mp4"
    cmd_vid = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-an", "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium",
        str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd_vid, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    max_seconds = 25.0
    total_frames = int(max_seconds * FPS)
    prev_events_len = 0

    for f in range(total_frames):
        t = f * DT
        ai_state["pulse"] += 1
        raw_action, hand_x = _ai_gesture_policy(
            t, menu, menu_stage, t - stage_entered_t, game, controller, ai_state
        )
        cam_surf = sim_hand_surface(raw_action, hand_x, t)
        controller.observe(raw_action, hand_x, DT)
        lane = controller.lane
        pose = controller.pose if controller.tracking else ""
        status = controller.status
        confirmation = 0.0
        point_progress = 0.0

        if menu:
            game.time += DT
            if stage_blend < 1.0:
                stage_blend = min(1.0, stage_blend + DT / 0.42)
            if menu_stage == "gesture_guide":
                if controller.release_required:
                    if controller.candidate == "rest" and controller.held >= 0.13:
                        controller.release_required = False
                else:
                    confirmation = (
                        min(1.0, controller.center_held / 0.78)
                        if (controller.tracking and not lane and controller.pose == "point")
                        else 0.0
                    )
                    if controller.confirm(("point",), 0.78):
                        sfx_events.append((t, "win"))
                        menu_stage = "main"
                        stage_blend = 0.0
                        stage_entered_t = t
                        controller.release_required = True
            else:
                if controller.release_required:
                    if controller.candidate == "rest" and controller.held >= 0.13:
                        controller.release_required = False
                else:
                    confirmation = controller.confirmation(game, menu, False)
                    selected = controller.confirm(("point", "heavy"), 0.78)
                    if selected == "heavy":
                        game.difficulty = (game.difficulty + 1) % 3
                        ai_state["diff_switched"] += 1
                        sfx_events.append((t, "parry"))
                        controller.release_required = True
                    elif selected == "point":
                        sfx_events.append((t, "win"))
                        game.mode = "play"
                        menu = False
                        controller.release_required = True
        else:
            confirmation = controller.confirmation(game, menu, False)
            if game.mode == "prepare":
                ai_state["prep_t"] += DT
                pick = controller.confirm(("point", "light", "heavy", "palm"), 0.78)
                if pick:
                    game.prepare(pick)
                    sfx_events.append((t, "win" if pick == "point" else "parry" if pick == "heavy" else "hit"))
                    controller.release_required = game.mode != "prepare"
            else:
                game.step(DT, controller.command(game))
            for _, effect in game.events[prev_events_len:]:
                sfx_events.append((t, effect))
            prev_events_len = len(game.events)
            if controller.pose == "point":
                point_progress = controller.confirmation(game, menu, False)

        view.draw(
            game,
            screen,
            camera=cam_surf,
            menu=menu,
            camera_status=status,
            waiting=False,
            checkpoint=None,
            confirmation=confirmation,
            lane=lane,
            point_progress=point_progress,
            menu_stage=menu_stage,
            stage_blend=stage_blend,
            pose=pose,
        )
        rgb_bytes = pygame.image.tostring(screen, "RGB")
        proc.stdin.write(rgb_bytes)

    proc.stdin.close()
    proc.wait()
    if hasattr(view, "living_menu"):
        view.living_menu.close()
    pygame.quit()

    # Build clean 25s soundtrack: mix real game bgm_menu / guild theme + real gameplay SFX hits/chimes!
    wav_path = SCRATCH / "ai_demo_audio.wav"
    n_samp = int(SR * max_seconds)
    abuf = np.zeros(n_samp, dtype=np.float32)

    bgm_file = PROJ_ROOT / "assets" / "audio" / "vadim_makes_sound-atlas-china-567494.mp3"
    if bgm_file.is_file():
        bgm_wav = SCRATCH / "bgm_decoded.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(bgm_file), "-t", str(max_seconds), "-ar", str(SR), "-ac", "1", str(bgm_wav)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        with wave.open(str(bgm_wav), "rb") as wf:
            raw_b = wf.readframes(wf.getnframes())
        bgm_arr = np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0
        L = min(len(bgm_arr), n_samp)
        abuf[:L] += bgm_arr[:L] * 0.42
    else:
        for tn in range(0, int(max_seconds), 2):
            _mix(abuf, tn + 0.2, _dan_tranh_note(293.66 if tn % 4 == 0 else 440.0, 1.5), 0.16)

    for ts, eff in sfx_events:
        if eff in ("win", "parry", "interact", "chapter"):
            _mix(abuf, ts, _chime(660.0 if eff != "parry" else 523.25, 0.5), 0.24)
        elif eff in ("hit", "strike", "blade"):
            _mix(abuf, ts, _sword_slash_sfx() if eff == "blade" else _bag_thud(), 0.28)

    abuf[:int(SR * 0.4)] *= np.linspace(0, 1, int(SR * 0.4))
    abuf[-int(SR * 0.8):] *= np.linspace(1, 0, int(SR * 0.8))
    pcm = np.clip(abuf * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.column_stack([pcm, pcm]).tobytes())

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(wav_path), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(final_mp4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"EXPORTED AI GAMEPLAY DEMO -> {final_mp4} ({final_mp4.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
