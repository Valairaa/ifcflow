// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Undo / redo. Call `snapshot()` BEFORE a change (add, delete, connect, move,
// edit a value). `undo()` returns the state from before that change.
import { useCallback, useRef } from "react";

const LIMIT = 100; // keep the last 100 steps

export function useHistory<T>() {
  const past = useRef<T[]>([]);
  const future = useRef<T[]>([]);

  const snapshot = useCallback((state: T) => {
    // Deleting a node fires two events (node + its wires) with the same state:
    // store it only once, so one Ctrl+Z undoes one user action.
    if (past.current[past.current.length - 1] === state) return;
    past.current.push(state);
    if (past.current.length > LIMIT) past.current.shift();
    future.current = []; // a new change makes "redo" impossible
  }, []);

  const undo = useCallback((current: T): T | undefined => {
    const previous = past.current.pop();
    if (previous !== undefined) future.current.push(current);
    return previous;
  }, []);

  const redo = useCallback((current: T): T | undefined => {
    const next = future.current.pop();
    if (next !== undefined) past.current.push(current);
    return next;
  }, []);

  return { snapshot, undo, redo };
}
