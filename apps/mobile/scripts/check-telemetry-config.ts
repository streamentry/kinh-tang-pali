/**
 * Stops a store build that would ship without usage statistics. The app treats a missing or malformed configuration
 * as "send nothing" and hides the switch in Settings, so such a release looks fine and reports nothing.
 *
 * Uses the app's own rules. Never prints a value: the key must not reach a terminal log.
 */
import { nativeTelemetryConfig, nativeTelemetryEnvironment } from '../src/telemetry-config';

const env = process.env;
const fail = (problem: string) => {
  console.error(`${problem}\nExport EXPO_PUBLIC_TELEMETRY_ENDPOINT, EXPO_PUBLIC_TELEMETRY_KEY and (optional) `
    + 'EXPO_PUBLIC_TELEMETRY_KID before a store build. See docs/mobile-app.md.');
  process.exit(1);
};

const missing = ['EXPO_PUBLIC_TELEMETRY_ENDPOINT', 'EXPO_PUBLIC_TELEMETRY_KEY'].filter(name => !env[name]?.trim());
if (missing.length) fail(`Missing telemetry settings: ${missing.join(', ')}.`);
if (!nativeTelemetryConfig({
  endpoint: env.EXPO_PUBLIC_TELEMETRY_ENDPOINT, key: env.EXPO_PUBLIC_TELEMETRY_KEY, kid: env.EXPO_PUBLIC_TELEMETRY_KID,
})) fail('Telemetry settings are not valid: the endpoint must be a plain https URL, the key 43 base64url characters, the kid 1-32 characters.');

const environment = nativeTelemetryEnvironment({
  dev: false, variant: env.EXPO_PUBLIC_APP_VARIANT, override: env.EXPO_PUBLIC_TELEMETRY_ENVIRONMENT,
});
if (environment !== 'production') fail(`A store build must report as production, not ${environment}. Unset EXPO_PUBLIC_TELEMETRY_ENVIRONMENT.`);
console.log('Telemetry settings are present and valid.');
