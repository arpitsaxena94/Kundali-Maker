import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.arpit.kundalimaker',
  appName: 'Kundali Maker',
  webDir: 'www',
  server: {
    url: 'https://kundli-maker-staging.onrender.com',
    cleartext: false,
    androidScheme: 'https'
  },
  android: {
    allowMixedContent: false
  }
};

export default config;