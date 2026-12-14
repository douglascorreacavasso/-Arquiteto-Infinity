from pathlib import Path
from math import sin, cos, pi
from PIL import Image, ImageDraw, ImageFilter
p=Path('build'); p.mkdir(exist_ok=True)
n=512
base=Image.new('RGBA',(n,n),(0,0,0,0))
d=ImageDraw.Draw(base)
d.rounded_rectangle((24,24,488,488),radius=106,fill=(8,24,45,255),outline=(80,220,255,255),width=7)
pts=[(256+172*sin(t),256+166*sin(t)*cos(t)) for t in [2*pi*i/400 for i in range(401)]]
glow=Image.new('RGBA',base.size); ImageDraw.Draw(glow).line(pts,fill=(40,190,255,230),width=54,joint='curve')
base.alpha_composite(glow.filter(ImageFilter.GaussianBlur(22)))
d=ImageDraw.Draw(base)
d.line(pts,fill=(76,218,255,255),width=31,joint='curve')
d.line(pts,fill=(220,251,255,255),width=12,joint='curve')
base.save(p/'infinity.ico',sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
