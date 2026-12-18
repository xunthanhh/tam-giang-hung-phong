"""Draw simulated hand landmarks for bot previews."""
import math
import pygame
from perception.hand_tracker import HAND_CONN


def sim_hand_surface(raw_action, hand_x_norm, t_sec):
    """Render a realistic 200x112 simulated webcam surface with MediaPipe 21-point hand landmarks."""
    surf = pygame.Surface((200, 112))
    surf.fill((22, 28, 38))
    # Subtle warm room bokeh
    pygame.draw.ellipse(surf, (44, 39, 32), (10, 12, 58, 48))
    pygame.draw.ellipse(surf, (32, 42, 54), (130, 18, 56, 46))
    if hand_x_norm is None:
        return surf

    pose_map = {
        "Nhat Duong Chi": "point",
        "Kiem Quyet": "light",
        "Tu Khi": "heavy",
        "Kim Cang Ho The": "open",
        "Thu The": "open",
    }
    mode = pose_map.get(raw_action, "open")
    cx = hand_x_norm * 200.0
    cy = 58.0 + math.sin(t_sec * 3.0) * 1.8
    sc = 82.0
    sway = math.sin(t_sec * 2.2) * 0.025

    pts = [
        (0.0, 0.42),
        (-0.18, 0.30), (-0.30, 0.16), (-0.34, 0.03), (-0.28, -0.05),
        (-0.12, 0.06), (-0.13, -0.14), (-0.13, -0.29), (-0.13, -0.43),
        (0.01, 0.04), (0.02, -0.16), (0.02, -0.32), (0.02, -0.46),
        (0.13, 0.07), (0.15, -0.11), (0.15, -0.26), (0.15, -0.40),
        (0.24, 0.12), (0.26, -0.03), (0.26, -0.15), (0.26, -0.26),
    ]
    curled = {
        "open": set(),
        "point": {9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20},
        "light": {13, 14, 15, 16, 17, 18, 19, 20},
        "heavy": {17, 18, 19, 20},
    }[mode]
    curl_y = {
        9: 0.04, 10: 0.16, 11: 0.24, 12: 0.20,
        13: 0.07, 14: 0.18, 15: 0.25, 16: 0.21,
        17: 0.12, 18: 0.20, 19: 0.26, 20: 0.22,
    }
    lms = []
    for idx, (px, py) in enumerate(pts):
        if idx in curled:
            py = curl_y[idx]
            px *= 0.85
        lms.append((cx + (px + sway * (0.2 if idx > 0 else 0.0)) * sc, cy + py * sc))

    pygame.draw.line(surf, (152, 118, 94), (lms[0][0], 116), lms[0], 16)
    pygame.draw.polygon(surf, (162, 126, 100), [lms[0], lms[1], lms[5], lms[9], lms[13], lms[17]])
    for chain in ((1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)):
        pygame.draw.lines(surf, (168, 132, 106), False, [lms[i] for i in chain], 6)
    for a, b in HAND_CONN:
        pygame.draw.line(surf, (120, 240, 185), lms[a], lms[b], 2)
    for idx, pt in enumerate(lms):
        r = 3 if idx in (4, 8, 12, 16, 20) else 2
        col = (255, 224, 136) if idx in (4, 8, 12, 16, 20) else (246, 250, 248)
        pygame.draw.circle(surf, col, (round(pt[0]), round(pt[1])), r)
    return surf
