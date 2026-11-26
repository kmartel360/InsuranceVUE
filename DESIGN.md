---
name: InsureManager
description: PrimeVue-based insurance workflow UI for broker operations.
colors:
  action-slate: "#6b7280"
  action-slate-press: "#4b5563"
  shell-navy: "#152638"
  shell-navy-hover: "#435161"
  shell-navy-soft: "#687a8f"
  neutral-ink: "#111827"
  neutral-bg: "#f9fafb"
  neutral-panel: "#ffffff"
  neutral-border: "#e5e7eb"
  status-amber: "#f59e0b"
typography:
  display:
    fontFamily: "Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    fontSize: "2rem"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.2
  title:
    fontFamily: "Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.3
  body:
    fontFamily: "Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Inter, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.08em"
rounded:
  sm: "8px"
  md: "12px"
  full: "999px"
spacing:
  sm: "8px"
  md: "16px"
  lg: "20px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.action-slate}"
    textColor: "{colors.neutral-panel}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "36px"
  button-primary-hover:
    backgroundColor: "{colors.action-slate-press}"
    textColor: "{colors.neutral-panel}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "36px"
  input-default:
    backgroundColor: "{colors.neutral-panel}"
    textColor: "{colors.neutral-ink}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "44px"
  card-default:
    backgroundColor: "{colors.neutral-panel}"
    textColor: "{colors.neutral-ink}"
    rounded: "{rounded.md}"
    padding: "16px"
  nav-item-active:
    backgroundColor: "{colors.shell-navy-hover}"
    textColor: "{colors.neutral-panel}"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "40px"
---

# Design System: InsureManager

## 1. Overview

**Creative North Star: "The Trusted Brokerage Desk"**

This interface is a restrained operational workspace built for daily insurance work, not a showpiece. The visual language is calm, cool-toned, and procedural: white and light-surface work areas, a dark navy shell that anchors navigation, and a slate accent used for action and emphasis without turning the UI into a branded billboard.

The density is intentional. Tables, search, tabs, dialogs, and admin tools are allowed to carry real information as long as hierarchy stays sharp and controls remain familiar. PrimeVue conventions are an asset here: the UI earns trust by feeling standard where users expect standard behavior, then tightening the spacing and state language so the product feels deliberate rather than generic.

This system explicitly rejects interfaces that are playful or flashy, that feel like a marketing site, or that chase attention with decorative motion and trend styling. It should read as dependable business software the moment the user lands on it.

**Key Characteristics:**

- Calm cool-neutral surfaces with a darker shell for orientation
- Fixed, compact type scale for scanability in dense workflows
- Flat-by-default containers with light shadow reserved for overlays and lift moments
- Familiar form controls and table patterns tuned for business throughput
- Accent color used sparingly so actions stay legible and trustworthy

**Implementation:** Built in `frontend-primevue/` on **PrimeVue 4** (custom `AppTheme` extending Aura in `src/plugins/theme.ts`) and **Tailwind CSS v4** (`src/assets/main.css`, `--app-sidebar-width: 260px`, `--app-header-height: 64px`). Dark mode uses the `.app-dark` class selector, letting PrimeVue's `--p-surface-*` tokens flip automatically across light and dark surfaces.

## 2. Colors

The palette is restrained and workmanlike: soft neutrals for content, navy for structure, and slate for action, with amber reserved for admin or caution states.

### Primary

- **Action Slate** (`#6b7280`): The main interactive accent for primary buttons, avatars, active emphasis, and utility actions that need visibility without shouting.

### Secondary

- **Brokerage Navy** (`#152638`): The structural shell color for side navigation and branded anchoring surfaces. It frames the product and carries the application's strongest identity signal.

### Tertiary

- **Admin Amber** (`#f59e0b`): A limited-use state color for admin emphasis, warnings, and highlighted exceptions. It is not a decorative accent.

### Neutral

- **Ground Mist** (`#f9fafb`): The default application ground behind content.
- **Panel White** (`#ffffff`): Cards, forms, dialogs, and focused work surfaces.
- **Ledger Ink** (`#111827`): Primary text and high-contrast data.
- **Quiet Border** (`#e5e7eb`): Dividers, field strokes, and container edges.
- **Sidebar Steel** (`#435161`): Active navigation fill and darker shell hover treatment.
- **Sidebar Slate** (`#687a8f`): Muted shell text and softer shell highlights.

### Named Rules

**The One Accent Rule.** Action Slate is the default accent on product surfaces. Navy structures the shell; amber signals exception. Do not turn every state into a different brand color.

**The Shell Separation Rule.** The dark navy family belongs to navigation and framing surfaces first. Keep the main work canvas light so tasks, forms, and tables remain readable for long sessions.

## 3. Typography

**Display Font:** Inter (with system sans fallback)  
**Body Font:** Inter (with system sans fallback)  
**Label/Mono Font:** Inter (with system sans fallback)

**Character:** This system uses one family and a tight scale. Inter gives the UI a clean business tone without feeling cold, and its range of weights supports dense data, compact labels, and strong page headers without introducing a second voice.

### Hierarchy

