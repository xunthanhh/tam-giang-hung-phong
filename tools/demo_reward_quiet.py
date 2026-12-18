"""Minimal reward UI proposal, no gameplay or save changes."""
from pathlib import Path
from tempfile import gettempdir
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_campaign import Campaign,CampaignView,SIZE,pygame,cv2,mix_capture
from game.mission_result_quiet import QuietResultPreview,ease


def main():
    pygame.init();pygame.display.set_mode((1,1))
    v=CampaignView();preview=QuietResultPreview(v);screen=pygame.Surface(SIZE)
    g=Campaign();g.restore_homecoming(reported=True)
    scratch=Path(gettempdir());total=14.
    writer=cv2.VideoWriter(str(scratch/'reward_quiet_picture.mp4'),cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*'H264'),30,SIZE);assert writer.isOpened()
    for frame in range(round(total*30)):
        t=frame/30
        if t<12.1:preview.draw(t,screen)
        else:g.time=t;v.draw(g,screen)
        if 11.6<t<12.6:
            dark=pygame.Surface(SIZE);dark.fill((8,12,14))
            amount=ease((t-11.6)/.5) if t<12.1 else 1-ease((t-12.1)/.5)
            dark.set_alpha(round(255*amount));screen.blit(dark,(0,0))
        writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
        if frame==round(5.9*30):pygame.image.save(screen,'Demo_Thuong_Toi_Gian_V3.png')
    writer.release()
    mix_capture(scratch/'reward_quiet_audio.wav',total,
        [(0,'ben_nuoc'),(1.1,'chapter'),(2.65,'interact'),(3.7,'swing'),(4.8,'swing'),(6.0,'swing'),(11.7,'travel')],
        lead=0,speed=1)
    print('14s minimal UI proposal. Existing movement frames, no unlock or save changes.',flush=True)


if __name__=='__main__':main()
