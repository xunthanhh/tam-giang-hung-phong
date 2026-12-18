"""Small moving scenery layers for the 2D campaign."""

import math
import random

import pygame

from game.env_fx import soft_dot


class CampaignAmbience:
    def __init__(self, size):
        self.size = size
        self.layer = pygame.Surface(size,pygame.SRCALPHA)
        rng = random.Random(2701)
        self.seeds = [tuple(rng.random() for _ in range(5)) for _ in range(120)]

    @staticmethod
    def pennant(surface, x, y, t, hue, strength=1.):
        pygame.draw.line(surface,(48,35,25),(x,y),(x,y+106),4)
        pygame.draw.line(surface,(158,119,72),(x-1,y),(x-1,y+104),1)
        pygame.draw.circle(surface,(208,154,95),(x,y),3)
        top = []
        bottom = []
        for i in range(11):
            u = i/10
            bend = math.sin(t*4.1-u*4.7)*9*u*strength
            tip_x = x+u*(70+6*math.sin(t*2.6)*strength)
            top.append((tip_x,y+14+bend+8*u))
            bottom.append((tip_x,y+41+bend+4*u))
        pygame.draw.polygon(surface,hue,[*top,*reversed(bottom)])
        pygame.draw.aalines(surface,(182,126,86),False,top)
        pygame.draw.aalines(surface,(55,37,30),False,bottom)

    @staticmethod
    def lantern(surface, x, y, t):
        hang = 3.8*math.sin(t*2.2+x*.015)
        bx,by=x+hang,y+32-.42*abs(hang)
        pygame.draw.aaline(surface,(92,67,46),(x,y),(bx,by-7))
        intensity = 80+20*math.sin(t*9+x)+12*math.sin(t*18)
        surface.blit(soft_dot(30,(255,154,49),int(intensity)//6*6,.10),(bx-30,by-30))
        pygame.draw.ellipse(surface,(72,52,34),(bx-9,by-12,18,25))
        pygame.draw.ellipse(surface,(229,132,55),(bx-6,by-10,12,20))
        pygame.draw.ellipse(surface,(255,209,117),(bx-4,by-9,8,18))
        pygame.draw.line(surface,(102,64,35),(bx,by-11),(bx,by+11),1)
        pygame.draw.line(surface,(68,46,30),(bx-7,by-11),(bx+7,by-11),2)
        pygame.draw.aaline(surface,(178,106,55),(bx,by+11),(bx+1.1*hang,by+19))

    def road_wind(self,surface,game,ground=None):
        for i,(a,b,c,d,e) in enumerate(self.seeds[32:40]):
            root=640+(a*game.scene.length-game.camera-640)*.62
            if not -160<root<1420:
                continue
            branch=[]
            for k in range(8):
                u=k/7
                gust=math.sin(game.time*1.3+i+u*.7)
                px=root+u*(90+50*b)+gust*7*u*u
                py=-16+(47+65*c)*u*u+gust*4*u
                branch.append((px,py))
                if k<2:
                    continue
                for side in (-1,1):
                    tip=(px+13+6*d,py+side*(10+8*e)+gust*2)
                    pygame.draw.polygon(surface,(57+k,66+k,47+k//2),[(px,py),(px+7,py+side*8),tip])
            pygame.draw.aalines(surface,(66,64,48),False,branch)
        # Roots are fixed to the lane; gusts bend only the upper stems and leaves.
        for i,(a,b,c,d,e) in enumerate(self.seeds[:10 if game.scene.map_id==6 else 22]):
            world=90+a*(game.scene.length-180)
            if game.scene.map_id==6 and world>3650:
                continue
            x=640+(world-game.camera-640)*.80
            if not -80<x<1360:
                continue
            y=ground(world) if ground is not None else 492+int(b*44)
            gust=math.sin(game.time*1.6-world*.002)+.35*math.sin(game.time*3+c*5)
            for j in range(3):
                length=23+22*d+j*7
                tip=x+(j-1)*12+gust*5
                mid=(x+(tip-x)*.36,y-length*.55)
                pygame.draw.aalines(surface,(89,87,61),False,[(x,y),mid,(tip,y-length)])
                for k in range(3):
                    u=.42+.22*k
                    lx=x+(tip-x)*u*u
                    ly=y-u*length
                    side=1 if (i+j+k)%2 else -1
                    end=lx+side*(9+7*e)+gust*2
                    pygame.draw.polygon(surface,(83+j*5,91+j*4,59),[(lx,ly),(end,ly-5-gust),(lx+side*5,ly-4)])

    def water(self, surface, map_id, t, x_offset):
        self.layer.fill((0,0,0,0))
        base = {3:438,4:341,6:389}[map_id]
        for a,b,c,d,e in self.seeds[:64]:
            x = (a*1310+t*(11+d*15))%1310
            if (map_id==3 and not 160<x<697) or (map_id==4 and 537<x<1008) or (map_id==6 and not 469<x<1130):
                continue
            x-=x_offset
            y = base+(b-.48)*70+4*math.sin(t*2.1+c*8)
            length = 3+c*31
            light = int((24+61*e)*(.51+.49*math.sin(t*3+d*40)))
            color = (168,195,208,light) if map_id==4 else (219,192,159,light)
            pygame.draw.aaline(self.layer,color,(x,y),(x+length,y+.4))
        if map_id in (3,6):
            for i,(left,right,y) in enumerate(((220,537,429),(335,697,449)) if map_id==3 else ((545,1018,404),(625,1085,425))):
                u=(t*.018+i*.34)%1
                x=left+(right-left)*u-x_offset
                by=y+2*math.sin(t*2+i)
                fade=int(185*min(1,u*8,(1-u)*8))
                pygame.draw.aaline(self.layer,(149,166,170,fade//2),(x-34,by+5),(x+24,by+4))
                pygame.draw.polygon(self.layer,(40,34,35,fade),[(x-18,by),(x+21,by-1),(x+13,by+6),(x-10,by+6)])
                pygame.draw.arc(self.layer,(81,62,46,fade),(x-9,by-10,19,16),0,math.pi,3)
                pygame.draw.circle(self.layer,(255,174,72,fade),(x+14,by-3),2)
        surface.blit(self.layer,(0,0))

    def backdrop(self, surface, game, offset):
        map_id,t = game.scene.map_id,game.time
        if map_id in (3,4):
            self.water(surface,map_id,t,offset)
        if map_id in (1,2,7):
            marks={1:((228,385),(1012,390)),2:((825,283),),7:((226,279),(1031,281))}[map_id]
            for x,y in marks:
                self.pennant(surface,x-offset,y,t,(118,59,47) if map_id in (1,2) else (145,69,48),1.23 if map_id==2 else .67)
        if map_id in (3,7,8):
            fixtures={3:((560,421),(1025,321)),7:((231,270),(1044,270)),8:((474,259),(1005,283))}[map_id]
            for x,y in fixtures:
                self.lantern(surface,x-offset,y,t)
        if map_id in (4,8):
            for i,(x,y) in enumerate(((957,241),(820,203)) if map_id==4 else ((862,156),(913,158))):
                x-=offset
                swing=math.sin(t*2.53+i)*8
                knots=[(x+swing*(q/9)**1.65,y+12*q) for q in range(10)]
                pygame.draw.lines(surface,(47,32,29),False,knots,4)
                pygame.draw.aalines(surface,(129,98,69),False,knots)
                if map_id==8:
                    tip_x,tip_y=knots[-1]
                    pygame.draw.ellipse(surface,(146,143,125),(tip_x-6,tip_y-1,11,17),2)

    def foreground(self, surface, game):
        map_id,t = game.scene.map_id,game.time
        if map_id not in (1,2,4,5,6):
            return
        self.layer.fill((0,0,0,0))
        if map_id in (1,2,5,6):
            count=42 if map_id in (1,2) else 25
            if map_id==5:
                count=8
            for a,b,c,d,e in self.seeds[:count]:
                x=(a*1370+t*(35+65*d))%1370-45
                y=242+(b*400+t*(21+12*e)*(1 if map_id in (5,6) else -1))%410
                pulse=.53+.47*math.sin(t*3.4+c*50)
                if map_id==1:
                    pygame.draw.aaline(self.layer,(248,151,62,int(147*pulse)),(x,y),(x-6*d,y+5))
                elif map_id==2:
                    pygame.draw.circle(self.layer,(204,190,170,int(130*pulse)),(x,y),1+int(d>.8))
                else:
                    dx=math.sin(t*3.4+c*20)*5.4
                    pygame.draw.polygon(self.layer,(156,133+int(d*54),61,int(150*pulse)),
                                        [(x-dx,y-1),(x+dx,y+2),(x+dx*.53,y+5),(x-dx*.66,y+2)])
        if map_id==4:
            for a,b,c,d,e in self.seeds[:56]:
                x=(a*1280-t*(280+c*155))%1280
                y=(b*720+t*(420+e*280))%720
                pygame.draw.aaline(self.layer,(187,211,227,55+int(80*d)),(x,y),(x-17-13*c,y+25+19*e))
                if d>.77:
                    spray=(t*1.55+b)%1
                    sy=522+c*64-80*spray+86*spray**2
                    pygame.draw.circle(self.layer,(172,203,222,int(108*(1-spray))),(x,sy),1+int(e>.55))
        surface.blit(self.layer,(0,0))
