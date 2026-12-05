import { useMemo, useRef, useState } from "react";
import { Globe, Images, Search, Sparkles, Upload } from "lucide-react";
import { api, thumbUrl } from "../api";
import { patchShot, shotIndexAt } from "../model";
import { useStore } from "../store";

const norm = (w: string) => (w.length > 3 && w.endsWith("s") && !w.endsWith("ss") ? w.slice(0, -1) : w);

export function MediaBin() {
  const clips = useStore(s => s.clips);
  const [q, setQ] = useState("");
  const [faces, setFaces] = useState(false);
  const [tag, setTag] = useState<string | null>(null);
  const [meaning, setMeaning] = useState(false), [hits, setHits] = useState<{ id: string; score: number }[] | null>(null), [busy, setBusy] = useState(false);

  /** Search by what the picture means ("a candle in a dark room"), using the footage index. Needs the optional AI install. */
  const askMeaning = async () => {
    if (!q.trim()) return;
    setBusy(true);
    try { setHits(await api(`/api/search?q=${encodeURIComponent(q)}`)); }
    catch (e: any) { useStore.getState().toast(e.message, "bad"); setMeaning(false); }
    finally { setBusy(false); }
  };

  const top = useMemo(() => {
    const f: Record<string, number> = {};
    clips.forEach(c => c.tags.forEach(t => { f[t] = (f[t] || 0) + 1; }));
    return Object.entries(f).sort((a, b) => b[1] - a[1]).slice(0, 24).map(e => e[0]);
  }, [clips]);

  const list = useMemo(() => {
    if (meaning && hits) { const byId = new Map(clips.map(c => [c.id, c])); return hits.map(h => byId.get(h.id)).filter(Boolean) as typeof clips; }
    const words = q.toLowerCase().split(/\s+/).filter(Boolean).map(norm);
    return clips.filter(c => (faces || c.people < 2) && (!tag || c.tags.includes(tag))
      && words.every(w => c.id.includes(w) || c.tags.some(t => norm(t).startsWith(w)))).slice(0, 200);
  }, [clips, q, faces, tag, meaning, hits]);

  const [web, setWeb] = useState(false), [wq, setWq] = useState(""), [wkind, setWkind] = useState<"photo" | "video">("photo");
  const [wres, setWres] = useState<any[] | null>(null), [wbusy, setWbusy] = useState(""), [wdone, setWdone] = useState<Record<string, string>>({});
  const webSearch = async () => {
    if (!wq.trim()) return;
    setWbusy("searching"); setWres(null);
    try { setWres(await api(`/api/online/search?q=${encodeURIComponent(wq)}&kind=${wkind}`)); }
    catch (e: any) { useStore.getState().toast(e.message, "bad"); }
    finally { setWbusy(""); }
  };
  const webAdd = async (it: any) => {
    const st = useStore.getState();
    setWbusy(it.title);
    try {
      const r = await api<{ id: string }>("/api/online/import", { item: it, query: wq });
      setWdone(d => ({ ...d, [it.url]: r.id }));
      await st.reloadClips();
      st.toast(`Added as #${r.id}. Find it in the library (tag "web"), drag it onto a shot.${/BY/.test(it.license) ? " Its credit line goes into the YouTube text." : ""}`, "ok");
    } catch (e: any) { st.toast(e.message, "bad"); }
    finally { setWbusy(""); }
  };
  const pick = useRef<HTMLInputElement>(null);
  const [sending, setSending] = useState("");
  /** Send photos / videos from this PC to the library, one by one (the server converts each into a clip). */
  const upload = async (files: FileList | File[]) => {
    const st = useStore.getState(), list = Array.from(files);
    let last = "";
    for (const [i, file] of list.entries()) {
      setSending(`${i + 1}/${list.length}  ${file.name}`);
      try {
        const r = await fetch(`/api/media?filename=${encodeURIComponent(file.name)}`, { method: "POST", headers: { "X-Studio-Token": window.STUDIO_TOKEN }, body: file });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(j.error || r.statusText);
        last = j.id;
      } catch (e: any) { st.toast(`${file.name}: ${e.message}`, "bad"); }
    }
    setSending("");
    await st.reloadClips();
    if (last) { setQ(last); setTag(null); setMeaning(false); setHits(null); st.toast(`Added to the library as #${last}. Drag it onto a shot, or double-click it.`, "ok"); }
  };

  /** Double-click: put this clip into the selected shot, or the shot under the playhead. */
  const use = (id: string) => {
    const s = useStore.getState();
    if (!s.doc) return;
    const sel = s.sel && s.sel.kind === "shot" ? s.sel.id : s.doc.shots[shotIndexAt(s.doc, s.t)]?.id;
    if (!sel) return;
    s.commit(d => patchShot(d, sel, { clip: id, start: 1 }));
    s.toast("Clip replaced", "ok");
  };

  return (
    <aside className="bin panel" onDragOver={e => { if (e.dataTransfer.types.includes("Files")) e.preventDefault(); }}
      onDrop={e => { if (e.dataTransfer.files.length) { e.preventDefault(); void upload(e.dataTransfer.files); } }}>
      <div className="ph"><Images size={14} /> Media <span className="grow" /><span className="dim mono" style={{ textTransform: "none" }}>{sending || (busy ? "searching…" : list.length)}</span>
        <button className={"ico" + (web ? " on" : " ghost")} title="Search the internet (Wikimedia Commons) for photos and videos" onClick={() => setWeb(!web)}><Globe size={14} /></button>
        <button className="ico ghost" title="Add your own photos or videos from this PC (or drop files on this panel)" disabled={!!sending} onClick={() => pick.current?.click()}><Upload size={14} /></button>
        <input ref={pick} type="file" multiple hidden accept="image/*,video/*" onChange={e => { if (e.target.files?.length) void upload(e.target.files); e.target.value = ""; }} /></div>
      {web && <>
        <div className="bin-search">
          <input type="text" placeholder="Search the web: icon, Lalibela, candle…" value={wq} onChange={e => setWq(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void webSearch(); e.stopPropagation(); }} />
          <select value={wkind} onChange={e => { setWkind(e.target.value as any); setWres(null); }} style={{ width: 78 }}><option value="photo">Photos</option><option value="video">Videos</option></select>
        </div>
        <div className="dim" style={{ padding: "6px 10px 0", fontSize: 11.5 }}>{wbusy === "searching" ? "Searching Wikimedia Commons…" : wbusy ? `Adding ${wbusy}…` : "Free-to-use files only. Press Enter, then click Add."}</div>
        <div className="pb"><div className="binGrid">
          {(wres ?? []).map(it => (
            <div key={it.url} className="media" title={`${it.title}\n${it.license}${it.author ? " · " + it.author : ""}`}>
              <img src={it.thumb} alt="" loading="lazy" referrerPolicy="no-referrer" />
              <div className="cap">{it.license}</div>
              <button className={"ico" + (wdone[it.url] ? " on" : "")} style={{ position: "absolute", top: 4, right: 4 }} disabled={!!wbusy || !!wdone[it.url]} onClick={() => void webAdd(it)}>{wdone[it.url] ? "#" + wdone[it.url] : "Add"}</button>
            </div>))}
        </div>{wres && !wres.length && <div className="empty-state" style={{ height: 120 }}>Nothing found. Try other words.</div>}</div>
      </>}
      <div className="bin-search" style={{ display: web ? "none" : undefined }}>
        <div style={{ position: "relative", flex: 1 }}>
          <Search size={13} style={{ position: "absolute", left: 8, top: 8, color: "var(--dim)" }} />
          <input type="text" placeholder={meaning ? "Describe the picture, then press Enter" : "Search: candle, roots, 6988904…"} value={q}
            onChange={e => { setQ(e.target.value); if (!meaning) setHits(null); }} onKeyDown={e => { if (e.key === "Enter" && meaning) void askMeaning(); e.stopPropagation(); }} style={{ paddingLeft: 26 }} />
        </div>
        <button className={"ico" + (meaning ? " on" : " ghost")} title="Search by meaning: describe the picture in a sentence (first use builds an index, about a minute)" onClick={() => { setMeaning(!meaning); setHits(null); }}><Sparkles size={14} /></button>
      </div>
      <div className="chips" style={{ display: web ? "none" : undefined }}>
        {top.map(t => <button key={t} className={"chipbtn" + (tag === t ? " on" : "")} onClick={() => setTag(tag === t ? null : t)}>{t}</button>)}
      </div>
      {meaning && !hits && <div className="dim" style={{ padding: "6px 10px 0", fontSize: 11.5 }}>Type a sentence such as "a single candle in a dark room" and press Enter.</div>}
      <label className="row dim" style={{ padding: "6px 10px 0", fontSize: 11.5, display: web ? "none" : undefined }}><input type="checkbox" checked={faces} onChange={e => setFaces(e.target.checked)} /> include clips with faces</label>
      <div className="pb" style={{ display: web ? "none" : undefined }}>
        <div className="binGrid">
          {list.map(c => (
            <div key={c.id} className="media" draggable title={`#${c.id}  ${c.tags.join(" ")}\nDrag onto a shot, or double-click to use it`}
              onDragStart={e => { e.dataTransfer.setData("text/clip", c.id); e.dataTransfer.effectAllowed = "copy"; }}
              onDoubleClick={() => use(c.id)}>
              <img src={thumbUrl(c.id)} alt="" loading="lazy" />
              {c.people === 2 && <span className="face">face</span>}
              <div className="cap">{c.tags.slice(0, 3).join(" · ")}</div>
            </div>
          ))}
        </div>
        {!list.length && <div className="empty-state" style={{ height: 120 }}>No clips match.</div>}
      </div>
    </aside>
  );
}
