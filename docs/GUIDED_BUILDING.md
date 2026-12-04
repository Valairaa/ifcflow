# Guided building: from tool library to "what can I do next?"

Status: **built** on branch `feature/guided-building` (all five parts and the
learning landscape). Where things live:

| Part | Code | Data / tests |
|---|---|---|
| 1. "What next?" under a node | `components/NextSteps.tsx`, `guide.ts`, `App.tsx` (addNext) | `recipes/guide.json`, `tests/test_guide.py` |
| 1b. "What comes before?" left of a node, and next steps for all ~770 nodes | `src/ifcwizard/related.py` (at build time -> `wheels/related.json`), `guide.ts` (beforeSteps), `App.tsx` (addBefore) | `tests/test_related.py` |
| 2. Steps as sentences | `guide.ts` (sentence), `words.ts` | `recipes/guide.json`, `src/ifcwizard/words.json` |
| 3. Story view (pane "Story", preset "Story + 3D", default for new users) | `components/StoryView.tsx` | |
| 4. Missions + learning landscape | `components/Landscape.tsx`, `missions.ts` | `recipes/missions.json`, `tests/test_missions.py` |
| 5. AI as copilot | the wizard ("Let the wizard do it" in the story) | |

Everyday words ("Decken", "doors", "fenêtres") work in Select Elements
(`src/ifcwizard/words.py`). In professional mode "What next?" and "What comes
before?" start folded; the story lists only inputs a step can't run without.

**Curated and computed.** guide.json curates the next steps of the core
nodes, and can preset the new node's inputs from the current one
(`"values": {"fields": ["{pset}.{property}"]}`: a table after Set Property
lists that property). For every other node `related.py` finds the fitting
nodes from what the ports carry: the same noun (`context` <- `add_context`,
`representation` <- `add_wall_representation`) or IFC class from
IfcOpenShell's docstrings; ties go to the same IfcOpenShell module, the core
nodes, then nodes that need few inputs themselves. Curated steps come first.
For an input that already has a wire, "What comes before?" offers the steps
that fit in between (`between.ts`): next steps of the wire's source that give
the same kind of thing, e.g. Filter Elements between Find Walls and Set
Property; a click inserts it into the wire.

**Results follow the step.** A step after another one shows what that one
did: Base Quantities has a `table` output with the quantities and units,
Elements to Table / Color by read the same names as Filter (incl.
`Klassifikation.eBKP-H`), and the toolbar names the step a long run is busy
with ("Berechne «IFC laden»…").

## The problem

IFC Wizard has ~770 nodes. The library on the left is complete, but it is
organised like the software (Model, Find, Build, Properties, ...), not like the
user's task. A planner without programming experience has to know *which* tool
comes next. Three things make that hard today:

1. **Recall instead of recognition.** The user must remember or search the
   next tool; nothing on screen says what the step they just placed can lead to.
2. **Too many equal-looking choices.** Simple mode cuts the list, but every
   tool still looks equally relevant at every moment.
3. **Wires are an abstraction.** "Output `elements` into input `elements`" is
   programming vocabulary. Laypeople think in sentences: *take the model, find
   the external walls, set the fire rating, export to Excel*.

What already helps: the wizard (goal first, a few questions, nodes are built),
"drag a wire into empty space: only fitting tools", the start-screen examples,
and the optional AI. The proposal builds on these.

## What research and other tools say

