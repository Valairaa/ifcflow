// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// The workspace: files the graph can read (IFC, Excel, CSV, JSON, PDF, ...)
// and files that export nodes have written. In the browser these files only
// live in this tab's memory: nothing is uploaded to any server.
// Download what you want to keep.
import { useRef } from "react";
import type { WorkspaceFile } from "../engine";
import { formatSize } from "../download";

interface Props {
  files: WorkspaceFile[];
  labels: { files: string; upload: string; download: string; remove: string; dropHint: string };
  onUpload: (files: FileList) => void;
  onDownload: (name: string) => void;
  onDelete: (name: string) => void;
}

export default function FilesPanel({ files, labels, onUpload, onDownload, onDelete }: Props) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <aside className="files-panel">
      <div className="files-header">
        <strong>{labels.files}</strong>
        <button onClick={() => input.current?.click()}>⬆ {labels.upload}</button>
        <input
          ref={input}
          type="file"
          multiple
          hidden
          onChange={(e) => {
            if (e.target.files?.length) onUpload(e.target.files);
            e.target.value = "";
          }}
        />
      </div>
      {files.length === 0 && <p className="files-empty">{labels.dropHint}</p>}
      <ul>
        {files.map((file) => (
          <li key={file.name} title={file.name}>
            <span className="file-name">{file.name}</span>
            <small>{formatSize(file.size)}</small>
            <button title={labels.download} onClick={() => onDownload(file.name)}>
              ⬇
            </button>
            <button title={labels.remove} onClick={() => onDelete(file.name)}>
              ✕
            </button>
          </li>
        ))}
      </ul>
    </aside>
  );
}
