from pathlib import Path
import shutil
for end in (False,True):
 name='closing' if end else 'opening'
 p=Path('compositions')/name
 p.mkdir(exist_ok=True)
 for f in ['gsap.min.js','bela-bereka.ttf','logo.jpg','9100004.jpg']:
  shutil.copy2(Path('assets')/f,p/f)
 title='ሰብ ጥበብ' if end else 'ኦ ዝ መንክር ወዕጹብ'
 sub='ኦ ዝ መንክር ወዕጹብ' if end else 'ሰብ ጥበብ'
 h="""<!doctype html><html lang="ti"><meta charset="utf-8"><script src="gsap.min.js"></script>
<style>@font-face{font-family:b;src:url(bela-bereka.ttf)}*{margin:0}body,main{width:1920px;height:1080px;background:#080f1e;overflow:hidden}
main{position:relative;text-align:center;font-family:b}
main>*{position:absolute}#night{inset:0;width:100%;height:100%;opacity:.68}
#v{inset:0;background:radial-gradient(ellipse at 50% 25%,transparent 10%,#080f20cc 82%),linear-gradient(transparent 20%,#0911239f 61%,#090d18a1)}
#logo{top:273px;left:862px;width:196px;border-radius:50%;box-shadow:0 0 48px #eba6534d}
#name{top:482px;font-size:134px;width:100%;color:#ffdfa0;text-shadow:0 5px 26px #060713}
#sub{top:732px;font-size:66px;color:#fff3d9;width:100%}
#gold{top:694px;left:643px;width:634px;height:2px;background:linear-gradient(90deg,transparent,#eac273,transparent)}
#gold:after{content:'';position:absolute;top:-6px;left:310px;width:14px;height:14px;background:#ffe4ad;transform:rotate(45deg)}
#veil{inset:0;background:#050711}</style>
<main id="card" data-composition-id="card" data-start="0" data-duration="12" data-width="1920" data-height="1080" data-fps="24">
<img id="night" src="9100004.jpg"><div id="v"></div><img id="logo" src="logo.jpg"><div id="name">TITLE</div><div id="gold"></div><div id="sub">SUB</div><div id="veil"></div></main><script>
const t=gsap.timeline({paused:true});t.to('#night',{scale:1.105,duration:12,ease:'none'},0).from('#logo',{opacity:0,scale:.92,duration:1.65},.72).from('#name',{opacity:0,y:18,duration:1.6},1.32).from('#gold',{scaleX:0,duration:1.55},1.98).from('#sub',{opacity:0,duration:1.6},2.5).to(['#logo','#name','#gold','#sub'],{opacity:0,duration:1.4},9.4).fromTo('#veil',{opacity:0},{opacity:END,duration:1.6},10.4);
window.__timelines={card:t}</script></html>"""
 (p/'index.html').write_text(h.replace('TITLE',title).replace('SUB',sub).replace('END',str(int(end))),encoding='utf8')
