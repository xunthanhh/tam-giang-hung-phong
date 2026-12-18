"""Replace Veo's mis-spelled 'Hừng Phong' ending in the uploaded Google Flow 1080p video
with an organic black sumi-e ink-wash bleed ('loang đen') and a chiseled metallic-gold
Vietnamese title 'TAM GIANG HÙNG PHONG' + crimson seal stamp.
Exports both:
  1) Tam_Giang_Hung_Phong_Opening_Trailer_1080p.mp4 (1920x1080 @ 24fps)
  2) assets/menu/tam_giang_loading_intro.mp4 (1280x720 @ 30fps for real-time Pygame loading)
"""

import math
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJ_ROOT = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\vo-lam-truyen-ky")
ART_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\brain\410e5dc6-c3a1-4db0-a46e-580d1e65a130")
SRC_FLOW_MP4 = ART_DIR / ".user_uploaded" / "media_1797342887075_2218b406.mp4"
SCRATCH = ART_DIR / "scratch"
SCRATCH.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJ_ROOT))
from tools.trailer_audio import SR, _mix

W, H = 1920, 1080
FPS = 24
CLEAN_CUT_FRAME = 175   # 7.29s: 100% text-free frame cleanly before Veo draws 'Hừng Phong'
TOTAL_SECONDS = 10.5
TOTAL_FRAMES = int(round(TOTAL_SECONDS * FPS))  # 252 frames


def _load_serif(size):
    for p in (
        r"C:\Windows\Fonts\palab.ttf",
        r"C:\Windows\Fonts\timesbd.ttf",
        r"C:\Windows\Fonts\cambriab.ttf",
        r"C:\Windows\Fonts\seguisb.ttf",
    ):
        if Path(p).is_file():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _create_ink_field(w, h, seed=77):
    """Build a normalized 0..1 organic sumi-e ink expansion threshold map (loang mực đen)."""
    rng = np.random.default_rng(seed)
    gw, gh = 320, 180
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    nx = (xx / gw - 0.5) * 2.0
    ny = (yy / gh - 0.5) * 2.0

    # Ink spreads inward from perimeter & diagonally across upper-right / lower-left first
    dist_center = np.sqrt(nx * nx * 0.85 + ny * ny * 1.1)
    ink = 1.15 - dist_center * 0.72

    # Multi-scale organic calligraphic brush blobs & tendrils
    noise = np.zeros((gh, gw), dtype=np.float32)
    for _ in range(36):
        cx = rng.uniform(-0.1, 1.1) * gw
        cy = rng.uniform(-0.1, 1.1) * gh
        rx = rng.uniform(14, 52)
        ry = rng.uniform(10, 38)
        ang = rng.uniform(0, math.pi)
        dx = xx - cx
        dy = yy - cy
        u = dx * math.cos(ang) + dy * math.sin(ang)
        v = -dx * math.sin(ang) + dy * math.cos(ang)
        noise += rng.uniform(0.14, 0.36) * np.exp(-((u / rx) ** 2 + (v / ry) ** 2) * 1.6)

    # Fine ink splatter speckles along brush front
    fine = cv2.GaussianBlur(rng.uniform(-0.18, 0.18, (gh, gw)).astype(np.float32), (0, 0), 2.2)
    field = np.clip((ink + noise * 0.75 + fine) / 2.0, 0.0, 1.0)
    field = cv2.resize(field, (w, h), interpolation=cv2.INTER_CUBIC)
    return field


