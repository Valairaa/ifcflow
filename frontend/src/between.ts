// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// "What comes before?" for an input that already has a wire: the steps that fit
// in between, e.g. Filter Elements between Find Walls and Set Property. Kept apart
// from guide.ts so it runs in `npm test` (only type imports).
import type { NextStep } from "./guide";
import type { PortSpec } from "./types";

const MAX_BETWEEN = 4; // per input, next to the steps for open inputs

/**
 * `afterSource`: the next steps of the wire's source that take what the wire
 * carries. Those that give the same kind of thing to `input` fit in between:
 * the wire goes into the new step (`via`), its output (`from`) into `input`.
 */
export function betweenSteps(
  afterSource: NextStep[],
  input: Pick<PortSpec, "name" | "type">,
  targetType: string,
  group: string,
): NextStep[] {
  return afterSource
    .flatMap((step) => {
      if (step.spec.type_id === targetType) return []; // the same step twice
      const fitting = step.spec.outputs.filter((o) => o.type === input.type);
      const out = fitting.find((o) => o.name === input.name) ?? fitting[0];
      return out ? [{ spec: step.spec, from: out.name, to: input.name, via: step.to, group }] : [];
    })
    .slice(0, MAX_BETWEEN);
}
