from pathlib import Path
import json,math
D=455.4
def fr(t):return round(t*24)
L=[g.splitlines() for g in Path('lyrics.txt').read_text(encoding='utf8').strip().split('\n\n')]
lines=[]
def group(text,times,last):
 for l,t,e in zip(text,times,times[1:]+[last]):
  lines.append(dict(text=l,start=round(t,2),end=round(e,2)))
def praise(t,end):
 group(L[0][:3]*2+L[0][3:]*2,[t+x for x in (0,5.72,9.54,11.99,17.72,21.5,24.06,25.65,27.2,29.82,31.42,32.97)],end)
praise(30.14,65.64)
praise(65.64,101.29)
for i,v in enumerate([
 [116.04,120.72,125.91,131.18,135.9,140.13,144.04,148.25,151.76],
 [166.65,171.35,176.42,181.9,186.48,190.62,194.64,198.72,202.43],
 [217.24,221.89,226.99,232.55,237.15,241.31,245.22,249.48,253.04],
 [267.91,272.56,277.78,282.98,287.73,291.82,295.88,300.1,303.97],
 [318.46,323.67,328.06,333.73,338.36,342.67,346.52,350.73,354.14]]):group(L[i+1]+L[6],v[:-1],v[-1])
praise(354.14,389.64)
praise(389.64,425.19)
# Cues are dissolve midpoints. A third field is the source in-point in seconds.
shots=[
 (0,14090582,6),(5.9,5423432,10),(12,'book'),(18.65,'opening'),
 (30.14,'angels'),(35.86,10627048),(42.13,'9100011'),(47.86,'luke'),(54.2,8318959,2),(59.96,'panel364'),
 (65.64,'asmara'),(71.36,10620112,1),(77.63,'9100012'),(83.36,9000046),(89.7,'panel3612'),(95.46,6032544),
 (101.29,6960054,4),(108.5,9100004),
 (116.04,10881198,12),(120.72,'throne'),(125.91,'9100011'),(131.18,'child'),(135.9,'9100012'),(144.04,6655122,1),
 (151.76,'michael'),(159.1,8720691,1),
 (166.65,16587649,28),(171.35,'annunciation'),(176.42,'throne'),(181.9,'angels'),(186.48,'panel366'),(194.64,10627048,1),
 (202.43,'bizen'),(209.9,5423432,46),
 (217.24,11355346),(221.89,'milk'),(226.99,'throne'),(232.55,'9100012'),(237.15,'mother'),(245.22,10620112,9),
 (253.04,4460397,2),(260.5,'9100013'),
 (267.91,'watch'),(272.56,9100004),(277.78,9100005),(282.98,'gifts'),(287.73,'9100014'),(295.88,'9100011'),(303.97,6032544,4),(309.8,'9100012'),(314.4,'9100004'),
 (318.46,'child'),(323.67,9000038),(328.06,8720681,2),(333.73,9000046),(338.36,'panel367'),(346.52,6327827,4),
 (354.14,'enda'),(359.86,9000040),(366.13,'angels'),(371.86,8318959,8),(378.2,'panel364'),(383.96,'9100011'),
 (389.64,'michael'),(395.36,10627048,2),(401.63,'panel3612'),(407.36,6655122,3),(413.7,'9100014'),(419.46,'9100012'),
 (425.19,'9100011'),(432.1,16587649,54),(437.62,14090582,17),(443.92,'closing')]
# Replacements use the original dissolve midpoints and the locked lyric timeline.
replacements = {
    0: ('brandIntro', 0),
    47.86: ('endaMurals', 0.2),
    176.42: ('luke',),
    272.56: ('bethlehemStar', 0.7),
    277.78: ('magiTravel', 1.0),
    282.98: ('yeha',),
    432.1: ('bethlehemWide', 0.75),
    116.04: ('devotionalBethlehem',),
    131.18: ('devotionalNewborn',),
    232.55: ('devotionalCreation',),
    181.9: ('devotionalCreatures',),
    287.73: ('flowGifts', 0.5),
    333.73: ('flowLinen', 2.8),
    12: ('endaDetail',),
    35.86: ('ledetAsmara', 40.0),
    54.2: ('flowCandles', 0.5),
    59.96: ('ledetAsmara', 99.5),
    71.36: ('ledetAsmara', 86.5),
    89.7: ('endaFrieze', 3.5),
    144.04: ('flowNativity', 0.0),
    194.64: ('flowKebero', 0.3),
    217.24: ('flowDoorway', 3.5),
    245.22: ('ledetAsmara', 78.4),
    303.97: ('ledetAsmara', 47.5),
    323.67: ('ledetAsmara', 20.0),
    338.36: ('flowStars', 0.0),
    371.86: ('ledetAsmara', 54.0),
    378.2: ('endaGate', 1.5),
    395.36: ('flowBethlehem', 0.0),
    359.86: ('endaHolyFamily', 1.6),
    401.63: ('flowManuscript', 0.5),
    407.36: ('ledetAsmara', 66.0),
}
shots = [(t, *replacements.get(t, (k, *source))) for t, k, *source in shots]

def file(k):
 if k=='devotionalLinenMotion':return 'assets/devotionalLinenMotion.mp4'
 if k=='ldetnaChildren':return 'assets/ldetnaChildren.reframed.mp4'
 if k in ('opening','closing','brandIntro','bethlehemStar','magiTravel','bethlehemWide','ledetAsmara','nativityChoirAbuDhabi','ldetnaChildren','endaMurals','endaHolyFamily','flowNativity','flowBethlehem','flowLinen','flowGifts','flowCandles','flowKebero','flowDoorway','flowStars','flowManuscript','endaFrieze','endaGate',10620112):return 'assets/'+str(k)+'.mp4'
 if isinstance(k,str):return 'assets/'+k+'.jpg'
 return '../../library/stock/p%d.mp4'%k
def stamp(t):
 ms=round(t*1000);return f'00:{ms//60000:02}:{ms//1000%60:02},{ms%1000:03}'
if __name__=='__main__':
 p=json.loads(Path('../zemenkir-magi/project.json').read_text(encoding='utf8'))
 p['audio']='audio/song.wav';p['title']='ኦ ዝ መንክር ወዕጹብ · ልደት v3';p['subtitles']['lines']=lines
 p['shots']=[dict(at=t,clip=str(k) if type(k)==int and k!=10620112 else file(k),start=ss[0] if ss else 0,pan=.5,transition='dissolve',move='out' if i%2 else 'in') for i,(t,k,*ss) in enumerate(shots)]
 Path('project.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf8')
 Path('Zemenkir.srt').write_text(''.join(str(i+1)+'\n'+stamp(l['start'])+' --> '+stamp(l['end'])+'\n'+l['text']+'\n\n' for i,l in enumerate(lines)),encoding='utf8')
 print(len(shots),len(lines))
