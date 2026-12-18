"""Film one controlled exchange per hit type, using the campaign renderer."""
from pathlib import Path
import sys
from tempfile import gettempdir

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from game.campaign import Campaign, Enemy, Input
from tools.demo_all_moves import ExhibitionView
from tools.demo_campaign import SIZE, cv2, pygame, mix_capture


class ContactView(ExhibitionView):
    def draw_activity(self,*args):
        pass


def main():
    pygame.init()
    pygame.display.set_mode((1,1))
    view=ContactView()
    screen=pygame.Surface(SIZE)
    scratch=Path(gettempdir())
    writer=cv2.VideoWriter(str(scratch/'impact_v2_picture.mp4'),cv2.CAP_MSMF,
                           cv2.VideoWriter_fourcc(*'H264'),60,SIZE)
    assert writer.isOpened()
    events=[(0.,'trong_tran')]
    titles=('Đòn tay','Kiếm chém trúng','Bổ kiếm','Lính gạt kiếm','Lính đánh trúng Bách')
    frames=0
    try:
        for i,title in enumerate(titles):
            g=Campaign()
            g.enter(2)
            g.x=1150
            g.camera=g.x-585
            enemy=Enemy.spawn('guard',g.x+(76 if i==0 else 88))
            enemy.health=enemy.max_health=150
            g.enemies=[enemy]
            g.boxing=i==0
            enemy.state='recover'
            enemy.timer=4.
            if i==4:
                enemy.state='wind';enemy.wind=enemy.timer=.90
            cursor=len(g.events)
            parried=False
            hit=None
            for tick in range(150):
                # Arm a facing guard on the contact beat for the parry example.
                if i==3 and tick==39:
                    enemy.state='idle';enemy.counter_cooldown=0.
                cmd=Input(light=i in (0,1,3) and tick==30,heavy=i==2 and tick==30,face=1)
                g.step(1/60,cmd)
                for _,effect in g.events[cursor:]:
                    parried|=effect=='parry'
                    events.append((frames/60,effect))
                cursor=len(g.events)
                hit=hit or (g.contact if i==4 else enemy.contact)
                view.demo_actors=[]
                view.collect_actors=True
                view.draw(g,screen)
                view.collect_actors=False
                cx=view.project_x((g.x+enemy.x)/2,g.camera)
                rect=pygame.Rect(round(cx)-310,261,620,349)
                zoomed=pygame.transform.smoothscale(screen.subsurface(rect),SIZE)
                screen.blit(zoomed,(0,0));view.frame=screen
                zoom=SIZE[0]/rect.width
                for pose,x,y,height,facing,color,alpha,lean,reflect,lift,shadow in view.demo_actors:
                    view.actor(pose,(x-rect.x)*zoom,(y-rect.y)*zoom,height*zoom,
                               facing,color,alpha,lean,reflect,lift*zoom,shadow)
                # Repeat the contact layer over the enlarged actors.
                for actor in (g,enemy):
                    impact=actor.contact
                    if impact is not None and 0<=g.time-impact.time<.42:
                        feet=view.ground(g.floor)
                        canvas=pygame.Surface(SIZE,pygame.SRCALPHA)
                        original=view.frame
                        view.frame=canvas
                        view.contact_particles(actor,g,feet)
                        view.frame=original
                        screen.blit(pygame.transform.smoothscale(canvas.subsurface(rect),SIZE),(0,0))
                view.panel(pygame.Rect(25,22,550,78),238)
                view.text('TRẦN BÁCH   /   GIAO ĐẤU   ·   TỐC ĐỘ THẬT',44,30,16,(228,196,142))
                view.text(title,44,54,27)
                if hit and 0<=g.time-hit.time<.15 and i in (1,2):
                    pygame.image.save(screen,'Va_Cham_V2_Kiem.png')
                writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR))
                frames+=1
            assert (parried and not hit) if i==3 else hit and hit.blade==(i!=0),(i,hit,parried)
    finally:
        writer.release()
    mix_capture(scratch/'impact_v2_audio.wav',frames/60,events,lead=0,speed=1)
    pygame.quit()
    print(frames, 'frames')


if __name__=='__main__':main()
