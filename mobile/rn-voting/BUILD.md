# Build — City of Sulphur Voting App (Pure React Native, No Expo)

## One-time setup

### 1. Install Node.js 18+
https://nodejs.org — use the LTS version

### 2. Install Android Studio (free)
https://developer.android.com/studio
- On first launch: Install → Android SDK Platform 34 + Build-Tools 34

### 3. Set environment variables (Windows)
Open: System Properties → Environment Variables → System variables

Add new:
  ANDROID_HOME = C:\Users\YourName\AppData\Local\Android\Sdk
  JAVA_HOME    = C:\Program Files\Android\Android Studio\jbr

Add to PATH:
  %ANDROID_HOME%\platform-tools
  %ANDROID_HOME%\tools\bin

### 4. Install React Native CLI
```
npm install -g @react-native-community/cli
```

---

## Build the APK

Open a terminal in THIS folder:

```bash
# Install JS dependencies
npm install

# Build the APK directly with Gradle (no device needed)
cd android
gradlew.bat assembleRelease
```

APK location:
```
android\app\build\outputs\apk\release\app-release.apk
```

---

## Install on Android phones

Copy the APK to each phone and tap to install.
First time: Android will ask to "Allow from this source" — tap Allow.

---

## If it doesn't build

**"SDK location not found"** — create file `android/local.properties`:
```
sdk.dir=C:\\Users\\YourName\\AppData\\Local\\Android\\Sdk
```

**"JAVA_HOME not found"** — set JAVA_HOME to the jbr folder inside Android Studio:
```
C:\Program Files\Android\Android Studio\jbr
```

**Gradle download slow** — first build downloads Gradle (~150MB). Let it finish.
Subsequent builds are fast (under 1 minute).

---

## Notes

- This is a pure React Native app with NO Expo dependency
- No EAS account, no cloud builds, no paid services
- Works 100% offline once node_modules are installed
- Same APK runs on all Android phones (Android 6.0+)
