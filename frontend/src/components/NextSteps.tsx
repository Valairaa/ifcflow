// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// "What can you do now?": the next building blocks after a step, as buttons.
// A click adds the node and wires it (see App: addNext / addBefore). Used
// under (next) and left of (before) the selected node in the node view and
// at the current step of the story view.
//
//   What next?  [▣ Filter] [▣ Elements to Table] [▣ Colour by] … [⌕ More]
//
// Steps with a `group` are listed under it ("What comes before?" per input).
import { Search, Sparkles } from "lucide-react";
import { Fragment, useState } from "react";
import type { NextStep } from "../guide";
import type { Language } from "../i18n";
import { nodeDescription, nodeLabel } from "../i18n/nodes";
import { IconTile, nodeIcon } from "../icons";
import { groupOf } from "../library";

const TEXTS = {
  en: {
    title: "What next?",
    before: "What comes before?",
    more: "More",
    end: "Done here: this step is an end.",
  },
  de: {
    title: "Wie weiter?",
    before: "Was kommt davor?",
    more: "Mehr",
    end: "Hier ist Schluss: dieser Schritt ist ein Ende.",
  },
  fr: {
    title: "Et ensuite ?",
    before: "Qu'est-ce qui vient avant ?",
    more: "Plus",
    end: "Terminé ici : cette étape est une fin.",
  },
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
  /** "before": the nodes that deliver this node's open inputs. */
  kind?: "next" | "before";
}

export default function NextSteps({
  steps,
  lang,
  onPick,
  onMore,
  look = "bar",
  collapsed = false,
  kind = "next",
}: Props) {
  const t = TEXTS[lang];
  const title = kind === "before" ? t.before : t.title;
  const [open, setOpen] = useState(!collapsed);
  if (!steps.length && (!onMore || kind === "before")) return null;
  if (!open)
    return (
      <button className="next-steps-pill nodrag" onClick={() => setOpen(true)}>
        <Sparkles size={13} /> {title}
      </button>
    );
  return (
    <div className={`next-steps next-steps-${look} nodrag nowheel`} role="group" aria-label={title}>
      <span className="next-steps-title">
        <Sparkles size={13} /> {title}
      </span>
      {steps.map((step, i) => {
        const group = groupOf(step.spec);
        const heading = step.group && step.group !== steps[i - 1]?.group;
        return (
          <Fragment key={`${step.spec.type_id}:${step.from}:${step.to}`}>
            {heading && <span className="next-steps-group">{step.group}</span>}
            <button
              className={`next-step ${step.recommended ? "recommended" : ""}`}
              title={nodeDescription(step.spec, lang)}
              onClick={() => onPick(step)}
            >
              <IconTile icon={nodeIcon(step.spec, group.id)} color={group.color} size={18} />
              <span>{nodeLabel(step.spec, lang)}</span>
            </button>
          </Fragment>
        );
      })}
      {onMore && kind === "next" && (
        <button className="next-step more" onClick={onMore} title={t.more}>
          <Search size={13} /> {t.more}
        </button>
      )}
      {!steps.length && !onMore && kind === "next" && (
        <span className="next-steps-end">{t.end}</span>
      )}
    </div>
  );
}
