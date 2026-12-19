from edit import *
from PIL import Image,ImageDraw,ImageFont
import subprocess as sp,sys
out=Path('../../exports/zemenkir-christmas-v3')
def clock(t):
 x=round(t*100);return f'0:{x//6000:02}:{x//100%60:02}.{x%100:02}'
def setup():
 a="""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Prayer,Bela Bereka,90,&H00DDF5FF,&H00DDF5FF,&H70120808,&H70120808,0,0,0,0,100,100,0,0,1,1,3,5,10,10,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
 font=ImageFont.truetype('assets/bela-bereka.ttf',90)
 for l in lines:
  word=l['text'];gold=word.startswith(('ኦ','እዝስ'));size=min(102 if gold else 94,int(90*1630/font.getlength(word)))
  st=r'{\pos(960,884)\fad(135,110)\fs'+str(size)+(r'\c&HA5E4FF&' if gold else '')+'}'
  a+='Dialogue: 0,'+clock(l['start'])+','+clock(l['end'])+',Prayer,,0,0,0,,'+st+word+'\n'
 Path('Zemenkir.ass').write_text(a,encoding='utf-8-sig')
 im=Image.new('RGBA',(1920,500));draw=ImageDraw.Draw(im)
 for y in range(500):
  t=min(1,y/405);alpha=int(199*t*t*(3-2*t))
  draw.line((0,y,1919,y),(6,6,18,alpha))
 for sign in [-1,1]:
  for x in range(25,214):
   draw.line((960+sign*x,394,960+sign*x,395),(236,190,112,int(200*(214-x)/189)))
  x=960+sign*22;draw.polygon([(x-4,395),(x,391),(x+4,395),(x,399)],fill='#efca83')
 draw.polygon([(956,379),(964,379),(963,391),(975,390),(975,399),(963,398),(964,411),(956,411),(957,398),(945,399),(945,390),(957,391)],fill='#f7d692')
 im.save('assets/veil.png')
def run(*args):sp.run(['ffmpeg','-y','-v','error',*map(str,args)],check=True)
clean=out/'Zemenkir-clean-1080p.mp4'
final=out/'Zemenkir-1080p.mp4'
enable='+'.join(f'between(t,{a},{b})' for a,b in [(30.14,101.29),(116.04,151.76),(166.65,202.43),(217.24,253.04),(267.91,303.97),(318.46,425.19)])
vf="[0:v][1:v]overlay=0:580:enable='"+enable+"',ass=Zemenkir.ass:fontsdir=assets[v]"
if __name__=='__main__':
 setup()
 if 'test' in sys.argv:
  run('-i','build/9100011.jpg','-i','assets/veil.png','-filter_complex',"[0:v]setpts=PTS+269/TB[x];[x][1:v]overlay=0:580,ass=Zemenkir.ass:fontsdir=assets,scale=800:450[v]",'-map','[v]','-frames:v',1,'build/test.jpg')
 else:
  from effects import FILTER
  import sys as _s; _s.path.insert(0,'../..')
  from core import overlays, project
  overlays.make_logo(project.load('zemenkir-christmas-v3'),1920,1080,False,'build/logo.png')
  run('-f','concat','-safe',0,'-i','build/join.txt','-c:v','copy','-an','build/base.mp4')
  run('-i','build/base.mp4','-i','assets/fx.mp4','-loop',1,'-framerate',24,'-i','assets/vignette.png','-i','audio/song.wav','-loop',1,'-framerate',24,'-i','build/logo.png','-filter_complex',FILTER,'-map','[look]','-map','3:a','-frames:v',fr(D),'-c:v','libx264','-threads',8,'-preset','medium','-crf',15,'-pix_fmt','yuv420p','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-c:a','aac','-b:a','320k','-movflags','+faststart',clean)
  run('-i',clean,'-i','assets/veil.png','-filter_complex',vf,'-map','[v]','-map','0:a','-c:v','libx264','-threads',8,'-preset','veryfast','-crf',16,'-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',final)
