"""Standalone animated title study. Reads the original art and never writes a save."""
import math
import os
from pathlib import Path
from tempfile import gettempdir
import sys

import cv2
import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.demo_campaign import mix_capture
from game.campaign import DIFFICULTIES
from game.campaign_data import SCENES

W,H=1280,720
ART_H=646
LOOP=12.
FPS=30
TAU=math.tau
BRACER=[(331,308),(342,306),(354,309),(368,312),(374,318),(372,330),(367,340),
        (364,359),(362,380),(370,392),(374,405),(370,419),(357,430),(344,425),
        (333,415),(327,408),(327,399),(330,378),(329,350),(327,334),(327,318)]
WEAPON=[(297,366),(302,362),(308,365),(312,369),(333,387),(332,401),(346,412),
        (354,410),(365,403),(375,401),(381,405),(382,411),(379,417),
        (398,434),(429,459),(464,486),(499,510),(530,531),(565,549),(568,552),
        (548,556),(529,556),(508,552),(486,544),(466,533),(429,501),(391,462),
        (365,435),(360,439),(353,439),(350,433),(351,426),(330,403),(308,385),
        (303,381),(304,401),(309,410),(306,436),(295,456),(279,467),
        (274,454),(273,438),(285,416),(294,402),(298,381),(295,377)]


def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)


def mask_for(points):
    mask=np.zeros((H,W),np.uint8)
    cv2.fillPoly(mask,[np.array(points,np.int32)],255)
    return mask


def key_curve(t,keys):
    for (a,u),(b,v) in zip(keys,keys[1:]):
        if t<=b:
            return u+(v-u)*smooth((t-a)/(b-a))
    return keys[-1][1]


