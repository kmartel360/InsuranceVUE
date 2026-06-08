import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.insurancemanager.app',
  appName: 'Insurance Manager',
  webDir: 'dist',
  server: {
    // During live-reload development point to your dev server
    // Remove or comment out for production builds
    // url: 'http://192.168.x.x:5174',
    // cleartext: true,
  },
  android: {
    buildOptions: {
      keystorePath: undefined,
      keystorePassword: undefined,
      keystoreAlias: undefined,
      keystoreAliasPassword: undefined,
    },
    // Allow mixed content for dev; production uses HTTPS only
    allowMixedContent: false,
    captureInput: true,
    webContentsDebuggingEnabled: true, // flip to false for release
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 0,        // we call hide() manually from main.ts
      launchAutoHide: false,
      backgroundColor: '#ffffff',
      showSpinner: false,
      androidSpinnerStyle: 'small',
      iosSpinnerStyle: 'small',
      spinnerColor: '#6366f1',
    },
    StatusBar: {
      style: 'DEFAULT',
      backgroundColor: '#ffffff',
      overlaysWebView: false,
    },
  },
};

export default config;
