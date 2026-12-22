"""Generate the original 64-color DOS Shell loader panel."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import random,struct
out=Path('.work/dos91/art')
out.mkdir(exist_ok=True,parents=True)
def font(n,headline=False):
    return ImageFont.truetype('/System/Library/Fonts/Supplemental/Impact.ttf' if headline else '/System/Library/Fonts/Menlo.ttc',n,index=0 if headline else 1)
ink='#111127'
cream='#fff4cd'
preview=Image.new('RGB',(224,288))
for k,(name,accent) in enumerate([('DSHELL','#78f2b5')]):
    im=Image.new('RGB',(224,288),ink)
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,223,287),outline=accent,width=2)
    d.rectangle((0,0,223,29),fill=accent)
    d.text((10,6),'DOSPGA',font=font(15),fill=ink)
    d.text((212,6),'SYSTEM',font=font(15),fill=ink,anchor='ra')
    sky=Image.new('RGB',(108,81),'#1d193d')
    g=ImageDraw.Draw(sky)
    rand=random.Random(91)
    for i in range(60):g.point((rand.randrange(108),rand.randrange(64)),cream)
    g.rounded_rectangle((15,7,93,63),4,'#c2ad95')
    g.rounded_rectangle((20,11,88,55),3,ink)
    g.rectangle((42,64,66,68),fill='#958677')
    g.rectangle((13,69,95,76),fill=cream)
    g.rectangle((79,58,85,59),fill=accent)
    g.text((26,21),'C:\\>_',font=font(17),fill=accent)
    for y in range(13,54,3):g.line((22,y,86,y),'#124343')
    im.paste(sky.resize((216,162),Image.Resampling.NEAREST),(4,33))
    d.text((112,228),'FreeDOS',font=font(46,True),fill=cream,anchor='mm')
    d.text((112,272),'COMMAND PROMPT',font=font(12),fill=accent,anchor='mm')
    idx=im.quantize(64,dither=Image.Dither.NONE)
    pal=idx.getpalette()
    data=bytearray(512)
    struct.pack_into('<6sBBHH',data,0,b'TLART\0',2,0,224,288)
    for i in range(64):data[256+i*4:259+i*4]=bytes(pal[3*i:3*i+3])
    (out/(name+'.ART')).write_bytes(data+idx.tobytes())
    preview.paste(idx.convert('RGB'),(224*k,0))
preview.save(out.parent/'covers.png')
