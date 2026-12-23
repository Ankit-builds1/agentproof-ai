// Maps the demo's reads to the recorded files that the static site serves.
export function recorded(path:string) {
  const [,id,evidence] = /^\/api\/runs\/([0-9a-f-]{36})(\/evidence)?$/.exec(path) ?? [];
  if (id) return `/data/${evidence ? "evidence" : "run"}-${id}.json`;
  return `/data${path.split("?")[0]!.slice("/api".length)}.json`;
}
