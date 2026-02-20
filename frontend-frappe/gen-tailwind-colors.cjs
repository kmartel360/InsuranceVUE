// Generates tailwind-colors.cjs with all frappe-ui colors as a CJS module
const fs = require('fs');
const colors = JSON.parse(fs.readFileSync('./node_modules/frappe-ui/tailwind/colors.json', 'utf8'));

function resolveRef(ref) {
  const parts = ref.split('/');
  if (parts[0] === 'neutral') return parts[1] === 'white' ? '#ffffff' : '#000000';
  if (parts[0] === 'lightMode') return colors.lightMode[parts[1]][parts[2]];
  if (parts[0] === 'darkMode') return colors.darkMode[parts[1]][parts[2]];
  if (parts[0] === 'overlay') return colors.overlay[parts[1]][parts[2]];
  return null;
}

const palette = {
  inherit: 'inherit',
  current: 'current',
  transparent: 'transparent',
  black: '#000000',
  white: '#ffffff',
};

// Add light mode color shades
Object.keys(colors.lightMode).forEach(color => {
  palette[color] = {};
  Object.keys(colors.lightMode[color]).forEach(shade => {
    palette[color][shade] = colors.lightMode[color][shade];
  });
});

// Add overlay colors
palette['black-overlay'] = {};
Object.keys(colors.overlay.black).forEach(shade => {
  palette['black-overlay'][shade] = colors.overlay.black[shade];
});

palette['white-overlay'] = {};
Object.keys(colors.overlay.white).forEach(shade => {
  palette['white-overlay'][shade] = colors.overlay.white[shade];
});

// Add semantic colors using CSS variables with fallbacks
['outline', 'surface', 'ink'].forEach(cat => {
  palette[cat] = {};
  Object.keys(colors.themedVariables.light[cat]).forEach(name => {
    const fallback = resolveRef(colors.themedVariables.light[cat][name]);
    palette[cat][name] = `var(--${cat}-${name}, ${fallback})`;
  });
});

const output = `module.exports = ${JSON.stringify(palette, null, 2)};\n`;
fs.writeFileSync('./tailwind-colors.cjs', output);
console.log('Written tailwind-colors.cjs');
