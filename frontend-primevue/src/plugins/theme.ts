import { definePreset } from '@primeuix/themes'
import Aura from '@primeuix/themes/aura'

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
      50:  '#f5f7f9',
      100: '#e8ecf1',
      200: '#c9d4dc',
      300: '#909EAE',
      400: '#7d8fa0',
      500: '#687A8F',
      600: '#435161',
      700: '#364353',
      800: '#273445',
      900: '#152638',
      950: '#0d1a29',
    },
  },
  semantic: {
    primary: {
      50:  '{brand.50}',
      100: '{brand.100}',
      200: '{brand.200}',
      300: '{brand.300}',
      400: '{brand.400}',
      500: '{brand.500}',
      600: '{brand.600}',
      700: '{brand.700}',
      800: '{brand.800}',
      900: '{brand.900}',
      950: '{brand.950}',
    },
  },
})
