// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// The 3D view, written directly against three.js (MIT). React only creates
// it once and passes new data (see components/Viewer3D.tsx).
//
// Performance:
//   * each model is ONE mesh (one draw call) with a table triangle -> element
//   * highlighting reuses the model's vertex buffers, only a new index list
//   * it only draws when something changed (camera moved, new data), so an
//     idle view costs no CPU / battery
// Robustness:
//   * models the view already has are not sent again (see web.scene "known")
//   * a lost WebGL context is reported instead of a black area
//
// Coordinates: metres, Z up (like IFC).
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import type { Camera } from "../layout";
import type { SceneData, SceneElement, SceneModel } from "../types";

export type ViewName = "top" | "front" | "side" | "iso";

export interface Picked {
  model: string;
  element: SceneElement;
}

interface ModelEntry {
  version: string;
  geometry: THREE.BufferGeometry;
  mesh: THREE.Mesh;
  edges: THREE.LineSegments | null;
  triangleElement: Uint32Array;
  elements: SceneElement[];
  idToIndex: Map<number, number>;
  /** The model's own colours (shared, never changed) and the element of each vertex. */
  originalColors: Float32Array;
  vertexElement: Int32Array;
}

/** Colours from the colour nodes: model key -> element id -> "#rrggbb". */
export type ColorMap = Map<string, Map<number, string>>;
const NEUTRAL = "#d1d1d6"; // elements without a colour while a colouring is shown

const EDGE_LIMIT = 400_000; // triangles; above this no edge lines (too slow to build)
const VIEW_DIRECTIONS: Record<ViewName, THREE.Vector3> = {
  top: new THREE.Vector3(0, -0.0001, 1),
  front: new THREE.Vector3(0, -1, 0.0001),
  side: new THREE.Vector3(1, 0, 0.0001),
  iso: new THREE.Vector3(1, -1.25, 0.95),
};

const floats = (bytes: Uint8Array) =>
  new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4);
const uints = (bytes: Uint8Array) =>
  new Uint32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4);

export class SceneView {
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  // "persp" turns freely; top / front / side are parallel views like plans (Rhino).
  private perspective = new THREE.PerspectiveCamera(45, 1, 0.05, 20000);
  private parallel = new THREE.OrthographicCamera(-10, 10, 10, -10, 0.01, 100000);
  private camera: THREE.PerspectiveCamera | THREE.OrthographicCamera = this.perspective;
  private mode: Camera = "persp";
  private parallelHeight = 20; // metres visible from top to bottom (zoom 1)
  private controls: OrbitControls;
  private headlight = new THREE.DirectionalLight(0xffffff, 2.2);
  private models = new Map<string, ModelEntry>();
  private previews = new THREE.Group();
  private highlight = new THREE.Group();
  private grid: THREE.GridHelper | null = null;
  private frame = 0;
  private observer: ResizeObserver;
  private dark = false;
  private xray = false;
  private showEdges = true;
  private highlighted: Map<string, Set<number>> = new Map();
  private highlightedNodes = new Set<string>();
  private picked: Picked[] = [];
  private fittedOnce = false;

