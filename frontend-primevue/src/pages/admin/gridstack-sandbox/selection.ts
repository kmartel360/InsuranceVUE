import type { InjectionKey } from "vue";

export interface FieldStyle {
  bold: boolean;
  italic: boolean;
  /** Hex color without leading '#' (ColorPicker native format), empty = no override. */
  color: string;
  bgColor: string;
  align: "left" | "center" | "right";
  fontSize: "sm" | "base" | "lg";
}

export interface SelectionStore {
  selectedId: string | null;
  styles: Record<string, FieldStyle>;
}

export const SELECTION_KEY: InjectionKey<SelectionStore> = Symbol("gridstack-sandbox-selection");

export const DEFAULT_FIELD_STYLE: FieldStyle = {
  bold: false,
  italic: false,
  color: "",
  bgColor: "",
  align: "left",
  fontSize: "base",
};
