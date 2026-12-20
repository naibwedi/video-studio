import numpy as np,soundfile as sf
from pathlib import Path
v,s=sf.read('../../.cache/vocals/zemenkir-full-cinematic.wav')
v=v.mean(axis=1)
e=20*np.log10(np.std(v[:455*s].reshape(-1,s//10),1)+1e-7)
for a,b in [(28,64),(64,100),(116,152),(166,202),(217,253),(268,304),(318,354),(353,389),(389,425)]:
 print(a, b)
 for i in range(a,b,6):
  print(i,' '.join(''.join(' .-oxX'[int(np.clip((v+44)//5,0,5))] for v in e[j*10:j*10+10]) for j in range(i,i+6)))
print('activity',[(t,int(max(e[t*10:t*10+10]))) for t in range(455) if max(e[t*10:t*10+10])>-25 and not any(a<=t<b for a,b in [(28,100),(116,152),(166,202),(217,253),(268,304),(318,425)])])
