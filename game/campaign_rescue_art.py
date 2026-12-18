"""Register the painted sprites and the moving parts of the prison wagon."""

import pygame
import cv2
import numpy as np


def load_school_sprites(directory):
    """Register action sheets at one adult height and floor baseline."""
    sprites={}
    sheets=(('school_straights',('jab','cross')),
            ('school_power',('hook','uppercut')),
            ('school_acrobatics',('spin','roll')),
            ('school_blades',('cut','chop','walk')),
            ('school_disciples',('pupil_fist','pupil_sword')),
            ('school_companions',('hai','lam')),
            ('school_master',('master',)),
            ('kungfu_back_kick',('back_kick',)),
            ('kungfu_jump_front',('jump_front',)),
            ('kungfu_tornado',('tornado',)),
            ('kungfu_aerial',('aerial',)))
    for filename,actions in sheets:
        sheet=pygame.image.load(directory/f'{filename}.png')
        width,height=sheet.get_size()
        martial=filename.startswith('kungfu_')
        count_per_action=24 if martial else 12
        rows=count_per_action//6*len(actions)
        tiles=[]
        for index in range(rows*6):
            row,col=divmod(index,6)
            left,top=col*width//6,row*height//rows
            rect=pygame.Rect(left,top,(col+1)*width//6-left,(row+1)*height//rows-top)
            tile=sheet.subsurface(rect).copy()
            alpha=pygame.surfarray.array_alpha(tile)
            if martial:
                # Remove the low-opacity export matte before registering a pose.
                alpha=np.clip((alpha.astype(np.float32)-220)*255/28,0,255).astype(np.uint8)
            count,labels,stats,_=cv2.connectedComponentsWithStats((alpha>150).astype(np.uint8))
            if count<2:
                raise ValueError(f'Empty pose {index} in {filename}')
            body=1+int(np.argmax(stats[1:,cv2.CC_STAT_AREA]))
            silhouette=cv2.dilate((labels==body).astype(np.uint8),np.ones((3,3),np.uint8))
            pixels=pygame.surfarray.pixels_alpha(tile)
            pixels[:]=np.minimum(alpha,silhouette*255)
            del pixels
            tiles.append(tile)
        reference=24 if filename=='school_blades' else 0
        standing=tiles[reference].get_bounding_rect(min_alpha=90).height
        if standing==0:
            raise ValueError(f'Empty standing pose in {filename}')
        scale=300/standing
        for index,tile in enumerate(tiles):
            bounds=tile.get_bounding_rect(min_alpha=90)
            image=pygame.transform.smoothscale(tile,(round(tile.get_width()*scale),round(tile.get_height()*scale)))
            canvas=(640,560) if martial else (520,440)
            frame=pygame.Surface(canvas,pygame.SRCALPHA)
            action=actions[index//count_per_action]
            offset_x=tile.get_width()*scale/2
            if action=='walk' and bounds.height>20:
                a=pygame.surfarray.array_alpha(tile).T
                top_slice=a[bounds.top:bounds.top+max(8,round(bounds.height*.26)),:]
                xs=np.nonzero(top_slice>140)[1]
                if xs.size:
                    offset_x=float(np.median(xs))*scale
            frame.blit(image,(round(canvas[0]/2-offset_x),round((canvas[1]-10)-bounds.bottom*scale)))
            prefix='kungfu' if martial else 'school'
            sprites[f'{prefix}_{action}_{index%count_per_action}']=frame
    return sprites


def load_pass_riders(directory):
    """Trot/rear drawings share physical scale and hoof baseline, not crop size."""
    sprites={}
    for file,columns,rows,names,per_action in (
            ('pass_ride_v2',4,3,('bach',),12),
            ('pass_companions_v2',6,4,('hai','lam'),12),
            ('pass_dismount_v2',4,7,('descend_bach','descend_hai','descend_lam'),8),
            ('pass_rear_v2',6,4,('rear',),24)):
        sheet=pygame.image.load(directory/f'{file}.png')
        width,height=sheet.get_size()
        tiles=[]
        for i in range(rows*columns):
            if file=='pass_dismount_v2' and i==27:
                tiles.append(None)
                continue
            row,col=divmod(i,columns)
            left,top=col*width//columns,row*height//rows
            tile=sheet.subsurface((left,top,(col+1)*width//columns-left,(row+1)*height//rows-top)).copy()
            alpha=pygame.surfarray.array_alpha(tile)
            alpha=np.clip((alpha.astype(np.float32)-220)*255/28,0,255).astype(np.uint8)
            count,labels,stats,_=cv2.connectedComponentsWithStats((alpha>150).astype(np.uint8))
            if count<2:
                raise ValueError(f'Empty mounted pose {file} {i}')
            body=1+int(np.argmax(stats[1:,cv2.CC_STAT_AREA]))
            mask=cv2.dilate((labels==body).astype(np.uint8),np.ones((3,3),np.uint8))
            pixels=pygame.surfarray.pixels_alpha(tile)
            pixels[:]=np.minimum(alpha,mask*255)
            del pixels
            tiles.append(tile)
        for group,name in enumerate(names):
            first=tiles[group*per_action]
            scale=300/first.get_bounding_rect(min_alpha=90).height
            for i in range(per_action):
                tile=tiles[group*per_action+i]
                bounds=tile.get_bounding_rect(min_alpha=90)
                image=pygame.transform.smoothscale(tile,(round(tile.get_width()*scale),round(tile.get_height()*scale)))
                frame=pygame.Surface((640,480),pygame.SRCALPHA)
                frame.blit(image,(round(320-tile.get_width()*scale/2),round(470-bounds.bottom*scale)))
                sprites[f'mount_{name}_{i}']=frame
            if file=='pass_dismount_v2':
                tile=tiles[24+group]
                bounds=tile.get_bounding_rect(min_alpha=90)
                image=pygame.transform.smoothscale(tile,(round(tile.get_width()*scale),round(tile.get_height()*scale)))
                frame=pygame.Surface((640,480),pygame.SRCALPHA)
                frame.blit(image,(round(320-tile.get_width()*scale/2),round(470-bounds.bottom*scale)))
                sprites[f'mount_park_{group}']=frame
    return sprites


def load_pass_people(directory):
    """Extract actual silhouettes; generated sheets do not always honour their grid.

    Group by foot baselines, isolate one body plus its stool/weapon, and retain
    the standing reference scale for every crouch, kick and fall in that action.
    """
    sprites={}
    sheets=(('pass_stealth_v3',4,6,('sneak_bach','sneak_hai','sneak_lam'),8),
            ('pass_allies_fight_v3',0,8,('hai_blade','hai_kick','lam_blade','lam_kick'),8),
            ('pass_allies_walk_v3',6,4,('hai_walk','lam_walk'),12),
            ('pass_guard_spear_v3',4,6,('spear_defend','spear_counter'),12),
            ('pass_guard_blade_v3',4,6,('blade_defend','blade_counter'),12),
            ('pass_guard_fall_v3',4,6,('spear_fall','blade_fall'),12),
            ('pass_camp_rest_v3',4,3,('camp',),12),
            ('pass_drop_v3',4,3,('drop',),12),
            ('pass_carry_v3',4,3,('carry',),12),
            ('rescue_walk_v4',4,6,('civilian_walk0','civilian_walk1','civilian_walk2'),8),
            ('rescue_exit_v4',4,6,('civilian_exit0','civilian_exit1','civilian_exit2'),8))
    for file,columns,expected_rows,actions,steps in sheets:
        sheet=pygame.image.load(directory/f'{file}.png')
        alpha=pygame.surfarray.array_alpha(sheet).T
        alpha=np.clip((alpha.astype(np.float32)-175)*255/75,0,255).astype(np.uint8)
        binary=cv2.morphologyEx((alpha>155).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        count,labels,stats,centres=cv2.connectedComponentsWithStats(binary)
        candidates=[i for i in range(1,count) if stats[i,cv2.CC_STAT_HEIGHT]>36 and stats[i,cv2.CC_STAT_AREA]>450]
        if columns:
            bodies=sorted(candidates,key=lambda i:stats[i,4],reverse=True)[:columns*expected_rows]
        else:
            biggest=max(stats[i,4] for i in candidates)
            bodies=[i for i in candidates if stats[i,4]>biggest*.27]
        median=float(np.median([stats[i,3] for i in bodies]))
        rows=[]
        for i in sorted(bodies,key=lambda n:stats[n,1]+stats[n,3]):
            floor=float(stats[i,1]+stats[i,3])
            row=next((r for r in rows if abs(r[0]-floor)<median*.18),None)
            if row is None:
                rows.append([floor,[i]])
            else:
                row[1].append(i)
        rows.sort(key=lambda r:r[0])
        if len(rows)!=expected_rows or columns and any(len(r[1])!=columns for r in rows):
            raise ValueError(f'{file}: invalid silhouette rows {[len(r[1]) for r in rows]}')
        for row in rows:
            row[1].sort(key=lambda i:centres[i,0])
        sequences=[]
        if columns:
            ordered=[(i,col,len(row[1])) for row in rows for col,i in enumerate(row[1])]
            sequences=[ordered[g*steps:(g+1)*steps] for g in range(len(actions))]
        else:
            # This source contains a defensive row and an attacking row per move.
            # Register the attacking row, preserving its real contact pose.
            for g in range(len(actions)):
                row=rows[g*2+1][1]
                if len(row)==7:
                    picks=(0,1,2,3,4,4,5,6)
                else:
                    picks=tuple(round(i*(len(row)-1)/(steps-1)) for i in range(steps))
                sequences.append([(row[k],k,len(row)) for k in picks])
        for action,sequence in zip(actions,sequences):
            reference=sequence[7 if file=='rescue_exit_v4' else 0][0]
            scale=300/stats[reference,3]
            for frame_index,(body,col,ncols) in enumerate(sequence):
                x,y,w,h=stats[body,:4]
                floor=y+h
                near=[]
                for i in range(1,count):
                    if i in bodies or stats[i,4]<stats[body,4]*.035:
                        continue
                    px,py=centres[i]
                    if abs((stats[i,1]+stats[i,3])-floor)<22 and col*sheet.get_width()/ncols<px<(col+1)*sheet.get_width()/ncols:
                        near.append(i)
                ids=[body,*near]
                left=max(0,min(stats[i,0] for i in ids)-4)
                top=max(0,min(stats[i,1] for i in ids)-4)
                right=min(sheet.get_width(),max(stats[i,0]+stats[i,2] for i in ids)+4)
                bottom=min(sheet.get_height(),max(stats[i,1]+stats[i,3] for i in ids)+4)
                tile=sheet.subsurface((left,top,right-left,bottom-top)).copy()
                mask=np.isin(labels[top:bottom,left:right],ids).astype(np.uint8)
                mask=cv2.dilate(mask,np.ones((3,3),np.uint8))
                solid=cv2.erode(mask,np.ones((3,3),np.uint8))
                pixels=pygame.surfarray.pixels_alpha(tile)
                pixels[:]=np.maximum(np.minimum(alpha[top:bottom,left:right],mask*255),solid*255).T
                del pixels
                image=pygame.transform.smoothscale(tile,(round(tile.get_width()*scale),round(tile.get_height()*scale)))
                frame=pygame.Surface((640,440),pygame.SRCALPHA)
                anchor=(col+.5)*sheet.get_width()/ncols
                frame.blit(image,(round(320+(left-anchor)*scale),round(430+(top-floor)*scale)))
                sprites[f'veteran_{action}_{frame_index}']=frame
                if action=='drop' and frame_index==11 and near:
                    idle=tile.copy()
                    pixels=pygame.surfarray.pixels_alpha(idle)
                    body_mask=cv2.dilate((labels[top:bottom,left:right]==body).astype(np.uint8),np.ones((3,3),np.uint8))
                    pixels[:]=(body_mask*255).T
                    del pixels
                    image=pygame.transform.smoothscale(idle,(round(idle.get_width()*scale),round(idle.get_height()*scale)))
                    idle_frame=pygame.Surface((640,440),pygame.SRCALPHA)
                    idle_frame.blit(image,(round(320+(left-anchor)*scale),round(430+(top-floor)*scale)))
                    sprites['veteran_bach_idle_0']=idle_frame
                    crate=max(near,key=lambda n:stats[n,4])
                    cx,cy,cw,ch=stats[crate,:4]
                    part=sheet.subsurface((cx,cy,cw,ch)).copy()
                    pixels=pygame.surfarray.pixels_alpha(part)
                    pixels[:]=np.where(labels[cy:cy+ch,cx:cx+cw]==crate,255,0).astype(np.uint8).T
                    del pixels
                    image=pygame.transform.smoothscale(part,(round(cw*scale),round(ch*scale)))
                    box=pygame.Surface((640,440),pygame.SRCALPHA)
                    box.blit(image,image.get_rect(midbottom=(320,430)))
                    sprites['veteran_chest_0']=box
    return sprites


def load_locomotion_v5(directory):
    sprites={}
    for filename,names in (('bach_locomotion_v5',('bach_walk','bach_jog')),
                           ('guard_locomotion_v5',('spear_walk','blade_walk'))):
        sheet=pygame.image.load(directory/(filename+'.png'))
        w,h=sheet.get_size()
        scale=None
        for group,name in enumerate(names):
            for index in range(12):
                row,col=divmod(group*12+index,6)
                tile=sheet.subsurface((col*w//6,row*h//4,w//6,h//4)).copy()
                alpha=pygame.surfarray.array_alpha(tile).T
                rgb=pygame.surfarray.array3d(tile).transpose(1,0,2)
                clean=(alpha>238)&~(np.min(rgb,axis=2)>210)
                mask=cv2.morphologyEx(clean.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
                count,labels,stats,_=cv2.connectedComponentsWithStats(mask)
                body=1+int(np.argmax(stats[1:,4]))
                x,y,bw,bh=stats[body,:4]
                solid=(labels==body).astype(np.uint8)
                pixels=pygame.surfarray.pixels_alpha(tile)
                pixels[:]=(solid*255).T
                del pixels
                if scale is None:scale=300/bh
                # Center on head/upper-chest centerline so swinging arms/legs never jitter X.
                head_slice=solid[y+int(bh*.05):y+max(10,int(bh*.28))]
                positions=np.nonzero(head_slice)[1]
                if not positions.size:
                    positions=np.nonzero(solid[y+int(bh*.35):y+int(bh*.60)])[1]
                pivot=float(np.median(positions))
                part=tile.subsurface((x,y,bw,bh))
                img_h=round(bh*scale)
                image=pygame.transform.smoothscale(part,(round(bw*scale),img_h))
                # Airborne jog stride frames tuck knees up; keep head level smooth instead of dropping head to floor.
                stride_lift=min(22,max(0,round((294-img_h)*.62))) if 'jog' in name else 0
                frame=pygame.Surface((640,440),pygame.SRCALPHA)
                frame.blit(image,(round(320+(x-pivot)*scale),430-img_h-stride_lift))
                sprites[f'veteran_{name}_{index}']=frame
    return sprites


def load_captain_sprites(directory):
    """Load the 6x4 bearded gold-armored Boss locomotion/parry/dodge & slash/aerial/fall sheets."""
    sprites={}
    specs=(
        ('captain_locomotion_defend',(('walk',12),('defend',6),('dodge',6))),
        ('captain_combat',(('slash',12),('aerial',6),('fall',6))),
    )
    scale=None
    for filename,groups in specs:
        path=directory/f'{filename}.png'
        if not path.is_file():
            continue
        sheet=pygame.image.load(path)
        w,h=sheet.get_size()
        cells=[]
        for index in range(24):
            row,col=divmod(index,6)
            tile=sheet.subsurface((col*w//6,row*h//4,(col+1)*w//6-col*w//6,(row+1)*h//4-row*h//4)).copy()
            alpha=pygame.surfarray.array_alpha(tile).T
            count,labels,stats,_=cv2.connectedComponentsWithStats((alpha>90).astype(np.uint8))
            if count<2:
                continue
            body=1+int(np.argmax(stats[1:,4]))
            bx,by,bw,bh=stats[body,:4]
            # Keep sword tips / dropped broadsword pieces close to body within the same cell
            keep=[i for i in range(1,count) if stats[i,4]>45]
            x0=min(stats[i,0] for i in keep)
            y0=min(stats[i,1] for i in keep)
            x1=max(stats[i,0]+stats[i,2] for i in keep)
            y1=max(stats[i,1]+stats[i,3] for i in keep)
            mask=np.isin(labels,keep).astype(np.uint8)
            pixels=pygame.surfarray.pixels_alpha(tile)
            pixels[:]=np.minimum(alpha,mask*255).T
            del pixels
            cells.append((tile.subsurface((x0,y0,x1-x0,y1-y0)).copy(),bx-x0,by-y0,bw,bh))
        if scale is None and cells:
            scale=300/max(1,cells[0][4])
        cursor=0
        for action,total in groups:
            for idx in range(total):
                part,rx,ry,rbw,rbh=cells[cursor]
                cursor+=1
                pw,ph=part.get_size()
                sw,sh=max(1,round(pw*scale)),max(1,round(ph*scale))
                image=pygame.transform.smoothscale(part,(sw,sh))
                a=pygame.surfarray.array_alpha(part).T
                top_slice=a[ry:ry+max(8,int(rbh*.26)),:]
                xs=np.nonzero(top_slice>120)[1]
                pivot=float(np.median(xs)) if xs.size else (rx+rbw*.5)
                frame=pygame.Surface((640,440),pygame.SRCALPHA)
                frame.blit(image,(round(320-pivot*scale),430-sh))
                sprites[f'veteran_captain_{action}_{idx}']=frame
    return sprites


def _frames(sheet, prefix, row_cuts, pivots, run_frames=0):
    width=sheet.get_width()
    cell_width=width//4
    cell_height=max(max(b-a for a,b in zip(cuts,cuts[1:])) for cuts in row_cuts)+12
    frames={}
    for index,pivot in enumerate(pivots):
        row,col=divmod(index,4)
        top,bottom=row_cuts[col][row:row+2]
        left=col*width//4
        tile=sheet.subsurface((left,top,(col+1)*width//4-left,bottom-top))
        bounds=tile.get_bounding_rect(min_alpha=80)
        frame=pygame.Surface((cell_width+124,cell_height),pygame.SRCALPHA)
        # Cell heights differ between source sheets. The old hard-coded 340
        # lifted every walking frame above the baseline of the standing pose.
        lift=0
        frame.blit(tile,(round(frame.get_width()/2-pivot*cell_width),
                         cell_height-7-bounds.bottom-lift))
        frames[f'{prefix}_{index}']=frame
    return frames


def load_rescue_sprites(directory):
    guards=pygame.image.load(directory/'man2_spearman.png')
    hero=pygame.image.load(directory/'man2_bach_scabbard.png')
    people=pygame.image.load(directory/'man2_captives.png')
    spear_cuts=(0,guards.get_height()//2,guards.get_height())
    hero_cuts=tuple(row*hero.get_height()//3 for row in range(4))
    sprites=_frames(guards,'man2_spear',(spear_cuts,)*4,
                   (.48,.46,.46,.47,.36,.35,.40,.48))
    sprites.update(_frames(hero,'man2_bach',(hero_cuts,)*4,
                          (.40,.40,.41,.42,.43,.43,.42,.42,.50,.49,.48,.43),8))
    sprites.update(_frames(people,'man2_captive',
                          ((0,338,625,887),(0,341,629,887),(0,329,619,887),(0,327,619,887)),
                          (.47,.42,.46,.43)*3))
    return sprites


def load_tea_sprites(directory):
    stall=pygame.image.load(directory/'man2_tea_stall.png')
    people=pygame.image.load(directory/'man2_tea_people.png')
    hero=pygame.image.load(directory/'man2_tea_bach.png')
    sprites={}
    for key,rect in (('tea_shelter',(20,51,1120,741)),('tea_table',(1197,219,688,536))):
        section=stall.subsurface(rect)
        sprites[key]=section.subsurface(section.get_bounding_rect(min_alpha=80)).copy()
    stool=stall.subsurface((1568,560,286,154)).copy()
    silhouette=pygame.Surface(stool.get_size(),pygame.SRCALPHA)
    pygame.draw.polygon(silhouette,(255,255,255,255),
                        ((4,36),(51,19),(257,1),(284,28),(270,52),(277,127),
                         (252,139),(216,92),(75,113),(63,151),(28,149),(20,125),
                         (31,61),(10,53)))
    stool.blit(silhouette,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
    sprites['tea_stool']=stool
    people_cuts=tuple(row*people.get_height()//3 for row in range(4))
    sprites.update(_frames(people,'tea_guest',(people_cuts,)*4,
                           (.53,.50,.45,.48,.49,.48,.49,.49,.51,.50,.50,.50)))
    hero_cuts=(0,hero.get_height()//2,hero.get_height())
    sprites.update(_frames(hero,'tea_bach',(hero_cuts,)*4,(.51,.49,.48,.49,.49,.49,.49,.49)))
    return sprites


def load_boxing_sprites(directory):
    steps=pygame.image.load(directory/'bach_boxing_straights.png')
    steps=steps.subsurface((0,steps.get_height()*2//3,steps.get_width(),steps.get_height()//3))
    sprites=_frames(steps,'boxing_step',((0,steps.get_height()),)*4,(.48,.47,.48,.51))
    for name,pivot in (('jab',.49),('cross',.53),('hook',.49),('uppercut',.50),('defense',.50)):
        sheet=pygame.image.load(directory/f'bach_boxing_{name}_v2.png')
        height=sheet.get_height()
        frames=_frames(sheet,f'boxing_{name}',((0,height//2,height),)*4,(pivot,)*8)
        standing=frames[f'boxing_{name}_0'].get_bounding_rect(min_alpha=80).height
        scale=298/standing
        for key,pose in frames.items():
            image=pygame.transform.smoothscale(pose,(round(pose.get_width()*scale),round(pose.get_height()*scale)))
            frame=pygame.Surface((440,340),pygame.SRCALPHA)
            floor=333+round(pose.get_height()*scale)-round((pose.get_height()-7)*scale)
            frame.blit(image,image.get_rect(midbottom=(220,floor)))
            sprites[key]=frame
    return sprites


def load_prison_wagon(path):
    """Keep the painted frame, pivoting door and wheel interiors on separate layers."""
    body=pygame.transform.smoothscale(pygame.image.load(path),(312,156))
    # Wrought-iron corner braces stay on the painted uprights when the gate opens.
    for x in (26,229):
        for y in (34,86):
            inward=1 if x==26 else -1
            pts=[(x,y),(x+16*inward,y),(x+16*inward,y+3),(x+4*inward,y+4),
                 (x+3*inward,y+13),(x,y+13)]
            pygame.draw.polygon(body,(72,61,48),pts)
            pygame.draw.aaline(body,(134,112,82),(x,y),(x+15*inward,y))
            for dx,dy in ((2,3),(12,2),(2,10)):
                pygame.draw.circle(body,(171,147,108),(x+dx*inward,y+dy),1)
    gate_rect=pygame.Rect(146,31,55,66)
    gate=body.subsurface(gate_rect).copy()
    body.fill((0,0,0,0),gate_rect)
    wheels=[]
    radius=23
    mask=pygame.Surface((radius*2,radius*2),pygame.SRCALPHA)
    pygame.draw.circle(mask,(255,255,255,255),(radius,radius),radius)
    for hub in ((60,127),(202,127)):
        rect=mask.get_rect(center=hub)
        wheel=body.subsurface(rect).copy()
        wheel.blit(mask,(0,0),special_flags=pygame.BLEND_RGBA_MULT)
        pygame.draw.circle(body,(0,0,0,0),hub,radius)
        wheels.append((hub,wheel))
    return body,gate_rect,gate,wheels
