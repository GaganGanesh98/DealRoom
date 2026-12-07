"use client";
// Drag in files or whole folders, pick an access level per file, upload.
//
// Files go up one at a time, each through the uploadFile server action, so every row shows
// its own result: the new document id, or the API's reason for refusing it (unsupported,
// duplicate, or blocked by the secret scan). Nothing is sent until "Upload" is pressed.
import { FileUp, FolderUp, Loader2, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { uploadFile } from "@/app/actions";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { AccessLevel } from "@/lib/types";
import { DEFAULT_LEVEL, formatSize, isClutter, LEVELS, problemWith, SUPPORTED } from "@/lib/upload";
import { cn } from "@/lib/utils";
import { filesFromDrop, filesFromInput, type PickedFile } from "./read-drop";

type Row = PickedFile & {
  key: string;
  level: AccessLevel;
  state: { kind: "ready" } | { kind: "skipped"; why: string } | { kind: "uploading" }
    | { kind: "done"; documentId: string; visible: boolean } | { kind: "failed"; why: string };
};

export function UploadPanel() {
  const [rows, setRows] = useState<Row[]>([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);

  function add(picked: PickedFile[]) {
    const fresh = picked
      .filter((p) => !isClutter(p.path))
      .map((p): Row => {
        const why = problemWith(p.path, p.file.size);
        return { ...p, key: `${p.path}-${p.file.size}-${p.file.lastModified}`, level: DEFAULT_LEVEL,
          state: why ? { kind: "skipped", why } : { kind: "ready" } };
      });
    setRows((current) => {
      const known = new Set(current.map((r) => r.key)); // dropping the same file twice adds it once
      return [...current, ...fresh.filter((r) => !known.has(r.key))];
    });
  }

  function update(key: string, change: Partial<Row>) {
    setRows((current) => current.map((r) => (r.key === key ? { ...r, ...change } : r)));
  }

  function setAllLevels(level: AccessLevel) {
    setRows((current) => current.map((r) => (r.state.kind === "ready" ? { ...r, level } : r)));
  }

  async function uploadAll() {
    setBusy(true);
    let done = 0;
    let failed = 0;
    for (const row of rows.filter((r) => r.state.kind === "ready")) {
      update(row.key, { state: { kind: "uploading" } });
      const form = new FormData();
      form.append("file", row.file);
      form.append("access_level", row.level);
      form.append("path", row.path);
      const result = await uploadFile(form);
      if (result.ok) {
        done += 1;
        update(row.key, { state: { kind: "done", documentId: result.result.document_id,
          visible: result.result.visible_to_buyers } });
      } else {
        failed += 1;
        update(row.key, { state: { kind: "failed", why: result.error } });
      }
    }
    setBusy(false);
    if (done) toast.success(`${done} document${done > 1 ? "s" : ""} added to the data room`);
    if (failed) toast.error(`${failed} file${failed > 1 ? "s" : ""} refused`, { description: "See the reason on each row." });
  }

  const ready = rows.filter((r) => r.state.kind === "ready").length;

  return (
    <div className="space-y-4">
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={async (e) => {
          e.preventDefault();
          setDragging(false);
          add(await filesFromDrop(e.dataTransfer.items));
        }}
        className={cn("flex flex-col items-center gap-3 rounded-lg border-2 border-dashed px-6 py-10 text-center",
          dragging ? "border-accent bg-accent/5" : "border-border")}>
        <Upload className="size-8 text-muted-foreground" />
        <p className="font-medium">Drop files or folders here</p>
        <p className="text-sm text-muted-foreground">{SUPPORTED.join(", ")} · up to 20 MB each</p>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => fileInput.current?.click()}><FileUp />Choose files</Button>
          <Button variant="outline" size="sm" onClick={() => folderInput.current?.click()}><FolderUp />Choose folder</Button>
        </div>
        <input ref={fileInput} type="file" multiple hidden accept={SUPPORTED.join(",")}
          onChange={(e) => { if (e.target.files) add(filesFromInput(e.target.files)); e.target.value = ""; }} />
        {/* webkitdirectory is not in React's types, but every current browser supports it. */}
        <input ref={folderInput} type="file" hidden {...{ webkitdirectory: "" }}
          onChange={(e) => { if (e.target.files) add(filesFromInput(e.target.files)); e.target.value = ""; }} />
      </div>

      {rows.length > 0 && (
        <div className="rounded-lg border">
          <div className="flex flex-wrap items-center gap-3 border-b p-3 text-sm">
            <span className="font-medium">{rows.length} file{rows.length > 1 ? "s" : ""}</span>
            <label className="ml-auto flex items-center gap-2 text-muted-foreground">
              Set all to
              <select disabled={busy} defaultValue="" onChange={(e) => e.target.value && setAllLevels(e.target.value as AccessLevel)}
                className="rounded-md border bg-background px-2 py-1 text-foreground">
                <option value="" disabled>choose…</option>
                {LEVELS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
              </select>
            </label>
            <Button size="sm" disabled={busy || ready === 0} onClick={uploadAll}>
              {busy ? <Loader2 className="animate-spin" /> : <Upload />}Upload {ready || ""}
            </Button>
          </div>
          <ul className="divide-y">
            {rows.map((row) => (
              <li key={row.key} className="flex flex-wrap items-center gap-3 p-3 text-sm">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-mono text-xs" title={row.path}>{row.path}</p>
                  <p className="text-xs text-muted-foreground">{formatSize(row.file.size)}</p>
                </div>
                <select aria-label={`Access level for ${row.path}`} value={row.level}
                  disabled={busy || row.state.kind !== "ready"}
                  onChange={(e) => update(row.key, { level: e.target.value as AccessLevel })}
                  title={LEVELS.find((l) => l.value === row.level)?.hint}
                  className="rounded-md border bg-background px-2 py-1">
                  {LEVELS.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
                </select>
                <RowStatus row={row} />
                {(row.state.kind === "ready" || row.state.kind === "skipped") && (
                  <button aria-label={`Remove ${row.path}`} disabled={busy}
                    onClick={() => setRows((current) => current.filter((r) => r.key !== row.key))}
                    className="text-muted-foreground hover:text-foreground"><Trash2 className="size-4" /></button>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function RowStatus({ row }: { row: Row }) {
  const s = row.state;
  if (s.kind === "ready") return <Badge>Ready</Badge>;
  if (s.kind === "uploading") return <Badge><Loader2 className="size-3 animate-spin" />Uploading</Badge>;
  if (s.kind === "done") {
    const note = s.visible ? "visible to buyers" : row.level === "summary_only" ? "summary waiting for you" : "seller only";
    return <Badge variant={s.visible || row.level === "never_share" ? "success" : "warning"}>{s.documentId} · {note}</Badge>;
  }
  return <Badge variant={s.kind === "skipped" ? "neutral" : "danger"} className="max-w-md whitespace-normal text-left">{s.why}</Badge>;
}
