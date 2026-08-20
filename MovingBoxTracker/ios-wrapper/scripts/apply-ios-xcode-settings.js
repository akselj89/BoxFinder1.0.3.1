const fs = require("fs");
const path = require("path");

const wrapperDir = path.resolve(__dirname, "..");
const configPath = path.join(wrapperDir, "ios-deploy.config.json");
const capacitorConfigPath = path.join(wrapperDir, "capacitor.config.json");
const iosDir = path.join(wrapperDir, "ios");
const iosAppDir = path.join(iosDir, "App", "App");
const infoPlistPath = path.join(iosAppDir, "Info.plist");
const entitlementsPath = path.join(iosAppDir, "App.entitlements");
const pbxprojPath = path.join(iosDir, "App", "App.xcodeproj", "project.pbxproj");
const assetsDir = path.join(iosAppDir, "Assets.xcassets");

const config = JSON.parse(fs.readFileSync(configPath, "utf8"));

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

function readText(file) {
  return fs.readFileSync(file, "utf8");
}

function writeTextIfChanged(file, value) {
  const current = fs.existsSync(file) ? readText(file) : null;
  if (current === value) return false;
  ensureDir(path.dirname(file));
  fs.writeFileSync(file, value, "utf8");
  return true;
}

function readJson(file) {
  return JSON.parse(readText(file));
}

function writeJsonIfChanged(file, value) {
  return writeTextIfChanged(file, JSON.stringify(value, null, 2) + "\n");
}

function escapeXml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function copyFileIfChanged(from, to) {
  ensureDir(path.dirname(to));

  if (fs.existsSync(to)) {
    const source = fs.readFileSync(from);
    const current = fs.readFileSync(to);
    if (source.length === current.length && source.equals(current)) return false;
  }

  fs.copyFileSync(from, to);
  return true;
}

function syncDirectory(from, to) {
  if (!fs.existsSync(from)) {
    throw new Error("Missing source directory: " + from);
  }

  ensureDir(to);
  let changed = false;
  const expectedEntries = new Set();

  for (const entry of fs.readdirSync(from, { withFileTypes: true })) {
    expectedEntries.add(entry.name);
    const src = path.join(from, entry.name);
    const dest = path.join(to, entry.name);

    if (entry.isDirectory()) {
      if (syncDirectory(src, dest)) changed = true;
    } else if (copyFileIfChanged(src, dest)) {
      changed = true;
    }
  }

  for (const entry of fs.readdirSync(to, { withFileTypes: true })) {
    if (!expectedEntries.has(entry.name)) {
      fs.rmSync(path.join(to, entry.name), { recursive: true, force: true });
      changed = true;
    }
  }

  return changed;
}

function syncCapacitorConfig() {
  const capConfig = readJson(capacitorConfigPath);
  capConfig.appId = config.bundleIdentifier;
  capConfig.appName = config.appName;
  return writeJsonIfChanged(capacitorConfigPath, capConfig);
}

function plistString(key, value) {
  return `\t<key>${escapeXml(key)}</key>\n\t<string>${escapeXml(value)}</string>`;
}

function upsertPlistString(plist, key, value) {
  const entry = plistString(key, value);
  const escapedKey = key.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const pattern = new RegExp(`\\s*<key>${escapedKey}<\\/key>\\s*<string>[\\s\\S]*?<\\/string>`, "m");

  if (pattern.test(plist)) {
    return plist.replace(pattern, "\n" + entry);
  }

  return plist.replace(/\n<\/dict>/, "\n" + entry + "\n</dict>");
}

function syncInfoPlist() {
  if (!fs.existsSync(infoPlistPath)) {
    throw new Error("Missing generated Info.plist: " + infoPlistPath);
  }

  let plist = readText(infoPlistPath);
  plist = upsertPlistString(plist, "CFBundleDisplayName", config.displayName);
  plist = upsertPlistString(plist, "CFBundleName", config.appName);
  plist = upsertPlistString(plist, "NSCameraUsageDescription", config.privacy.cameraUsageDescription);
  plist = upsertPlistString(plist, "NSPhotoLibraryUsageDescription", config.privacy.photoLibraryUsageDescription);
  plist = upsertPlistString(plist, "NSPhotoLibraryAddUsageDescription", config.privacy.photoLibraryAddUsageDescription);

  if (config.appStoreCategory && config.appStoreCategory.primary) {
    plist = upsertPlistString(plist, "LSApplicationCategoryType", "public.app-category." + config.appStoreCategory.primary.toLowerCase());
  }

  return writeTextIfChanged(infoPlistPath, plist);
}

