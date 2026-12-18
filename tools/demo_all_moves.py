"""A labelled rehearsal of existing playable moves, without camera or save writes."""
import argparse
import json
from pathlib import Path
from tempfile import gettempdir
import sys
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.demo_campaign import Campaign,Input,CampaignView,SIZE,pygame,cv2,mix_capture
from game.campaign import BOXING_MOVES,MARTIAL_MOVES,SWORD_FORMS,Enemy,LIEN_HOAN_DURATION
from game.campaign_data import PRACTICE,SCENES

SPEED=.8
STEP=1/60


class Rehearsal(Campaign):
    def __init__(self):
        self.demo_scene=replace(SCENES[0],npc='')
        super().__init__()

    @property
    def scene(self):return self.demo_scene

    @property
    def level(self):return 5  # Preview all existing forms; no campaign unlock is written.


class ExhibitionView(CampaignView):
    def hud(self,*args,**kwargs):pass
    def route_guide(self,*args):pass
    def practice_guide(self,*args):pass
    def draw_dojo_class(self,*args,**kwargs):pass
    def draw_practice_field(self,*args):pass

    def actor(self,pose,x,y,height,facing,color,alpha=255,lean=0,reflect=False,lift=0.,shadow=True):
        if getattr(self,'collect_actors',False):
            self.demo_actors.append((pose,x,y,height,facing,color,alpha,lean,reflect,lift,shadow))
            return
        super().actor(pose,x,y,height,facing,color,alpha,lean,reflect,lift,shadow)


def catalog():
    rows=[]
    for source,moves in BOXING_MOVES.items():
        for turn,move in enumerate(moves):
            rows.append(dict(group='TAY KHÔNG · BOXING',name=move.name,kind='boxing',source=source,turn=turn,duration=move.duration,expected='boxing:'+move.sprite))
    for name,turn in (('Đá xoay tại võ đường',0),('Lộn vai tại võ đường',1)):
        rows.append(dict(group='CĂN BẢN VÕ ĐƯỜNG',name=name,kind='school',turn=turn,expected='school:'+('spin' if turn==0 else 'roll')))
    for move in MARTIAL_MOVES:
        rows.append(dict(group='CƯỚC PHÁP · NHÀO LỘN',name=move.name,kind='martial',source=move.source,duration=move.duration,expected='martial:'+move.sprite))
    rows.append(dict(group='VÕ CÔNG NHẬN THƯỞNG',name='Liên Hoàn Cước',kind='chain',expected='lien_hoan'))
    for weapon,group in ((0,'KIẾM PHÁP'),(1,'BIẾN THỂ DÙNG ĐAO')):
        for source,title,duration in (('light','Chém ngang',.39),('heavy','Bổ xuống',.67)):
            rows.append(dict(group=group,name=title,kind='basic',weapon=weapon,source=source,duration=duration,expected=source))
        for form in SWORD_FORMS:
            rows.append(dict(group=group,name=form.name,kind='form',weapon=weapon,source=form.source,follow=form.follow,duration=form.duration,expected='form:'+form.name,unlock=form.unlock))
    rows.extend((dict(group='PHÒNG THỦ',name='Giữ thế đỡ',kind='guard',expected='guard'),
                 dict(group='PHÒNG THỦ',name='Né tránh · đổi vị trí',kind='dodge',expected='dodge')))
    return rows


def attack(source):return Input(light=source=='light',heavy=source=='heavy',face=1)


def scenario(row):
    g=Rehearsal();g.practice=len(PRACTICE);g.dojo_departing=True
    g.x=1350.;g.camera=g.x-585;g.inspected=True;g.chapter_card=0.
    g.weapon=row.get('weapon',0)
    plan=[(.30,Input())]
    pulse=STEP
    kind=row['kind']
    if kind=='boxing':
        g.boxing=True;g.boxing_turn[row['source']]=row['turn']
        plan.extend(((pulse,attack(row['source'])),(row['duration']+.55,Input())))
    elif kind=='school':
        g.practice=6;g.practice_hits=row['turn'];g.dojo_departing=False
        g.x=240.;g.camera=0.;g.inspected=False
        plan.extend(((pulse,Input(dodge=True)),(.78,Input())))
    elif kind=='basic':
        plan.extend(((pulse,attack(row['source'])),(row['duration']+.6,Input())))
    elif kind in ('martial','form','chain'):
        source='heavy' if kind=='chain' else row['source']
        g.lien_hoan_unlocked=kind=='chain'
        if source=='parry':
            enemy=Enemy.spawn('guard',g.x+87)
            enemy.health=enemy.max_health=150
            enemy.state='wind';enemy.timer=.55;enemy.wind=.77
            g.enemies=[enemy]
            plan.extend(((.27,Input(guard=True,face=1)),(.05,Input())))
        elif source=='guard':plan.extend(((.38,Input(guard=True,face=1)),(.05,Input())))
        elif source=='dodge':plan.extend(((pulse,Input(dodge=True,move=-1,face=1)),(.80,Input())))
        else:plan.extend(((pulse,attack(source)),(.73 if source=='heavy' else .46,Input())))
        follow=Input(dodge=True,face=1) if kind=='martial' else attack('heavy' if kind=='chain' else row['follow'])
        plan.extend(((pulse,follow),((LIEN_HOAN_DURATION if kind=='chain' else row['duration'])+.60,Input())))
    elif kind=='guard':plan.extend(((1.1,Input(guard=True,face=1)),(.45,Input())))
    else:plan.extend(((pulse,Input(dodge=True,move=-1,face=1)),(.9,Input())))
    return g,plan


