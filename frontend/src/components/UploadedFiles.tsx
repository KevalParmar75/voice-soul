import { useRef, useState } from "react";
import { FileText } from "lucide-react";

export type UploadSource = {
  id: string;
  name: string;
  kind: string;
  text?: string;
  legacy?: boolean;
  enabled?: boolean;
  url?: string;
};

type Props = {
  siteId: string;
  sources: UploadSource[];
  busy: boolean;
  send: (path: string, body: object, method: string, message: string) => Promise<unknown>;
};

export function UploadedFiles({ sources, ...props }: Props) {
  const files = sources.filter((s) => s.kind === "document");
  if (!files.length) return null;
  return (
    <div className="svw-files">
      <strong>Uploaded files ({files.length})</strong>
      {files.map((file) => <FileRow key={file.id} file={file} {...props} />)}
    </div>
  );
}

function FileRow({ siteId, file, busy, send }: Omit<Props, "sources"> & { file: UploadSource }) {
  const [draft, edit] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const path = `/api/studio/${siteId}`;
  const actions = path + "/sources/" + file.id;

  async function replace(next: File) {
    const data = new FormData();
    data.append("file", next);
    const local = /\.(docx|txt|md|markdown|csv)$/i.test(next.name);
    const endpoint = local ? path + "/documents" : `/api/sites/${siteId}/documents`;
    data.append("replace_id", file.id);
    if (await send(endpoint, data, "POST", "File replaced.")) edit(null);
  }

  return (
    <div className="svw-file">
      <div className="svw-file-name">
        <FileText size={17} aria-hidden />
        <strong>{file.name}</strong>
        <small>{file.enabled ? "Enabled" : "Disabled"}</small>
      </div>
      {draft !== null && (
        <>
          <label>
            {file.legacy ? "Recovered text (the original may be incomplete)" : "Indexed text"}
            <textarea value={draft} maxLength={120000} rows={7} onChange={(e) => edit(e.target.value)} disabled={busy} />
          </label>
          <small>Saving changes updates the assistant's answers. It doesn't modify your original file.</small>
        </>
      )}
      <input hidden type="file" ref={input} accept=".pdf,.png,.jpg,.jpeg,.webp,.docx,.txt,.md,.markdown,.csv"
        onChange={(event) => {
          const next = event.target.files?.[0];
          event.target.value = "";
          if (next && confirm(`Replace "${file.name}" with "${next.name}"?`)) void replace(next);
        }} />
      <div className="svw-file-actions">
        {draft === null ? (
          <>
            <button type="button" disabled={busy} onClick={() => edit(file.text ?? "")}>Edit text</button>
            <button type="button" disabled={busy} onClick={() => input.current?.click()}>Replace</button>
            <button type="button" disabled={busy} onClick={() => send(actions, { action: "toggle" }, "POST", "Index updated")}>
              {file.enabled ? "Disable" : "Enable"}
            </button>
            <button type="button" disabled={busy} onClick={() => {
              if (confirm(`Remove "${file.name}" and its indexed text from this assistant?`))
                void send(actions, { action: "delete" }, "POST", "File removed.");
            }}>Remove</button>
          </>
        ) : (
          <>
            <button type="button" disabled={busy || !draft.trim() || draft === file.text} onClick={async () => {
              if (await send(path + "/documents/" + file.id, { text: draft }, "PUT", "Indexed text saved.")) edit(null);
            }}>Save text</button>
            <button type="button" disabled={busy} onClick={() => edit(null)}>Cancel</button>
          </>
        )}
      </div>
    </div>
  );
}
