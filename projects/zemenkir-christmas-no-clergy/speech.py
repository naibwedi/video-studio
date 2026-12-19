import torch,torchaudio,numpy as np,soundfile as sf,re
from torchaudio.pipelines import MMS_FA
torch.set_num_threads(5)
m=MMS_FA.get_model()
d=MMS_FA.get_labels()
v,s=sf.read('../../.cache/vocals/zemenkir-full-cinematic.wav',dtype='float32')
v=torchaudio.functional.resample(torch.from_numpy(v.mean(1)),s,16000)
with torch.inference_mode():
 for k,t in enumerate([29,65,115,165.6,216.2,266.8,317.4,353,388.5]):
  x=m(v[int(t*16000):int((t+38)*16000)][None])[0][0];np.save(f'build/em{k}.npy',x.numpy())
  out=x.argmax(-1)
  print(t,' '.join(str(round(t+i*2,1))+":"+''.join(d[j] for j in torch.unique_consecutive(out[i*100:(i+1)*100]) if j) for i in range(19)),flush=True)
