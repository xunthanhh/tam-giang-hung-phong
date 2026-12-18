"""Capture a standalone reward-screen proposal. No save or combat changes."""
from pathlib import Path
from tempfile import gettempdir
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_campaign import Campaign,CampaignView,SIZE,pygame,cv2,mix_capture
from game.mission_result_preview import MissionResultPreview,ease


def main():
    pygame.init();pygame.display.set_mode((1,1))
    v=CampaignView();preview=MissionResultPreview(v)
    screen=pygame.Surface(SIZE)
    g=Campaign();g.restore_homecoming(reported=True)
    scratch=Path(gettempdir())
    writer=cv2.VideoWriter(str(scratch/'reward_ui_picture.mp4'),cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*'H264'),30,SIZE);assert writer.isOpened()
    total=14.
    for frame in range(round(total*30)):
        t=frame/30
        if t<11.7:
            preview.draw(t,screen)
        else:
            g.time=t;v.draw(g,screen)
        if 11.1<t<12.2:
            dark=pygame.Surface(SIZE);dark.fill((8,12,14))
            alpha=ease((t-11.1)/.6) if t<11.7 else 1-ease((t-11.7)/.5)
            dark.set_alpha(round(255*alpha));screen.blit(dark,(0,0))
        writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
        if frame==round(5.3*30):pygame.image.save(screen,'Demo_Thuong_Nhiem_Vu.png')
    writer.release()
    mix_capture(scratch/'reward_ui_audio.wav',total,
        [(0,'ben_nuoc'),(1,'chapter'),(2.5,'learn'),(4.1,'swing'),(5.2,'swing'),(6.5,'swing'),(11.2,'travel')],lead=0,speed=1)
    print('14s UI proposal exported. Uses existing action frames. No gameplay unlock or save mutation.',flush=True)


if __name__=='__main__':main()
