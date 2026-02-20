import forms from '@tailwindcss/forms'
import typography from '@tailwindcss/typography'

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ['selector', '[data-theme="dark"]'],
  content: [
    './index.html',
    './src/**/*.{vue,ts,js}',
    './node_modules/frappe-ui/**/*.{vue,ts,js}',
  ],
  theme: {
    extend: {},
  },
  plugins: [forms, typography],
}
