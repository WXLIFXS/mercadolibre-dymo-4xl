"""Layout and vector-frame detection shared by the native app, no GUI dependencies."""
from dataclasses import dataclass
from typing import Optional
import fitz

@dataclass
class CropConfig:
    x_percent: float = 5.24
    y_percent: float = 3.37
    width_percent: float = 42.95
    height_percent: float = 66.90
    fill_label: bool = True

def crop_config_to_rect(r:fitz.Rect,c:CropConfig)->fitz.Rect:
    x0=r.x0+r.width*c.x_percent/100
    y0=r.y0+r.height*c.y_percent/100
    x1=min(r.x1,x0+r.width*c.width_percent/100)
    y1=min(r.y1,y0+r.height*c.height_percent/100)
    if x0<r.x0 or y0<r.y0 or x1<=x0 or y1<=y0: raise ValueError('Recorte inválido.')
    return fitz.Rect(x0,y0,x1,y1)

def detect_label_crop_config(page:fitz.Page,fill_label=True)->Optional[CropConfig]:
    r=page.rect
    if (abs(r.width-288)<4 and abs(r.height-432)<4):
        return CropConfig(0,0,100,100,fill_label)
    candidates=[]
    for drawing in page.get_drawings():
        b=drawing.get('rect')
        if b and r.width*.25<=b.width<=r.width*.90 and r.height*.40<=b.height<=r.height*.95:
            candidates.append(b)
    if not candidates:return None
    b=max(candidates,key=lambda t:t.width*t.height)
    return CropConfig((b.x0-r.x0)/r.width*100,(b.y0-r.y0)/r.height*100,b.width/r.width*100,b.height/r.height*100,fill_label)
