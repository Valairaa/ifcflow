// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// "What can you do now?": the next building blocks after a step, as buttons.
// A click adds the node and wires it (see App: addNext). Used under the
// selected node in the node view and at the end of the story view.
//
//   What next?  [▣ Filter] [▣ Elements to Table] [▣ Colour by] … [⌕ More]
import { Search, Sparkles } from "lucide-react";
import { useState } from "react";
import type { NextStep } from "../guide";
import type { Language } from "../i18n";
import { nodeDescription, nodeLabel } from "../i18n/nodes";
import { IconTile, nodeIcon } from "../icons";
import { groupOf } from "../library";

const TEXTS = {
  en: { title: "What next?", more: "More", end: "Done here: this step is an end." },
  de: { title: "Wie weiter?", more: "Mehr", end: "Hier ist Schluss: dieser Schritt ist ein Ende." },
  fr: { title: "Et ensuite ?", more: "Plus", end: "Terminé ici : cette étape est une fin." },
};

interface Props {
  steps: NextStep[];
  lang: Language;
  onPick: (step: NextStep) => void;
  /** Open the search for everything that fits (null: the step has no output). */
  onMore: (() => void) | null;
  /** "bar": compact, under a node; "cards": larger, in the story. */
  look?: "bar" | "cards";
  /** Start as a small "What next?" button (professional mode: a calm canvas). */
  collapsed?: boolean;
}

export default function NextSteps({
  steps,
  lang,
  onPick,
  onMore,
  look = "bar",
  collapsed = false,
}: Props) {
  const t = TEXTS[lang];
  const [open, setOpen] = useState(!collapsed);
  if (!steps.length && !onMore) return null;
  if (!open)
    return (
      <button className="next-steps-pill nodrag" onClick={() => setOpen(true)}>
        <Sparkles size={13} /> {t.title}
      </button>
    );
  return (
    <div
      className={`next-steps next-steps-${look} nodrag nowheel`}
      role="group"
      aria-label={t.title}
    >
      <span className="next-steps-title">
        <Sparkles size={13} /> {t.title}
      </span>
      {steps.map((step) => {
        const group = groupOf(step.spec);
        return (
          <button
            key={`${step.spec.type_id}:${step.from}`}
            className={`next-step ${step.recommended ? "recommended" : ""}`}
            title={nodeDescription(step.spec, lang)}
            onClick={() => onPick(step)}
          >
            <IconTile icon={nodeIcon(step.spec, group.id)} color={group.color} size={18} />
            <span>{nodeLabel(step.spec, lang)}</span>
          </button>
        );
      })}
      {onMore && (
        <button className="next-step more" onClick={onMore} title={t.more}>
          <Search size={13} /> {t.more}
        </button>
      )}
      {!steps.length && !onMore && <span className="next-steps-end">{t.end}</span>}
    </div>
  );
}
