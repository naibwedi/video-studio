declare global { interface Window { STUDIO_TOKEN: string } }

export async function api<T = any>(path: string, body?: unknown): Promise<T> {
  const init: RequestInit = body === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json", "X-Studio-Token": window.STUDIO_TOKEN }, body: JSON.stringify(body),
  };
  const r = await fetch(path, init);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((j as any).error || r.statusText);
  return j as T;
}

export const isLibraryClip = (id: string) => /^(pb)?\d+$/.test(id);

// Clips given as a file path in project.json are served from the open project's folder.
let PROJECT = "";
export const setProject = (name: string) => { PROJECT = name; };
const projectUrl = (kind: string, id: string) => `/api/p${kind}/${PROJECT}/${id.split("/").map(encodeURIComponent).join("/")}`;

export const thumbUrl = (id: string) => isLibraryClip(id) ? `/api/thumb/${id}` : projectUrl("thumb", id);
export const stripUrl = (id: string) => isLibraryClip(id) ? `/api/strip/${id}` : projectUrl("strip", id);
export const clipUrl = (id: string) => isLibraryClip(id) ? `/api/clip/${id}` : projectUrl("clip", id);
export const audioUrl = (name: string) => `/audio/${name}`;