  private materials = {
    solid: new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.9,
      metalness: 0,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: 1,
      polygonOffsetUnits: 1,
    }),
    glass: new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.2,
      metalness: 0,
      transparent: true,
      opacity: 0.35,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
    edges: new THREE.LineBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.22 }),
    preview: new THREE.MeshStandardMaterial({
      color: 0x00c7be,
      transparent: true,
      opacity: 0.4,
      side: THREE.DoubleSide,
      depthWrite: false,
    }),
    selected: new THREE.MeshStandardMaterial({
      color: 0x5aa9ff,
      emissive: 0x062a5c,
      roughness: 0.55,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
    }),
    picked: new THREE.MeshStandardMaterial({
      color: 0xffb340,
      emissive: 0x4a2400,
      roughness: 0.6,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    }),
  };

  constructor(
    private container: HTMLElement,
    private onContextLost: () => void,
  ) {
    this.renderer = new THREE.WebGLRenderer({
      antialias: true,
      powerPreference: "high-performance",
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.localClippingEnabled = true; // section plane
    container.appendChild(this.renderer.domElement);
    this.renderer.domElement.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      this.onContextLost();
    });

    for (const camera of [this.perspective, this.parallel]) {
      camera.up.set(0, 0, 1);
      camera.position.set(20, -25, 18);
      this.scene.add(camera);
    }
    this.controls = this.makeControls();

    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8a90, 1.4));
    this.camera.add(this.headlight); // light comes from the viewer: every face is readable
    this.headlight.position.set(0.3, 0.6, 1);
    this.scene.add(this.previews, this.highlight);

    this.observer = new ResizeObserver(() => this.resize());
    this.observer.observe(container);
    this.resize();
  }

  private makeControls(): OrbitControls {
    const controls = new OrbitControls(this.camera, this.renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.12;
    controls.screenSpacePanning = true;
    controls.zoomToCursor = true;
    const flat = this.mode !== "persp";
    // Plans: no turning, the left mouse button moves the view (like Rhino's Top view).
    controls.enableRotate = !flat;
    controls.mouseButtons = {
      LEFT: flat ? THREE.MOUSE.PAN : THREE.MOUSE.ROTATE,
      MIDDLE: THREE.MOUSE.DOLLY,
      RIGHT: THREE.MOUSE.PAN,
    };
    controls.touches = {
      ONE: flat ? THREE.TOUCH.PAN : THREE.TOUCH.ROTATE,
      TWO: THREE.TOUCH.DOLLY_PAN,
    };
    controls.addEventListener("change", () => this.requestRender());
    // the user moves the camera: no more automatic fitting while a model builds up
    controls.addEventListener("start", () => (this.fittedOnce = true));
    return controls;
  }

  /** Perspective (turn freely) or a parallel view from the top, front or side. */
  setCamera(mode: Camera) {
    if (mode === this.mode && this.controls) return;
    this.mode = mode;
    const next = mode === "persp" ? this.perspective : this.parallel;
    next.add(this.headlight);
    this.camera = next;
    const target = this.controls.target.clone();
    this.controls.dispose();
    this.controls = this.makeControls();
    this.controls.target.copy(target);
    this.resize();
    this.view(mode === "persp" ? "iso" : mode);
  }

  get cameraMode(): Camera {
    return this.mode;
  }

  // --- Data -------------------------------------------------------------------------------

  /** New scene from a run. Models with a known version are kept as they are. */
  setScene(data: SceneData) {
    // Models arrive complete (the editor keeps their buffers); only new versions are built.
    for (const [key, entry] of this.models) {
      const next = data.models.find((m) => m.key === key);
      if (!next || next.version !== entry.version) this.removeModel(key);
    }
    for (const model of data.models) {
      if (!this.models.has(model.key)) this.addModel(model);
    }
    this.setPreviews(data);
    this.updateGrid();
    this.updateHighlight();
    if (!this.fittedOnce && this.models.size + this.previews.children.length > 0) {
      // a model that is still building up (parts arriving) is fitted again with each part
      this.fittedOnce = !data.models.every((m) => m.draft);
      this.view(this.mode === "persp" ? "iso" : this.mode);
    }
    this.requestRender();
  }

  /** The next scene is fitted into view, even after the user moved the camera. */
  fitNextScene() {
    this.fittedOnce = false;
  }

  /** Versions of the models the view has (sent with the next scene request). */
  knownVersions(): string[] {
    return [...this.models.values()].map((m) => m.version);
  }

  private addModel(model: SceneModel) {
    if (!model.positions || !model.indices || !model.triangle_element) return;
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(floats(model.positions), 3));
    geometry.setAttribute("normal", new THREE.BufferAttribute(floats(model.normals!), 3));
    // own copy: colourings change it, the editor's buffer stays as it is
    geometry.setAttribute("color", new THREE.BufferAttribute(floats(model.colors!).slice(), 3));
    const index = uints(model.indices);
    geometry.setIndex(new THREE.BufferAttribute(index, 1));
    const opaque = (model.transparent_from ?? index.length / 3) * 3;
    geometry.addGroup(0, opaque, 0);
    geometry.addGroup(opaque, index.length - opaque, 1);
    geometry.computeBoundingBox();
    geometry.computeBoundingSphere();

    const mesh = new THREE.Mesh(geometry, [this.materials.solid, this.materials.glass]);
    mesh.userData.model = model.key;
    this.scene.add(mesh);
    let edges: THREE.LineSegments | null = null;
    if (index.length / 3 < EDGE_LIMIT && !model.draft) {
      edges = new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 25), this.materials.edges);
      edges.visible = this.showEdges;
      this.scene.add(edges);
    }
    const elements = model.elements ?? [];
    const triangleElement = uints(model.triangle_element);
    const vertexElement = new Int32Array(model.positions.byteLength / 12).fill(-1);
    for (let t = 0; t < triangleElement.length; t++) {
      for (let k = 0; k < 3; k++) vertexElement[index[t * 3 + k]] = triangleElement[t];
    }
    const entry: ModelEntry = {
      version: model.version,
      geometry,
      mesh,
      edges,
      triangleElement,
      elements,
      idToIndex: new Map(elements.map((e, i) => [e.id, i])),
      originalColors: floats(model.colors!),
      vertexElement,
    };
    this.models.set(model.key, entry);
    this.paint(model.key, entry);
  }

  // --- Colourings (Color / Color by Property nodes) ---------------------------------------

  private coloring: ColorMap = new Map();

  /** Show colours from the colour nodes; an empty map shows the model's own colours. */
  setColoring(coloring: ColorMap) {
    this.coloring = coloring;
    for (const [key, entry] of this.models) this.paint(key, entry);
    this.requestRender();
  }

  private paint(key: string, entry: ModelEntry) {
    const attribute = entry.geometry.getAttribute("color") as THREE.BufferAttribute;
    const target = attribute.array as Float32Array;
    const active = [...this.coloring.values()].some((m) => m.size > 0);
    if (!active) {
      target.set(entry.originalColors);
    } else {
      // one colour per element (r, g, b); elements without one: neutral grey
      const neutral = new THREE.Color(NEUTRAL);
      const perElement = new Float32Array(entry.elements.length * 3);
      for (let i = 0; i < entry.elements.length; i++)
        perElement.set([neutral.r, neutral.g, neutral.b], i * 3);
      const color = new THREE.Color();
      for (const [id, hex] of this.coloring.get(key) ?? []) {
        const index = entry.idToIndex.get(id);
        if (index === undefined) continue;
        color.setStyle(hex);
        perElement.set([color.r, color.g, color.b], index * 3);
      }
      for (let v = 0; v < entry.vertexElement.length; v++) {
        const owner = entry.vertexElement[v];
        if (owner < 0) continue;
        target[v * 3] = perElement[owner * 3];
        target[v * 3 + 1] = perElement[owner * 3 + 1];
        target[v * 3 + 2] = perElement[owner * 3 + 2];
      }
    }
    attribute.needsUpdate = true;
  }

  private removeModel(key: string) {
    const entry = this.models.get(key);
    if (!entry) return;
    this.scene.remove(entry.mesh);
    entry.geometry.dispose();
    if (entry.edges) {
      this.scene.remove(entry.edges);
      entry.edges.geometry.dispose();
    }
    this.models.delete(key);
  }

  private setPreviews(data: SceneData) {
    for (const child of [...this.previews.children]) {
      this.previews.remove(child);
      if (child instanceof THREE.Mesh || child instanceof THREE.LineSegments)
        child.geometry.dispose();
    }
    for (const preview of data.previews) {
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute("position", new THREE.BufferAttribute(floats(preview.positions), 3));
      geometry.setIndex(new THREE.BufferAttribute(uints(preview.indices), 1));
      geometry.computeVertexNormals();
      // a shape coloured by the Color node gets its own, nearly solid colour
      const material = preview.color
        ? new THREE.MeshStandardMaterial({
            color: preview.color,
            transparent: true,
            opacity: 0.85,
            side: THREE.DoubleSide,
          })
        : this.materials.preview;
      const mesh = new THREE.Mesh(geometry, material);
      mesh.userData.node = preview.node;
      mesh.userData.material = material;
      this.previews.add(mesh);
      const lines = new THREE.LineSegments(
        new THREE.EdgesGeometry(geometry, 25),
        new THREE.LineBasicMaterial({ color: preview.color ?? 0x00a19a }),
      );
      lines.userData.node = preview.node;
      this.previews.add(lines);
    }
  }

  // --- Highlight and picking ---------------------------------------------------------------

  /** Elements of the selected nodes (by model key) and their shapes (by node id). */
  setHighlight(elements: Map<string, Set<number>>, nodes: Set<string>) {
    this.highlighted = elements;
    this.highlightedNodes = nodes;
    this.updateHighlight();
  }

  private focused: Map<string, Set<number>> = new Map();

  /** Show elements in orange and zoom to them (e.g. a row of the clash list). */
  setFocus(elements: Map<string, Set<number>>, zoom = true) {
    this.focused = elements;
    this.updateHighlight();
    if (zoom && [...elements.values()].some((ids) => ids.size > 0)) this.fit(true);
  }

  /** How many of these elements the view shows (have a shape in a model). */
  countVisible(elements: Map<string, Set<number>>): number {
    let count = 0;
    for (const [key, ids] of elements) {
      const entry = this.models.get(key);
      if (entry) for (const id of ids) if (entry.idToIndex.has(id)) count++;
    }
    return count;
  }

  /** Element ids by GlobalId (to find the elements of a table row). */
  findGlobalIds(globalIds: string[]): Map<string, Set<number>> {
    const wanted = new Set(globalIds);
    const found = new Map<string, Set<number>>();
    for (const [key, entry] of this.models)
      for (const element of entry.elements)
        if (element.global_id && wanted.has(element.global_id)) {
          if (!found.has(key)) found.set(key, new Set());
          found.get(key)!.add(element.id);
        }
    return found;
  }

  setPicked(picked: Picked[]) {
    this.picked = picked;
    this.updateHighlight();
  }

  private updateHighlight() {
    for (const child of [...this.highlight.children]) {
      this.highlight.remove(child);
      if (child instanceof THREE.Mesh) child.geometry.dispose();
    }
    let any = false;
    for (const [key, entry] of this.models) {
      const ids = this.highlighted.get(key);
      if (ids?.size) any = this.addSubset(entry, ids, this.materials.selected) || any;
      const orange = new Set(this.focused.get(key) ?? []);
      for (const p of this.picked) if (p.model === key) orange.add(p.element.id);
      if (orange.size) this.addSubset(entry, orange, this.materials.picked);
    }
    for (const child of this.previews.children) {
      const selected = this.highlightedNodes.has(child.userData.node);
      if (child instanceof THREE.Mesh)
        child.material = selected ? this.materials.selected : child.userData.material;
      any = any || selected;
    }
    // Something selected (or x-ray on): the rest of the model becomes see-through.
    const ghost = this.xray || any;
    this.materials.solid.transparent = ghost;
    this.materials.solid.opacity = ghost ? 0.14 : 1;
    this.materials.solid.depthWrite = !ghost;
    this.materials.solid.needsUpdate = true;
    this.materials.edges.opacity = ghost ? 0.1 : this.dark ? 0.35 : 0.22;
    this.requestRender();
  }

  /** A mesh with only the triangles of the given elements (shares the vertex buffers). */
  private addSubset(entry: ModelEntry, ids: Set<number>, material: THREE.Material): boolean {
    const wanted = new Uint8Array(entry.elements.length);
    for (const id of ids) {
      const index = entry.idToIndex.get(id);
      if (index !== undefined) wanted[index] = 1;
    }
    const source = entry.geometry.index!.array as Uint32Array;
    const picked: number[] = [];
    for (let t = 0; t < entry.triangleElement.length; t++) {
      if (wanted[entry.triangleElement[t]])
        picked.push(source[t * 3], source[t * 3 + 1], source[t * 3 + 2]);
    }
    if (picked.length === 0) return false;
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", entry.geometry.getAttribute("position"));
    geometry.setAttribute("normal", entry.geometry.getAttribute("normal"));
    geometry.setIndex(new THREE.BufferAttribute(new Uint32Array(picked), 1));
    const mesh = new THREE.Mesh(geometry, material);
    mesh.renderOrder = 2;
    this.highlight.add(mesh);
    return true;
  }

  /** The element under a screen point (client coordinates), or null. */
  /** What is under a screen point (the part cut away by the section plane does not count). */
  private hitAt(clientX: number, clientY: number, withShapes = false): THREE.Intersection | null {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const pointer = new THREE.Vector2(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1,
    );
    const ray = new THREE.Raycaster();
    ray.setFromCamera(pointer, this.camera);
    const targets: THREE.Object3D[] = [...this.models.values()].map((m) => m.mesh);
    if (withShapes && this.previews.visible)
      targets.push(...this.previews.children.filter((c) => c instanceof THREE.Mesh));
    const hits = ray.intersectObjects(targets, false);
    return hits.find((h) => !this.sectionOn || this.section.distanceToPoint(h.point) >= 0) ?? null;
  }

  /**
   * A point on a surface for measuring. Clicks near a corner snap to it
   * (12 pixels), so lengths between corners are exact.
   */
  measurePoint(clientX: number, clientY: number): THREE.Vector3 | null {
    const hit = this.hitAt(clientX, clientY, true);
    if (!hit || !hit.face) return hit?.point.clone() ?? null;
    const mesh = hit.object as THREE.Mesh;
    const position = mesh.geometry.getAttribute("position");
    const rect = this.renderer.domElement.getBoundingClientRect();
    const toScreen = (p: THREE.Vector3) => {
      const v = p.clone().project(this.camera);
      return new THREE.Vector2(((v.x + 1) / 2) * rect.width, ((1 - v.y) / 2) * rect.height);
    };
    const clicked = toScreen(hit.point);
    let best: THREE.Vector3 | null = null;
    let bestDistance = 12;
    for (const index of [hit.face.a, hit.face.b, hit.face.c]) {
      const corner = new THREE.Vector3().fromBufferAttribute(position, index);
      mesh.localToWorld(corner);
      const distance = toScreen(corner).distanceTo(clicked);
      if (distance < bestDistance) {
        bestDistance = distance;
        best = corner;
      }
    }
    return best ?? hit.point.clone();
  }

  private measure = new THREE.Group();

  /** Draw a measurement: dots at the points and a line between them. */
  setMeasure(points: THREE.Vector3[]) {
    for (const child of [...this.measure.children]) {
      this.measure.remove(child);
      if (child instanceof THREE.Points || child instanceof THREE.Line) {
        child.geometry.dispose();
        (child.material as THREE.Material).dispose();
      }
    }
    if (!this.measure.parent) this.scene.add(this.measure);
    if (points.length) {
      const geometry = new THREE.BufferGeometry().setFromPoints(points);
      const dots = new THREE.Points(
        geometry,
        new THREE.PointsMaterial({
          color: 0xff9500,
          size: 10,
          sizeAttenuation: false,
          depthTest: false,
        }),
      );
      dots.renderOrder = 10;
      this.measure.add(dots);
      if (points.length > 1) {
        const line = new THREE.Line(
          geometry.clone(),
          new THREE.LineBasicMaterial({ color: 0xff9500, depthTest: false }),
        );
        line.renderOrder = 10;
        this.measure.add(line);
      }
    }
    this.requestRender();
  }

  pick(clientX: number, clientY: number): Picked | null {
    const hit = this.hitAt(clientX, clientY);
    if (!hit || hit.faceIndex == null) return null;
    const key = hit.object.userData.model as string;
    const entry = this.models.get(key)!;
    return { model: key, element: entry.elements[entry.triangleElement[hit.faceIndex]] };
  }

  // --- Camera --------------------------------------------------------------------------------

  private bounds(onlyPicked = false): THREE.Box3 {
    const box = new THREE.Box3();
    if (onlyPicked) {
      // the picked / focused elements (orange), if there are any
      for (const child of this.highlight.children)
        if (child instanceof THREE.Mesh && child.material === this.materials.picked)
          box.union(indexedBounds(child.geometry));
      if (!box.isEmpty()) return box;
    }
    for (const entry of this.models.values()) box.union(entry.geometry.boundingBox!);
    for (const child of this.previews.children) box.expandByObject(child);
    return box;
  }

  /** Look at everything (or the picked element) from a standard direction. */
  view(name: ViewName = "iso", onlyPicked = false) {
    const box = this.bounds(onlyPicked);
    if (box.isEmpty()) return;
    const sphere = box.getBoundingSphere(new THREE.Sphere());
    const radius = Math.max(sphere.radius, 0.5);
    const direction = VIEW_DIRECTIONS[name].clone().normalize();
    const camera = this.camera;
    let distance: number;
    if (camera instanceof THREE.PerspectiveCamera) {
      // Use the narrower of the two angles, so it also fits in a slim view.
      const vertical = THREE.MathUtils.degToRad(camera.fov / 2);
      const horizontal = Math.atan(Math.tan(vertical) * camera.aspect);
      distance = (radius / Math.sin(Math.min(vertical, horizontal))) * 1.05;
      camera.near = Math.max(distance / 1000, 0.01);
      camera.far = distance * 100;
    } else {
      const aspect = this.aspect();
      this.parallelHeight = Math.max(2 * radius, (2 * radius) / aspect) * 1.08;
      camera.zoom = 1;
      distance = radius * 4;
      camera.near = 0.01;
      camera.far = distance + radius * 4;
      this.updateParallel();
    }
    const center = box.getCenter(new THREE.Vector3());
    this.controls.target.copy(center);
    camera.position.copy(center).addScaledVector(direction, distance);
    if (camera instanceof THREE.OrthographicCamera) {
      // Parallel views: fit the real outline of the box as seen from this side.
      camera.lookAt(center);
      camera.updateMatrixWorld();
      const outline = new THREE.Box3();
      for (const x of [box.min.x, box.max.x])
        for (const y of [box.min.y, box.max.y])
          for (const z of [box.min.z, box.max.z])
            outline.expandByPoint(
              new THREE.Vector3(x, y, z).applyMatrix4(camera.matrixWorldInverse),
            );
      const width = outline.max.x - outline.min.x;
      const height = outline.max.y - outline.min.y;
      this.parallelHeight = Math.max(height, width / this.aspect(), 0.5) * 1.15;
      this.updateParallel();
    }
    camera.updateProjectionMatrix();
    this.controls.update();
    this.requestRender();
  }

  /** Keep the current direction, frame everything (or the picked element). */
  fit(onlyPicked = false) {
    if (this.mode !== "persp") return this.view(this.mode, onlyPicked);
    const direction = this.camera.position.clone().sub(this.controls.target);
    VIEW_DIRECTIONS.iso.copy(direction.lengthSq() > 0 ? direction : VIEW_DIRECTIONS.iso);
    this.view("iso", onlyPicked);
    VIEW_DIRECTIONS.iso.set(1, -1.25, 0.95);
  }

  // --- Settings --------------------------------------------------------------------------------

  setTheme(dark: boolean) {
    this.dark = dark;
    this.scene.background = new THREE.Color(dark ? 0x1c1c1e : 0xf2f2f5);
    this.materials.edges.color.set(dark ? 0x000000 : 0x1d1d1f);
    this.updateGrid();
    this.updateHighlight();
  }

  setXray(on: boolean) {
    this.xray = on;
    this.updateHighlight();
  }

  // --- Vectors of the selected nodes (arrows and dots) -----------------------------------

  private vectors = new THREE.Group();

  setVectors(arrows: { from: number[]; direction: number[] }[], points: number[][]) {
    for (const child of [...this.vectors.children]) {
      this.vectors.remove(child);
      child.traverse((part) => {
        if (
          part instanceof THREE.Mesh ||
          part instanceof THREE.Line ||
          part instanceof THREE.Points
        ) {
          part.geometry.dispose();
          (part.material as THREE.Material).dispose();
        }
      });
    }
    if (!this.vectors.parent) this.scene.add(this.vectors);
    const color = 0xf9a825; // the colour of vector ports and wires
    for (const { from, direction } of arrows) {
      const d = new THREE.Vector3(...direction);
      const length = d.length();
      if (length < 1e-9) continue;
      const head = Math.min(length * 0.25, 0.35);
      const arrow = new THREE.ArrowHelper(
        d.normalize(),
        new THREE.Vector3(...from),
        length,
        color,
        head,
        head * 0.55,
      );
      arrow.traverse((part) => {
        if (part instanceof THREE.Mesh || part instanceof THREE.Line) {
          (part.material as THREE.Material).depthTest = false; // always visible
          part.renderOrder = 9;
        }
      });
      this.vectors.add(arrow);
    }
    if (points.length) {
      const geometry = new THREE.BufferGeometry().setFromPoints(
        points.map((p) => new THREE.Vector3(p[0], p[1], p[2])),
      );
      const dots = new THREE.Points(
        geometry,
        new THREE.PointsMaterial({ color, size: 8, sizeAttenuation: false, depthTest: false }),
      );
      dots.renderOrder = 9;
      this.vectors.add(dots);
    }
    this.requestRender();
  }

  // --- Section plane ------------------------------------------------------------------------

  private section = new THREE.Plane(new THREE.Vector3(0, 0, -1), 0);
  private sectionOn = false;

  /**
   * Cut the model: everything above the height (axis z, like a floor plan) or
   * beyond the position (x / y) is hidden. `share` 0..1 goes through the model.
   */
  setSection(axis: "x" | "y" | "z" | null, share = 0.5) {
    this.sectionOn = axis !== null;
    if (axis) {
      const box = this.bounds();
      if (!box.isEmpty()) {
        const index = { x: 0, y: 1, z: 2 }[axis];
        const low = box.min.getComponent(index);
        const high = box.max.getComponent(index);
        const normal = new THREE.Vector3();
        normal.setComponent(index, -1); // keep what is below / before the cut
        this.section.set(normal, low + (high - low) * share);
      }
    }
    const planes = this.sectionOn ? [this.section] : [];
    for (const material of Object.values(this.materials)) material.clippingPlanes = planes;
    for (const child of this.previews.children)
      if (child instanceof THREE.Mesh || child instanceof THREE.LineSegments)
        (child.material as THREE.Material).clippingPlanes = planes;
    this.requestRender();
  }

  setShapes(on: boolean) {
    this.previews.visible = on;
    this.requestRender();
  }

  setEdges(on: boolean) {
    this.showEdges = on;
    for (const entry of this.models.values()) if (entry.edges) entry.edges.visible = on;
    this.requestRender();
  }

  private updateGrid() {
    if (this.grid) {
      this.scene.remove(this.grid);
      this.grid.geometry.dispose();
    }
    const box = this.bounds();
    const size = box.isEmpty()
      ? 20
      : Math.max(10, Math.ceil(box.getSize(new THREE.Vector3()).length() * 1.5));
    const divisions = Math.min(200, Math.round(size));
    this.grid = new THREE.GridHelper(
      size,
      divisions,
      this.dark ? 0x48484a : 0xc7c7cc,
      this.dark ? 0x2c2c2e : 0xe5e5ea,
    );
    this.grid.rotation.x = Math.PI / 2; // three.js grids lie in XZ; IFC ground is XY
    const center = box.isEmpty() ? new THREE.Vector3() : box.getCenter(new THREE.Vector3());
    this.grid.position.set(center.x, center.y, box.isEmpty() ? 0 : box.min.z - 0.01);
    this.scene.add(this.grid);
    this.requestRender();
  }

  // --- Drawing -----------------------------------------------------------------------------------

  private resize() {
    const { clientWidth: w, clientHeight: h } = this.container;
    if (w === 0 || h === 0) return;
    this.renderer.setSize(w, h, false);
    this.perspective.aspect = w / h;
    this.perspective.updateProjectionMatrix();
    this.updateParallel();
    this.requestRender();
  }

  private aspect(): number {
    const { clientWidth: w, clientHeight: h } = this.container;
    return w > 0 && h > 0 ? w / h : 1;
  }

  private updateParallel() {
    const half = this.parallelHeight / 2;
    const aspect = this.aspect();
    Object.assign(this.parallel, {
      left: -half * aspect,
      right: half * aspect,
      top: half,
      bottom: -half,
    });
    this.parallel.updateProjectionMatrix();
  }

  /** Draw on the next frame; keeps drawing while the camera glides (damping). */
  requestRender() {
    if (this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = 0;
      const moving = this.controls.update();
      this.renderer.render(this.scene, this.camera);
      if (moving) this.requestRender();
    });
  }

  get canvas(): HTMLCanvasElement {
    return this.renderer.domElement;
  }

  dispose() {
    cancelAnimationFrame(this.frame);
    this.observer.disconnect();
    this.controls.dispose();
    for (const key of [...this.models.keys()]) this.removeModel(key);
    this.setPreviews({ models: [], previews: [] });
    this.updateHighlight();
    Object.values(this.materials).forEach((m) => m.dispose());
    this.renderer.dispose();
    this.renderer.domElement.remove();
  }
}

/** Bounding box of the triangles in the index (computeBoundingBox looks at ALL vertices). */
function indexedBounds(geometry: THREE.BufferGeometry): THREE.Box3 {
  const box = new THREE.Box3();
  const position = geometry.getAttribute("position");
  const index = geometry.index!.array;
  const point = new THREE.Vector3();
  for (let i = 0; i < index.length; i++)
    box.expandByPoint(point.fromBufferAttribute(position, index[i]));
  return box;
}
