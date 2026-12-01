// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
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
  X,
} from "lucide-react";
import type { ReactNode } from "react";
import type { FlowNode } from "../api";
import { IconTile, nodeIcon } from "../icons";
import { groupOf } from "../library";
import type { ElementInfo, NodeResultJson, SceneElement } from "../types";
import ValueView from "./ValueView";

export type InspectorPage = "info" | "files";

interface Props {
  page: InspectorPage;
  onPage: (page: InspectorPage) => void;
  node: FlowNode | null;
  /** Element picked in the 3D view (shown instead of the node). */
  picked: { model: string; element: SceneElement; info: ElementInfo | null } | null;
  onClosePicked: () => void;
  /** How many elements are picked in 3D, and "Use as selection" (-> node). */
  pickCount: number;
  onUseSelection: () => void;
  /** Several nodes selected: put a frame around them. */
  onFrameSelection: () => void;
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
    element: string;
    storey: string;
    typeName: string;
    materials: string;
    properties: string;
    close: string;
    picked: string;
    useSelection: string;
    addHint: string;
    frameSelection: string;
  };
  labelOf: (node: FlowNode) => string;
  descriptionOf: (node: FlowNode) => string;
  portLabel: (name: string) => string;
  breadcrumb: (node: FlowNode) => string;
  filesPanel: ReactNode;
  /** Button "show this stage in 3D" for the selected node (or null). */
  stageButton: ReactNode;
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
        {page === "files" ? (
          props.filesPanel
        ) : props.picked ? (
          <ElementPage {...props} />
        ) : (
          <InfoPage {...props} />
        )}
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
          <div className="selection-bar">
            <span>
              <strong>{props.selectedCount}</strong> {texts.selected}
            </span>
            <button className="button primary" onClick={props.onFrameSelection}>
              {texts.frameSelection}
            </button>
          </div>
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

      {props.stageButton}

      {spec.docs_url && /^https?:\/\//i.test(spec.docs_url) && (
        <a className="link-button" href={spec.docs_url} target="_blank" rel="noopener">
          <ExternalLink size={14} /> {texts.help}
        </a>
      )}
    </div>
  );
}

/** An element picked in the 3D view: what it is and all its properties. */
function ElementPage({ picked, texts, onClosePicked, pickCount, onUseSelection }: Props) {
  if (!picked) return null;
  const { element, info } = picked;
  const facts: [string, string | null | undefined][] = [
    ["GlobalId", element.global_id],
    [texts.storey, info?.container],
    [texts.typeName, info?.type],
    [texts.materials, info?.materials?.join(", ")],
  ];
  return (
    <div className="node-info">
      <div className="node-info-head">
        <span className="element-badge">{element.ifc_class.replace(/^Ifc/, "")}</span>
        <div style={{ flex: 1, minWidth: 0 }}>
          <h2>{element.name || `#${element.id}`}</h2>
          <p className="muted">
            {texts.element} · {element.ifc_class}
          </p>
        </div>
        <button className="icon-button" title={texts.close} onClick={onClosePicked}>
          <X size={16} />
        </button>
      </div>
      <div className="selection-bar">
        <span>
          <strong>{pickCount}</strong> {texts.picked}
        </span>
        <button className="button primary" onClick={onUseSelection}>
          {texts.useSelection}
        </button>
      </div>
      <p className="muted small-hint">{texts.addHint}</p>
      {info?.description && <p className="description">{info.description}</p>}
      <dl className="facts">
        {facts
          .filter(([, value]) => value)
          .map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
      </dl>
      {info?.error && <p className="error-box">{info.error}</p>}
      {info?.psets && Object.keys(info.psets).length > 0 && (
        <>
          <h4>{texts.properties}</h4>
          {Object.entries(info.psets).map(([pset, values]) => (
            <details key={pset} className="pset" open={Object.keys(info.psets).length <= 3}>
              <summary>{pset}</summary>
              <dl className="facts">
                {Object.entries(values)
                  .filter(([name]) => name !== "id")
                  .map(([name, value]) => (
                    <div key={name}>
                      <dt>{name}</dt>
                      <dd>{typeof value === "object" ? JSON.stringify(value) : String(value)}</dd>
                    </div>
                  ))}
              </dl>
            </details>
          ))}
        </>
      )}
    </div>
  );
}
