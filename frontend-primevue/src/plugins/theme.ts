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
 *   - Primary Ink Navy (#1B2430 / hover #2C3747 / press #111720): Primary CTA & interactive focus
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
      "50": "#f2f4f7",
      "100": "#e2e7ee",
      "200": "#c5cfdc",
      "300": "#9aa9be",
      "400": "#6d8099",
      "500": "#4c5e75",
      "600": "#3a485b",
      "700": "#2c3747",
      "800": "#232d3b",
      "900": "#1b2430",
      "950": "#111720",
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
    colorScheme: {
      light: {
        primary: {
          color: "{primary.900}",
          inverseColor: "#ffffff",
          hoverColor: "{primary.700}",
          activeColor: "{primary.950}",
          contrastColor: "#ffffff",
        },
        highlight: {
          background: "{primary.50}",
          focusBackground: "{primary.100}",
          color: "{primary.900}",
          focusColor: "{primary.950}",
        },
      },
      dark: {
        primary: {
          color: "{primary.200}",
          inverseColor: "{primary.950}",
          hoverColor: "{primary.100}",
          activeColor: "{primary.50}",
          contrastColor: "{primary.950}",
        },
        highlight: {
          background: "color-mix(in srgb, {primary.300}, transparent 84%)",
          focusBackground: "color-mix(in srgb, {primary.300}, transparent 76%)",
          color: "rgba(255, 255, 255, 0.87)",
          focusColor: "rgba(255, 255, 255, 0.95)",
        },
      },
    },
    content: {
      borderRadius: "{border.radius.xs}",
    },
    formField: {
      borderRadius: "{border.radius.md}",
    },
    list: {
      padding: "0.25rem",
      gap: "0.125rem",
      option: {
        borderRadius: "{border.radius.xs}",
        padding: "0.45rem 0.625rem",
      },
      optionGroup: {
        padding: "0.4rem 0.625rem",
        fontWeight: "600",
      },
    },
    navigation: {
      list: {
        padding: "0.25rem",
        gap: "0.125rem",
      },
      item: {
        borderRadius: "{border.radius.xs}",
        padding: "0.45rem 0.625rem",
      },
      submenuLabel: {
        padding: "0.375rem 0.625rem",
        fontWeight: "600",
      },
    },
    overlay: {
      select: {
        borderRadius: "{border.radius.md}",
        shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
      },
      popover: {
        borderRadius: "{border.radius.md}",
        shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
      },
      modal: {
        borderRadius: "{border.radius.md}",
        shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
      },
      navigation: {
        shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
      },
    },
  },
  components: {
    avatar: {
      root: {
        borderRadius: "{border.radius.xs}",
      },
    },
    card: {
      root: {
        borderRadius: "{border.radius.xs}",
        shadow: "0 1px 3px 0 rgba(15, 23, 42, 0.08), 0 1px 2px -1px rgba(15, 23, 42, 0.06)",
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
    tabs: {
      tablist: {
        background: "transparent",
        borderColor: "{content.border.color}",
        borderWidth: "0 0 1px 0",
      },
      tab: {
        padding: "0.625rem 0.875rem",
        fontWeight: "600",
        gap: "0.375rem",
        borderWidth: "0 0 2px 0",
        borderColor: "transparent",
        hoverBorderColor: "transparent",
        margin: "0 0 -1px 0",
      },
      activeBar: {
        height: "2px",
        bottom: "-1px",
      },
      colorScheme: {
        light: {
          tab: {
            color: "{surface.500}",
            hoverColor: "{surface.900}",
            activeColor: "{surface.900}",
            activeBorderColor: "{primary.color}",
          },
          activeBar: {
            background: "{primary.color}",
          },
        },
        dark: {
          tab: {
            color: "{surface.400}",
            hoverColor: "{surface.0}",
            activeColor: "{surface.0}",
            activeBorderColor: "{primary.color}",
          },
          activeBar: {
            background: "{primary.color}",
          },
        },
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
          primary: {
            background: "{surface.100}",
            color: "{surface.700}",
          },
          secondary: {
            background: "{surface.100}",
            color: "{surface.600}",
          },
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
        dark: {
          primary: {
            background: "{surface.800}",
            color: "{surface.200}",
          },
          secondary: {
            background: "{surface.800}",
            color: "{surface.300}",
          },
          success: {
            background: "color-mix(in srgb, {emerald.500}, transparent 82%)",
            color: "{emerald.300}",
          },
          warn: {
            background: "color-mix(in srgb, {amber.500}, transparent 82%)",
            color: "{amber.300}",
          },
          danger: {
            background: "color-mix(in srgb, {red.500}, transparent 82%)",
            color: "{red.300}",
          },
          info: {
            background: "{surface.800}",
            color: "{surface.200}",
          },
        },
      },
    },
    toast: {
      root: {
        borderRadius: "{border.radius.md}",
      },
      closeButton: {
        borderRadius: "{border.radius.xs}",
      },
      colorScheme: {
        light: {
          info: {
            background: "{surface.0}",
            borderColor: "{surface.200}",
            color: "{surface.700}",
            detailColor: "{surface.600}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
          },
          success: {
            background: "{emerald.50}",
            borderColor: "{emerald.200}",
            color: "{emerald.700}",
            detailColor: "{surface.700}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
          },
          warn: {
            background: "{amber.50}",
            borderColor: "{amber.200}",
            color: "{amber.800}",
            detailColor: "{surface.700}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
          },
          error: {
            background: "{red.50}",
            borderColor: "{red.200}",
            color: "{red.600}",
            detailColor: "{surface.700}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.08)",
          },
        },
        dark: {
          info: {
            background: "{surface.900}",
            borderColor: "{surface.700}",
            color: "{surface.200}",
            detailColor: "{surface.300}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.32)",
          },
          success: {
            background: "color-mix(in srgb, {emerald.950}, {surface.900} 40%)",
            borderColor: "color-mix(in srgb, {emerald.700}, transparent 45%)",
            color: "{emerald.300}",
            detailColor: "{surface.100}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.32)",
          },
          warn: {
            background: "color-mix(in srgb, {amber.950}, {surface.900} 40%)",
            borderColor: "color-mix(in srgb, {amber.700}, transparent 45%)",
            color: "{amber.300}",
            detailColor: "{surface.100}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.32)",
          },
          error: {
            background: "color-mix(in srgb, {red.950}, {surface.900} 40%)",
            borderColor: "color-mix(in srgb, {red.700}, transparent 45%)",
            color: "{red.300}",
            detailColor: "{surface.100}",
            shadow: "0 4px 12px rgba(0, 0, 0, 0.32)",
          },
        },
      },
    },
  },
});
