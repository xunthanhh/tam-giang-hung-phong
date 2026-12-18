"""
Tao 4 ban nhac nen (BGM) phong cach co trang Viet Nam / A Dong (vong lap muot, xuat .ogg):
  - assets/audio/bgm_menu.ogg : Dan tranh + sao truc u am (Menu / Trailer)
  - assets/audio/bgm_1.ogg    : Truong Nha Ho (cang thang, phuc kich / tro tan)
  - assets/audio/bgm_2.ogg    : Ben Do Ma (ma mi tren dam pha)
  - assets/audio/bgm_3.ogg    : Song Du Tam Giang (trong tran don dap dau Boss)
"""
import os
import shutil
import subprocess
import wave

import numpy as np

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT, "assets", "audio")
os.makedirs(AUDIO_DIR, exist_ok=True)


def _plucked(freq, dur, rng, bright=1.0):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    vib = 1.0 + 0.0045 * np.sin(2 * np.pi * 5.0 * t)
    sig = (0.62 * np.sin(2 * np.pi * freq * vib * t)
           + 0.28 * bright * np.sin(2 * np.pi * freq * 2 * vib * t) * np.exp(-t * 2.6)
           + 0.14 * bright * np.sin(2 * np.pi * freq * 3 * t) * np.exp(-t * 4.8)
           + 0.06 * rng.normal(0, 1, n).astype(np.float32) * np.exp(-t * 45.0))
    return sig * np.minimum(1.0, t / 0.01) * np.exp(-t * 2.1)


def _flute(freq, dur, rng):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    vib = 1.0 + 0.009 * np.sin(2 * np.pi * 4.8 * t) * np.minimum(1.0, t / 0.35)
    tone = 0.72 * np.sin(2 * np.pi * freq * vib * t) + 0.18 * np.sin(2 * np.pi * freq * 2 * vib * t)
    breath = np.convolve(rng.normal(0, 1, n).astype(np.float32), np.ones(12, np.float32) / 12, mode="same") * 0.12
    env = np.minimum(1.0, t / 0.18) * np.minimum(1.0, (dur - t) / 0.22)
    return (tone + breath) * np.maximum(0.0, env)


def _drum(dur=0.45, pitch=70.0, rng=None):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    f = pitch * (1.0 + 1.35 * np.exp(-t * 30.0))
    body = np.sin(2 * np.pi * f * t) * np.exp(-t * 7.2)
    hit = (rng.normal(0, 0.3, n).astype(np.float32) if rng else 0.0) * np.exp(-t * 35.0)
    return body + hit


def _woodblock(dur=0.12):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    return (np.sin(2 * np.pi * 880 * t) + 0.4 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-t * 34.0) * 0.35


def _mix_loop(buf, t_sec, sig, gain=1.0):
    L = len(buf)
    i0 = int(round(t_sec * SR)) % L
    n = len(sig)
    if i0 + n <= L:
        buf[i0:i0 + n] += sig * gain
    else:
        k = L - i0
        buf[i0:] += sig[:k] * gain
        buf[:n - k] += sig[k:] * gain


def _save_ogg(name, buf):
    peak = float(np.max(np.abs(buf)))
    if peak > 0.88:
        buf = buf * (0.88 / peak)
    pcm = (buf * 32767.0).astype(np.int16)
    stereo = np.column_stack([pcm, pcm]).tobytes()
    wav_p = os.path.join(AUDIO_DIR, f"{name}.wav")
    ogg_p = os.path.join(AUDIO_DIR, f"{name}.ogg")
    with wave.open(wav_p, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo)
    if shutil.which("ffmpeg"):
        r = subprocess.run(["ffmpeg", "-y", "-i", wav_p, "-c:a", "libvorbis", "-q:a", "4", ogg_p], capture_output=True)
        if r.returncode == 0 and os.path.exists(ogg_p):
            os.remove(wav_p)
            return ogg_p
    return wav_p


def build_all():
    rng = np.random.default_rng(2026)
    # Ngu cung Re thu (D4, F4, G4, A4, C5, D5)
    D3, F3, A3 = 146.83, 174.61, 220.00
    D4, F4, G4, A4, C5, D5 = 293.66, 349.23, 392.00, 440.00, 523.25, 587.33

    # 1) bgm_menu (16s loop): Sao truc + Dan tranh
    b = np.zeros(SR * 16, np.float32)
    for ts, fq in [(0.0, D4), (2.0, F4), (3.5, G4), (4.5, A4), (6.5, G4), (8.0, D4),
                   (10.0, A4), (11.5, C5), (13.0, A4), (14.5, F4)]:
        _mix_loop(b, ts, _flute(fq, 1.9, rng), 0.36)
    for i, fq in enumerate([D3, A3, D4, F4, A3, D4, G4, A4] * 4):
        _mix_loop(b, i * 0.5, _plucked(fq, 1.1, rng, 0.8), 0.25)
    print("BGM:", _save_ogg("bgm_menu", b))

    # 2) bgm_1 (12s loop): Truong Nha Ho - cang thang, trong tram + dan tranh
    b = np.zeros(SR * 12, np.float32)
    for ts in np.arange(0, 12, 0.75):
        _mix_loop(b, ts, _drum(0.42, 62.0 if int(ts * 4) % 3 == 0 else 76.0, rng), 0.42)
    for i, fq in enumerate([D4, D4, F4, G4, A4, G4, F4, D4, C5, A4, G4, F4, D4, A3, D4, F4]):
        _mix_loop(b, i * 0.75, _plucked(fq, 0.9, rng, 1.1), 0.34)
    print("BGM:", _save_ogg("bgm_1", b))

    # 3) bgm_2 (16s loop): Ben Do Ma - ma mi, tieng phach + dan tranh + sao
    b = np.zeros(SR * 16, np.float32)
    for ts in np.arange(0.5, 16, 2.0):
        _mix_loop(b, ts, _woodblock(), 0.45)
        _mix_loop(b, ts + 0.35, _woodblock(), 0.28)
    for i, fq in enumerate([D4, A4, F4, G4, D4, C5, A4, F4] * 2):
        _mix_loop(b, i * 1.0, _plucked(fq, 1.5, rng, 0.7), 0.32)
    for ts, fq in [(1.0, A4), (5.0, C5), (9.0, G4), (13.0, F4)]:
        _mix_loop(b, ts, _flute(fq, 2.6, rng), 0.30)
    print("BGM:", _save_ogg("bgm_2", b))

    # 4) bgm_3 (12s loop): Song Du Tam Giang - trong tran don dap dau Boss
    b = np.zeros(SR * 12, np.float32)
    for ts in np.arange(0, 12, 0.3):
        acc = 0.65 if abs((ts % 1.2)) < 0.05 else 0.38
        _mix_loop(b, ts, _drum(0.32, 66.0 if acc > 0.5 else 88.0, rng), acc)
    riff = [D4, F4, G4, A4, D5, C5, A4, G4] * 3
    for i, fq in enumerate(riff):
        _mix_loop(b, i * 0.5, _plucked(fq, 0.65, rng, 1.3), 0.36)
    _mix_loop(b, 0.0, _flute(D5, 2.2, rng), 0.32)
    _mix_loop(b, 6.0, _flute(A4, 2.2, rng), 0.32)
    print("BGM:", _save_ogg("bgm_3", b))


if __name__ == "__main__":
    build_all()