def _build_title_plate(w, h):
    """Create crisp sculpted metallic-gold 'TAM GIANG HÙNG PHONG' + red seal '[Ấn]' overlay."""
    plate = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    f_sub = _load_serif(26)
    f_title = _load_serif(102)
    f_seal = _load_serif(26)

    cx, cy = w // 2, int(h * 0.48)
    title_str = "TAM GIANG HÙNG PHONG"
    sub_str = "HUYẾT LỘ TAM GIANG  ·  CỔ ĐÔ HUẾ"

    # Measure title to center text + crimson seal harmoniously
    tmp_d = ImageDraw.Draw(plate, "RGBA")
    tb = tmp_d.textbbox((0, 0), title_str, font=f_title)
    tw = tb[2] - tb[0]
    th = tb[3] - tb[1]
    seal_w = 48
    total_w = tw + 22 + seal_w
    tx = cx - total_w // 2
    ty = cy - th // 2 - tb[1]

    # Soft dark sumi-e brush backing glow behind title text
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gd.ellipse((cx - total_w // 2 - 140, cy - 135, cx + total_w // 2 + 140, cy + 145), fill=(4, 5, 8, 200))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=45))
    plate.alpha_composite(glow)

    # Render title alpha mask first so we can fill with rich brushed metallic gold gradient
    mask_img = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask_img)
    md.text((tx, ty), title_str, fill=255, font=f_title)

    # Dark sculpted drop shadow + crisp dark edge outline
    sh_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh_img, "RGBA")
    for ox, oy in ((-3, 3), (3, 3), (0, 5), (0, 8), (-2, 0), (2, 0)):
        sd.text((tx + ox, ty + oy), title_str, fill=(6, 7, 10, 235), font=f_title)
    sh_img = sh_img.filter(ImageFilter.GaussianBlur(radius=1.5))
    plate.alpha_composite(sh_img)

    # Metallic antique gold gradient fill masked by glyphs
    grad = np.zeros((h, w, 4), dtype=np.uint8)
    y_norm = np.clip((np.arange(h, dtype=np.float32)[:, None] - (cy - th * 0.55)) / max(1.0, th * 1.1), 0.0, 1.0)
    r_ch = (255 * (1.0 - y_norm * 0.36) + 190 * (y_norm * 0.36)).clip(0, 255).astype(np.uint8)
    g_ch = (238 * (1.0 - y_norm * 0.50) + 138 * (y_norm * 0.50)).clip(0, 255).astype(np.uint8)
    b_ch = (176 * (1.0 - y_norm * 0.68) + 64 * (y_norm * 0.68)).clip(0, 255).astype(np.uint8)
    grad[:, :, 0] = r_ch
    grad[:, :, 1] = g_ch
    grad[:, :, 2] = b_ch
    grad[:, :, 3] = np.array(mask_img)
    plate.alpha_composite(Image.fromarray(grad, "RGBA"))

    # Subtitle + hairline rules + crimson vermilion seal stamp
    d = ImageDraw.Draw(plate, "RGBA")
    sx = tx + tw + 22
    sy = cy - seal_w // 2
    d.rounded_rectangle((sx, sy, sx + seal_w, sy + seal_w), radius=5, fill=(178, 36, 28, 245), outline=(244, 212, 168, 220), width=2)
    d.text((sx + seal_w // 2, sy + seal_w // 2), "Ấn", fill=(252, 246, 234, 255), font=f_seal, anchor="mm")

    line_y = cy + int(th * 0.62) + 22
    d.line([(cx - 320, line_y), (cx + 320, line_y)], fill=(232, 194, 122, 185), width=2)
    d.text((cx + 2, line_y + 34), sub_str, fill=(8, 10, 14, 220), font=f_sub, anchor="mm")
    d.text((cx, line_y + 32), sub_str, fill=(238, 218, 174, 242), font=f_sub, anchor="mm")
    return plate, (cx - total_w // 2, cy - th // 2, cx + total_w // 2, cy + th // 2)


def _drum_impact():
    t = np.arange(int(SR * 1.4), dtype=np.float32) / SR
    f = 92.0 * np.exp(-t * 5.0) + 40.0
    boom = np.sin(2 * math.pi * f * t) * np.exp(-t * 2.8)
    ring = np.sin(2 * math.pi * 660.0 * t) * 0.14 * np.exp(-t * 4.0)
    return (boom * 0.85 + ring).astype(np.float32)


def main():
    test_only = "--test-frame" in sys.argv
    cap = cv2.VideoCapture(str(SRC_FLOW_MP4))
    if not cap.isOpened():
        raise FileNotFoundError(f"Missing uploaded video: {SRC_FLOW_MP4}")

    ink_field = _create_ink_field(W, H)
    title_plate, title_box = _build_title_plate(W, H)

    # Read clean frames 0..CLEAN_CUT_FRAME
    clean_frames = []
    for i in range(CLEAN_CUT_FRAME + 1):
        ok, bgr = cap.read()
        if not ok:
            break
        if bgr.shape[1] != W or bgr.shape[0] != H:
            bgr = cv2.resize(bgr, (W, H), interpolation=cv2.INTER_LANCZOS4)
        clean_frames.append(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
    cap.release()
    hold_base = clean_frames[-1]

    out_1080 = PROJ_ROOT / "Tam_Giang_Hung_Phong_Opening_Trailer_1080p.mp4"
    out_720 = PROJ_ROOT / "assets" / "menu" / "tam_giang_loading_intro.mp4"
    out_720.parent.mkdir(parents=True, exist_ok=True)
    raw_mp4 = SCRATCH / "flow_fixed_raw.mp4"

    if not test_only:
        cmd_vid = [
            "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
            "-an", "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "medium",
            str(raw_mp4),
        ]
        proc = subprocess.Popen(cmd_vid, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    else:
        proc = None

    indices = [int(round(8.6 * FPS))] if test_only else range(TOTAL_FRAMES)

    for f in indices:
        t = f / float(FPS)
        if f <= CLEAN_CUT_FRAME:
            rgb = clean_frames[f].copy()
        else:
            # Slow living zoom drift on the last clean frame during ink-wash + title hold
            u_h = (f - CLEAN_CUT_FRAME) / max(1.0, float(TOTAL_FRAMES - CLEAN_CUT_FRAME))
            zoom = 1.0 + 0.032 * u_h
            cw, ch = int(round(W / zoom)), int(round(H / zoom))
            rx0 = (W - cw) // 2
            ry0 = (H - ch) // 2
            rgb = cv2.resize(hold_base[ry0:ry0 + ch, rx0:rx0 + cw], (W, H), interpolation=cv2.INTER_LANCZOS4)

        # Sumi-e black ink spread ('loang đen') ramping smoothly over t = 5.9s .. 8.0s
        if t >= 5.90:
            ink_u = min(1.0, (t - 5.90) / 2.10)
            ink_e = ink_u * ink_u * (3.0 - 2.0 * ink_u)
            # Soft spreading ink threshold + overall atmospheric darkening behind the title
            thresh = 1.05 - ink_e * 0.92
            ink_mask = np.clip((ink_field - thresh) / 0.16, 0.0, 1.0)
            overall_dark = ink_e * 0.72
            alpha_ink = np.clip(np.maximum(overall_dark, ink_mask * 0.92), 0.0, 0.94)[:, :, None]
            ink_rgb = np.array([6.0, 7.0, 11.0], dtype=np.float32)[None, None, :]
            rgb = np.clip(rgb.astype(np.float32) * (1.0 - alpha_ink) + ink_rgb * alpha_ink, 0, 255).astype(np.uint8)

        frame_pil = Image.fromarray(rgb, "RGB").convert("RGBA")

        # Sharp sculpted title reveal starting at t = 7.35s
        if t >= 7.35:
            tu = min(1.0, (t - 7.35) / 0.55)
            te = 1.0 - (1.0 - tu) ** 3
            sc = 1.08 - 0.08 * te
            pw, ph = int(round(W * sc)), int(round(H * sc))
            t_scaled = title_plate.resize((pw, ph), Image.Resampling.LANCZOS)
            ox, oy = (pw - W) // 2, (ph - H) // 2
            t_crop = t_scaled.crop((ox, oy, ox + W, oy + H))
            t_arr = np.array(t_crop)
            t_arr[:, :, 3] = (t_arr[:, :, 3].astype(np.float32) * te).astype(np.uint8)
            frame_pil.alpha_composite(Image.fromarray(t_arr, "RGBA"))

            # Subtle golden specular glint sweeping cleanly across title letters (t=7.9..9.1s)
            if 7.90 <= t <= 9.15:
                gu = (t - 7.90) / 1.25
                gx = title_box[0] + (title_box[2] - title_box[0]) * gu
                glint = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                gd = ImageDraw.Draw(glint, "RGBA")
                gi = int(round(65 * math.sin(gu * math.pi)))
                gd.polygon([(gx - 35, title_box[1] - 25), (gx + 25, title_box[1] - 25), (gx - 15, title_box[3] + 25), (gx - 75, title_box[3] + 25)], fill=(255, 246, 212, gi))
                glint = glint.filter(ImageFilter.GaussianBlur(radius=16))
                frame_pil.alpha_composite(glint)

        # Clean fade out at very end (10.0s .. 10.5s) for smooth transition into game menu
        if t >= 10.0:
            fu = min(1.0, (t - 10.0) / 0.50)
            fade = Image.new("RGBA", (W, H), (6, 7, 10, int(round(255 * fu))))
            frame_pil.alpha_composite(fade)

        if test_only:
            out_test = SCRATCH / "flow_title_check.png"
            frame_pil.convert("RGB").save(out_test, "PNG")
            print(f"Saved Flow title fix check -> {out_test}")
            return

        proc.stdin.write(frame_pil.convert("RGB").tobytes())

    proc.stdin.close()
    proc.wait()

    # Decode uploaded Flow audio cleanly and layer resonant drum/steel hit at title reveal (t=7.35s)
    orig_wav = SCRATCH / "flow_orig_audio.wav"
    mixed_wav = SCRATCH / "flow_fixed_audio.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(SRC_FLOW_MP4), "-ar", str(SR), "-ac", "1", str(orig_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    n_samp = int(SR * TOTAL_SECONDS)
    abuf = np.zeros(n_samp, dtype=np.float32)
    with wave.open(str(orig_wav), "rb") as wf:
        raw_b = wf.readframes(wf.getnframes())
    src_arr = np.frombuffer(raw_b, dtype=np.int16).astype(np.float32) / 32768.0
    L = min(len(src_arr), n_samp)
    abuf[:L] += src_arr[:L]
    _mix(abuf, 7.35, _drum_impact(), 0.42)
    abuf[-int(SR * 0.6):] *= np.linspace(1.0, 0.0, int(SR * 0.6))
    pcm = np.clip(abuf * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(mixed_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.column_stack([pcm, pcm]).tobytes())

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(mixed_wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", str(out_1080)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    # Also export crisp 1280x720 @ 30fps copy for game startup loading intro
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(out_1080), "-vf", "scale=1280:720:flags=lanczos,fps=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-c:a", "aac", "-b:a", "192k", str(out_720)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"EXPORTED 1080p -> {out_1080} ({out_1080.stat().st_size / 1024 / 1024:.2f} MB)")
    print(f"EXPORTED 720p GAME INTRO -> {out_720} ({out_720.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
