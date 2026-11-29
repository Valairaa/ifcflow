// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Lukas Stoeckli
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
}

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
  private camera = new THREE.PerspectiveCamera(45, 1, 0.05, 20000);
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
  private picked: Picked | null = null;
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
    container.appendChild(this.renderer.domElement);
    this.renderer.domElement.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      this.onContextLost();
    });

    this.camera.up.set(0, 0, 1);
    this.camera.position.set(20, -25, 18);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.12;
    this.controls.screenSpacePanning = true;
    this.controls.addEventListener("change", () => this.requestRender());

    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8a90, 1.4));
    this.scene.add(this.camera);
    this.camera.add(this.headlight); // light comes from the viewer: every face is readable
    this.headlight.position.set(0.3, 0.6, 1);
    this.scene.add(this.previews, this.highlight);

    this.observer = new ResizeObserver(() => this.resize());
    this.observer.observe(container);
    this.resize();
  }

  // --- Data -------------------------------------------------------------------------------

  /** New scene from a run. Models with a known version are kept as they are. */
  setScene(data: SceneData) {
    const keep = new Set(data.models.map((m) => m.key));
    for (const [key, entry] of this.models) {
      const next = data.models.find((m) => m.key === key);
      if (!keep.has(key) || (next && !next.unchanged && next.version !== entry.version))
        this.removeModel(key);
    }
    for (const model of data.models) {
      if (!model.unchanged && !this.models.has(model.key)) this.addModel(model);
    }
    this.setPreviews(data);
    this.updateGrid();
    this.updateHighlight();
    if (!this.fittedOnce && this.models.size + this.previews.children.length > 0) {
      this.fittedOnce = true;
      this.view("iso");
    }
    this.requestRender();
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
    geometry.setAttribute("color", new THREE.BufferAttribute(floats(model.colors!), 3));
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
    if (index.length / 3 < EDGE_LIMIT) {
      edges = new THREE.LineSegments(new THREE.EdgesGeometry(geometry, 25), this.materials.edges);
      edges.visible = this.showEdges;
      this.scene.add(edges);
    }
    const elements = model.elements ?? [];
    this.models.set(model.key, {
      version: model.version,
      geometry,
      mesh,
      edges,
      triangleElement: uints(model.triangle_element),
      elements,
      idToIndex: new Map(elements.map((e, i) => [e.id, i])),
    });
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
      const mesh = new THREE.Mesh(geometry, this.materials.preview);
      mesh.userData.node = preview.node;
      this.previews.add(mesh);
      const lines = new THREE.LineSegments(
        new THREE.EdgesGeometry(geometry, 25),
        new THREE.LineBasicMaterial({ color: 0x00a19a }),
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

  setPicked(picked: Picked | null) {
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
      if (this.picked?.model === key)
        this.addSubset(entry, new Set([this.picked.element.id]), this.materials.picked);
    }
    for (const child of this.previews.children) {
      const selected = this.highlightedNodes.has(child.userData.node);
      if (child instanceof THREE.Mesh)
        child.material = selected ? this.materials.selected : this.materials.preview;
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
  pick(clientX: number, clientY: number): Picked | null {
    const rect = this.renderer.domElement.getBoundingClientRect();
    const pointer = new THREE.Vector2(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1,
    );
    const ray = new THREE.Raycaster();
    ray.setFromCamera(pointer, this.camera);
    const meshes = [...this.models.values()].map((m) => m.mesh);
    const hit = ray.intersectObjects(meshes, false)[0];
    if (!hit || hit.faceIndex == null) return null;
    const key = hit.object.userData.model as string;
    const entry = this.models.get(key)!;
    return { model: key, element: entry.elements[entry.triangleElement[hit.faceIndex]] };
  }

  // --- Camera --------------------------------------------------------------------------------

  private bounds(only?: Picked | null): THREE.Box3 {
    const box = new THREE.Box3();
    if (only) {
      const sub = this.highlight.children.find(
        (c) => c instanceof THREE.Mesh && c.material === this.materials.picked,
      ) as THREE.Mesh | undefined;
      if (sub) return indexedBounds(sub.geometry);
    }
    for (const entry of this.models.values()) box.union(entry.geometry.boundingBox!);
    for (const child of this.previews.children) box.expandByObject(child);
    return box;
  }

  /** Look at everything (or the picked element) from a standard direction. */
  view(name: ViewName = "iso", onlyPicked = false) {
    const box = this.bounds(onlyPicked ? this.picked : null);
    if (box.isEmpty()) return;
    const sphere = box.getBoundingSphere(new THREE.Sphere());
    const radius = Math.max(sphere.radius, 0.5);
    // Use the narrower of the two angles, so it also fits in a slim view.
    const vertical = THREE.MathUtils.degToRad(this.camera.fov / 2);
    const horizontal = Math.atan(Math.tan(vertical) * this.camera.aspect);
    const distance = (radius / Math.sin(Math.min(vertical, horizontal))) * 1.05;
    const direction = VIEW_DIRECTIONS[name].clone().normalize();
    this.controls.target.copy(sphere.center);
    this.camera.position.copy(sphere.center).addScaledVector(direction, distance);
    this.camera.near = Math.max(distance / 1000, 0.01);
    this.camera.far = distance * 100;
    this.camera.updateProjectionMatrix();
    this.controls.update();
    this.requestRender();
  }

  /** Keep the current direction, frame everything (or the picked element). */
  fit(onlyPicked = false) {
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
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.requestRender();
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
