"""Render the title-menu proposal independently of the campaign and save file."""
import math
import os
from pathlib import Path
import sys

import pygame

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game.campaign import DIFFICULTIES
from game.campaign_data import SCENES
from game.campaign_save import load_checkpoint


SIZE = (1280, 720)
INK = (26, 43, 43)
CREAM = (246, 236, 213)
GOLD = (209, 175, 116)
MIST = (198, 207, 199)
RED = (145, 58, 46)


class TitleStudy:
    def __init__(self):
        self.art = pygame.image.load(ROOT / 'Poster_Huyet_Lo_Tam_Giang_Clean.png').convert()
        self.art = pygame.transform.smoothscale(self.art, SIZE)
        font_dir = Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts'
        self.fonts = {}
        for key, name, size in (
            ('title', 'pala.ttf', 71), ('place', 'constanb.ttf', 23),
            ('action', 'seguisb.ttf', 25), ('body', 'segoeui.ttf', 18),
            ('key', 'seguisb.ttf', 17), ('small', 'segoeui.ttf', 16),
        ):
            self.fonts[key] = pygame.font.Font(str(font_dir / name), size)

    def text(self, surface, value, key, color, x, y, align='topleft'):
        glyph = self.fonts[key].render(value, True, color)
        surface.blit(glyph, glyph.get_rect(**{align: (x, y)}))

    def wordmark(self, screen):
        # Place the ink lettering directly in the open sky above the river.
        letters = [self.fonts['place'].render(ch, True, INK) for ch in 'TAM GIANG']
        width = sum(ch.get_width() for ch in letters) + (len(letters)-1)*5
        x = 1032-width//2
        for ch in letters:
            screen.blit(ch, (x, 68))
            x += ch.get_width()+5
        self.text(screen, 'Hùng Phong', 'title', INK, 1032, 109, 'midtop')
        for side in (-1, 1):
            pygame.draw.aaline(screen, (114, 90, 64), (1032+side*18, 205), (1032+side*75, 205))
        # Three channels of the lagoon in a small cinnabar maker's mark.
        seal = pygame.Rect(1020, 193, 24, 24)
        pygame.draw.rect(screen, RED, seal, border_radius=3)
        for dy in (0, 4, 8):
            pygame.draw.aalines(screen, CREAM, False,
                                [(1024+i, 200+dy+math.sin(i*.40)*1.25) for i in range(16)])

    def draw(self, screen, checkpoint=None, difficulty=1, active=None, progress=0., camera=None):
        screen.blit(self.art, (0, 0))
        self.wordmark(screen)
        scene = SCENES[checkpoint['scene']] if checkpoint else SCENES[0]
        location = scene.name if checkpoint else 'Sân tập An Nghĩa Đường'
        actions = [('point', 'Tiếp tục' if checkpoint else 'Nhập môn', location, '1 ngón')]
        if checkpoint:
            actions.append(('light', 'Chơi từ đầu', '', '2 ngón'))
        actions.append(('heavy', 'Độ khó ván mới' if checkpoint else 'Độ khó', DIFFICULTIES[difficulty], '3 ngón'))
        panel = pygame.Surface((410, 101+len(actions)*67), pygame.SRCALPHA)
        pygame.draw.rect(panel, (23, 39, 41, 240), panel.get_rect(), border_radius=9)
        pygame.draw.rect(panel, (185, 161, 119, 180), panel.get_rect(), 1, border_radius=9)
        self.text(panel, 'Giữ tay ở giữa khung hình để chọn', 'body', CREAM, 20, 13)
        bottom = 0
        for i, (pose, name, detail, number) in enumerate(actions):
            y = 49+i*67
            row = pygame.Rect(13, y, 384, 61)
            primary = i == 0
            selected = active == pose
            fill = (235, 222, 191) if primary else (43, 61, 62)
            pygame.draw.rect(panel, fill, row, border_radius=5)
            if selected:
                pygame.draw.rect(panel, GOLD, row, 2, border_radius=5)
            fg = INK if primary else CREAM
            self.text(panel, name, 'action' if primary else 'body', fg, 29, y+(3 if primary else 17))
            if primary:
                self.text(panel, detail, 'small', (63, 78, 72), 30, y+35)
            elif detail:
                self.text(panel, detail, 'key', GOLD, 275, y+19, 'topright')
            pill = pygame.Rect(302, y+14, 80, 32)
            pygame.draw.rect(panel, INK if primary else (67, 84, 81), pill, border_radius=4)
            self.text(panel, number, 'key', CREAM, pill.centerx, pill.centery-1, 'center')
            if selected and progress:
                pygame.draw.line(panel, RED if primary else GOLD, (row.left+4,row.bottom-2),
                                 (row.left+4+round((row.width-8)*min(1.,progress)),row.bottom-2), 3)
            bottom=row.bottom
        pygame.draw.circle(panel, (126, 169, 145) if camera is not None or active else (186, 160, 117),
                           (25,bottom+24), 4)
        status='Đã nhận tay' if active else 'Webcam đã kết nối' if camera is not None else 'Đang chờ webcam'
        self.text(panel, status,'small',MIST,38,bottom+12)
        screen.blit(panel,(823,295))
        if camera is not None:
            frame=pygame.transform.smoothscale(camera,(160,90))
            screen.blit(frame,(1072,613))


if __name__ == '__main__':
    os.environ.setdefault('SDL_VIDEODRIVER','dummy')
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_mode((1,1))
    menu=TitleStudy()
    screen=pygame.Surface(SIZE)
    menu.draw(screen)
    pygame.image.save(screen,ROOT/'Menu_Tam_Giang_Hung_Phong_Nhap_Mon.png')
    checkpoint=load_checkpoint() or {'scene':3}
    menu.draw(screen,checkpoint,active='point',progress=.68)
    pygame.image.save(screen,ROOT/'Menu_Tam_Giang_Hung_Phong_Tiep_Tuc.png')
    pygame.quit()
