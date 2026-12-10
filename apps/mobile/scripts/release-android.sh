#!/usr/bin/env bash
# Build a signed Google Play bundle (.aab) on this machine.
#
#   set -a; source ~/.config/kinh-tang-pali/store.env; set +a
#   # ANDROID_UPLOAD_KEYSTORE_PASSWORD is required
#   APP_BUILD_NUMBER=5 scripts/release-android.sh
#
# The upload key lives outside the repository (default ~/.config/kinh-tang-pali/upload-keystore.jks)
# and its password in the mode-0600 store.env file, outside the repository.
# Google re-signs with the app signing key it holds (Play App Signing); losing the upload key
# means asking Play support to reset it, so keep a backup of both.
set -euo pipefail
cd "$(dirname "$0")/.."

: "${APP_BUILD_NUMBER:?Set APP_BUILD_NUMBER higher than the last versionCode uploaded to Play}"
: "${ANDROID_UPLOAD_KEYSTORE_PASSWORD:?Source ~/.config/kinh-tang-pali/store.env first}"
export EXPO_PUBLIC_APP_VARIANT=production
keystore="${ANDROID_UPLOAD_KEYSTORE:-$HOME/.config/kinh-tang-pali/upload-keystore.jks}"
[[ -f "$keystore" ]] || { echo "Upload keystore not found: $keystore" >&2; exit 1; }
keystore_password="$ANDROID_UPLOAD_KEYSTORE_PASSWORD"
export ANDROID_UPLOAD_KEYSTORE="$keystore"
export JAVA_HOME="${JAVA_HOME_21:-$(/usr/libexec/java_home -v 21)}"

npm --prefix ../.. run source:sync:manifest
npm --prefix ../.. run mobile:database
./node_modules/.bin/expo prebuild --platform android --clean --no-install

# Keep signing values in the child process environment, never in command arguments.
(cd android && python3 ../scripts/run-signed-gradle.py ./gradlew --no-daemon :app:bundleRelease)

out="build/release"
mkdir -p "$out"
aab="$out/kinh-tang-pali-android-$APP_BUILD_NUMBER.aab"
cp android/app/build/outputs/bundle/release/app-release.aab "$aab"

# Refuse to hand over a bundle that is not signed by the upload key.
expected="$(KS_PW="$keystore_password" "$JAVA_HOME/bin/keytool" -list -v -keystore "$keystore" -storepass:env KS_PW | awk '/SHA256:/ && !n++ {print $2}')"
actual="$("$JAVA_HOME/bin/keytool" -printcert -jarfile "$aab" | awk '/SHA256:/ && !n++ {print $2}')"
if [[ -z "$expected" || "$actual" != "$expected" ]]; then
  echo "Bundle signer $actual does not match the upload key $expected" >&2
  exit 1
fi
shasum -a 256 "$aab"
echo "Signed by upload key $actual"
