// Browser-only: turn a drag-and-drop into a flat list of files with their folder paths.
//
// A dropped folder arrives as a FileSystemDirectoryEntry, not as files. We walk it
// ourselves. readEntries() returns at most ~100 entries per call, so it is called until
// it returns an empty batch.

export type PickedFile = { file: File; path: string }; // path: "Deal/Finance/Q3.pdf", or the name

export async function filesFromDrop(items: DataTransferItemList): Promise<PickedFile[]> {
  // Read every entry synchronously first: the DataTransfer is cleared once we await.
  const entries = Array.from(items)
    .map((item) => item.webkitGetAsEntry())
    .filter((entry): entry is FileSystemEntry => entry !== null);
  const nested = await Promise.all(entries.map((entry) => walk(entry, "")));
  return nested.flat();
}

/** Files chosen with <input type="file" webkitdirectory> carry their folder path already. */
export function filesFromInput(list: FileList): PickedFile[] {
  return Array.from(list).map((file) => ({ file, path: file.webkitRelativePath || file.name }));
}

async function walk(entry: FileSystemEntry, parent: string): Promise<PickedFile[]> {
  const path = parent ? `${parent}/${entry.name}` : entry.name;
  if (entry.isFile) {
    const file = await new Promise<File>((resolve, reject) => (entry as FileSystemFileEntry).file(resolve, reject));
    return [{ file, path }];
  }
  const reader = (entry as FileSystemDirectoryEntry).createReader();
  const children: FileSystemEntry[] = [];
  for (;;) {
    const batch = await new Promise<FileSystemEntry[]>((resolve, reject) => reader.readEntries(resolve, reject));
    if (batch.length === 0) break;
    children.push(...batch);
  }
  const nested = await Promise.all(children.map((child) => walk(child, path)));
  return nested.flat();
}
