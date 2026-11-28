// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
//
// Shown on an empty canvas: three steps to get going, and example graphs
// that open with one click (with a small sample model, so nothing is needed).
import { EXAMPLES, type Example } from "../examples";
import type { TranslationKey } from "../i18n";

interface Props {
  t: (key: TranslationKey) => string;
  onOpenExample: (example: Example) => void;
}

export default function StartScreen({ t, onOpenExample }: Props) {
  return (
    <div className="start-screen">
      <h2>{t("welcomeTitle")}</h2>
      <ol className="start-steps">
        <li>{t("step1")}</li>
        <li>{t("step2")}</li>
        <li>{t("step3")}</li>
      </ol>
      <h3>{t("examplesTitle")}</h3>
      <div className="example-cards">
        {EXAMPLES.map((example) => (
          <button key={example.id} className="example-card" onClick={() => onOpenExample(example)}>
            <span className="example-icon">{example.icon}</span>
            <strong>{t(example.title)}</strong>
            <small>{t(example.text)}</small>
          </button>
        ))}
      </div>
    </div>
  );
}
