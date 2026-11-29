// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Right sidebar with two pages:
//
//   [ Info | Files ]
//   Info:  the selected node: what it does, its status, its results, help link.
//          Nothing selected: short tips how the editor works.
//   Files: the workspace (IFC, Excel, ...), see FilesPanel.tsx.
import {
  CircleAlert,
  CircleCheck,
  CircleDashed,
  CircleSlash,
  ExternalLink,
  Lightbulb,
} from "lucide-react";
import type { ReactNode } from "react";
import type { FlowNode } from "../api";
import { IconTile, nodeIcon } from "../icons";
import { groupOf } from "../library";
import type { NodeResultJson } from "../types";
import ValueView from "./ValueView";

export type InspectorPage = "info" | "files";

interface Props {
  page: InspectorPage;
  onPage: (page: InspectorPage) => void;
  node: FlowNode | null;
  selectedCount: number;
  result: NodeResultJson | undefined;
  texts: {
    info: string;
    files: string;
    tipsTitle: string;
    tips: string[];
    help: string;
    results: string;
    selected: string;
    status: Record<"ok" | "error" | "skipped" | "disabled" | "idle", string>;
  };
  labelOf: (node: FlowNode) => string;
  descriptionOf: (node: FlowNode) => string;
  portLabel: (name: string) => string;
  breadcrumb: (node: FlowNode) => string;
  filesPanel: ReactNode;
  fileCount: number;
}

const STATUS_ICONS = {
  ok: CircleCheck,
  error: CircleAlert,
  skipped: CircleDashed,
  disabled: CircleSlash,
  idle: CircleDashed,
};

export default function Inspector(props: Props) {
  const { page, texts } = props;
  return (
    <aside className="sidebar inspector" aria-label={texts.info}>
      <div className="segmented full" role="tablist">
        {(["info", "files"] as const).map((p) => (
          <button
            key={p}
            role="tab"
            aria-selected={page === p}
            className={page === p ? "active" : ""}
            onClick={() => props.onPage(p)}
          >
            {p === "info" ? texts.info : texts.files}
            {p === "files" && props.fileCount > 0 && (
              <span className="count">{props.fileCount}</span>
            )}
          </button>
        ))}
      </div>
      <div className="inspector-scroll">
        {page === "files" ? props.filesPanel : <InfoPage {...props} />}
      </div>
    </aside>
  );
}

function InfoPage(props: Props) {
  const { node, result, texts } = props;
  if (!node) {
    return (
      <div className="tips">
        <h3>
          <Lightbulb size={16} /> {texts.tipsTitle}
        </h3>
        {props.selectedCount > 1 && (
          <p className="muted">
            {props.selectedCount} {texts.selected}
          </p>
        )}
        <ul>
          {texts.tips.map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
      </div>
    );
  }
  const spec = node.data.spec;
  const group = groupOf(spec);
  const status = node.data.enabled ? (result?.status ?? "idle") : "disabled";
  const StatusIcon = STATUS_ICONS[status];
  return (
    <div className="node-info">
      <div className="node-info-head">
        <IconTile icon={nodeIcon(spec, group.id)} color={group.color} size={40} />
        <div>
          <h2>{props.labelOf(node)}</h2>
          <p className="muted">{props.breadcrumb(node)}</p>
        </div>
      </div>
      <p className="description">{props.descriptionOf(node)}</p>

      <div className={`status-pill status-${status}`}>
        <StatusIcon size={14} />
        {texts.status[status]}
        {result?.status === "ok" && <span className="muted"> · {result.duration_ms} ms</span>}
      </div>
      {result?.error && <p className="error-box">{result.error}</p>}

      {result && Object.keys(result.outputs).length > 0 && (
        <>
          <h4>{texts.results}</h4>
          <dl className="outputs">
            {Object.entries(result.outputs).map(([name, value]) => (
              <div key={name}>
                <dt>{props.portLabel(name)}</dt>
                <dd>
                  <ValueView value={value} />
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}

      {spec.docs_url && (
        <a className="link-button" href={spec.docs_url} target="_blank" rel="noopener">
          <ExternalLink size={14} /> {texts.help}
        </a>
      )}
    </div>
  );
}
