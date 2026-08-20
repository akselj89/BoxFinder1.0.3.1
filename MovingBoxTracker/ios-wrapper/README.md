# BoxFinder iOS Wrapper

This folder is a separate Capacitor workspace for preparing BoxFinder for iOS.

It is intentionally kept separate from the live web app files one level up. The live web app continues to use:

- `../index.html`
- `../app.js`
- `../manifest.json`
- `../sw.js`
- `../icon-192.svg`
- `../icon-512.svg`

The iOS wrapper copies those files into `www/` and applies iOS-only wording and packaging changes there.

## What is in this folder

- `package.json` — Capacitor project setup and helper commands
- `capacitor.config.json` — app name, bundle identifier, and web bundle folder
- `ios-deploy.config.json` — one source of truth for iOS deployment settings
- `scripts/prepare-ios-web.js` — copies the live app into `www/` and applies iOS-only cleanup
- `scripts/apply-ios-xcode-settings.js` — refreshes generated Xcode settings after Capacitor creates or syncs `ios/`
- `www/` — generated app bundle for Capacitor
- `APP_STORE_READINESS.md` — App Store and TestFlight checklist
- `PRIVACY_POLICY_DRAFT.md` — privacy-policy starting point

## iOS workflow

From this folder, run:

```bash
npm run prepare:ios-web
```

This refreshes `www/` from the live app files without changing the live app files.

The shared iOS deployment settings live in `ios-deploy.config.json`. That file controls the bundle identifier, app name, privacy text, associated domains, app icon source, and splash image source used by the generated Xcode project.

## Mac handoff

Capacitor iOS projects must be created and built on macOS with Xcode.

On a Mac, use the wrapper commands instead of running Capacitor directly:

```bash
cd ios-wrapper
npm install
npm run cap:add:ios
npm run cap:sync:ios
npm run cap:open:ios
```

The commands automatically:

- refresh the iOS web bundle in `www/`
- create or sync the Capacitor `ios/` project
- apply the settings from `ios-deploy.config.json`
- update the generated app display name and privacy permission text
- create/update associated-domain entitlements
- copy the prepared iOS app icon set into Xcode assets
- copy the splash/logo image into Xcode assets

If the `ios/` folder does not exist yet, `npm run apply:ios-settings` updates `capacitor.config.json` and exits cleanly. The native Xcode files are patched after `npm run cap:add:ios` or `npm run cap:sync:ios` creates them.

## Important placeholders to review

Before submitting to Apple, review:

- `capacitor.config.json` → `appId`
  - Current placeholder: `com.boxfinder.app`
  - Replace with the final Apple bundle ID if needed.
- `www/index.html` → `apple-itunes-app`
  - Contains a placeholder App Store ID until Apple assigns the app ID.
- App Store Connect metadata
  - The generated Xcode project is refreshed automatically, but store listing text, screenshots, pricing, review answers, and final submission still need to be completed manually in App Store Connect.
- App icons and splash image
  - The prepared icon set and splash/logo source are configured in `ios-deploy.config.json`. Replace those files if you want different final artwork.
- Privacy policy
  - Start from `PRIVACY_POLICY_DRAFT.md`, then publish the final version at a public URL before App Store submission.

## Live web app safety

The preparation script only reads from the parent app and writes inside this folder. It does not edit the live files.