function createEntitlements() {
  const domains = config.associatedDomains || [];
  const domainLines = domains.map((domain) => `\t\t<string>${escapeXml(domain)}</string>`).join("\n");

  const entitlements = [
    "<?xml version=\"1.0\" encoding=\"UTF-8\"?>",
    "<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">",
    "<plist version=\"1.0\">",
    "<dict>",
    "\t<key>com.apple.developer.associated-domains</key>",
    "\t<array>",
    domainLines,
    "\t</array>",
    "</dict>",
    "</plist>",
    ""
  ].filter((line) => line !== "").join("\n");

  return writeTextIfChanged(entitlementsPath, entitlements);
}

function syncPbxproj() {
  if (!fs.existsSync(pbxprojPath)) {
    throw new Error("Missing generated Xcode project: " + pbxprojPath);
  }

  let pbxproj = readText(pbxprojPath);
  pbxproj = pbxproj.replace(/PRODUCT_BUNDLE_IDENTIFIER = [^;]+;/g, `PRODUCT_BUNDLE_IDENTIFIER = ${config.bundleIdentifier};`);

  if (/CODE_SIGN_ENTITLEMENTS = [^;]+;/g.test(pbxproj)) {
    pbxproj = pbxproj.replace(/CODE_SIGN_ENTITLEMENTS = [^;]+;/g, "CODE_SIGN_ENTITLEMENTS = App/App.entitlements;");
  } else {
    pbxproj = pbxproj.replace(/(\n\s*INFOPLIST_FILE = App\/Info\.plist;)/g, "$1\n\t\t\t\tCODE_SIGN_ENTITLEMENTS = App/App.entitlements;");
  }

  return writeTextIfChanged(pbxprojPath, pbxproj);
}

function syncAppIcon() {
  const source = path.join(wrapperDir, config.assets.appIconSet);
  const dest = path.join(assetsDir, "AppIcon.appiconset");
  return syncDirectory(source, dest);
}

function syncSplashImage() {
  const source = path.join(wrapperDir, config.assets.splashImage);
  if (!fs.existsSync(source)) {
    throw new Error("Missing splash image: " + source);
  }

  const splashDir = path.join(assetsDir, "Splash.imageset");
  ensureDir(splashDir);

  const fileName = path.basename(source);
  const splashPath = path.join(splashDir, fileName);
  const copiedSplash = copyFileIfChanged(source, splashPath);

  const contents = {
    images: [
      {
        idiom: "universal",
        filename: fileName,
        scale: "1x"
      },
      {
        idiom: "universal",
        scale: "2x"
      },
      {
        idiom: "universal",
        scale: "3x"
      }
    ],
    info: {
      version: 1,
      author: "xcode"
    }
  };

  return copiedSplash || writeJsonIfChanged(path.join(splashDir, "Contents.json"), contents);
}

function main() {
  const changes = [];

  if (syncCapacitorConfig()) changes.push("capacitor.config.json");

  if (!fs.existsSync(iosDir)) {
    console.log("No generated ios/ project found yet. Updated Capacitor config only. Run `npm run cap:add:ios` or `npm run cap:sync:ios` on a Mac to create and patch the native project.");
    return;
  }

  if (syncInfoPlist()) changes.push("ios/App/App/Info.plist");
  if (createEntitlements()) changes.push("ios/App/App/App.entitlements");
  if (syncPbxproj()) changes.push("ios/App/App.xcodeproj/project.pbxproj");
  if (syncAppIcon()) changes.push("ios/App/App/Assets.xcassets/AppIcon.appiconset");
  if (syncSplashImage()) changes.push("ios/App/App/Assets.xcassets/Splash.imageset");

  if (changes.length === 0) {
    console.log("iOS Xcode settings are already up to date.");
  } else {
    console.log("Applied iOS Xcode settings:");
    for (const change of changes) console.log("- " + change);
  }
}

main();
