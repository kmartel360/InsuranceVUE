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

let rootVars = {};
let darkVars = {};

// themed light variables
Object.keys(colors.themedVariables.light).forEach(cat => {
  Object.keys(colors.themedVariables.light[cat]).forEach(name => {
    rootVars['--' + cat + '-' + name] = resolveRef(colors.themedVariables.light[cat][name]);
  });
});

// themed dark variables
Object.keys(colors.themedVariables.dark).forEach(cat => {
  Object.keys(colors.themedVariables.dark[cat]).forEach(name => {
    darkVars['--' + cat + '-' + name] = resolveRef(colors.themedVariables.dark[cat][name]);
  });
});

// lightMode color shades
Object.keys(colors.lightMode).forEach(color => {
  Object.keys(colors.lightMode[color]).forEach(shade => {
    rootVars['--' + color + '-' + shade] = colors.lightMode[color][shade];
  });
});

// darkMode color shades
Object.keys(colors.darkMode).forEach(color => {
  Object.keys(colors.darkMode[color]).forEach(shade => {
    darkVars['--dark-' + color + '-' + shade] = colors.darkMode[color][shade];
  });
});

let css = ':root {\n';
Object.keys(rootVars).forEach(k => { css += '  ' + k + ': ' + rootVars[k] + ';\n'; });
css += '}\n\n[data-theme="dark"] {\n';
Object.keys(darkVars).forEach(k => { css += '  ' + k + ': ' + darkVars[k] + ';\n'; });
css += '}\n';

fs.writeFileSync('./frappe-ui-vars.css', css);
console.log('Written frappe-ui-vars.css with', Object.keys(rootVars).length, 'root vars and', Object.keys(darkVars).length, 'dark vars');