- **Display** (700, `2rem`, 1.15): Reserved for major page and auth headings such as the login title or detail-page hero headers.
- **Headline** (600, `1.25rem`, 1.2): Primary page titles on list and dashboard surfaces.
- **Title** (600, `1rem`, 1.3): Card titles, section headings, and table-adjacent headings.
- **Body** (400, `0.9375rem`, 1.5): Default UI copy, form values, table body content, and helper text. Long prose should still stay within readable line length, but most product copy is intentionally short.
- **Label** (600, `0.75rem`, 1.2, `0.08em` letter-spacing): Small metadata, uppercase field labels, group headers, and compact UI annotations.

### Named Rules

**The Fixed-Scale Rule.** Product screens use a fixed rem scale, not fluid headline theatrics. Consistency across routes matters more than dramatic size shifts.

**The Scan-First Rule.** In dense views, weight and contrast do the hierarchy work before size does. Increase size sparingly; increase clarity aggressively.

## 4. Elevation

This system is flat by default with selective lift. Most work surfaces rely on panel color, border contrast, and spacing rather than heavy drop shadows. Shadows appear when a surface must separate from the flow: mobile drawer overlays, floating controls, transient pills, and dialogs.

### Shadow Vocabulary

- **Overlay Lift** (`box-shadow: 0 20px 40px rgba(0, 0, 0, 0.18)`): Mobile sidebar and large temporary overlays that must clearly sit above the workspace.
- **Utility Lift** (`box-shadow: 0 1px 2px rgba(0, 0, 0, 0.08)`): Small floating controls, drag handles, and compact utility chrome.
- **Panel Lift** (`box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08)`): Lightweight dialog or popover separation when borders alone are not enough.

### Named Rules

**The Flat-By-Default Rule.** If a surface is part of the normal work canvas, keep it flat. Use lift to indicate layering or temporary state, never to make ordinary cards feel fashionable.

## 5. Components

### Buttons

- **Shape:** Gently curved edges (`8px radius`).
- **Primary:** Action Slate fill (`#6b7280`) with white text, compact height (`36px`), and moderate horizontal padding (`16px`). Primary buttons should feel dependable, not promotional.
- **Hover / Focus:** Hover deepens to Action Slate Press (`#4b5563`). Focus treatment should stay clear and functional rather than glowing or theatrical.
- **Secondary / Ghost / Tertiary:** Secondary actions rely on outline, text, or tonal contrast rather than competing with the primary action. Icon-only controls stay round and quiet.

### Chips

- **Style:** Small tonal tags with muted semantic fills, compact text, and low visual mass.
- **State:** Use chips for status or filtering cues, not decoration. Inactive or closed states should read quieter than active warnings.

### Cards / Containers

- **Corner Style:** Soft panels with `12px` corners for standalone auth and summary surfaces; tighter `8px` corners are acceptable for utility chrome.
- **Background:** Panel White (`#ffffff`) on Ground Mist (`#f9fafb`) is the default content pairing.
- **Shadow Strategy:** Flat at rest. Add only Utility Lift or Panel Lift when the component floats above the page.
- **Border:** Quiet Border (`#e5e7eb`) provides most separation.
- **Internal Padding:** The dominant rhythm is `16px` with `20px` used for roomier shells and page padding.

### Inputs / Fields

- **Style:** White or neutral-panel fields with clear borders, `44px` search/input height, and `8px` radii.
- **Focus:** Focus should sharpen contrast and state clarity, not invent a new personality. Search and form controls should remain visually aligned with PrimeVue defaults and the app shell.
- **Error / Disabled:** Errors use straightforward semantic contrast; disabled states dim without becoming low-contrast.

### Navigation

- **Style:** The app shell uses a dark navy sidebar (`#152638`) with muted slate labels by default and stronger filled active states (`#435161`).
- **Typography:** Navigation labels use compact text (`0.875rem`-`0.9375rem`) with medium-to-semibold weight.
- **States:** Default items stay quiet, hover brightens text and adds a subtle tonal fill, active items use solid fill plus strong contrast. Admin routes earn amber treatment because they represent a special mode, not a second brand.
- **Mobile Treatment:** Navigation becomes an overlay drawer with clear shadow separation and an immediate close affordance.

### Global Search

- **Style:** Wide centered search inside the header, `44px` field height, generous internal padding, grouped result lists, and compact metadata lines.
- **Behavior:** Search is a command surface for real work. Result rows prioritize the primary identifier first, then supporting metadata, with quiet directional icons or state tags.

## 6. Do's and Don'ts

### Do:

- **Do** keep the main workspace light and readable, with dark navy reserved for shell framing and orientation.
- **Do** use Action Slate (`#6b7280`) sparingly for primary actions and high-value emphasis.
- **Do** keep headings, labels, buttons, and table cells on a tight fixed scale that supports scanning.
- **Do** prefer flat panels with borders before adding shadows.
- **Do** keep forms, tables, tabs, and dialogs visually familiar so the product feels dependable under daily use.

### Don't:

- **Don't** make the interface playful or flashy. This is a business web app.
- **Don't** let the product feel like a marketing site through oversized hero styling, decorative gradients, or attention-seeking motion.
- **Don't** flood content surfaces with navy, amber, or any other saturated accent; the work canvas must stay calm.
- **Don't** use heavy shadows, glassmorphism, or decorative blur as the default surface treatment.
- **Don't** invent novel form controls or non-standard navigation patterns when familiar PrimeVue patterns already serve the workflow.