class RiverPainting:
    def __init__(self):
        original=cv2.imread(str(ROOT/'Poster_Huyet_Lo_Tam_Giang_Clean.png'))
        self.paint=original.copy()
        patch=cv2.imread(str(ROOT/'assets/bg/menu_bracer_plate.png'))
        if patch is None:raise FileNotFoundError('menu_bracer_plate.png')
        # This is a registered crop of the restored costume and river behind the blade.
        left,top=263,298
        inside=cv2.bitwise_or(mask_for(BRACER),mask_for(WEAPON))
        seed=np.full((H,W),cv2.GC_BGD,np.uint8)
        rim=cv2.dilate(inside,np.ones((11,11),np.uint8))
        seed[rim>0]=cv2.GC_PR_BGD
        seed[inside>0]=cv2.GC_PR_FGD
        seed[cv2.erode(inside,np.ones((9,9),np.uint8))>0]=cv2.GC_FGD
        cv2.setRNGSeed(19)
        cv2.grabCut(original,seed,None,np.zeros((1,65)),np.zeros((1,65)),4,cv2.GC_INIT_WITH_MASK)
        alpha=np.uint8((seed%2)*255)
        # The pale tunic touches the steel in the painting. Pin the cutting
        # edge to its ink contour so no piece of cloth travels with the sword.
        edge=np.array([(368,433),(395,456),(416,472),(436,489),(453,502),
                       (470,516),(487,529),(504,539),(519,546),(536,551),
                       (547,553),(562,552),(567,551)])
        for column in range(368,569):
            bottom=round(np.interp(column,edge[:,0],edge[:,1]))
            alpha[bottom+1:,column]=0
        alpha=cv2.GaussianBlur(alpha,(3,3),.52)
        ph,pw=patch.shape[:2]
        cut=np.s_[top:top+ph,left:left+pw]
        erase=cv2.dilate(inside,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(25,25)))[cut].copy()
        bx,by,bw,bh=cv2.boundingRect(erase)
        self.paint=cv2.seamlessClone(patch,original,erase,
                                     (left+bx+bw//2,top+by+bh//2),cv2.NORMAL_CLONE)
        self.arm=np.dstack((original,alpha))
        # Premultiplication prevents the old background bleeding into the moving edge.
        self.arm[:,:,:3]=np.uint8(original*(alpha[...,None]/255.))
        self.arm=self.arm[260:580,240:690].copy()
        yy,xx=np.mgrid[260:580,240:690].astype(np.float32)
        self.ax,self.ay=xx,yy
        self.y,self.x=np.mgrid[:H:2,:W:2].astype(np.float32)
        x,y=self.x,self.y
        def fall(cx,cy,rx,ry):return np.exp(-((x-cx)/rx)**2-((y-cy)/ry)**2)
        self.body=fall(478,263,145,210)*smooth((680-y)/155)*smooth((x-289)/68)
        self.head=fall(504,153,84,84)
        self.hand=fall(645,251,54,54)
        self.sash=fall(299,506,53,83)
        self.neck=fall(273,274,50,67)
        self.ear=fall(283,225,27,19)
        self.flank=fall(162,345,71,64)
        self.tail=fall(84,432,25,61)
        self.water=fall(996,508,280,54)*smooth((x-704)/95)
        sky_pts=[(560,0),(1279,0),(1279,191),(1190,180),(1110,183),(1020,215),
                 (913,210),(865,205),(850,106),(706,90),(682,142),(655,133),
                 (625,91),(584,46)]
        self.sky=cv2.GaussianBlur(mask_for(sky_pts),(0,0),9)[::2,::2]/255.
        self.sky=self.sky.astype(np.float32)
        self.grid=np.dstack(np.meshgrid(np.arange(W,dtype=np.float32),np.arange(H,dtype=np.float32)))
        # Preserve the figure's aspect ratio and all four edges in the shorter artwork area.
        center=np.arange(W,dtype=np.float32)-W/2
        source_x=W/2+center*(H/ART_H)-(H/ART_H-1)*W/2*(center/(W/2))**5
        self.fit_x=np.repeat(source_x[None,:],ART_H,axis=0)
        self.fit_y=np.broadcast_to(np.linspace(0,H-1,ART_H,dtype=np.float32)[:,None],self.fit_x.shape).copy()

    def render(self,t):
        t=t%LOOP
        phase=TAU*t/LOOP
        guard=key_curve(t,((0,0),(1.7,0),(3.4,.75),(4.45,1),(5.1,.96),
                           (5.78,1.35),(6.3,1.20),(8.4,0),(12,0)))
        breath=math.sin(2*phase)
        nod=math.sin(phase-.7)+.55*math.sin(2*phase+.6)
        dx=(self.body*(2.4*breath+2.0*guard)+self.head*2*guard+
            self.hand*(3*breath+4*guard)+self.neck*(self.y-308)*.135*nod+
            self.ear*3.0*math.sin(phase*4)+self.tail*6.5*math.sin(phase*2)+
            self.sash*3.4*math.sin(phase*3)+self.water*1.6*np.sin(self.y*.18+phase*3))
        dy=(self.body*(-2.6*breath-2*guard)-self.hand*5*guard-self.head*2.2*guard-
            self.neck*(self.x-225)*.13*nod-self.flank*1.9*breath)
        grid=self.grid-cv2.resize(np.dstack((dx,dy)).astype(np.float32),(W,H))
        # Two overlapping cloud drifts make a seamless one-direction loop.
        sky=cv2.resize(self.sky,(W,H))
        grid[:,:,0]-=sky*(50*t/LOOP)
        frame=cv2.remap(self.paint,grid,None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
        blend=float(smooth(t/LOOP))
        grid[:,:,0]+=sky*50
        top=cv2.remap(self.paint,grid[:280],None,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101)
        frame[:280]=cv2.addWeighted(frame[:280],1-blend,top,blend,0)
        # Follow the sleeve at the elbow; forearm, grip and blade rotate as one rigid piece.
        elbow_x,elbow_y=350,315
        a=math.radians(24*guard+1.6*breath)
        ex=elbow_x+dx[elbow_y//2,elbow_x//2]
        ey=elbow_y+dy[elbow_y//2,elbow_x//2]
        X=self.ax-ex;Y=self.ay-ey
        mx=(elbow_x+X*math.cos(a)-Y*math.sin(a)-240).astype(np.float32)
        my=(elbow_y+X*math.sin(a)+Y*math.cos(a)-260).astype(np.float32)
        arm=cv2.remap(self.arm,mx,my,cv2.INTER_LINEAR)
        under=frame[260:580,240:690]
        under[:]=np.clip(arm[:,:,:3]+under*(1-arm[:,:,3:4]/255.),0,255).astype(np.uint8)
        self.wildlife(frame,t)
        return cv2.remap(frame,self.fit_x,self.fit_y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)

    @staticmethod
    def wildlife(frame,t):
        for i in range(5):
            u=((t/LOOP+.025*i+.31)%1)
            x=-90+1460*u
            y=85+59*u+13*math.sin(u*TAU)+abs(i-2)*6
            if not 575<x<1290:continue
            fade=smooth((x-575)/55)
            flap=math.sin(TAU*(t*2+(i%3)/3))
            span=(7+i%2)*fade
            pts=[(x-span,y-2-flap*3),(x-span*.55,y-1-flap*2.8),(x,y),
                 (x+span*.47,y-2-flap*3.7),(x+span,y-2.4-flap*3.5)]
            cv2.polylines(frame,[np.int32(np.array(pts)*16)],False,(87,91,83),1,cv2.LINE_AA,4)
        for i in range(8):
            u=(t/LOOP+(i*.381966))%1
            angle=TAU*(u*2+i*.17)
            x=(i*113)%520+160*u+33*math.sin(angle)
            y=-65+860*u+13*math.cos(angle)
            length=6+i%4*1.4
            vec=np.array([math.cos(angle*.5+i),math.sin(angle*.5+i)])*length
            cross=np.array([-vec[1],vec[0]])*.22*(.4+.6*abs(math.sin(angle)))
            c=np.array((x,y))
            points=np.array([c-vec,c-vec*.15+cross,c+vec,c+vec*.18-cross])
            cv2.fillConvexPoly(frame,np.int32(points*16),((48,77,73),(54,92,96),(51,79,82))[i%3],
                               cv2.LINE_AA,4)


class MenuRail:
    """The full illustration and all controls have separate screen space."""
    def __init__(self):
        fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
        self.small=pygame.font.Font(str(fonts/'segoeui.ttf'),16)
        self.button=pygame.font.Font(str(fonts/'seguisb.ttf'),22)
        self.word=pygame.font.Font(str(fonts/'constan.ttf'),31)
        self.caps=pygame.font.Font(str(fonts/'constanb.ttf'),14)

    def draw(self,screen,checkpoint=None,difficulty=1,hand=None,progress=0.):
        y=ART_H
        pygame.draw.rect(screen,(20,32,34),(0,y,W,H-y))
        pygame.draw.line(screen,(139,130,105),(0,y),(W,y))
        ivory=(242,239,224); celadon=(173,196,180); pale=(184,195,191)
        x=38
        for char in 'TAM GIANG':
            glyph=self.caps.render(char,True,celadon)
            screen.blit(glyph,(x,y+8))
            x+=glyph.get_width()+2
        screen.blit(self.word.render('Hùng Phong',True,ivory),(36,y+26))
        pygame.draw.line(screen,(75,87,83),(235,y+14),(235,H-13))
        actions=[(267,'point','1','Tiếp tục' if checkpoint else 'Nhập môn',
                  SCENES[checkpoint['scene']].name if checkpoint else 'An Nghĩa Đường')]
        if checkpoint:
            actions.append((540,'light','2','Chơi từ đầu','An Nghĩa Đường'))
        actions.append((795 if checkpoint else 599,'heavy','3','Độ khó ván mới' if checkpoint else 'Độ khó',
                        DIFFICULTIES[difficulty]))
        for x,pose,number,label,detail in actions:
            primary=pose=='point'
            pygame.draw.circle(screen,(192,212,188) if primary else (65,83,82),(x+15,y+34),15,
                               0 if primary else 1)
            key=self.small.render(number,True,(28,48,43) if primary else ivory)
            screen.blit(key,key.get_rect(center=(x+15,y+33)))
            screen.blit(self.button.render(label,True,ivory),(x+41,y+10))
            screen.blit(self.small.render(detail,True,pale),(x+42,y+40))
            if hand==pose and progress>0:
                pygame.draw.line(screen,celadon,(x+41,H-5),(x+41+int(153*progress),H-5),2)
        right=1248
        heading=self.small.render('Giữ số ngón tương ứng',True,ivory)
        hint=self.small.render('ở giữa khung webcam',True,pale)
        screen.blit(heading,heading.get_rect(topright=(right,y+16)))
        screen.blit(hint,hint.get_rect(topright=(right,y+39)))


def capture():
    os.environ.setdefault('SDL_VIDEODRIVER','dummy')
    os.environ.setdefault('SDL_AUDIODRIVER','dummy')
    pygame.init()
    pygame.display.set_mode((1,1))
    picture=RiverPainting()
    rail=MenuRail()
    screen=pygame.Surface((W,H))
    scratch=Path(gettempdir())
    writer=cv2.VideoWriter(str(scratch/'living_menu_picture.mp4'),cv2.CAP_MSMF,
                           cv2.VideoWriter_fourcc(*'H264'),FPS,(W,H))
    if not writer.isOpened():raise RuntimeError('Cannot open H.264 writer')
    # One complete cycle, kept at real time so the return to the guard pose is visible.
    try:
        for frame in range(round(LOOP*FPS)):
            artwork=picture.render(frame/FPS)
            surface=pygame.image.frombuffer(cv2.cvtColor(artwork,cv2.COLOR_BGR2RGB).tobytes(),(W,ART_H),'RGB')
            screen.blit(surface,(0,0))
            rail.draw(screen)
            if frame==round(5.7*FPS):
                pygame.image.save(screen,ROOT/'Tam_Giang_Hung_Phong_Menu_Dong.png')
            rgb=np.frombuffer(pygame.image.tobytes(screen,'RGB'),np.uint8).reshape(H,W,3)
            writer.write(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
    finally:
        writer.release()
    mix_capture(scratch/'living_menu_audio.wav',LOOP,[(5.46,'swing')],lead=0.,speed=1.)
    pygame.quit()


if __name__=='__main__':
    capture()
