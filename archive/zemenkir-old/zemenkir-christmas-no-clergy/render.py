from edit import *
from PIL import Image,ImageOps,ImageDraw,ImageFilter,ImageEnhance
import subprocess as sp,sys,os,time
def run(cmd):
 sp.run(['ffmpeg','-v','error','-y','-filter_complex_threads','4',*map(str,cmd)],check=True)
def prepare():
 for k,f,box in [('watch',14,(.015,.025,.635,.645)),('gifts',14,(.256,.115,.944,.803)),('child',11,(.29,.226,.86,.796)),('mother',11,(.012,.06,.695,.743))]:
  im=Image.open('assets/91000%d.jpg'%f);im.crop(tuple(round(x*im.size[i%2]) for i,x in enumerate(box))).save('assets/'+k+'.jpg',quality=98)
 for k in {k for t,k,*_ in shots if type(k)==str and file(k).endswith('.jpg')}:
  im=ImageOps.exif_transpose(Image.open(file(k))).convert('RGB')
  if k=='angels':im=im.transpose(Image.Transpose.ROTATE_270)
  if k in ('angels','asmara','michael','enda','bizen','9100011','9100012','9100014','9100013','9100004','child','mother','gifts','watch','endaDetail','devotionalBethlehem','devotionalCreatures','devotionalGifts','devotionalNewborn','devotionalCreation'):
   a=ImageOps.fit(im,(1920,1080),Image.Resampling.LANCZOS,centering=(.5,.23 if k in ['asmara','michael','enda'] else .5))
  else:
   a=ImageOps.fit(im,(1920,1080)).filter(ImageFilter.GaussianBlur(55));a=Image.blend(a,Image.new('RGB',a.size,'#0b1120'),.8)
   g=ImageDraw.Draw(a)
   for x in [78,1842]:
    g.line((x,0,x,1080),'#80603d',2)
    for y in range(-32,1120,64):
     g.polygon([(x,y-26),(x-14,y),(x,y+26),(x+14,y)],fill='#201e25',outline='#c19b5e',width=2)
     g.polygon([(x,y-6),(x-4,y),(x,y+6),(x+4,y)],fill='#c19b5e')
   w,h=im.size;r=min(1460/w,824/h);im=im.resize((round(r*w),round(r*h)),Image.Resampling.LANCZOS)
   w,h=im.size;x=(1920-w)//2;y=(900-h)//2
   for off,c in [(13,'#99733f'),(6,'#dfbd79')]:g.rectangle((x-off,y-off,x+w+off,y+h+off),outline=c,width=2)
   a.paste(im,(x,y))
  a.save('build/'+k+'.jpg',quality=97,subsampling=0)
def build(lo,hi):
 dest=Path('build/part%02d.mp4'%lo)
 if dest.exists() and dest.stat().st_size>20000:return
 args=[];filters=[];first=fr(shots[lo][0]);last=fr(shots[hi][0]) if hi<len(shots) else fr(D)
 for i in range(lo,hi):
  t,k,*ss=shots[i];start=fr(t)-(12 if i!=lo else 0)
  end=fr(shots[i+1][0])+12 if i+1<hi else last
  n=end-start;j=i-lo
  src=file(k)
  if src.endswith('jpg') or k in (9000038,9000040,9000046):
   if src.endswith('jpg'):src='build/'+k+'.jpg'
   args+=['-threads','2','-i',src]
   amp=0.042 if k in ('book','luke','milk','panel364','panel367','panel366','panel3612','annunciation','throne','devotionalCreatures','devotionalGifts') else .063
   step=f'(in/{n})' if i%2==0 else f'(1-in/{n})'
   x=f'{960*amp}*{step}';y=f'{540*amp}*{step}'
   vf=f"trim=end_frame=1,scale=1920:1080,format=yuv444p,loop=loop={n}:size=1:start=0,settb=1/24,setpts=N,fps=24,perspective=x0={x}:y0={y}:x1=W-{x}:y1={y}:x2={x}:y2=H-{y}:x3=W-{x}:y3=H-{y}:eval=frame"
  else:
   args+=['-threads','2','-ss',str(ss[0] if ss else 0),'-i',src]
   vf='fps=24,scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,format=yuv444p,tpad=stop_mode=clone:stop_duration=2'
   if type(k)==int:vf+=',eq=saturation=0.92:contrast=1.035:brightness=-0.013'
  if i==0 and k!='brandIntro':vf+=',fade=in:0:32'
  filters.append(f'[{j}:v]{vf},setsar=1,trim=end_frame={n},settb=1/24,setpts=N[v{j}]')
  if j:filters.append(f'[u{j-1}][v{j}]xfade=transition=fade:duration=1:offset={(start-first)/24:.7f}[u{j}]')
  else:filters.append('[v0]null[u0]')
 filters.append(f'[u{j}]format=yuv420p[final]')
 tmp=dest.with_suffix('.tmp.mp4')
 print('start',lo,hi,last-first,time.ctime(),flush=True)
 run(args+['-filter_complex',';'.join(filters),'-map','[final]','-r',24,'-frames:v',last-first,'-an','-c:v','libx264','-preset','veryfast','-threads',5,'-crf',15,'-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',tmp])
 frames=int(sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=nb_frames','-of','csv=p=0',str(tmp)]))
 if frames!=last-first:raise ValueError((frames,last-first))
 tmp.replace(dest);print('done',lo,time.ctime(),flush=True)
cuts=[0]+[i for i,(t,*_) in enumerate(shots) if t in (30.14,65.64,101.29,135.9,166.65,202.43,237.15,267.91,303.97,338.36,366.13,401.63,432.1)]+[len(shots)]
if __name__=='__main__':
 prepare()
 for a,b in zip(cuts,cuts[1:]):build(a,b)
 Path('build/join.txt').write_text(''.join("file 'part%02d.mp4'\n"%i for i in cuts[:-1]))

