import { definePreset } from "@primeuix/themes";
import Aura from "@primeuix/themes/aura";

/**
 * InsureManager Design Language v2.0 ("The Trusted Brokerage Desk")
 *
 * Geometry:
 *   - Panels, Cards, Tags, Messages: 2px architectural radius, flat at rest
 *   - Interactive Controls (Buttons, Inputs, Selects, Dialogs, Menus): 4px radius
 *
 * Brand & Neutral Scale:
 *   - Action Slate (#6b7280 / press #4b5563): Primary CTA & interactive focus
 *   - Brokerage Navy (#152638): Structural sidebar shell & primary chart series
 *   - Semantic status (Emerald / Amber / Red): Strictly for state & data meaning
 */
export const AppTheme = definePreset(Aura, {
  primitive: {
    borderRadius: {
      none: "0",
      xs: "2px",
      sm: "2px",
      md: "4px",
      lg: "4px",
      xl: "4px",
    },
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
    content: {
      borderRadius: "{border.radius.xs}",
    },
    formField: {
      borderRadius: "{border.radius.md}",
    },
    overlay: {
      select: {
        borderRadius: "{border.radius.md}",
      },
      popover: {
        borderRadius: "{border.radius.md}",
      },
      modal: {
        borderRadius: "{border.radius.md}",
      },
    },
  },
  components: {
    card: {
      root: {
        borderRadius: "{border.radius.xs}",
        shadow: "none",
      },
    },
    button: {
      root: {
        borderRadius: "{border.radius.md}",
      },
    },
    message: {
      root: {
        borderRadius: "{border.radius.xs}",
      },
    },
    tag: {
      root: {
        borderRadius: "{border.radius.xs}",
        fontSize: "0.75rem",
        fontWeight: "600",
        padding: "0.15rem 0.45rem",
      },
      colorScheme: {
        light: {
          success: {
            background: "{emerald.50}",
            color: "{emerald.700}",
          },
          warn: {
            background: "{amber.50}",
            color: "{amber.800}",
          },
          danger: {
            background: "{red.50}",
            color: "{red.600}",
          },
          info: {
            background: "{surface.100}",
            color: "{surface.700}",
          },
        },
      },
    },
  },
});
