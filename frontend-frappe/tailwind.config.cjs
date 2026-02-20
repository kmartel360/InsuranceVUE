const plugin = require('tailwindcss/plugin')
const forms = require('@tailwindcss/forms')
const typography = require('@tailwindcss/typography')
const colorPalette = require('./tailwind-colors.cjs')

// Frappe-UI base styles
const frappeBase = {
  'html': {
    fontFamily: 'InterVar, ui-sans-serif, system-ui, sans-serif',
    fontOpticalSizing: 'auto',
  },
  'html, body, button, p, span, div': {
    fontVariationSettings: "'opsz' 24",
    WebkitFontSmoothing: 'antialiased',
    MozOsxFontSmoothing: 'grayscale',
  },
}

// Frappe-UI form component styles
const frappeComponents = {
  '.form-input, .form-textarea, .form-select': {
    height: '1.75rem',
    borderRadius: '0.5rem',
    borderWidth: '1px',
    borderColor: 'var(--surface-gray-2)',
    backgroundColor: 'var(--surface-gray-2)',
    paddingTop: '0.375rem',
    paddingBottom: '0.375rem',
    paddingLeft: '0.5rem',
    paddingRight: '0.5rem',
    fontSize: '14px',
    color: 'var(--ink-gray-8)',
    transition: 'colors 150ms',
  },
  '.form-input:hover, .form-textarea:hover, .form-select:hover': {
    borderColor: 'var(--outline-gray-modals)',
    backgroundColor: 'var(--surface-gray-3)',
  },
  '.form-input:focus, .form-textarea:focus, .form-select:focus': {
    borderColor: 'var(--outline-gray-4)',
    backgroundColor: 'var(--surface-white)',
    boxShadow: '0 1px 2px rgba(0,0,0,0.1)',
    outline: 'none',
    ring: 'none',
  },
}

/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ['selector', '[data-theme="dark"]'],
  content: [
    './index.html',
    './src/**/*.{vue,ts,js}',
    './node_modules/frappe-ui/**/*.{vue,ts,js}',
  ],
  theme: {
    colors: colorPalette,
    borderRadius: {
      none: '0px',
      sm: '0.25rem',
      DEFAULT: '0.5rem',
      md: '0.625rem',
      lg: '0.75rem',
      xl: '1rem',
      '2xl': '1.25rem',
      full: '9999px',
    },
    boxShadow: {
      sm: '0px 1px 2px rgba(0, 0, 0, 0.1)',
      DEFAULT: '0px 0px 1px rgba(0, 0, 0, 0.45), 0px 1px 2px rgba(0, 0, 0, 0.1)',
      md: '0px 0px 1px rgba(0, 0, 0, 0.12), 0px 0.5px 2px rgba(0, 0, 0, 0.15), 0px 2px 3px rgba(0, 0, 0, 0.16)',
      lg: '0px 0px 1px rgba(0, 0, 0, 0.35), 0px 6px 8px -4px rgba(0, 0, 0, 0.1)',
      xl: '0px 0px 1px rgba(0, 0, 0, 0.19), 0px 1px 2px rgba(0, 0, 0, 0.07), 0px 6px 15px -5px rgba(0, 0, 0, 0.11)',
      '2xl': '0px 0px 1px rgba(0, 0, 0, 0.2), 0px 1px 3px rgba(0, 0, 0, 0.05), 0px 10px 24px -3px rgba(0, 0, 0, 0.1)',
      none: 'none',
    },
    fontSize: {
      '2xs': ['11px', { lineHeight: '1.15', letterSpacing: '0.01em', fontWeight: '420' }],
      xs:    ['12px', { lineHeight: '1.15', letterSpacing: '0.02em', fontWeight: '420' }],
      sm:    ['13px', { lineHeight: '1.15', letterSpacing: '0.02em', fontWeight: '420' }],
      base:  ['14px', { lineHeight: '1.15', letterSpacing: '0.02em', fontWeight: '420' }],
      lg:    ['16px', { lineHeight: '1.15', letterSpacing: '0.02em', fontWeight: '400' }],
      xl:    ['18px', { lineHeight: '1.15', letterSpacing: '0.01em', fontWeight: '400' }],
      '2xl': ['20px', { lineHeight: '1.15', letterSpacing: '0.01em', fontWeight: '400' }],
      '3xl': ['24px', { lineHeight: '1.15', fontWeight: '400', letterSpacing: '0.005em' }],
    },
    screens: {
      sm: '640px',
      md: '768px',
      lg: '1024px',
      xl: '1280px',
    },
    extend: {
      textColor: { ink: colorPalette.ink },
      backgroundColor: { surface: colorPalette.surface },
      fill: { ink: colorPalette.ink, surface: colorPalette.surface },
      stroke: { ink: colorPalette.ink },
      placeholderColor: { ink: colorPalette.ink },
      borderColor: () => ({
        DEFAULT: 'var(--outline-gray-1)',
        outline: colorPalette.outline,
      }),
      ringColor: { outline: colorPalette.outline },
      divideColor: { outline: colorPalette.outline },
      spacing: {
        4.5: '1.125rem', 5.5: '1.375rem', 6.5: '1.625rem', 7.5: '1.875rem',
        8.5: '2.125rem', 9.5: '2.375rem', 10.5: '2.625rem', 11.5: '2.875rem',
        12.5: '3.125rem', 13: '3.25rem', 13.5: '3.375rem', 14.5: '3.625rem',
        15: '3.75rem', 15.5: '3.875rem',
      },
      width: { 3.5: '0.875rem', 112: '28rem', wizard: '650px' },
      height: { 3.5: '0.875rem' },
      minWidth: { 40: '10rem', 50: '18rem' },
      maxHeight: { 52: '13rem' },
    },
  },
  plugins: [
    forms,
    typography,
    plugin(function ({ addBase, addComponents }) {
      addBase(frappeBase)
      addComponents(frappeComponents)
    }),
  ],
}
