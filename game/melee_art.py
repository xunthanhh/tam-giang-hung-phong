"""Shared importer for the campaign and trailer animation sheets."""

import cv2
import numpy as np
import pygame


def atlas(path, names):
    sheet = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if sheet is None:
        raise FileNotFoundError(path)
    h,w = sheet.shape[:2]
    b,g,r = np.moveaxis(sheet.astype(np.int16),-1,0)
    excess = g - np.maximum(b,r)
    alpha = np.clip((104-excess)*3,0,255).astype(np.uint8)
    sheet[...,1] = np.minimum(g,np.maximum(b,r)+14)
    rgba = np.dstack((sheet[...,::-1],alpha))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(np.uint8(alpha>55),connectivity=8)
    items = {}
    for i,name in enumerate(names):
        y,x = divmod(i,4)
        panel = labels[int(y*h/2):int((y+1)*h/2),int(x*w/4):int((x+1)*w/4)]
        frequencies = np.bincount(panel.ravel(),minlength=n)
        if n < 2 or frequencies[1:].max() == 0:
            raise ValueError(f'No character in {path.name}: {name}')
        label = 1+int(np.argmax(frequencies[1:]))
        lx,ly,bw,bh,_ = stats[label]
        x0,y0 = max(0,lx-3),max(0,ly-3)
        tile = np.s_[y0:ly+bh+3,x0:lx+bw+3]
        isolated = rgba[tile].copy()
        isolated[:,:,3] *= cv2.dilate(np.uint8(labels[tile]==label),np.ones((7,7),np.uint8))
        rh,cw = panel.shape
        image = pygame.image.frombuffer(isolated.tobytes(),(isolated.shape[1],isolated.shape[0]),'RGBA')
        frame = pygame.Surface((cw+116,rh+14),pygame.SRCALPHA)
        # A long blade may reach a neighbouring cell. Register the whole figure to its assigned cell.
        frame.blit(image,(58+x0-int(x*w/4),rh+7-isolated.shape[0]))
        items[name] = frame
    return items

def bach_combat_atlas(path):
    """Register painted poses at the pelvis, leaving long blades in adjacent grid cells intact."""
    rgb=cv2.cvtColor(cv2.imread(str(path)),cv2.COLOR_BGR2RGB)
    r,g,b=rgb.astype(np.int16).transpose(2,0,1)
    alpha=np.clip((104-(g-np.maximum(r,b)))*3,0,255).astype(np.uint8)
    rgb[:,:,1]=np.minimum(g,np.maximum(r,b)+14)
    _,labels,stats,centres=cv2.connectedComponentsWithStats((alpha>45).astype(np.uint8))
    figures=[i for i in range(1,len(stats)) if stats[i,4]>3500]
    if len(figures)!=24:
        raise ValueError(f'Expected 24 full-body poses, found {len(figures)}')
    figures.sort(key=lambda i:centres[i,1])
    pelvis=((126,381,639,897,1135,1406),(121,382,634,881,1137,1401),
            (127,379,624,892,1133,1380),(129,377,636,881,1138,1410))
    sprites={}
    for row,action in enumerate(('light','heavy','tumble','land')):
        order=sorted(figures[row*6:row*6+6],key=lambda i:centres[i,0])
        for column,i in enumerate(order):
            x,y,w,h=stats[i,:4]
            mask=cv2.dilate((labels[y:y+h,x:x+w]==i).astype(np.uint8),np.ones((3,3),np.uint8))
            arr=np.dstack((rgb[y:y+h,x:x+w],alpha[y:y+h,x:x+w]*mask))
            image=pygame.image.frombuffer(arr.tobytes(),(w,h),'RGBA')
            cell=pygame.Surface((416,256),pygame.SRCALPHA)
            cell.blit(image,(208+x-pelvis[row][column],249-h))
            sprites[f'paint_{action}_{column}']=cell
    return sprites

def acrobatic_atlas(path, anchors, prefix):
    """Extract six painted poses per move, registered to a consistent floor and pivot."""
    rgb=cv2.cvtColor(cv2.imread(str(path)),cv2.COLOR_BGR2RGB)
    r,g,b=rgb.astype(np.int16).transpose(2,0,1)
    alpha=np.clip((104-(g-np.maximum(r,b)))*3,0,255).astype(np.uint8)
    rgb[:,:,1]=np.minimum(g,np.maximum(r,b)+14)
    _,labels,stats,centres=cv2.connectedComponentsWithStats((alpha>45).astype(np.uint8))
    figures=[i for i in range(1,len(stats)) if stats[i,4]>2700]
    expected=len(anchors)*6
    if len(figures)!=expected:
        raise ValueError(f'{path.name}: expected {expected} poses, found {len(figures)}')
    figures.sort(key=lambda i:centres[i,1])
    canvas_height=round(rgb.shape[0]/len(anchors)*1.05)
    canvas_width=round(rgb.shape[1]/6*1.55)
    sprites={}
    for row,pivots in enumerate(anchors):
        order=sorted(figures[row*6:row*6+6],key=lambda i:centres[i,0])
        for column,i in enumerate(order):
            x,y,w,h=stats[i,:4]
            part=np.s_[y:y+h,x:x+w]
            mask=(labels[part]==i).astype(np.uint8)
            image=pygame.image.frombuffer(np.dstack((rgb[part],alpha[part]*mask)).tobytes(),(w,h),'RGBA')
            cell=pygame.Surface((canvas_width,canvas_height),pygame.SRCALPHA)
            cell.blit(image,(canvas_width//2+x-pivots[column],canvas_height-h-7))
            sprites[f'{prefix}_{row}_{column}']=cell
    return sprites
