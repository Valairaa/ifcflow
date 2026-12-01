// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The workspace: files the graph can read (IFC, Excel, CSV, JSON, PDF, ...)
// and files that export nodes have written. In the browser these files only
// live in this tab's memory: nothing is uploaded to any server.
// Download what you want to keep.
import { Download, File, FileBox, FileSpreadsheet, Upload, X } from "lucide-react";
import { useRef } from "react";
import type { WorkspaceFile } from "../engine";
import { formatSize } from "../download";

interface Props {
  files: WorkspaceFile[];
  labels: { upload: string; download: string; remove: string; dropHint: string };
  onUpload: (files: FileList) => void;
  onDownload: (name: string) => void;
  onDelete: (name: string) => void;
}

function fileIcon(name: string) {
  if (/\.ifc(zip|xml)?$/i.test(name)) return FileBox;
  if (/\.(xlsx|csv)$/i.test(name)) return FileSpreadsheet;
  return File;
}

export default function FilesPanel({ files, labels, onUpload, onDownload, onDelete }: Props) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <div className="files-panel">
      <button className="drop-zone" onClick={() => input.current?.click()}>
        <Upload size={20} />
        <strong>{labels.upload}</strong>
        <small>{labels.dropHint}</small>
      </button>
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
      <ul className="file-list">
        {files.map((file) => {
          const Icon = fileIcon(file.name);
          return (
            <li key={file.name} title={file.name}>
              <Icon size={18} className="file-icon" />
              <span className="file-name">
                {file.name}
                <small>{formatSize(file.size)}</small>
              </span>
              <button
                className="icon-button"
                title={labels.download}
                aria-label={labels.download}
                onClick={() => onDownload(file.name)}
              >
                <Download size={15} />
              </button>
              <button
                className="icon-button"
                title={labels.remove}
                aria-label={labels.remove}
                onClick={() => onDelete(file.name)}
              >
                <X size={15} />
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
