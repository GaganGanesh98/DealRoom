"use client";
// Browse the connected Google Drive, pick files or whole folders, choose an access level
// per file, import. Imports go one file at a time through the same pipeline as uploads,
// so the same checks (secret scan, duplicates, summary review) and audit rows apply.
import { ChevronRight, FileText, Folder, FolderInput, Loader2, Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { importDriveFile, listDrive } from "@/app/actions";
import { Button } from "@/components/ui/button";
import type { AccessLevel, DriveFile } from "@/lib/types";
import { DEFAULT_LEVEL, formatSize, LEVELS, problemWith } from "@/lib/upload";
import { RowStatus, type RowState } from "./row-status";

type Crumb = { id: string; name: string };
type Row = { file: DriveFile; path: string; level: AccessLevel; state: RowState };

export function DriveBrowser({ session }: { session: string }) {
  const [trail, setTrail] = useState<Crumb[]>([{ id: "root", name: "My Drive" }]);
  const [listing, setListing] = useState<DriveFile[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [queue, setQueue] = useState<Row[]>([]);
  const [busy, setBusy] = useState(false);
  const folder = trail[trail.length - 1];

  useEffect(() => {
    let current = true;
    setListing(null);
    listDrive(session, folder.id).then((result) => {
      if (!current) return;
      if (result.ok) setListing(result.files);
      else setError(result.error);
    });
    return () => { current = false; };
  }, [session, folder.id]);

  function enqueue(files: { file: DriveFile; path: string }[]) {
    setQueue((rows) => {
      const known = new Set(rows.map((r) => r.file.id));
      const fresh = files.filter((f) => !known.has(f.file.id)).map((f): Row => {
        // Google Docs have no size until exported; the API checks the real size.
        const why = problemWith(f.path, f.file.size ?? 1);
        return { ...f, level: DEFAULT_LEVEL, state: why ? { kind: "skipped", why } : { kind: "ready" } };
      });
      return [...rows, ...fresh];
    });
  }

  async function addFolder(item: DriveFile) {
    const result = await listDrive(session, item.id, true);
    if (!result.ok) return toast.error(`Could not read ${item.name}`, { description: result.error });
    enqueue(result.files.map((f) => ({ file: f, path: `${item.name}/${f.path}` })));
    toast.success(`${result.files.length} files from ${item.name} added to the list`);
  }

  function update(id: string, change: Partial<Row>) {
    setQueue((rows) => rows.map((r) => (r.file.id === id ? { ...r, ...change } : r)));
  }

  async function importAll() {
    setBusy(true);
    let done = 0;
    for (const row of queue.filter((r) => r.state.kind === "ready")) {
      update(row.file.id, { state: { kind: "uploading" } });
      const result = await importDriveFile({ session, fileId: row.file.id, accessLevel: row.level, path: row.path });
      if (result.ok) done += 1;
      update(row.file.id, {
        state: result.ok
          ? { kind: "done", documentId: result.result.document_id, visible: result.result.visible_to_buyers }
          : { kind: "failed", why: result.error },
      });
    }
    setBusy(false);
    if (done) toast.success(`${done} document${done > 1 ? "s" : ""} imported from Drive`);
  }

  if (error) return <p role="alert" className="rounded-md border border-danger/40 bg-danger-muted p-3 text-sm text-danger">{error}</p>;
  const ready = queue.filter((r) => r.state.kind === "ready").length;

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <section className="rounded-lg border">
        <nav className="flex flex-wrap items-center gap-1 border-b p-3 text-sm">
          {trail.map((crumb, i) => (
            <span key={crumb.id} className="inline-flex items-center gap-1">
              {i > 0 && <ChevronRight className="size-3 text-muted-foreground" />}
              <button className="hover:underline" onClick={() => setTrail(trail.slice(0, i + 1))}>{crumb.name}</button>
            </span>
          ))}
        </nav>
        {listing === null ? (
          <p className="flex items-center gap-2 p-4 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" />Loading…</p>
        ) : listing.length === 0 ? (
          <p className="p-4 text-sm text-muted-foreground">This folder is empty.</p>
        ) : (
          <ul className="divide-y">
            {listing.map((item) => (
              <li key={item.id} className="flex items-center gap-3 p-3 text-sm">
                {item.is_folder ? <Folder className="size-4 text-accent" /> : <FileText className="size-4 text-muted-foreground" />}
                {item.is_folder ? (
                  <button className="min-w-0 flex-1 truncate text-left hover:underline"
                    onClick={() => setTrail([...trail, { id: item.id, name: item.name }])}>{item.name}</button>
                ) : (
                  <span className="min-w-0 flex-1 truncate">{item.name}</span>
                )}
                {item.size !== null && <span className="text-xs text-muted-foreground">{formatSize(item.size)}</span>}
                <Button size="sm" variant="outline" disabled={busy}
                  onClick={() => (item.is_folder ? addFolder(item) : enqueue([{ file: item, path: item.name }]))}>
                  {item.is_folder ? <><FolderInput />Add folder</> : <><Plus />Add</>}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="rounded-lg border">
        <div className="flex items-center gap-3 border-b p-3 text-sm">
          <span className="font-medium">To import: {queue.length}</span>
          <Button size="sm" className="ml-auto" disabled={busy || ready === 0} onClick={importAll}>
            {busy ? <Loader2 className="animate-spin" /> : <FolderInput />}Import {ready || ""}
          </Button>
        </div>
        {queue.length === 0 ? (
          <p className="p-4 text-sm text-muted-foreground">Add files or folders from the left. Each starts as Never share.</p>
        ) : (
          <ul className="divide-y">
            {queue.map((row) => (
              <li key={row.file.id} className="flex flex-wrap items-center gap-3 p-3 text-sm">
                <p className="min-w-0 flex-1 truncate font-mono text-xs" title={row.path}>{row.path}</p>
                <select aria-label={`Access level for ${row.path}`} value={row.level} disabled={busy || row.state.kind !== "ready"}
                  onChange={(e) => update(row.file.id, { level: e.target.value as AccessLevel })}
                  className="rounded-md border bg-background px-2 py-1">
                  {LEVELS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
                </select>
                <RowStatus state={row.state} level={row.level} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
