// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Lukas Stöckli
//
// Icons for tools and groups. They come from Lucide (ISC license, free line
// icons, see THIRD_PARTY_NOTICES.md), so the editor looks the same on every
// system and does not depend on emoji fonts.
//
// A node is shown as a white line icon on a rounded square in the colour of
// its group (like the app icons in system settings):  [■] Select Elements
import {
  Calculator,
  BoxSelect,
  Layers2,
  ArrowDownWideNarrow,
  Replace,
  TableCellsMerge,
  Tags,
  FilePen,
  TableProperties,
  MousePointerClick,
  PaintBucket,
  Palette,
  Expand,
  Ampersand,
  Ban,
  Split,
  ListChecks,
  Axis3d,
  RotateCw,
  TriangleRight,
  ArrowUpFromLine,
  CircleDot,
  Locate,
  ArrowUpDown,
  Blocks,
  BookOpen,
  Bookmark,
  Box,
  Braces,
  BrickWall,
  Building2,
  Code,
  Columns3,
  Combine,
  Diff,
  Dna,
  FileInput,
  FileOutput,
  FilePlus,
  FileSearch,
  FileSpreadsheet,
  FolderOpen,
  FolderTree,
  Hammer,
  Hash,
  Info,
  Layers,
  Link,
  List,
  ListFilter,
  ListOrdered,
  ListTree,
  Merge,
  MoveUpRight,
  GitBranch,
  Move,
  Move3d,
  Package,
  Paperclip,
  PenLine,
  Pencil,
  Puzzle,
  RefreshCw,
  Ruler,
  RulerDimensionLine,
  Save,
  Scale,
  ScanSearch,
  ScissorsLineDashed,
  Shapes,
  ShieldCheck,
  Sigma,
  SlidersHorizontal,
  SquarePen,
  StickyNote,
  Table,
  Table2,
  Tag,
  TextCursorInput,
  ToggleLeft,
  Trash2,
  Type,
  Ungroup,
  Wrench,
  Zap,
  type LucideIcon,
} from "lucide-react";
import type { NodeSpec } from "./types";

/** Icon of each hand-written node. Others use the icon of their group. */
const NODE_ICONS: Record<string, LucideIcon> = {
  "ifc.load": FolderOpen,
  "ifc.new": FilePlus,
  "ifc.save": Save,
  "ifc.select": ScanSearch,
  "ifc.filter": ListFilter,
  "ifc.by_global_id": MousePointerClick,
  "ifc.element_info": Info,
  "ifc.global_ids": Hash,
  "ifc.get_property": Tag,
  "ifc.get_psets": FolderTree,
  "ifc.set_property": PenLine,
  "ifc.set_psets": Layers,
  "ifc.quantities": RulerDimensionLine,
  "ifc.base_quantities": Calculator,
  "ifc.get_attribute": Type,
  "ifc.set_attribute": Pencil,
  "ifc.create_project": Building2,
  "ifc.storeys": Layers,
  "ifc.zones_from_spaces": BoxSelect,
  "ifc.split_layers": Layers2,
  "ifc.name_storeys": Tags,
  "ifc.sort_into_storeys": ArrowDownWideNarrow,
  "ifc.change_class": Replace,
  "ifc.classify_table": TableCellsMerge,
  "ifc.contents": Package,
  "ifc.assign_container": ArrowUpDown,
  "ifc.create_type": Dna,
  "ifc.assign_type": Bookmark,
  "ifc.assign_material": Blocks,
  "ifc.add_classification": ListOrdered,
  "ifc.get_classification": FileSearch,
  "ifc.create_element": BrickWall,
  "ifc.deconstruct": Puzzle,
  "ifc.remove_elements": Trash2,
  "patch.move_rotate": Move3d,
  "patch.merge": Merge,
  "patch.extract": ScissorsLineDashed,
  "patch.convert_unit": Ruler,
  "patch.new_global_ids": RefreshCw,
  "patch.change_schema": FileOutput,
  "check.clash": Zap,
  "geom.from_element": Box,
  "geom.box": Box,
  "geom.boolean": Combine,
  "geom.move": Move,
  "geom.info": Ruler,
  "data.read_table": FileSpreadsheet,
  "data.table": Table,
  "data.apply_rules": Scale,
  "data.read_json": Braces,
  "data.list_files": FolderTree,
  "data.column": Columns3,
  "data.elements_to_table": Table2,
  "data.match_table": Link,
  "data.table_to_model": TableProperties,
  "data.update_excel": FilePen,
  "data.write_table": FileOutput,
  "data.write_json": Braces,
  "data.link_document": Paperclip,
  "params.number": SlidersHorizontal,
  "params.text": TextCursorInput,
  "params.boolean": ToggleLeft,
  "params.panel": StickyNote,
  "math.operation": Sigma,
  "math.compare": Diff,
  "list.length": Hash,
  "list.item": ListOrdered,
  "list.flatten": Ungroup,
  "list.graft": ListTree,
  "list.filter": ListFilter,
  "script.python": Code,
  "logic.if": Split,
  "logic.and": Ampersand,
  "logic.or": GitBranch,
  "logic.not": Ban,
  "logic.all_any": ListChecks,
  "data.map_values": Table2,
  "view.color": PaintBucket,
  "view.color_by": Palette,
  "vec.vector": MoveUpRight,
  "vec.deconstruct": Axis3d,
  "vec.math": Sigma,
  "vec.dot": CircleDot,
  "vec.scale": Expand,
  "vec.unit": MoveUpRight,
  "vec.angle": TriangleRight,
  "vec.rotate": RotateCw,
  "vec.distance": Ruler,
  "vec.normals": ArrowUpFromLine,
  "vec.element_axes": Locate,
};

/** Icons of the groups in the library (see library.ts). */
export const GROUP_ICONS: Record<string, LucideIcon> = {
  model: Building2,
  find: ScanSearch,
  build: Hammer,
  props: Tag,
  check: ShieldCheck,
  geometry: Shapes,
  vector: MoveUpRight,
  view: Palette,
  logic: GitBranch,
  data: FileSpreadsheet,
  params: SlidersHorizontal,
  math: Sigma,
  lists: List,
  script: Code,
  ifcopenshell: Blocks,
};

/** Generated nodes: "edit" (ifcopenshell.api), "read" (util) or a patch recipe. */
function advancedIcon(spec: NodeSpec): LucideIcon {
  if (spec.category.startsWith("IfcOpenShell patch")) return Wrench;
  if (spec.category.startsWith("IfcOpenShell api")) return SquarePen;
  return BookOpen;
}

export function nodeIcon(spec: NodeSpec, groupId: string): LucideIcon {
  if (spec.category.startsWith("IfcOpenShell")) return advancedIcon(spec);
  return NODE_ICONS[spec.type_id] ?? GROUP_ICONS[groupId] ?? FileInput;
}

/** A line icon on a rounded square in the given colour. */
export function IconTile({
  icon: Icon,
  color,
  size = 22,
}: {
  icon: LucideIcon;
  color: string;
  size?: number;
}) {
  return (
    <span
      className="icon-tile"
      style={{ background: color, width: size, height: size, borderRadius: size * 0.28 }}
      aria-hidden
    >
      <Icon size={size * 0.62} strokeWidth={2.2} color="white" />
    </span>
  );
}
