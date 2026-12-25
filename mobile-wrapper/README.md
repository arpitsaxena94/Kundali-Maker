# Kundali Maker Android

This Capacitor shell packages the tested staging web application at
https://kundli-maker-staging.onrender.com with the Kundali Maker launcher icon.

The web app is hosted remotely, so internet access is required. This wrapper
does not copy or expose API secrets and does not alter the production Render service.

The GitHub Actions workflow builds a debug APK and publishes it as an artifact.

Android rebuild trigger: keep the packaged web app aligned with the latest staging UI fixes.
