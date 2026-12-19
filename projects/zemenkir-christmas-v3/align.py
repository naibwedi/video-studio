import numpy as np,torch,torchaudio,uroman,re
from pathlib import Path
d=torchaudio.pipelines.MMS_FA.get_dict()
u=uroman.Uroman()
L=[x.splitlines() for x in Path('lyrics.txt').read_text(encoding='utf8').strip().split('\n\n')]
for k,t in enumerate([29,65,115,165.6,216.2,266.8,317.4,353,388.5]):
 f=Path(f'build/em{k}.npy')
 if not f.exists():continue
 E=torch.tensor(np.load(f))[None]
 E=torch.log_softmax(E,dim=-1)
 ls=L[k-1]+L[-1] if 2<=k<=6 else L[0][:3]*2+L[0][3:]*2
 tokens=[d['*']];slices=[]
 for l in ls:
  a=len(tokens);tokens.extend(d[x] for x in re.sub("[^a-z']",'',u.romanize_string(l,lcode='tir').lower()) if x in d);slices.append((a,len(tokens)));tokens.append(d['*'])
 al,sc=torchaudio.functional.forced_align(E,torch.tensor([tokens],dtype=torch.int32),blank=0)
 sp=torchaudio.functional.merge_tokens(al[0],sc[0].exp())
 print(k,' '.join('%.2f-%.2f'%(t+sp[a].start*.02,t+sp[b-1].end*.02) for a,b in slices),flush=True)
