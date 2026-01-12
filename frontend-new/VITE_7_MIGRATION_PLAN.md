# Vite 7.0 Migration Plan

## Current Status
- **Current Vite Version**: 5.4.11
- **Node.js Version**: v24.11.1 ✅ (Vite 7 requires Node 20.19+ or 22.12+)
- **Target Vite Version**: 7.x stable

## Key Changes in Vite 7

### 1. **Rolldown Bundler (Experimental)**
- Rust-powered bundler (4x-16x faster builds)
- Backward compatible with Rollup
- Optional but recommended

### 2. **Browser Targeting**
- Default changed from "modules" to "baseline-widely-available"
- Targets: Chrome 107+, Edge 107+, Firefox 104+, Safari 16+

### 3. **Node.js Requirements**
- Minimum: Node.js 20.19+ or 22.12+
- Node.js 18 no longer supported (EOL April 2025)

## Migration Steps

### Phase 1: Preparation (Pre-Migration)
- [x] Verify Node.js version (v24.11.1 ✅)
- [ ] Create git branch: `git checkout -b vite-7-migration`
- [ ] Backup current package-lock.json
- [ ] Document current build times for comparison
- [ ] Run tests to establish baseline

### Phase 2: Update Core Dependencies

#### Update package.json:
```json
{
  "devDependencies": {
    "vite": "^7.0.0",
    "@vitejs/plugin-vue": "^6.0.0",
    "@vitejs/plugin-vue-jsx": "^5.0.0",
    "vite-plugin-vuetify": "^3.0.0",
    "vite-svg-loader": "^6.0.0",
    "unplugin-auto-import": "^0.19.0",
    "unplugin-vue-components": "^0.28.0",
    "vite-plugin-pages": "^0.34.0",
    "vite-plugin-vue-layouts": "^0.12.0"
  }
}
```

### Phase 3: Update vite.config.js

#### Current Config Issues to Address:
1. Add explicit browser targeting
2. Consider Rolldown bundler
3. Update plugin configurations
4. Optimize build settings

#### Updated vite.config.js:
```javascript
import { fileURLToPath } from 'node:url'
import vue from '@vitejs/plugin-vue'
import vueJsx from '@vitejs/plugin-vue-jsx'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { defineConfig } from 'vite'
import vuetify from 'vite-plugin-vuetify'
import svgLoader from 'vite-svg-loader'

export default defineConfig({
  plugins: [
    vue(),
    vueJsx(),
    vuetify({
      styles: {
        configFile: 'src/assets/styles/variables/_vuetify.scss',
      },
    }),
    Components({
      dirs: ['src/@core/components', 'src/components'],
      dts: true,
      resolvers: [
        componentName => {
          if (componentName === 'VueApexCharts')
            return { name: 'default', from: 'vue3-apexcharts', as: 'VueApexCharts' }
        },
      ],
    }),
    AutoImport({
      imports: ['vue', 'vue-router', '@vueuse/core', '@vueuse/math', 'pinia'],
      vueTemplate: true,
      ignore: ['useCookies', 'useStorage'],
      eslintrc: {
        enabled: true,
        filepath: './.eslintrc-auto-import.json',
      },
    }),
    svgLoader(),
  ],
  
  // NEW: Explicit browser targeting for Vite 7
  build: {
    target: 'baseline-widely-available', // Chrome 107+, Firefox 104+, Safari 16+, Edge 107+
    chunkSizeWarningLimit: 5000,
    
    // OPTIONAL: Enable Rolldown (experimental but stable)
    // bundler: 'rolldown',
    
    // Optimize chunks for better caching
    rollupOptions: {
      output: {
        manualChunks: {
          'vue-vendor': ['vue', 'vue-router', 'pinia'],
          'vuetify': ['vuetify'],
          'charts': ['apexcharts', 'vue3-apexcharts'],
        },
      },
    },
  },
  
  // OPTIONAL: Enable Rolldown experimental features
  // experimental: {
  //   rolldown: true
  // },
  
  define: { 'process.env': {} },
  
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
      '@core': fileURLToPath(new URL('./src/@core', import.meta.url)),
      '@layouts': fileURLToPath(new URL('./src/@layouts', import.meta.url)),
      '@images': fileURLToPath(new URL('./src/assets/images/', import.meta.url)),
      '@styles': fileURLToPath(new URL('./src/assets/styles/', import.meta.url)),
      '@configured-variables': fileURLToPath(new URL('./src/assets/styles/variables/_template.scss', import.meta.url)),
    },
  },
  
  optimizeDeps: {
    exclude: ['vuetify'],
    entries: [
      './src/**/*.vue',
    ],
  },
  
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
      '/auth': {
        target: 'http://localhost:5000',
        changeOrigin: true,
      },
    },
  },
})
```

