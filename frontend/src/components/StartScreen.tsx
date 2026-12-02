// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Shown on an empty canvas: a short welcome, the wizard (the easiest start),
// three steps to get going, and
// example graphs that open with one click (with a small sample model, so
// nothing is needed to try IFC Wizard).
import {
  Cable,
  ChevronRight,
  FolderOpen,
  MousePointerClick,
  Plus,
  Sparkles,
  Wand2,
  Map as MapIcon,
} from "lucide-react";
import { EXAMPLES, type Example } from "../examples";
import { IconTile } from "../icons";
import type { TranslationKey } from "../i18n";

interface Props {
  t: (key: TranslationKey) => string;
  onOpenExample: (example: Example) => void;
  onOpenGraph: () => void;
  onSearch: () => void;
  onWizard: () => void;
  onLearn: () => void;
}

const STEPS = [
  { icon: FolderOpen, color: "#007aff", text: "step1" },
  { icon: Cable, color: "#ff9500", text: "step2" },
  { icon: Sparkles, color: "#34c759", text: "step3" },
] as const;

export default function StartScreen({
  t,
  onOpenExample,
  onOpenGraph,
  onSearch,
  onWizard,
  onLearn,
}: Props) {
  return (
    <div className="start-screen">
      <p className="eyebrow">IFC Wizard</p>
      <h1>{t("welcomeTitle")}</h1>
      <p className="lead">{t("welcomeLead")}</p>

      <button className="start-wizard" onClick={onWizard}>
        <IconTile icon={Wand2} color="#5e5ce6" size={40} />
        <span className="start-wizard-text">
          <strong>{t("wizardStartTitle")}</strong>
          {t("wizardStartText")}
        </span>
        <ChevronRight size={18} />
      </button>
      <button className="start-wizard" onClick={onLearn}>
        <IconTile icon={MapIcon} color="#30d158" size={40} />
        <span className="start-wizard-text">
          <strong>{t("learnStartTitle")}</strong>
          {t("learnStartText")}
        </span>
        <ChevronRight size={18} />
      </button>

      <ol className="start-steps">
        {STEPS.map((step, index) => (
          <li key={step.text}>
            <IconTile icon={step.icon} color={step.color} size={32} />
            <span>
              <strong>{index + 1}</strong> {t(step.text)}
            </span>
          </li>
        ))}
      </ol>

      <h3>{t("examplesTitle")}</h3>
      <div className="example-cards">
        {EXAMPLES.map((example) => (
          <button key={example.id} className="example-card" onClick={() => onOpenExample(example)}>
            <IconTile icon={example.icon} color={example.color} size={36} />
            <strong>{t(example.title)}</strong>
            <small>{t(example.text)}</small>
          </button>
        ))}
      </div>

      <div className="start-actions">
        <button className="button" onClick={onSearch}>
          <Plus size={15} /> {t("startEmpty")}
        </button>
        <button className="button" onClick={onOpenGraph}>
          <FolderOpen size={15} /> {t("open")}
        </button>
        <span className="muted">
          <MousePointerClick size={14} /> {t("emptyHint")}
        </span>
      </div>
    </div>
  );
}
