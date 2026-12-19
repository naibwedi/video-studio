from render import *
import shutil
h="""<!doctype html><html lang="ti"><meta charset="utf-8"><script src="assets/gsap.min.js"></script>
<style>@font-face{font-family:b;src:url(assets/bela-bereka.ttf)}*{margin:0}body,main{background:#080912;width:1920px;height:1080px;overflow:hidden}main{position:relative}
.shot{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:contrast(1.04) saturate(1.04) sepia(.06)}.sub{position:absolute;top:815px;width:100%;text-align:center;color:#fff5dd;font:80px/138px b;text-shadow:0 3px 7px #080610}.gold{font-size:87px;color:#ffe4a5}#veil{position:absolute;bottom:0;left:0;width:1920px}#dark{position:absolute;inset:0;background:#060818}</style>
<main id="full" data-composition-id="full" data-start="0" data-duration="455.4" data-width="1920" data-height="1080" data-fps="24">
<audio class="clip" data-start="0" data-duration="455.4" data-track-index="0" id="song" src="audio/song.wav"></audio>
"""
js='const t=gsap.timeline({paused:true});\n'
for i,(tm,k,*ss) in enumerate(shots):
 st=round(fr(tm)/24-(0 if i in cuts else .5),5)
 end=round(fr(shots[i+1][0])/24+(0 if i+1 in cuts else .5),5) if i<len(shots)-1 else D
 dur=round(end-st,5)
 src=Path(file(k))
 if src.suffix=='.jpg':
  src=Path('build')/(str(k)+'.jpg')
 elif src.name.startswith('p'):
  dest=Path('assets')/src.name
  if not dest.exists():shutil.copy2(src,dest)
  src=dest
 tag='img' if src.suffix=='.jpg' else 'video'
 h+=f'<{tag} class="clip shot" id="s{i}" data-start="{st}" data-duration="{dur}" data-track-index="{1+i%2}" src="{src.as_posix()}"'+('>' if tag=='img' else f' data-media-start="{ss[0] if ss else 0}" muted playsinline></video>')+'\n'
 if i not in cuts:js+=f't.fromTo("#s{i}",{{opacity:0}},{{opacity:1,ease:"none",duration:1}},{st});\n'
 if tag=='img':
  a,b=(1.045,1) if i%2 else (1,1.045)
  js+=f't.fromTo("#s{i}",{{scale:{a}}},{{scale:{b},duration:{dur},ease:"none"}},{st});\n'
h+='<video class="clip" id="fx" data-start="0" data-duration="455.4" data-track-index="4" src="assets/fx.mp4" muted playsinline style="position:absolute;inset:0;width:100%;height:100%;mix-blend-mode:screen"></video>\n'
h+='<img src="assets/vignette.png" id="vignette" style="position:absolute;inset:0;width:100%;height:100%">\n'
h+='<img src="assets/veil.png" id="veil" style="opacity:0">'
for a,b in [(30.14,101.29),(116.04,151.76),(166.65,202.43),(217.24,253.04),(267.91,303.97),(318.46,425.19)]:
 js+=f't.set("#veil",{{opacity:1}},{a}).set("#veil",{{opacity:0}},{b});\n'
for i,l in enumerate(lines):
 word=l['text'];gold=word.startswith(('ኦ','እዝስ'));d=round(l['end']-l['start'],2)
 h+=f'<div class="clip sub {"gold" if gold else ""}" id="line{i}" data-start="{l["start"]}" data-duration="{d}" data-track-index="3"><span id="txt{i}">{word}</span></div>\n'
 js+=f't.fromTo("#txt{i}",{{opacity:0}},{{opacity:1,duration:.135}},{l["start"]}).to("#txt{i}",{{opacity:0,duration:.11}},{l["end"]-.11:.2f});\n'
h+='<div id="dark"></div></main><script>'+js+'t.to("#dark",{opacity:0,duration:0.24},0);window.__timelines={full:t}</script></html>'
Path('index.html').write_text(h,encoding='utf8')