def run(args):
    rows=catalog();v=screen=writer=None
    if not args.verify:
        pygame.init();pygame.display.set_mode((1,1))
        v=ExhibitionView();screen=pygame.Surface(SIZE)
        writer=cv2.VideoWriter(str(Path(gettempdir())/'all_moves_picture.mp4'),cv2.CAP_MSMF,
            cv2.VideoWriter_fourcc(*'H264'),30,SIZE)
        assert writer.isOpened()
    frames=0;sim_total=0.;events=[];report=[]
    try:
        for number,row in enumerate(rows,1):
            g,plan=scenario(row);seen=set();local=0.;ticks=0;captured=False
            beginning=frames/30
            for duration,command in plan:
                remaining=duration
                while remaining>1e-7:
                    dt=min(STEP*SPEED,remaining);remaining-=dt
                    g.step(dt,command);local+=dt;ticks+=1
                    if g.guarding:seen.add('guard')
                    if g.action:seen.add(g.action)
                    if g.action=='martial_form':seen.add('martial:'+g.active_martial.sprite)
                    if g.action=='sword_form':seen.add('form:'+g.active_form.name)
                    if g.boxing_move and g.action in ('light','heavy'):seen.add('boxing:'+g.boxing_move.sprite)
                    if g.action=='dodge' and g.practicing:seen.add('school:'+g.practice_acrobat)
                    if writer and ticks%2==0:
                        v.demo_actors=[];v.collect_actors=True
                        v.draw(g,screen)
                        v.collect_actors=False
                        # A close view of the same game rendering and foot contact.
                        cx=v.project_x(g.x,g.camera)
                        crop=pygame.Rect(round(cx-360),228,720,405);crop.clamp_ip(screen.get_rect())
                        image=pygame.transform.smoothscale(screen.subsurface(crop),SIZE)
                        screen.blit(image,(0,0));v.frame=screen
                        # Draw source sprites at the final viewing size, avoiding
                        # a downsample to game scale followed by an enlargement.
                        zoom=SIZE[0]/crop.width
                        for pose,ax,ay,height,facing,color,alpha,lean,reflect,lift,shadow in v.demo_actors:
                            v.actor(pose,(ax-crop.x)*zoom,(ay-crop.y)*zoom,height*zoom,
                                    facing,color,alpha,lean,reflect,lift*zoom,shadow)
                        v.panel(pygame.Rect(26,22,1228,92),235)
                        v.text(row['group'],46,34,16,(238,199,133))
                        v.text(row['name'],46,59,36,(250,245,233))
                        v.text(f'{number:02d} / {len(rows):02d}',1232,42,27,align='topright')
                        note=f'Mở ở màn {row["unlock"]} · xem trước chiêu đã có' if 'unlock' in row else 'Động tác và hiệu ứng từ game hiện tại'
                        v.panel(pygame.Rect(26,662,1228,36),225)
                        v.text(note,44,671,16)
                        v.text('Trình diễn chậm 0,8×',1232,671,16,align='topright')
                        # Brief dark edges separate clips without hiding the strikes.
                        fade=max(0.,1-local/.12)
                        if fade:
                            shade=pygame.Surface(SIZE);shade.fill((10,14,13));shade.set_alpha(round(fade*255));screen.blit(shade,(0,0))
                        writer.write(cv2.cvtColor(pygame.surfarray.array3d(screen).transpose(1,0,2),cv2.COLOR_RGB2BGR));frames+=1
                        if row['expected'] in seen and not captured and g.action and g.action_time<g.action_total*.55:
                            if row['kind'] in ('martial','chain'):
                                pygame.image.save(screen,f'Tran_Bach_Bieu_Dien_{number:02d}.png')
                            captured=True
            assert row['expected'] in seen,(row,seen,g.action,g.link_source)
            for t,effect in g.events:
                events.append((beginning*SPEED+t,effect))
            report.append(dict(number=number,name=row['name'],group=row['group'],video_start=round(beginning,2),verified=row['expected']))
            sim_total+=local
            print(f'{number:02d}/{len(rows)} {row["name"]}: OK',flush=True)
    finally:
        if writer:writer.release()
    if writer:
        mix_capture(Path(gettempdir())/'all_moves_audio.wav',frames/30,events,lead=0,speed=SPEED)
    result=dict(segments=report,frames=frames,seconds=round(frames/30,2),playback_speed=SPEED,
                camera_opened=False,save_written=False,mode='isolated rehearsal with future sword forms enabled')
    Path('docs/TRAN_BACH_TOAN_BO_CHIEU.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'All {len(rows)} segments verified. Video: {frames/30:.2f}s',flush=True)
    if writer:pygame.quit()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--verify',action='store_true')
    run(parser.parse_args())
