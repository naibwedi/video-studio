from pathlib import Path
import urllib.request as u,urllib.parse as p,html,re,sys,concurrent.futures as cf,json
B='https://commons.wikimedia.org'
def get(url):
 return __import__('subprocess').check_output(['curl.exe','-fsSL','--max-time','25',url])
def cat(t):
 try:
  h=get(B+'/wiki/Category:'+p.quote(t,safe=',()')).decode()
  items=list(dict.fromkeys(html.unescape(p.unquote(x)) for x in re.findall(r'(?:gallerytext"><a href="/wiki/|<bdi dir="ltr"><a href="/wiki/)((?:Category|File):[^"]+)',h)))
  Path('build/'+t+'.json').write_text(json.dumps(items,ensure_ascii=False),encoding='utf8')
  print(t,len(items))
 except Exception as e:print(t,e)
def fetch(item):
 k,f=item
 try:
  page=B+'/wiki/'+p.quote(f,safe=':,()')
  h=get(page).decode()
  Path('build/'+k+'.html').write_text(h,encoding='utf8')
  link=html.unescape(re.search(r'class="fullImageLink"[^>]*>\s*<a href="([^"]+)',h)[1])
  if not link.startswith("https://upload.wikimedia.org/"):return
  __import__('time').sleep(3);b=get(link.split('?')[0])
  Path('assets/'+k+Path(p.urlsplit(link).path).suffix.lower()).write_bytes(b)
  print(k,len(b),flush=True)
 except Exception as e: print(k,e,flush=True)
with cf.ThreadPoolExecutor(1) as pool:
 if sys.argv[1]=='cat':list(pool.map(cat,sys.argv[2:]))
 else:list(pool.map(fetch,json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig')).items()))


