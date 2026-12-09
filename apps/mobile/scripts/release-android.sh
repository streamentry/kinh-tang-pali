#!/usr/bin/env bash
# Build a signed Google Play bundle (.aab) on this machine.
#
#   APP_BUILD_NUMBER=2 scripts/release-android.sh
#
# The upload key lives outside the repository (default ~/.config/kinh-tang-pali/upload-keystore.jks)
# and its password in the macOS Keychain (service kinh-tang-pali-android-upload-keystore).
# Google re-signs with the app signing key it holds (Play App Signing); losing the upload key
# means asking Play support to reset it, so keep a backup of both.
set -euo pipefail
cd "$(dirname "$0")/.."

: "${APP_BUILD_NUMBER:?Set APP_BUILD_NUMBER higher than the last versionCode uploaded to Play}"
export EXPO_PUBLIC_APP_VARIANT=production
keystore="${ANDROID_UPLOAD_KEYSTORE:-$HOME/.config/kinh-tang-pali/upload-keystore.jks}"
[[ -f "$keystore" ]] || { echo "Upload keystore not found: $keystore" >&2; exit 1; }
keychain_value="$(security find-generic-password -s kinh-tang-pali-android-upload-keystore -a upload -w)"
export JAVA_HOME="${JAVA_HOME_21:-$(/usr/libexec/java_home -v 21)}"

npm --prefix ../.. run source:sync:manifest
npm --prefix ../.. run mobile:database
./node_modules/.bin/expo prebuild --platform android --clean --no-install

# Signing values go through the environment, not argv, so they never show in `ps`.
(cd android && env \
  "ORG_GRADLE_PROJECT_android.injected.signing.store.file=$keystore" \
  "ORG_GRADLE_PROJECT_android.injected.signing.store.password=$keychain_value" \
  "ORG_GRADLE_PROJECT_android.injected.signing.key.alias=upload" \
  "ORG_GRADLE_PROJECT_android.injected.signing.key.password=$keychain_value" \
  ./gradlew --no-daemon :app:bundleRelease)

out="build/release"
mkdir -p "$out"
aab="$out/kinh-tang-pali-android-$APP_BUILD_NUMBER.aab"
cp android/app/build/outputs/bundle/release/app-release.aab "$aab"

# Refuse to hand over a bundle that is not signed by the upload key.
expected="$(KS_PW="$keychain_value" "$JAVA_HOME/bin/keytool" -list -v -keystore "$keystore" -storepass:env KS_PW | awk '/SHA256:/ && !n++ {print $2}')"
actual="$("$JAVA_HOME/bin/keytool" -printcert -jarfile "$aab" | awk '/SHA256:/ && !n++ {print $2}')"
if [[ -z "$expected" || "$actual" != "$expected" ]]; then
  echo "Bundle signer $actual does not match the upload key $expected" >&2
  exit 1
fi
shasum -a 256 "$aab"
echo "Signed by upload key $actual"
