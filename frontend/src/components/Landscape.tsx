// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The learning landscape: a map with three regions and a path of missions on
// the sample building, told by a narrator (missions.ts, recipes/missions.json).
// Nothing is locked (people choose; the next mission is only recommended).
// MissionBanner: the running mission at the top of the story view.
import { Check, Lightbulb, Map as MapIcon, Play, RotateCcw, Sparkles, X } from "lucide-react";
import { useState } from "react";
import type { Language } from "../i18n";
import {
  INTRO,
  MISSION_ORDER,
  MISSIONS,
  NARRATOR,
  missionText,
  nextMission,
  REGIONS,
  type Mission,
} from "../missions";

const TEXTS = {
  en: {
    title: "Learning landscape",
    progress: "{done} of {all} missions",
    start: "Start mission",
    again: "Play again",
    close: "Close",
    goal: "Your goal",
    hint: "Show a hint",
    solved: "Mission accomplished!",
    next: "Next mission",
    map: "Back to the map",
    replace: "Your current graph is replaced (undo with Ctrl+Z).",
  },
  de: {
    title: "Lernlandschaft",
    progress: "{done} von {all} Missionen",
    start: "Mission starten",
    again: "Nochmals spielen",
    close: "Schliessen",
    goal: "Dein Ziel",
    hint: "Tipp zeigen",
    solved: "Mission erfüllt!",
    next: "Nächste Mission",
    map: "Zurück zur Karte",
    replace: "Dein aktueller Graph wird ersetzt (rückgängig mit Ctrl+Z).",
  },
  fr: {
    title: "Paysage d'apprentissage",
    progress: "{done} missions sur {all}",
    start: "Lancer la mission",
    again: "Rejouer",
    close: "Fermer",
    goal: "Ton objectif",
    hint: "Voir un indice",
    solved: "Mission accomplie !",
    next: "Mission suivante",
    map: "Retour à la carte",
    replace: "Ton graphe actuel est remplacé (annuler avec Ctrl+Z).",
  },
};

const STEP_X = 170; // distance of the mission stones along the path
const MARGIN = 150;

/** Where the stone of the i-th mission sits: a gentle wave from left to right. */
function stone(i: number): { x: number; y: number } {
  return { x: MARGIN + i * STEP_X, y: 250 + Math.sin(i * 0.95) * 80 };
}

interface Props {
  lang: Language;
  /** Name of a node type as the editor shows it (for {ifc.select} in mission texts). */
  typeLabel: (typeId: string) => string;
  done: string[];
  /** The user has work on the canvas (starting a mission replaces it). */
  hasWork: boolean;
  onPlay: (missionId: string) => void;
  onClose: () => void;
}

export default function Landscape({ lang, typeLabel, done, hasWork, onPlay, onClose }: Props) {
  const t = TEXTS[lang];
  const recommended = nextMission(done);
  const [picked, setPicked] = useState<string | null>(recommended ?? MISSION_ORDER[0]);
  const width = MARGIN * 2 + (MISSION_ORDER.length - 1) * STEP_X;
  const points = MISSION_ORDER.map((_, i) => stone(i));
  // a smooth path through all stones (cubic curves, horizontal tangents)
  const path = points
    .map((p, i) => {
      if (i === 0) return `M ${p.x - 80} ${p.y} L ${p.x} ${p.y}`;
      const prev = points[i - 1];
      const mid = (prev.x + p.x) / 2;
      return `C ${mid} ${prev.y}, ${mid} ${p.y}, ${p.x} ${p.y}`;
    })
    .join(" ");
  const mission = picked ? MISSIONS[picked] : null;
  const regionOf = (id: string) => REGIONS.find((r) => r.missions.includes(id))!;

  return (
    <div className="landscape" role="dialog" aria-label={t.title}>
      <header className="landscape-head">
        <MapIcon size={20} />
        <h2>{t.title}</h2>
        <span className="landscape-progress">
          {t.progress
            .replace("{done}", String(done.length))
            .replace("{all}", String(MISSION_ORDER.length))}
        </span>
        <div className="landscape-bar" aria-hidden>
          <span style={{ width: `${(done.length / MISSION_ORDER.length) * 100}%` }} />
        </div>
        <button className="icon-button" onClick={onClose} title={t.close} aria-label={t.close}>
          <X size={18} />
        </button>
      </header>

      <Narrator lang={lang} text={INTRO[lang]} />

      <div className="landscape-map nowheel">
        <div className="landscape-world" style={{ width }}>
          <svg className="landscape-hills" width={width} height={420} aria-hidden>
            <path
              d={`M 0 360 Q ${width * 0.25} 300 ${width * 0.5} 350 T ${width} 330 L ${width} 420 L 0 420 Z`}
            />
          </svg>
          {REGIONS.map((region) => {
            const indices = region.missions.map((id) => MISSION_ORDER.indexOf(id));
            const left = stone(Math.min(...indices)).x - 90;
            const right = stone(Math.max(...indices)).x + 90;
            return (
              <div
                key={region.id}
                className="landscape-region"
                style={
                  { left, width: right - left, "--region": region.color } as React.CSSProperties
                }
              >
                <strong>{region.title[lang]}</strong>
                <span>{region.text[lang]}</span>
              </div>
            );
          })}
          <svg className="landscape-path" width={width} height={420} aria-hidden>
            <path d={path} />
          </svg>
          {MISSION_ORDER.map((id, i) => {
            const { x, y } = stone(i);
            const state = done.includes(id) ? "done" : id === recommended ? "next" : "open";
            return (
              <button
                key={id}
                className={`landscape-stone ${state} ${picked === id ? "picked" : ""}`}
                style={{ left: x, top: y, "--region": regionOf(id).color } as React.CSSProperties}
                onClick={() => setPicked(id)}
                aria-label={MISSIONS[id].title[lang]}
              >
                {state === "done" ? <Check size={22} /> : i + 1}
                <span className="landscape-stone-label">{MISSIONS[id].title[lang]}</span>
              </button>
            );
          })}
        </div>
      </div>

      {mission && (
        <MissionCard
          mission={mission}
          color={regionOf(mission.id).color}
          region={regionOf(mission.id).title[lang]}
          lang={lang}
          typeLabel={typeLabel}
          isDone={done.includes(mission.id)}
          warning={hasWork ? t.replace : null}
          onPlay={() => onPlay(mission.id)}
        />
      )}
    </div>
  );
}

