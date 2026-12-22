"""Original 224 x 288 indexed covers. Run from repo root with Pillow."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import struct,random
import sys
desk='--desk' in sys.argv
if desk:sys.argv.append('--news')
out=Path('.work/desk89/art' if desk else '.work/news88/art' if '--news' in sys.argv else '.work/apps86/art' if '--expanded' in sys.argv else '.work/apps82/art')
out.mkdir(parents=True,exist_ok=True)
styles=[
('shell','LINUX','TERMINAL','7af8b4','1d976c'),
('web','WEB','BROWSER','6de7ff','3369eb'),
('fm','FILES','FILE MANAGER','ffda63','ef7946'),
('lab','LUA','WORKBENCH','bfacff','7954f0'),
('edit','CODE','EDITOR','ff9877','d34f67'),
('pulse','PULSE','SYSTEM MONITOR','61f2ce','0ca6a4'),
('spark','SPARK','LOGIC GAME','ffca59','fc5777'),
('irc','CHAT','IRC  /  TLS','ff96ce','aa52ce'),
('center','APPS','APPLICATION CENTER','8afaca','2e9586'),
('bbs','BBS','DIAL DIRECTORY','ffbf78','e65952')]
if '--news' in sys.argv: styles.append(('news','NEWS','USENET READER','84d9ff','4471db'))
elif '--expanded' not in sys.argv: styles=styles[:8]
if desk:styles.extend([
    ('desk','DESK','LIL DESK','6de7ff','3766cf'),
    ('share','SHARE','NETWORK FILES','91ed96','229679'),
    ('vault','VAULT','LANTERN VAULT','ffda66','c05c47'),
    ('haul','HAUL','STARHAUL','f5a5ff','784ccd')])
ink='#101628'; white='#fff6de'
preview=Image.new('RGB',(4*236+12,12+300*((len(styles)+3)//4)),'#060812')
def font(size):
    return ImageFont.truetype('/System/Library/Fonts/Menlo.ttc',size,index=1)
for no,(id,title,caption,bright,dark) in enumerate(styles):
    a,b='#'+bright,'#'+dark
    bg=Image.new('RGB',(224,288),ink)
    d=ImageDraw.Draw(bg)
    d.rectangle((0,0,223,287),outline=a,width=2)
    d.rectangle((0,0,223,30),fill=a)
    d.text((11,6),"tangUX",font=font(15),fill=ink)
    d.text((212,6),f'NO. {no:02}',font=font(14),fill=ink,anchor='ra')
    # Low-resolution hero layer with stepped highlights and long shadows.
    im=Image.new('RGB',(108,87),ink)
    g=ImageDraw.Draw(im)
    rng=random.Random(no)
    for _ in range(55):
        x=rng.randrange(3,105);y=rng.randrange(4,83)
        g.point((x,y),rng.choice(['#313750','#454863',b]))
    for x,y in [(12,22),(90,56),(78,10),(22,66),(98,27)]:
        g.line((x-2,y,x+2,y),a);g.line((x,y-2,x,y+2),a);g.point((x,y),white)
    R=g.rectangle;P=g.polygon;E=g.ellipse;L=g.line
    if id=='web':
        E((21,10,85,74),b);E((19,7,83,71),ink,a,2)
        for w in (9,21): E((51-w,8,51+w,70),outline=a)
        for h in (7,18): E((20,39-h,82,39+h),outline=a)
        L((19,39,83,39),a);L((51,8,51,70),a)
        P([(55,37),(90,54),(77,58),(87,72),(78,78),(68,63),(59,74)],white,ink,2)
    if id=='fm':
        P([(19,23),(42,23),(48,29),(86,29),(86,68),(19,68)],b)
        for off in range(2):
            x=28+off*5;y=15-off*5
            R((x,y,x+41,y+44),white,ink)
            for i in range(4):R((x+6,y+6+i*5,x+32,y+7+i*5),b)
        P([(19,68),(27,35),(95,35),(86,68)],a,ink)
        L((28,37,92,37),white,2);R((33,45,53,50),ink)
    if id=='lab':
        E((27,20,79,72),b); E((29,19,76,65),a);E((42,14,81,56),b)
        E((58,26,69,37),white);E((76,7,88,19),a)
        for i in range(5):L((18+i,51+i,35+i,34+i),white)
        L((14,18,18,18),a);L((16,16,16,20),a)
    if id in ('shell','edit'):
        R((20,18,93,70),b);R((15,13,89,66),ink,a,2)
        R((16,14,88,23),a)
        for x in (19,24,29):R((x,17,x+2,19),ink)
        if id=='shell':
            L([(26,33),(38,43),(26,53)],white,4);R((45,51,62,54),a)
        else:
            for x,y,w in [(23,31,29),(30,38,37),(30,45,26),(23,52,16)]:R((x,y,x+w,y+2),white if x==23 else a)
            P([(51,62),(55,49),(84,20),(95,31),(65,60)],a,ink,2)
            P([(52,61),(56,50),(64,58)],white);L((63,50,85,28),b,3)
    if id=='pulse':
        for x in range(18,92,9):L((x,16,x,70),'#245056')
        for y in range(16,71,9):L((18,y,90,y),'#245056')
        pts=[(11,45),(31,45),(38,32),(45,47),(52,13),(61,66),(69,36),(74,45),(94,45)]
        L([(x,y+3) for x,y in pts],b,3);L(pts,a,2);E((91,42,97,48),white)
    if id=='spark':
        for y in range(5):
            for x in range(5):
                i,j=20+x*14,9+y*14
                on=(x,y) not in [(1,1),(3,3),(2,1),(2,3),(1,0),(3,4)]
                R((i,j+2,i+10,j+12),b);R((i,j,i+10,j+10),a if on else ink,b)
                if on:L((i+1,j+1,i+8,j+1),white)
    if id=='irc':
        P([(32,32),(94,32),(94,61),(82,61),(82,73),(68,61),(32,61)],b)
        P([(14,13),(77,13),(77,45),(42,45),(27,58),(27,45),(14,45)],a,ink,2)
        for x in (26,42,58):R((x,26,x+5,31),ink)
        L((52,52,86,52),white,2)
    if id=='center':
        for x,y in [(12,13),(43,13),(74,13),(12,44),(43,44)]:
            R((x+2,y+3,x+25,y+26),b)
            R((x,y,x+23,y+23),a,ink)
            L((x+5,y+7,x+18,y+7),ink,3)
            L((x+5,y+13,x+13,y+13),ink,2)
        P([(80,41),(89,41),(89,55),(98,55),(84,70),(70,55),(80,55)],white)
        L((71,72,97,72),a,3)
    if id=='bbs':
        R((16,11,91,64),b);R((13,8,88,61),a,ink)
        R((18,13,83,53),ink)
        L([(24,21),(34,29),(24,37)],white,3)
        R((39,35,51,37),a);R((72,56,80,58),ink)
        R((9,66,98,77),b,ink);R((9,65,98,73),a,ink)
        for x in (15,21,27,33):R((x,68,x+2,70),ink)
        L([(57,31),(62,31),(66,21),(70,42),(74,31),(79,31)],a,2)
    if id=='news':
        R((20,20,94,74),b)
        R((14,17,89,71),ink,a,2)
        R((20,10,88,65),white,ink,2)
        R((25,15,83,25),b)
        for x in range(27,78,12):R((x,18,x+6,21),white)
        R((25,30,47,47),ink)
        P([(25,46),(33,35),(39,41),(43,36),(47,46)],a)
        E((40,32,44,36),white)
        for y in range(30,59,5):R((53,y,81 if y%3 else 75,y+1),ink)
        for y in (51,56):R((25,y,46,y+1),ink)
        L([(15,27),(15,65),(19,69),(87,69),(90,66),(90,25)],a,3)
    if id=='desk':
        for x,y in [(11,10),(32,26)]:
            R((x+4,y+4,x+64,y+44),b)
            R((x,y,x+60,y+40),ink,a,2)
            R((x,y,x+60,y+8),a)
            for k in (4,9,14):R((x+k,y+3,x+k+2,y+5),ink)
            for k in (15,22,29):R((x+7,y+k,x+34,y+k+2),white)
        P([(72,43),(96,62),(85,62),(91,74),(85,77),(78,64),(71,72)],white,ink,2)
    if id=='share':
        for x,y in [(8,11),(58,46)]:
            P([(x,y),(x+15,y),(x+19,y+5),(x+41,y+5),(x+41,y+26),(x,y+26)],b)
            P([(x,y+26),(x+4,y+10),(x+45,y+10),(x+41,y+26)],a)
        L([(60,23),(77,23),(77,34)],white,3)
        P([(70,32),(84,32),(77,41)],white)
        L([(46,60),(29,60),(29,48)],white,3)
        P([(22,50),(29,41),(36,50)],white)
    if id=='vault':
        for r in (33,29,25):
            E((54-r,43-r,54+r,43+r),outline=b)
        L([(27,68),(27,38),(36,20),(54,13),(72,20),(81,38),(81,68)],ink,6)
        E((44,11,64,34),outline=white,width=2)
        R((40,30,68,61),a,ink,2)
        R((45,33,63,57),b)
        P([(47,54),(53,45),(53,37),(61,48),(60,54),(55,57)],white)
        for y in (25,60):R((37,y,71,y+5),a,ink)
        for x in (10,84):P([(x,42),(x+5,34),(x+10,42),(x+5,50)],a)
    if id=='haul':
        E((10,8,43,41),b)
        L([(5,34),(22,28),(48,14)],a,3)
        P([(25,62),(43,39),(94,24),(73,53),(43,67)],white,ink,2)
        P([(44,49),(84,31),(71,43),(49,54)],b)
        P([(39,58),(68,49),(44,73),(29,74)],a,ink)
        for y in (49,55,61):L((10,y+12,29,y),a,2)
    bg.paste(im.resize((216,174),Image.Resampling.NEAREST),(4,31))
    face=ImageFont.truetype('/System/Library/Fonts/Supplemental/Impact.ttf',49)
    for offset,col in ((3,b),(0,white)):d.text((112+offset,229+offset),title,font=face,fill=col,anchor='mm')
    d.text((112,268),caption,font=font(15),fill=a,anchor='mm')
    indexed=bg.quantize(64,dither=Image.Dither.NONE)
    palette=indexed.getpalette()
    data=bytearray(512)
    struct.pack_into('<6sBBHH',data,0,b'TLART\0',2,0,224,288)
    for i in range(len(palette)//3):data[256+i*4:259+i*4]=bytes(palette[3*i:3*i+3])
    (out/('L'+id.upper()+'.ART')).write_bytes(data+indexed.tobytes())
    preview.paste(indexed.convert('RGB'),(12+236*(no%4),12+300*(no//4)))
preview.save(out.parent/'covers.png')
