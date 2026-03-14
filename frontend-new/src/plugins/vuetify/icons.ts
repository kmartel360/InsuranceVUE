/* eslint-disable regex/invalid */
import type { IconAliases, IconProps } from 'vuetify'
import { Icon, addCollection } from '@iconify/vue'
import lucideIcons from '@iconify-json/lucide/icons.json'
import checkboxChecked from '@images/svg/checkbox-checked.svg'
import checkboxIndeterminate from '@images/svg/checkbox-indeterminate.svg'
import checkboxUnchecked from '@images/svg/checkbox-unchecked.svg'
import radioChecked from '@images/svg/radio-checked.svg'
import radioUnchecked from '@images/svg/radio-unchecked.svg'

// Pre-load Lucide icon data so icons render offline without CDN requests
addCollection(lucideIcons)

const customIcons: Record<string, unknown> = {
  'mdi-checkbox-blank-outline': checkboxUnchecked,
  'mdi-checkbox-marked': checkboxChecked,
  'mdi-minus-box': checkboxIndeterminate,
  'mdi-radiobox-marked': radioChecked,
  'mdi-radiobox-blank': radioUnchecked,
}

const aliases: Partial<IconAliases> = {
  info: 'lucide:info',
  success: 'lucide:check-circle',
  warning: 'lucide:triangle-alert',
  error: 'lucide:alert-circle',
  calendar: 'lucide:calendar',
  collapse: 'lucide:chevron-up',
  complete: 'lucide:check',
  cancel: 'lucide:x',
  close: 'lucide:x',
  delete: 'lucide:x-circle',
  clear: 'lucide:x',
  prev: 'lucide:chevron-left',
  next: 'lucide:chevron-right',
  delimiter: 'lucide:circle',
  sort: 'lucide:arrow-up',
  expand: 'lucide:chevron-down',
  menu: 'lucide:menu',
  subgroup: 'lucide:chevron-down',
  dropdown: 'lucide:chevron-down',
  edit: 'lucide:pencil',
  ratingEmpty: 'lucide:star',
  ratingFull: 'lucide:star',
  ratingHalf: 'lucide:star-half',
  loading: 'lucide:refresh-cw',
  first: 'lucide:chevrons-left',
  last: 'lucide:chevrons-right',
  unfold: 'lucide:unfold-vertical',
  file: 'lucide:paperclip',
  plus: 'lucide:plus',
  minus: 'lucide:minus',
  sortAsc: 'lucide:arrow-up',
  sortDesc: 'lucide:arrow-down',
}

/* eslint-enable */
export const iconify = {
  component: (props: IconProps) => {
    // Load custom SVG directly for checkbox/radio overrides
    if (typeof props.icon === 'string') {
      const iconComponent = customIcons[props.icon]
      if (iconComponent)
        return h(iconComponent as Parameters<typeof h>[0])
    }

    // Render all other icons via @iconify/vue (inline SVG)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const p = props as any
    return h(Icon, {
      icon: (props.icon as string) ?? 'lucide:circle-help',
      class: p.class,
      style: p.style,
      width: '1.125em',
      height: '1.125em',
    })
  },
}

export const icons = {
  defaultSet: 'iconify',
  aliases,
  sets: {
    iconify,
  },
}
