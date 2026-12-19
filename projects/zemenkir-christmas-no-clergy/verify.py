from finish import *
import numpy as np
from PIL import Image
import io
def sample(f,*opts):
 return sp.check_output(['ffmpeg','-v','error',*opts[:2],'-i',str(f),*opts[2:],'-'])
def track(f,t):
 return np.frombuffer(sample(f,'-ss',str(t),'-t','4','-vn','-ac','1','-ar','8000','-f','f32le'),dtype='f').astype(float)
def verify(f):
 p=json.loads(sp.check_output(['ffprobe','-v','error','-show_entries','stream=codec_name,duration,nb_frames,width,height,sample_rate,channels','-of','json',str(f)]))
 v,a=p['streams'];print(f.name,v,a,flush=True)
 assert int(v['nb_frames'])==fr(D) and abs(float(a['duration'])-D)<.05
 for t in [1,30,116,167,219,268,319,355,391,447]:
  x,y=track(f,t),track('audio/song.wav',t)
  c=np.fft.irfft(np.fft.rfft(x,65536)*np.fft.rfft(y,65536).conj())
  r=c.max()/np.linalg.norm(x)/np.linalg.norm(y)
  print(t, round(float(r),4),((int(c.argmax())+32768)%65536-32768)/8,'ms',flush=True)
def frames():
 img=Image.new('RGB',(1440,1350))
 for i,t in enumerate([3,14,24,32,44,50,69,74,80,92,123,128,139,161,173,178,191,224,240,262,274,285,299,307,320,336,343,356,373,384,398,409,421,430,435,450]):
  im=Image.open(io.BytesIO(sample(final,'-ss',str(t),'-frames:v','1','-vf','scale=480:270','-c:v','mjpeg','-q:v','2','-f','image2pipe')))
  img.paste(im,(i%3*480,i//3%5*270))
  if i==14:img.save(out/'Review-1.jpg',quality=92);img=Image.new('RGB',(1440,1350))
  if i==29:img.save(out/'Review-2.jpg',quality=92);img=Image.new('RGB',(1440,1350))
 img.crop((0,0,1440,540)).save(out/'Review-3.jpg',quality=92)
if __name__=='__main__':
 assert all(l['start']<l['end']<=r['start'] for l,r in zip(lines,lines[1:]))
 assert all(Path(file(k)).exists() for t,k,*_ in shots)
 verify(clean);verify(final);frames()
