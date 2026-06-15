import { definePreset } from "@primeuix/themes";
import Aura from "@primeuix/themes/aura";

/**
 * Brand colour palette (light → dark):
 *   300 → #909EAE  main accent / light highlights
 *   400 → #7d8fa0
 *   500 → #687A8F  primary interactive (buttons, focus rings)
 *   600 → #435161  hover / pressed states
 *   900 → #152638  dark navy (sidebar background)
 */
export const AppTheme = definePreset(Aura, {
  primitive: {
    brand: {
      "50": "#f9fafb",
      "100": "#f3f4f6",
      "200": "#e5e7eb",
      "300": "#d1d5db",
      "400": "#9ca3af",
      "500": "#6b7280",
      "600": "#4b5563",
      "700": "#374151",
      "800": "#1f2937",
      "900": "#111827",
      "950": "#030712",
    },
  },
  semantic: {
    primary: {
      50: "{brand.50}",
      100: "{brand.100}",
      200: "{brand.200}",
      300: "{brand.300}",
      400: "{brand.400}",
      500: "{brand.500}",
      600: "{brand.600}",
      700: "{brand.700}",
      800: "{brand.800}",
      900: "{brand.900}",
      950: "{brand.950}",
    },
  },
});
