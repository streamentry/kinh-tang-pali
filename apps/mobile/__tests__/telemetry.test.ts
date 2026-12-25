import type { TelemetryHandle } from '../../../src/lib/telemetry/controller';
import type { ProgressStore } from '../src/storage-core';
import identity from '../app-identity.json';

const mockStart = jest.fn();
let mockRandom: unknown = (count: number) => new Uint8Array(count);
jest.mock('../../../src/lib/telemetry/controller', () => ({ NO_TELEMETRY: { available: false }, startTelemetry: mockStart }));
jest.mock('expo-crypto', () => ({ get getRandomBytes() { if (mockRandom === 'missing') throw new Error('No native module'); return mockRandom; } }));

/** The published test vector's key (tests/helpers/telemetry.ts), never a real one. */
const CONFIGURED = { EXPO_PUBLIC_TELEMETRY_ENDPOINT: 'https://telemetry.test', EXPO_PUBLIC_TELEMETRY_KEY: 'AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8' };
const originalEnv = process.env;
const running = { available: true } as TelemetryHandle;

/** The build configuration is read once at import, so each case loads a fresh module on the device it describes. */
function load({ env = CONFIGURED as Record<string, string>, os = 'ios', isPad = false, width = 390 } = {}) {
  jest.resetModules();
  process.env = { ...originalEnv, ...env };
  const reactNative = require('react-native') as typeof import('react-native');
  jest.replaceProperty(reactNative.Platform, 'OS', os as 'ios');
  Object.defineProperty(reactNative.Platform, 'isPad', { configurable: true, value: isPad });
  jest.spyOn(reactNative.Dimensions, 'get').mockReturnValue({ width, height: 844, scale: 1, fontScale: 1 });
  const { nativeTelemetry } = require('../src/telemetry') as typeof import('../src/telemetry');
  return { nativeTelemetry, reactNative };
}
const createStore = () => ({
  getPreferenceText: jest.fn(() => 'saved'), setPreferenceText: jest.fn(), removePreferenceText: jest.fn(),
}) as unknown as jest.Mocked<ProgressStore>;

beforeEach(() => { mockRandom = (count: number) => new Uint8Array(count); mockStart.mockReturnValue(running); });
afterEach(() => { process.env = originalEnv; });

test('a build without configuration never starts telemetry', () => {
  const { nativeTelemetry } = load({ env: {} });
  expect(nativeTelemetry(createStore(), 'vi').available).toBe(false);
  expect(mockStart).not.toHaveBeenCalled();
});

test('a configured build starts once per store and keeps its data in that store', () => {
  const { nativeTelemetry } = load();
  const store = createStore();
  expect(nativeTelemetry(store, 'vi')).toBe(running);
  expect(nativeTelemetry(store, 'vi')).toBe(running);
  expect(mockStart).toHaveBeenCalledTimes(1);
  const { storage, crypto, metadata, platform } = mockStart.mock.calls[0][0];
  expect(platform).toBe('ios');
  expect(metadata).toMatchObject({ version: identity.version, locale: 'vi', device: 'phone' });
  expect(storage.get('k')).toBe('saved');
  storage.set('k', 'v');
  storage.remove('k');
  expect(store.setPreferenceText).toHaveBeenCalledWith('k', 'v');
  expect(store.removePreferenceText).toHaveBeenCalledWith('k');
  expect(crypto.randomUUID()).toBe('00000000-0000-4000-8000-000000000000');
});

test.each([
  [{ os: 'ios', isPad: true }, 'ios', 'tablet'],
  [{ os: 'android', width: 390 }, 'android', 'phone'],
  [{ os: 'android', width: 800 }, 'android', 'tablet'],
  [{ os: 'windows', width: 390 }, 'other', 'phone'],
])('%j is reported as %s %s', (device, platform, kind) => {
  const { nativeTelemetry } = load(device);
  nativeTelemetry(createStore(), 'en');
  expect(mockStart.mock.calls[0][0]).toMatchObject({ platform, metadata: { device: kind } });
});

test('sessions follow the app state, and stopping removes the listener', () => {
  const { nativeTelemetry, reactNative } = load();
  const remove = jest.fn();
  let change: ((state: string) => void) | undefined;
  jest.spyOn(reactNative.AppState, 'addEventListener').mockImplementation((_type, listener) => {
    change = listener as typeof change;
    return { remove } as never;
  });
  nativeTelemetry(createStore(), 'en');
  const client = { foreground: jest.fn(), background: jest.fn(), heartbeat: jest.fn() };
  const lifecycle = mockStart.mock.calls[0][0].lifecycle(client);
  lifecycle.start();
  change?.('active');
  change?.('background');
  expect(client.foreground).toHaveBeenCalled();
  expect(client.background).toHaveBeenCalledTimes(1);
  lifecycle.stop();
  expect(remove).toHaveBeenCalledTimes(1);
});

test.each([['missing'], [undefined]])('an older binary without secure random (%s) runs without telemetry', random => {
  mockRandom = random;
  const { nativeTelemetry } = load();
  expect(nativeTelemetry(createStore(), 'en').available).toBe(false);
  expect(mockStart).not.toHaveBeenCalled();
});

test('a telemetry failure never reaches the app', () => {
  mockStart.mockImplementation(() => { throw new Error('Storage damaged'); });
  const { nativeTelemetry } = load();
  expect(nativeTelemetry(createStore(), 'en').available).toBe(false);
});
