import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import vue from "@vitejs/plugin-vue";
import AutoImport from "unplugin-auto-import/vite";
import Components from "unplugin-vue-components/vite";
import { PrimeVueResolver } from "unplugin-vue-components/resolvers";
import { defineConfig } from "vite-plus";
import { VueMcp } from 'vite-plugin-vue-mcp';


// Resolve the VueUse function list directly from the local metadata file using
// an absolute path. This avoids unplugin-auto-import's use of local-pkg's
// resolveModule(), which relies on process.cwd() and breaks when the OXC
// VS Code extension loads this config from the workspace root instead of
// the frontend-primevue/ directory.
const __dirname = dirname(fileURLToPath(import.meta.url));
function vueuseFunctions(): string[] {
  try {
    const metaPath = join(__dirname, "node_modules/@vueuse/metadata/dist/index.json");
    const meta = JSON.parse(readFileSync(metaPath, "utf-8")) as {
      functions: { name: string; package: string; alias?: string[] }[];
    };
    return meta.functions
      .filter((f) => ["core", "shared"].includes(f.package))
      .flatMap((f) => [f.name, ...(f.alias ?? [])])
      .filter((f) => f && f.length >= 4);
  } catch {
    return []; // metadata not available — auto-imports will be empty for VueUse
  }
}

export default defineConfig(({ mode }) => {
  // "rust" mode: point to Axum backend on :5001, serve on :5175
  const isRustMode = mode === "rust";

  return {
    fmt: {},
    lint: {
      jsPlugins: [{ name: "vite-plus", specifier: "vite-plus/oxlint-plugin" }],
      rules: { "vite-plus/prefer-vite-plus-imports": "error" },
      options: { typeAware: true, typeCheck: true },
    },
    plugins: [
      vue(),
      VueMcp(),
      tailwindcss(),
      // Auto-import Vue/Router/Pinia composables
      AutoImport({
        imports: ["vue", "vue-router", { "@vueuse/core": vueuseFunctions() }, "pinia"],
        vueTemplate: true,
        dts: "src/auto-imports.d.ts",
      }),

      // Auto-register PrimeVue components + local components
      Components({
        dirs: ["src/components"],
        dts: "src/components.d.ts",
        resolvers: [PrimeVueResolver()],
      }),
    ],

    resolve: {
      alias: {
        "@": fileURLToPath(new URL("./src", import.meta.url)),
      },
    },

    server: {
      port: isRustMode ? 5175 : 5174,
      host: true, // bind to 0.0.0.0 so other devices on the LAN can reach it
      proxy: {
        "/api": {
          target: isRustMode ? "http://127.0.0.1:5001" : "http://127.0.0.1:5000",
          changeOrigin: true,
          cookieDomainRewrite: "localhost",
        },
      },
    },

    build: {
      target: "baseline-widely-available",
      chunkSizeWarningLimit: 5000,
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              { name: "vue-vendor", test: /node_modules\/(vue|vue-router|pinia)/ },
              { name: "primevue", test: /node_modules\/primevue/ },
            ],
          },
        },
      },
    },

    test: {
      globals: true,
      environment: "jsdom",
      setupFiles: ["src/test/setup.ts"],
      include: ["src/**/*.{test,spec}.{ts,tsx}"],
      coverage: {
        provider: "v8",
        reporter: ["text", "html"],
        exclude: ["node_modules/", "src/test/"],
      },
    },
  };
}); // end defineConfig