### Phase 4: Installation & Testing

#### Step 1: Clean Install
```bash
# Backup
cp package.json package.json.backup
cp package-lock.json package-lock.json.backup

# Clean install
rm -rf node_modules package-lock.json
npm install

# Or update in place
npm install vite@^7.0.0 @vitejs/plugin-vue@^6.0.0 @vitejs/plugin-vue-jsx@^5.0.0 --save-dev
```

#### Step 2: Test Development Server
```bash
npm run dev
```

**Check for:**
- Server starts without errors
- HMR (Hot Module Replacement) works
- All routes load correctly
- Console warnings (expected: browser target warnings)

#### Step 3: Test Production Build
```bash
npm run build
npm run preview
```

**Check for:**
- Build completes without errors
- Bundle sizes (should be similar or smaller)
- Preview server works
- All functionality intact

#### Step 4: Measure Performance
```bash
# Build with timing
time npm run build

# Compare with baseline from Phase 1
```

### Phase 5: Optional Rolldown Migration

If initial migration is successful, enable Rolldown:

```bash
# Install Rolldown
npm install rolldown-vite --save-dev
```

Update `vite.config.js`:
```javascript
export default defineConfig({
  build: {
    bundler: 'rolldown',
  },
  experimental: {
    rolldown: true
  },
  // ... rest of config
})
```

Test thoroughly - Rolldown is experimental but stable.

### Phase 6: Compatibility Checks

#### Check Plugin Compatibility:
- [x] `@vitejs/plugin-vue` → v6.0.0
- [x] `@vitejs/plugin-vue-jsx` → v5.0.0
- [ ] `vite-plugin-vuetify` → Check latest (currently 2.0.3)
- [ ] `vite-svg-loader` → v6.0.0
- [ ] `unplugin-auto-import` → v0.19.0+
- [ ] `unplugin-vue-components` → v0.28.0+

#### Vuetify 3 Compatibility:
Your Vuetify 3.7.5 should work with Vite 7. If issues arise:
```bash
npm install vuetify@latest vite-plugin-vuetify@latest --save
```

### Phase 7: Potential Issues & Solutions

#### Issue 1: CSS Not Loading
**Solution**: Check PostCSS config and SCSS handling
```javascript
css: {
  preprocessorOptions: {
    scss: {
      api: 'modern-compiler', // Vite 7 prefers modern API
    },
  },
}
```

#### Issue 2: Import Path Errors
**Solution**: Ensure all imports have explicit file extensions where needed
```javascript
// Before
import MyComponent from './MyComponent'

// After (if needed)
import MyComponent from './MyComponent.vue'
```

#### Issue 3: Plugin Incompatibility
**Solution**: Check plugin docs, update to latest, or temporarily disable

#### Issue 4: Build Size Increases
**Solution**: Enable tree-shaking and minification
```javascript
build: {
  minify: 'terser',
  terserOptions: {
    compress: {
      drop_console: true,
      drop_debugger: true,
    },
  },
}
```

### Phase 8: Rollback Plan

If critical issues arise:
```bash
# Restore backup
git checkout main
npm ci  # Restore from package-lock.json.backup if needed

# Or revert specific packages
npm install vite@5.4.11 @vitejs/plugin-vue@5.2.1 --save-dev
```

## Success Criteria

- [ ] Dev server starts without errors
- [ ] HMR works properly
- [ ] Production build completes
- [ ] All routes and pages load
- [ ] Bundle size acceptable
- [ ] Build time improved (target: 10-20% faster minimum)
- [ ] No regression in functionality
- [ ] All tests pass

## Post-Migration

1. Update documentation
2. Monitor production build times
3. Consider enabling Rolldown after 1-2 weeks of stability
4. Update CI/CD pipelines if needed
5. Document any workarounds or special configs

## Timeline Estimate

- **Phase 1-2**: 30 minutes (preparation + dependency updates)
- **Phase 3**: 30 minutes (config updates)
- **Phase 4**: 1-2 hours (testing and fixes)
- **Phase 5**: 1 hour (optional Rolldown)
- **Total**: 3-4 hours for full migration with testing

## References

- [Vite 7 Migration Guide](https://pt.vite.dev/guide/migration)
- [Rolldown Documentation](https://rolldown.rs/)
- [Vite 7 Release Notes](https://github.com/vitejs/vite/releases)
