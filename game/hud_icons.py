"""Hand-drawn vector glyphs for the combat dock. Coordinates use a 32px grid."""
from functools import lru_cache

import pygame


@lru_cache(maxsize=32)
def skill_glyph(slot, color):
    art=pygame.Surface((96,96),pygame.SRCALPHA)

    def line(points, width=2):
        pygame.draw.lines(art,color,False,[(round(x*3),round(y*3)) for x,y in points],width*3)

    def polygon(points):
        pygame.draw.polygon(art,color,[(round(x*3),round(y*3)) for x,y in points])

    def sword(start, tip, width=3):
        x,y=start
        tx,ty=tip
        length=((tx-x)**2+(ty-y)**2)**.5
        dx,dy=(tx-x)/length,(ty-y)/length
        nx,ny=-dy*width,dx*width
        base=(x+dx*7,y+dy*7)
        line((start,base))
        line(((base[0]-nx*1.6,base[1]-ny*1.6),(base[0]+nx*1.6,base[1]+ny*1.6)),1)
        polygon(((base[0]+nx,base[1]+ny),(tx,ty),(base[0]-nx,base[1]-ny)))

    if slot==0: # fast cut
        sword((8,25),(27,5),2)
        line(((5,19),(10,14)),1)
        line(((5,13),(9,9)),1)
    elif slot==1: # descending stroke
        sword((8,5),(24,24),3)
        line(((5,22),(9,26),(15,28)),1)
        line(((24,7),(27,12),(28,17)),1)
    elif slot==2: # rolling counter
        line(((8,24),(5,18),(6,11),(11,6),(19,5),(25,9),(27,15),(25,21),(19,24),(14,22)),2)
        polygon(((10,20),(18,20),(14,28)))
        polygon(((12,14),(17,9),(21,13),(16,18)))
    elif slot==3: # rising moon
        polygon(((21,4),(17,10),(15,17),(18,22),(24,23),(28,20),(25,26),
                 (19,29),(11,27),(6,21),(7,14),(12,7)))
        line(((18,14),(26,8)),1)
    elif slot==4: # double strike in the air
        sword((5,26),(20,8),2)
        sword((14,27),(28,6),2)
        line(((4,11),(10,6)),1)
    elif slot==5: # swallow
        polygon(((4,10),(15,13),(23,5),(27,6),(22,14),(28,17),(18,19),
                 (12,26),(11,20),(5,21),(10,16)))
        line(((16,27),(24,24),(28,21)),1)
    elif slot==6: # point strike
        sword((4,23),(27,12),2)
        line(((17,7),(22,5),(26,6)),1)
        line(((25,22),(28,18)),1)
        polygon(((12,25),(14,22),(16,25),(14,28)))
    elif slot==7: # falling blade
        sword((16,3),(16,23),3)
        line(((5,19),(10,23)),1)
        line(((27,19),(22,23)),1)
        line(((7,28),(12,26),(20,26),(25,28)),2)
    elif slot in (8,9):
        polygon(((8,16),(12,12),(14,7),(21,7),(26,11),(26,18),(22,22),(17,23),(11,26),(6,21)))
        if slot==8:
            line(((4,16),(9,12)),1)
            line(((13,27),(23,24)),1)
        else:
            line(((5,16),(6,11),(10,7)),1)
            line(((21,26),(27,23),(29,19)),1)
    elif slot==10:
        polygon(((7,10),(13,7),(15,12),(15,21),(11,24),(7,20)))
        polygon(((25,10),(19,7),(17,12),(17,21),(21,24),(25,20)))
    elif slot in (12,13,14,15):
        pygame.draw.circle(art,color,(30,21),8)
        line(((10,10),(14,18),(12,25),(7,28)),2)
        line(((11,12),(7,16),(5,13)),2)
        if slot==12:
            line(((14,18),(22,14),(29,14)),2)
            line(((23,23),(23,19),(27,21)),1)
        elif slot==13:
            line(((14,18),(7,18),(2,16)),2)
            line(((25,8),(28,12),(27,18)),1)
        elif slot==14:
            line(((14,18),(20,10),(27,8)),2)
            line(((24,26),(28,22),(29,15)),1)
        else:
            line(((14,18),(22,20),(27,17)),2)
            line(((3,23),(2,16),(5,8),(13,4),(22,5)),1)
            polygon(((19,2),(25,5),(20,8)))
    else:
        line(((6,10),(11,16),(18,19),(26,17)),2)
        polygon(((24,13),(29,16),(25,22)))
    return pygame.transform.smoothscale(art,(32,32))
