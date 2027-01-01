import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { TEST_KEY } from '../helpers/telemetry';

// Runs the real release scripts. Each run ends at the telemetry check or at the guard right after it
// (a keystore that does not exist, a malformed certificate), long before anything is built.
const mobile = fileURLToPath(new URL('../../apps/mobile/', import.meta.url));
const VALID = { EXPO_PUBLIC_TELEMETRY_ENDPOINT: 'https://telemetry.test', EXPO_PUBLIC_TELEMETRY_KEY: TEST_KEY };
const scripts = {
  'release-android.sh': {
    env: { ANDROID_UPLOAD_KEYSTORE: '/nonexistent/upload.jks', ANDROID_UPLOAD_KEYSTORE_PASSWORD: 'unused' },
    nextGuard: /Upload keystore not found/,
  },
  'release-ios.sh': {
    env: { ASC_KEY_ID: 'unused', ASC_ISSUER_ID: 'unused', ASC_KEY_PATH: '/nonexistent/key.p8', IOS_SIGNING_CERTIFICATE: 'malformed' },
    nextGuard: /IOS_SIGNING_CERTIFICATE must be/,
  },
};
const clean = Object.fromEntries(Object.entries(process.env).filter(([name]) => !name.startsWith('EXPO_PUBLIC_')));

function release(script: keyof typeof scripts, telemetry: Record<string, string>) {
  const run = spawnSync('bash', [`scripts/${script}`], {
    cwd: mobile, encoding: 'utf8', timeout: 60_000,
    // Node passes coverage on to child processes unless it is unset here. The check loads the app's source in its own
    // process, and those extra copies break the app's 100% coverage gate.
    env: { ...clean, NODE_V8_COVERAGE: undefined, APP_BUILD_NUMBER: '1', ...scripts[script].env, ...telemetry },
  });
  const output = run.stdout + run.stderr;
  assert.equal(run.status, 1, output);
  assert.ok(!output.includes(TEST_KEY), 'the key must never be printed');
  return output;
}

for (const script of Object.keys(scripts) as (keyof typeof scripts)[]) {
  const { nextGuard } = scripts[script];

  test(`${script} stops without valid telemetry settings`, () => {
    const blocked: [Record<string, string>, RegExp][] = [
      [{}, /Missing telemetry settings: EXPO_PUBLIC_TELEMETRY_ENDPOINT, EXPO_PUBLIC_TELEMETRY_KEY\./],
      [{ ...VALID, EXPO_PUBLIC_TELEMETRY_KEY: ' ' }, /Missing telemetry settings: EXPO_PUBLIC_TELEMETRY_KEY\./],
      [{ ...VALID, EXPO_PUBLIC_TELEMETRY_ENDPOINT: 'http://telemetry.test' }, /settings are not valid/],
      [{ ...VALID, EXPO_PUBLIC_TELEMETRY_KEY: `${TEST_KEY}x` }, /settings are not valid/],
      [{ ...VALID, EXPO_PUBLIC_TELEMETRY_ENVIRONMENT: 'staging' }, /must report as production, not staging/],
    ];
    for (const [telemetry, message] of blocked) {
      const output = release(script, telemetry);
      assert.match(output, message);
      assert.doesNotMatch(output, nextGuard);
    }
  });

  test(`${script} continues with valid telemetry settings`, () => {
    assert.match(release(script, VALID), nextGuard);
  });
}