function MissionCard(props: {
  mission: Mission;
  color: string;
  region: string;
  lang: Language;
  typeLabel: (typeId: string) => string;
  isDone: boolean;
  warning: string | null;
  onPlay: () => void;
}) {
  const { mission, lang } = props;
  const t = TEXTS[lang];
  return (
    <aside className="mission-card" style={{ "--region": props.color } as React.CSSProperties}>
      <span className="mission-region">{props.region}</span>
      <h3>{mission.title[lang]}</h3>
      <Narrator lang={lang} text={mission.story[lang]} small />
      <div className="mission-goal">
        <strong>{t.goal}</strong>
        <span>{missionText(mission.goal[lang], props.typeLabel, lang)}</span>
      </div>
      {props.warning && <p className="mission-warning">{props.warning}</p>}
      <button className="button primary mission-play" onClick={props.onPlay}>
        {props.isDone ? <RotateCcw size={16} /> : <Play size={16} />}
        {props.isDone ? t.again : t.start}
      </button>
    </aside>
  );
}

/** The narrator's avatar with a speech bubble. */
function Narrator({ lang, text, small }: { lang: Language; text: string; small?: boolean }) {
  return (
    <div className={`narrator ${small ? "small" : ""}`}>
      <span className="narrator-avatar" aria-hidden>
        {NARRATOR.name[0]}
      </span>
      <div className="narrator-bubble">
        <strong>
          {NARRATOR.name}, {NARRATOR.role[lang]}
        </strong>
        <span>{text}</span>
      </div>
    </div>
  );
}

/** The running mission, above the story: goal, hint on request, success. */
export function MissionBanner(props: {
  mission: Mission;
  solved: boolean;
  lang: Language;
  typeLabel: (typeId: string) => string;
  hasNext: boolean;
  onNext: () => void;
  onMap: () => void;
  onClose: () => void;
}) {
  const { mission, solved, lang } = props;
  const t = TEXTS[lang];
  const [hint, setHint] = useState(false);
  const color = REGIONS.find((r) => r.missions.includes(mission.id))?.color ?? "#0a84ff";
  return (
    <section
      className={`mission-banner ${solved ? "solved" : ""}`}
      style={{ "--region": color } as React.CSSProperties}
    >
      <div className="mission-banner-head">
        <span className="mission-banner-icon">
          {solved ? <Sparkles size={18} /> : <MapIcon size={18} />}
        </span>
        <strong>{solved ? t.solved : mission.title[lang]}</strong>
        <button
          className="icon-button small"
          onClick={props.onClose}
          title={t.close}
          aria-label={t.close}
        >
          <X size={14} />
        </button>
      </div>
      {solved ? (
        <>
          <Narrator lang={lang} text={mission.done[lang]} small />
          <div className="mission-banner-actions">
            {props.hasNext && (
              <button className="button primary" onClick={props.onNext}>
                <Play size={15} /> {t.next}
              </button>
            )}
            <button className="button" onClick={props.onMap}>
              <MapIcon size={15} /> {t.map}
            </button>
          </div>
        </>
      ) : (
        <>
          <p className="mission-banner-goal">
            <strong>{t.goal}:</strong> {missionText(mission.goal[lang], props.typeLabel, lang)}
          </p>
          {hint ? (
            <p className="mission-hint">
              <Lightbulb size={14} /> {missionText(mission.hint[lang], props.typeLabel, lang)}
            </p>
          ) : (
            <button className="text-button" onClick={() => setHint(true)}>
              <Lightbulb size={14} /> {t.hint}
            </button>
          )}
        </>
      )}
    </section>
  );
}
