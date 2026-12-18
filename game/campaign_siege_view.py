"""Grounded staging for the assault; shares the campaign's veteran animations."""
import math
import pygame
from game.campaign_siege import CELL_X, SAFE_X, ALLY_LANES
from game.campaign import MARTIAL_MOVES


def load_raid_sprites(directory):
    sprites={}
    sheets=(('raid_disciples',6,('hai_tornado','hai_aerial','lam_tornado','lam_aerial')),
            ('raid_cavalry',4,('horse_run','horse_lower','horse_recover')))
    for name,cols,actions in sheets:
        sheet=pygame.image.load(directory/f'{name}.png').convert_alpha()
        width=sheet.get_width()//cols
        height=sheet.get_height()//(3*len(actions))
        for row,action in enumerate(actions):
            for index in range(cols*3):
                y,x=divmod(index,cols)
                rect=(x*width,(row*3+y)*height,width,height)
                sprites[f'veteran_raid_{action}_{index}']=sheet.subsurface(rect)
    return sprites


def load_brothers(directory):
    sheet=pygame.image.load(directory/'rescued_brothers_v1.png').convert_alpha()
    w,h=sheet.get_size();sprites={}
    for i in range(16):
        col,row=i%4,i//4
        tile=sheet.subsurface((col*w//4,row*h//4,w//4,h//4)).copy()
        bounds=tile.get_bounding_rect(min_alpha=100)
        standing=sheet.subsurface((0,(i//8)*h//2,w//4,h//4)).get_bounding_rect(min_alpha=100)
        scale=300/standing.height
        image=pygame.transform.smoothscale(tile,(round(tile.get_width()*scale),round(tile.get_height()*scale)))
        frame=pygame.Surface((500,440),pygame.SRCALPHA)
        frame.blit(image,(250-round(bounds.centerx*scale),430-round(bounds.bottom*scale)))
        sprites[f'veteran_rescued_{i//8}_{i%8}']=frame
    return sprites


def draw_siege(view,g,floor,tint):
    project=lambda wx:view.project_x(wx,g.camera)
    for i,a in enumerate(g.mounted_allies):
        role=('hai','lam')[i%2]
        lift=0.
        if a.swing:
            phase=1-a.swing/a.action_total
            move=next((m for m in MARTIAL_MOVES if m.sprite==a.move_kind),None)
            if move:
                age=phase*a.action_total
                flight=max(0.,min(1.,(age-move.takeoff)/move.flight)) if move.flight else 0.
                lift=(5 if move.sprite=='aerial' else 33)*math.sin(math.pi*flight)
                if move.sprite=='aerial':
                    pose=f'veteran_raid_{role}_aerial_{min(17,int(phase*18))}'
                elif move.sprite=='tornado':
                    frame=min(12,int(age/move.contact*12)) if age<=move.contact else min(17,12+int((age-move.contact)/(a.action_total-move.contact)*6))
                    pose=f'veteran_raid_{role}_tornado_{frame}'
                else:
                    pose=f'veteran_{role}_kick_{min(7,int(phase*8))}'
            else:
                pose=f'veteran_{role}_{a.move_kind}_{min(7,int(phase*8))}'
        elif a.moving:
            pose=f'veteran_{role}_walk_{int(a.stride/11)%12}'
        else:pose=f'veteran_{role}_blade_0'
        if g.index==7 and i==5:
            frame=min(11,int((1-a.swing/a.action_total)*12)) if a.swing else int(a.stride/18)%4 if a.moving else 0
            pose=f'school_master_{frame}'
        y=view.ford_ground(a.x,floor) if g.index==5 else floor+ALLY_LANES[i]
        slide,lean=view.contact_motion(a,g.time)
        view.actor(pose,project(a.x)+slide,y,171,a.facing,tint,lean=lean,lift=lift)
        view.contact_particles(a,g,y)
    if g.index==7:
        view.ambience.pennant(view.frame,project(1450),floor-130,g.time,(107,78,48),.8)
        if g.master_capture>0:
            master=g.mounted_allies[5]
            view.text('THẦY BỊ VÂY',project(master.x),floor-167,16,(228,146,104),'midbottom')
        if g.defense_won:view.marker(project(1450),floor,g.time)
        return
    if g.index!=6:return
    opening=0. if g.cell_opened_at is None else min(1.,(g.time-g.cell_opened_at)/1.2)
    opening=opening*opening*(3-2*opening)
    age=-1. if g.cell_opened_at is None else g.time-g.cell_opened_at
    for i in range(2):
        blend=max(0.,min(1.,(age-1.2-i*.45)/1.0))
        blend=blend*blend*(3-2*blend)
        wx=CELL_X+(-43,42)[i]+(g.siege_rescued_x-CELL_X-92*i)*blend
        y=450+(floor+(-17,14)[i]-450)*blend
        moving=g.siege_rescued_moving or 0<blend<1
        exit_distance=math.hypot(92*i,floor+(-17,14)[i]-450)*blend
        frame=1+int((g.siege_rescued_stride+exit_distance)/14+i*.8)%7 if moving else 0
        view.actor(f'veteran_rescued_{i}_{frame}',project(wx),y,157,1,tint)
    # A physical barred door compresses around its left hinge as it opens.
    # All geometry is tied to the painted opening, never to the player camera.
    x=project(CELL_X)-85
    width=max(11,round(174*(1-opening*.94)))
    gate=pygame.Surface((width+12,148),pygame.SRCALPHA)
    for u in (0.,.16,.33,.50,.67,.84,1.):
        bx=6+round(u*width)
        pygame.draw.line(gate,(54,39,27),(bx,3),(bx,145),7)
        pygame.draw.line(gate,(125,95,58),(bx-1,4),(bx-1,143),2)
    for y in (4,45,101,144):
        pygame.draw.line(gate,(70,48,30),(3,y),(width+9,y),7)
        pygame.draw.line(gate,(157,123,73),(3,y-2),(width+9,y-2),1)
    if opening<.2:
        pygame.draw.rect(gate,(63,66,61),(width//2,73,13,18),border_radius=2)
        pygame.draw.circle(gate,(177,155,111),(width//2+6,80),2)
    view.world_image(gate,(round(x),312),460)
    # Flags, moving smoke and leaves use the same world projection as scenery.
    for wx in (1880,2450,3780):
        px=project(wx)
        if -60<px<1340:
            view.ambience.pennant(view.frame,px,floor-160,g.time+wx*.01,(138,67,46),.8)


def siege_status(view,g):
    if g.index==7:
        view.panel(pygame.Rect(350,66,480,73),240)
        title='ĐÃ BẢO VỆ ĐƯỢC THẦY' if g.defense_won else f'BẢO VỆ ĐẶNG HỔ · ĐỢT {g.defense_wave}/3'
        view.text(title,590,72,19,(238,199,133),'midtop')
        view.bar(370,102,300,9,g.guild_health/100,(171,133,78))
        view.text(f'Bị khống chế {int(g.master_capture)}%' if g.master_capture>0 else 'Thầy an toàn',810,98,16,align='topright')
        left,right,y=371,670,125
        project=lambda wx:round(left+(right-left)*wx/g.scene.length)
        pygame.draw.line(view.frame,(110,99,77),(left,y),(right,y),2)
        for enemy in g.living:
            if enemy.entry_at is None:
                x=project(enemy.x)
                pygame.draw.line(view.frame,(199,118,91),(x,y-3),(x,y+2),2)
        for ally in g.mounted_allies:
            pygame.draw.circle(view.frame,(137,164,143),(project(ally.x),y),3)
        x=project(g.x)
        pygame.draw.polygon(view.frame,(247,207,130),((x,y-7),(x-4,y-12),(x+4,y-12)))
        view.text('Vị trí trong sân',810,115,16,align='topright')
        if g.defense_captain is not None and g.defense_captain.health>0 and g.defense_captain.state!='entry_wait':
            view.text('Đội trưởng',view.project_x(g.defense_captain.x,g.camera),view.ground(g.floor)-180,16,(238,199,133),'midbottom')
        return
    if g.index!=6:return
    labels=('PHÁ VÒNG CANH','ĐÁNH VÀO TRẠI','ĐƯA HUYNH ĐỆ RA NGOÀI','RÚT LUI THÀNH CÔNG')
    view.panel(pygame.Rect(350,66,480,49),240)
    view.text(labels[g.siege_stage],590,69,16,(238,199,133),'midtop')
    rescued=2 if g.inspected else 0
    total=len(g.scene.enemies)+len(g.scene.reinforcements)
    view.text(f'6 huynh đệ tiếp ứng  ·  Lính đã hạ {total-len(g.living)-(8 if g.pending_wave else 0)}/{total}  ·  Cứu {rescued}/2',
              590,93,16,(230,225,211),'midtop')
