from edit import *
from pathlib import Path
import subprocess as sp
out=Path('../../exports/zemenkir-christmas-no-clergy')
chapters=[(0,'ኦ ዝ መንክር ወዕጹብ','Overture'),(30.14,'ሃሌ ሉያ','Opening praise'),(116.04,L[1][0],'The eternal becomes a child'),(166.65,L[2][0],'The mystery of the Virgin Mary'),(217.24,L[3][0],'The One who feeds creation'),(267.91,L[4][0],'The journey of the Magi'),(318.46,L[5][0],'The renewal of humanity'),(354.14,'ሃሌ ሉያ','Closing praise'),(425.19,'ሰብ ጥበብ','Coda')]
page="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>ኦ ዝ መንክር ወዕጹብ • ሰብ ጥበብ</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0b1120;color:#faf1dc;font:16px/1.45 'Segoe UI',sans-serif}main{max-width:1660px;margin:auto;padding:2.8vw}header,footer{display:flex;align-items:center;justify-content:space-between;gap:18px;flex-wrap:wrap}header{margin-bottom:22px}small,time,a{color:#e7c281}h1{margin:0;font-family:Ebrima,serif;font-weight:400}article{display:grid;grid-template-columns:1fr minmax(315px,26%);gap:2.2vw}section{min-width:0}video{width:100%;display:block;background:#000}aside{display:grid;align-content:start}button{background:transparent;color:inherit;border:none;cursor:pointer;padding:12px;text-align:left;font:inherit}aside button{display:grid;grid-template-columns:62px 1fr;border-top:1px solid #384056}aside small{display:block;color:#aeb9cd}time{font-variant-numeric:tabular-nums}button:is(:hover,.on){background:#222f46}header button{border:1px solid #586378;border-radius:5px}header button.on{color:#ffdfa1;border-color:#e7c281}footer{margin-top:24px;color:#bbc3d2;font-size:14px}a{text-decoration:none}a:hover{text-decoration:underline}#read{font:clamp(19px,2vw,36px) Ebrima,serif;text-align:center;color:#efcc8a;margin:20px auto;min-height:1.5em}@media(max-width:960px){article{display:block}aside{margin-top:10px}}
</style><main><header><div><small>ሰብ ጥበብ &nbsp; / &nbsp; SEB TIBEB &nbsp; / &nbsp; CHRISTMAS EDIT · NO-CLERGY EDITION</small><h1>ኦ ዝ መንክር ወዕጹብ</h1></div><div id="mode"><button class="on">Tigrinya lyrics</button> <button>Clean video</button></div></header><article><section><video playsinline controls preload="metadata" poster="Thumbnail.jpg" src="Zemenkir-1080p.mp4"></video><div id="read" lang="ti"></div><footer><a href="Zemenkir-1080p.mp4">Full HD video</a><a href="Zemenkir-clean-1080p.mp4">Clean master</a><a href="Zemenkir.srt">SRT subtitles</a><a href="Credits.md">Credits</a></footer></section><aside></aside></article></main>
<script>
const v=document.querySelector('video'),c=CHAPTERS,l=LYRICS,modes=[...document.querySelectorAll('#mode button')];
let mode=0;
const buttons=c.map(([t,name,desc])=>{let b=document.createElement('button');b.innerHTML='<time>'+Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')+'</time><span lang="ti">'+name+'<small lang="en">'+desc+'</small></span>';b.onclick=()=>{v.currentTime=t;v.play()};document.querySelector('aside').append(b);return b});
function update(){let t=v.currentTime;buttons.forEach((b,i)=>b.classList.toggle('on',t>=c[i][0]&&t<(c[i+1]?.[0]??456)));document.getElementById('read').textContent=mode?'':l.find(x=>x.start<=t&&x.end>t)?.text??''}
v.ontimeupdate=update;update();
modes.forEach((b,i)=>b.onclick=()=>{if(i===mode)return;const t=v.currentTime,playing=!v.paused;mode=i;modes.forEach((a,j)=>a.classList.toggle('on',j===i));v.src=i?'Zemenkir-clean-1080p.mp4':'Zemenkir-1080p.mp4';v.currentTime=t;if(playing)v.play();update()})
</script></html>"""
(out/'Watch.html').write_text(page.replace('CHAPTERS',json.dumps(chapters,ensure_ascii=False)).replace('LYRICS',json.dumps(lines,ensure_ascii=False)),encoding='utf8')
(out/'Chapters.txt').write_text('\n'.join(f'{round(t)//60:02}:{round(t)%60:02} {ti}' for t,ti,_ in chapters),encoding='utf8')
sp.run(['ffmpeg','-v','error','-y','-ss','5','-i','assets/opening.mp4','-frames:v','1','-vf','scale=1280:720','-q:v','1',str(out/'Thumbnail.jpg')],check=True)