| Finding | Source | Consequence for IFC Wizard |
|---|---|---|
| Novices learn faster from **worked examples** than from solving from scratch; guidance should be **faded** step by step; the benefit disappears for experts (expertise reversal). | Sweller & Cooper 1985; Renkl & Atkinson 2003; [overview](https://en.wikipedia.org/wiki/Worked-example_effect), [review](https://link.springer.com/doi/10.1007/s10648-010-9134-7) | Start from complete, running recipes the user changes; later offer "fill the gap" steps; keep the full node editor for experts. |
| **Progressive disclosure**: rarely used features on a second layer make software easier to learn; the risk is that hidden things are not found. | Nielsen; [LogRocket](https://blog.logrocket.com/ux-design/progressive-disclosure-ux-types-use-cases), [Shopify](https://www.shopify.com/partners/blog/progressive-disclosure) | Show 4-6 fitting next steps; "more ..." always opens the full search. |
| **Choice overload** is real only in some contexts (average effect near zero), it matters most when people have **no prior preference** - exactly the novice. | [Scheibehenne et al. 2010](https://abcwest.cogs.indiana.edu/pmwiki/pdf/scheibehenne.options.2010.pdf), Chernev et al. 2015 | Short, ranked suggestions for beginners; experts can still see everything. |
| **Trigger-action rules in sentence form** (IFTTT): people without experience learn multi-step rules quickly; the if-then metaphor can mislead when event vs. state differs. | [Ur et al. CHI 2014](https://typeset.io/pdf/practical-trigger-action-programming-in-the-smart-home-3k8docpusg.pdf), [Huang & Cakmak 2015](https://hcrlab.cs.washington.edu/assets/pdfs/2015/huang2015ubicomp.pdf) | Each step reads as a sentence with fill-in fields ("Find **walls** where **IsExternal = yes**"). |
| **Block-based** interfaces can lead end users to more success than data-flow (wires), which adds visual clutter. | [Ritschel et al. 2025](https://www.cs.ubc.ca/~rtholmes/papers/iwc_2025_ritschel.pdf) | Default view for laypeople: a list of steps, not a canvas with wires. |
| **Next-step suggestions** in workflow builders: Zapier's canvas suggests the next step from the existing ones; Zapier's editor is linear, Make/n8n are canvases. | [Zapier help](https://help.zapier.com/hc/en-us/articles/33907909469325-Your-canvas-can-now-suggest-steps-for-your-process), [comparison](https://clickup.com/blog/zapier-vs-n8n) | "What can you do now?" after every step; linear by default, canvas for branching. |
| **Players for non-experts**: Dynamo Player and Grasshopper Player run a prepared graph with a few inputs, no node knowledge needed. | [Dynamo Player](https://www.autodesk.com/blogs/aec/2017/04/12/dynamo-player-runs-scripts-in-revit/), [Grasshopper Player](https://rhino3d.com/features/grasshopper/player) | A recipe can be "played" (inputs only) or opened as steps. |
| **Natural language + direct manipulation together** beats either alone; generated workflows must stay editable; risk of over-reliance on AI output. | [arXiv 2608.26359](https://arxiv.org/pdf/2608.26359), [ChainBuddy](https://arxiv.org/html/2409.13588v2), [Alloy](https://arxiv.org/html/2510.10049v1) | AI only proposes steps the user sees and edits; never a hidden black box. Works offline without it. |
| Games teach in **short, situated tutorials** at the moment they matter, with persistent visual cues and the option to replay. Competence and autonomy drive motivation (self-determination theory); challenge-skill balance is plausible but weaker evidence than assumed. | [Apple: onboarding for games](https://developer.apple.com/app-store/onboarding-for-games/), [Roblox](https://create.roblox.com/docs/production/game-design/onboarding-techniques), [SDT in games](https://selfdeterminationtheory.org/wp-content/uploads/2024/06/2024_MollerKornfieldLu_CompDigitalGame.pdf), [Klarkowski et al. CHI 2016](https://www.cs.mcgill.ca/~jeromew/data/COMP766/CHI2016/p5583-klarkowski.pdf) | Missions instead of a manual; every step gives visible success (count, highlight in 3D); no dead ends (undo, plain-language errors with a fix button). |

## Options

| | A. Nodes + suggestions | B. **Story (steps) + nodes** | C. Chat only |
|---|---|---|---|
| Idea | Keep the canvas; after placing a node a "what now?" bar shows fitting next tools | A list of sentence steps is the default; the same graph is the node view for experts | Describe the task, the AI builds and runs it |
| Laypeople | better | **best**: no wires, always one obvious next action | easy start, hard to check and correct |
| Experts | unchanged | unchanged (node view) | worse |
| Robust / offline | yes | yes (same engine and graph) | needs an API key and network; results vary |
| Effort | small | medium | medium, but quality depends on the model |

**Recommendation: B, built in steps, with A as its first part and C as an
optional helper.** The graph stays the single source of truth (robust, the
same engine, tests stay valid); only the way of building it changes.

## The proposed experience

```
┌ Mission: Fire ratings on external walls ───────────── 2 of 4 ✓ ┐
│ ① Take the model         [ ZEGA.ifc ▾ ]                ✓ 1 model │
│ ② Find                   [ walls ▾ ] where [ external ▾ ]        │
│                                                ✓ 2 328 walls ◉3D │
│ ③ Set property           [ FireRating ▾ ] = [ EI60     ]        │
│ ④ ...                                                            │
│                                                                  │
│   What can you do with these 2 328 walls?                        │
│   [ Set a property ]  [ Colour by a property ]  [ Quantities ]   │
│   [ Export as Excel ] [ Check clashes ]         more ... (⌘K)    │
└──────────────────────────────────────────────── ⇄ node view ─────┘
```

1. **Goal first** (exists: the wizard). Cards + free text; a mission is a
   recipe opened as steps instead of being run invisibly.
2. **Steps as sentences.** Each node gets a sentence template with fill-in
   fields (from its inputs) and a plain verb. Results show right under the
   step: a count, a small table, the elements lit up in 3D.
3. **"What can you do now?"** after every step: 4-6 suggestions, ranked by
   (a) a curated next-step map per node, (b) the output's type (only steps that
   fit), (c) the data (walls present -> wall properties first). "more ..." =
   the existing search. This is the same mechanism in the node view (option A).
4. **Missions** = recipes as worked examples: open, run, change one value.
   Later "fill in the gap" missions where one step is left open (fading).
5. **Always safe:** undo, every step can be switched off, errors in plain
   words with a fix button (exists: missing input -> suggested node).
6. **AI as copilot (optional):** "Build it for me" proposes the steps; the
   user sees and edits them before anything runs (exists in the wizard).
7. **Node view** for experts and branching graphs; switching is lossless.
   A graph with branches shows in the story as nested steps; only very
   complex graphs stay node-only.

## Build plan (each part usable on its own)

1. **Next-step map + suggestion bar in the node view.** Data: per node type a
   short list of recommended next nodes and a verb ("Find", "Check", "Change",
   "Export"), in one JSON file next to `recipes/recipes.json`, checked by a test
   (every listed node exists and its first input accepts the output). UI: after
   placing or selecting a node, a bar under it with 4-6 buttons; a click adds
   the node to the right and wires it. Small, low risk, answers "what can I do
   after this?" directly.
2. **Sentence templates** per node (i18n DE/EN/FR) with fill-in fields.
3. **Story view**: the graph as a list of steps, live results per step,
   suggestions at the end; toggle to the node view.
4. **Missions**: the 8 recipes as step stories with progress; first "gap" missions.
5. **AI copilot** writes steps into the story (reuses the wizard's AI part).

## How to know it works

Five planners without programming experience, think aloud, three tasks on the
sample building (e.g. "mark the external walls EI60 and export them"). Measure:
time to the first result, tasks solved without help, where they hesitate, and
the System Usability Scale. Repeat after each build step.
