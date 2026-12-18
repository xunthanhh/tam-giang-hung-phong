"""Restrained wuxia reward-screen preview; never changes save files."""
from pathlib import Path
from tempfile import gettempdir
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_campaign import Campaign,CampaignView,SIZE,pygame,cv2,mix_capture
from game.mission_result_wuxia import WuxiaResultPreview,ease


def main():
    pygame.init();pygame.display.set_mode((1,1))
    v=CampaignView();preview=WuxiaResultPreview(v);screen=pygame.Surface(SIZE)
    g=Campaign();g.restore_homecoming(reported=True)
    scratch=Path(gettempdir());total=18.2
    writer=cv2.VideoWriter(str(scratch/'reward_wuxia_picture.mp4'),cv2.CAP_MSMF,
        cv2.VideoWriter_fourcc(*'H264'),30,SIZE);assert writer.isOpened()
    for frame in range(round(total*30)):
        t=frame/30
        if t<16.1:preview.draw(t,screen)
        else:g.time=t;v.draw(g,screen)
        if 15.5<t<16.7:
            dark=pygame.Surface(SIZE);dark.fill((8,12,14))
            amount=ease((t-15.5)/.6) if t<16.1 else 1-ease((t-16.1)/.6)
            dark.set_alpha(round(255*amount));screen.blit(dark,(0,0))
        writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
        if frame==round(7.4*30):pygame.image.save(screen,'Demo_Thuong_Vo_Hiep_V2.png')
    writer.release()
    mix_capture(scratch/'reward_wuxia_audio.wav',total,
        [(0,'ben_nuoc'),(.98,'swing'),(1.1,'chapter'),(2.0,'interact'),(3.35,'learn'),
         (4.8,'swing'),(5.9,'swing'),(7.2,'swing'),(10.1,'swing'),(11.2,'swing'),(12.4,'swing'),(15.6,'travel')],
        lead=0,speed=1)
    print('18.2s restrained wuxia UI proposal; existing frames; no save or combat changes.',flush=True)


if __name__=='__main__':main()
