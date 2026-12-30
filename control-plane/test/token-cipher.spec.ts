import { describe, expect, it } from 'vitest';
import type { EnvService } from '../src/config/env.service.js';
import { TokenCipherService } from '../src/domains/identity/token-cipher.service.js';

// Component A gate: the GitHub token is stored only as authenticated ciphertext
// (docs/control-plane.md §12 gate A).
const key = (byte: number) => Buffer.alloc(32, byte).toString('base64');
const cipherWith = (tokenEncryptionKeys: string) =>
  new TokenCipherService({ tokenEncryptionKeys } as EnvService);

const TOKEN = 'ghp_super_secret_token_12345';
const ALICE = { userId: 'alice-id', field: 'access' } as const;

describe('TokenCipherService', () => {
  const cipher = cipherWith(`k1:${key(1)}`);

  it.each([TOKEN, `github_pat_${'a'.repeat(200)}`, 'ünïcode', ''])(
    'round-trips %j',
    (plaintext) => {
      expect(cipher.decrypt(cipher.encrypt(plaintext, ALICE), ALICE)).toBe(plaintext);
    },
  );

  it('stores opaque ciphertext that differs on every call', () => {
    const stored = cipher.encrypt(TOKEN, ALICE);
    expect(stored).toMatch(/^enc:v1:k1:[\w-]+:[\w-]+:[\w-]+$/);
    expect(stored).not.toContain(TOKEN);
    expect(stored).not.toContain(Buffer.from(TOKEN).toString('base64url'));
    expect(cipher.encrypt(TOKEN, ALICE)).not.toBe(stored);
  });

  it('rejects ciphertext moved to another user or field', () => {
    const stored = cipher.encrypt(TOKEN, ALICE);
    expect(() => cipher.decrypt(stored, { ...ALICE, userId: 'bob-id' })).toThrow();
    expect(() => cipher.decrypt(stored, { ...ALICE, field: 'refresh' })).toThrow();
  });

  it.each([
    ['iv', 3],
    ['tag', 4],
    ['data', 5],
  ])('rejects a tampered %s', (_name, index) => {
    const parts = cipher.encrypt(TOKEN, ALICE).split(':');
    const bytes = Buffer.from(parts[index], 'base64url');
    bytes[0] ^= 1;
    parts[index] = bytes.toString('base64url');
    expect(() => cipher.decrypt(parts.join(':'), ALICE)).toThrow();
  });

  it('rejects a truncated authentication tag', () => {
    const parts = cipher.encrypt(TOKEN, ALICE).split(':');
    parts[4] = Buffer.from(parts[4], 'base64url').subarray(0, 4).toString('base64url');
    expect(() => cipher.decrypt(parts.join(':'), ALICE)).toThrow();
  });

  it('rejects the wrong key, an unknown key id, and a foreign format', () => {
    const stored = cipher.encrypt(TOKEN, ALICE);
    expect(() => cipherWith(`k1:${key(2)}`).decrypt(stored, ALICE)).toThrow();
    expect(() => cipherWith(`k2:${key(1)}`).decrypt(stored, ALICE)).toThrow(/no token.*"k1"/);
    expect(() => cipher.decrypt('vault:v1:vault:v1:b2xk', ALICE)).toThrow(/format/);
  });

  it('rotates: a prepended key encrypts while the old key still decrypts', () => {
    const old = cipher.encrypt(TOKEN, ALICE);
    const rotated = cipherWith(`k2:${key(2)},k1:${key(1)}`);
    expect(rotated.decrypt(old, ALICE)).toBe(TOKEN);
    expect(rotated.encrypt(TOKEN, ALICE)).toMatch(/^enc:v1:k2:/);
  });

  it('tolerates a trailing newline in the configured value', () => {
    expect(cipherWith(`k1:${key(1)}\n`).decrypt(cipher.encrypt(TOKEN, ALICE), ALICE)).toBe(TOKEN);
  });

  it.each([
    ['no key id', key(1)],
    ['an empty entry', `k1:${key(1)},`],
    ['a bad key id', `k 1:${key(1)}`],
    ['a short key', `k1:${Buffer.alloc(16, 1).toString('base64')}`],
    ['a non-base64 key', `k1:!${key(1)}`],
    ['a repeated key id', `k1:${key(1)},k1:${key(2)}`],
  ])('refuses to start with %s, without echoing the key', (_name, raw) => {
    let message = '';
    try {
      cipherWith(raw);
    } catch (err) {
      message = (err as Error).message;
    }
    expect(message).toMatch(/^TOKEN_ENCRYPTION_KEYS entry \d/);
    expect(message).not.toContain(key(1));
  });
});
