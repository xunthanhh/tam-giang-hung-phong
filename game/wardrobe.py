"""Dye the painted materials at display size, preserving ink, skin and highlights."""
import numpy as np
import pygame


COATS=((44,76,83),(99,65,44),(49,53,87),(99,51,47),(42,82,69),(75,53,85),(40,52,64))
PANTS=((56,53,60),(49,61,80),(80,63,49))
BOOTS=((45,40,38),(81,56,39),(45,56,68))
HATS=((161,132,86),(114,85,59),(84,99,107))
STEEL=((147,157,160),(142,147,147),(128,156,171),(111,121,128),
       (173,185,192),(129,166,171),(152,171,145),(175,137,109))


def dye(surface,pose,gear=None,brother=None):
    bounds=surface.get_bounding_rect(min_alpha=100)
    if bounds.width<2 or bounds.height<2:return
    tile=surface.subsurface(bounds)
    pixels=pygame.surfarray.pixels3d(tile)
    rgb=pixels.astype(np.float32)
    r,g,b=rgb.transpose(2,0,1)
    light=.30*r+.56*g+.14*b
    opaque=pygame.surfarray.array_alpha(tile)>100
    y=(np.arange(bounds.height)[None,:]+.5)/bounds.height
    x=(np.arange(bounds.width)[:,None]+.5)/bounds.width
    mounted=pose.startswith(('mount_','canter','ride_')) or '_ma_' in pose
    descent=int(pose.rsplit('_',1)[-1])/7 if 'descend_' in pose else 0.
    rider=(x>.20)&(x<.80)&(y<.51+.46*descent) if mounted else opaque
    region=opaque&rider
    if brother:
        olive=(g>b+3)&(r-g<22)&(g>r*.84)
        navy=(b>r*.88)&(b>g*.88)&(r-g<9)
        coat=(olive if brother=='hai' else navy)&(light>23)&(light<174)
        coat_color=(55,61,39) if brother=='hai' else (43,50,68)
    else:
        coat=(g>=r*.96)&(b>=r*.91)&(b<=g*1.20)&(g-b<48)
        coat&=(light>23)&(light<180)
        coat_color=COATS[gear[0]]
    def paint(mask,target,amount=.95):
        mask=region&mask
        if not mask.any():return
        lum=light[mask]
        # Trim extremes so a bright fold or a blade does not set exposure.
        center=np.clip(np.median(lum),46,133)
        values=np.asarray(target)+(lum-center)[:,None]*.71
        pixels[mask]=np.clip(rgb[mask]*(1-amount)+values*amount,0,255)
    paint(coat,coat_color)
    if brother:return
    _,pants,boots,hat,weapon=gear
    neutral=(r>=g)&(b>=g*.96)&(b>r*.79)&(light<133)
    paint(neutral&~coat,PANTS[pants])
    leather=(r>g*1.08)&(r<g*1.35)&(g>b*1.06)&(light<104)
    paint(leather&((y>.69) if not mounted else (y>.31)),BOOTS[boots])
    straw=(r>g*1.04)&(r<g*1.26)&(g>b*1.15)&(light>117)
    paint(straw&((y<.28) if not pose.startswith(('kungfu_','form_','paint_tumble','boxing_')) else True),HATS[hat],.84)
    if pose.startswith(('bac_','dao_','form_','paint_','stride_')) and weapon>=2:
        metal=(np.maximum.reduce((r,g,b))-np.minimum.reduce((r,g,b))<22)&(light>143)
        paint(metal,STEEL[weapon],.70)
