import type { CapacitorConfig } from "@capacitor/cli";
import { KeyboardResize } from "@capacitor/keyboard";

const isDebug = process.env.CAP_DEBUG === "true";

const config: CapacitorConfig = {
  appId: "com.insurancemanager.app",
  appName: "InsureManager",
  webDir: "dist",
  server: {
    androidScheme: "https",
    // For live-reload against a local dev server, uncomment and set your LAN IP:
    // url: "http://192.168.x.x:5174",
    // cleartext: true,
  },
  android: {
    allowMixedContent: false,
    captureInput: true,
    webContentsDebuggingEnabled: isDebug,
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 0,
      launchAutoHide: false,
      backgroundColor: "#1b2430",
      showSpinner: false,
    },
    StatusBar: {
      style: "LIGHT",
      backgroundColor: "#ffffff",
      overlaysWebView: false,
    },
    Keyboard: {
      resize: KeyboardResize.Body,
      resizeOnFullScreen: true,
    },
  },
};

export default config;
