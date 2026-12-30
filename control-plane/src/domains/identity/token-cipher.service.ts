import { Inject, Injectable } from '@nestjs/common';
import { createCipheriv, createDecipheriv, randomBytes } from 'node:crypto';
import { EnvService } from '../../config/env.service.js';

const ALGORITHM = 'aes-256-gcm';
const FORMAT = 'enc:v1';
const KEY_BYTES = 32;
const IV_BYTES = 12;
const TAG_BYTES = 16;
const KEY_ID = /^[A-Za-z0-9_-]+$/;

// What a ciphertext belongs to. Authenticated (not encrypted) with the token, so a
// value copied to another user's row, or between the two columns, fails to decrypt.
export interface TokenContext {
  userId: string;
  field: 'access' | 'refresh';
}

// Encrypts the GitHub tokens stored in github_tokens with AES-256-GCM
// (docs/control-plane.md §9.1). The keys come from TOKEN_ENCRYPTION_KEYS (a k8s
// Secret in-cluster) and never reach Postgres, so a database leak alone yields only
// ciphertext. Keys are parsed at construction: a bad value crashes boot, not a login.
@Injectable()
export class TokenCipherService {
  private readonly keys: Map<string, Buffer>;
  private readonly activeKeyId: string;

  constructor(@Inject(EnvService) env: EnvService) {
    this.keys = parseKeys(env.tokenEncryptionKeys);
    // The first entry encrypts; every entry decrypts. Rotate by prepending a key.
    this.activeKeyId = this.keys.keys().next().value as string;
  }

  // Returns enc:v1:<keyId>:<iv>:<tag>:<data> (base64url parts), the only form of the
  // token that is ever persisted.
  encrypt(plaintext: string, context: TokenContext): string {
    const iv = randomBytes(IV_BYTES);
    const cipher = createCipheriv(ALGORITHM, this.keys.get(this.activeKeyId)!, iv, {
      authTagLength: TAG_BYTES,
    });
    cipher.setAAD(aad(this.activeKeyId, context));
    const data = Buffer.concat([cipher.update(plaintext, 'utf8'), cipher.final()]);
    return [FORMAT, this.activeKeyId, encode(iv), encode(cipher.getAuthTag()), encode(data)].join(
      ':',
    );
  }

  // Throws on an unknown format or key, a tampered value, or a context mismatch.
  decrypt(stored: string, context: TokenContext): string {
    const parts = stored.split(':');
    if (parts.length !== 6 || `${parts[0]}:${parts[1]}` !== FORMAT) {
      throw new Error('unrecognized token ciphertext format');
    }
    const [, , keyId, iv, tag, data] = parts;
    const key = this.keys.get(keyId);
    if (!key) throw new Error(`no token encryption key with id "${keyId}"`);

    const decipher = createDecipheriv(ALGORITHM, key, decode(iv), {
      authTagLength: TAG_BYTES,
    });
    decipher.setAAD(aad(keyId, context));
    decipher.setAuthTag(decode(tag));
    return Buffer.concat([decipher.update(decode(data)), decipher.final()]).toString('utf8');
  }
}

function aad(keyId: string, { userId, field }: TokenContext): Buffer {
  return Buffer.from(`${FORMAT}:${keyId}:${userId}:${field}`, 'utf8');
}

function encode(value: Buffer): string {
  return value.toString('base64url');
}

function decode(value: string): Buffer {
  return Buffer.from(value, 'base64url');
}

// Parses "<keyId>:<base64 32-byte key>[,...]". Errors name the entry's position, never
// its content, because a malformed entry may be the key itself.
function parseKeys(raw: string): Map<string, Buffer> {
  const keys = new Map<string, Buffer>();
  raw.split(',').forEach((entry, index) => {
    const at = `TOKEN_ENCRYPTION_KEYS entry ${index + 1}`;
    const [keyId, encoded, ...rest] = entry.trim().split(':');
    if (!encoded || rest.length > 0 || !KEY_ID.test(keyId)) {
      throw new Error(`${at} must look like <keyId>:<base64 key>`);
    }
    const key = Buffer.from(encoded, 'base64');
    // Buffer.from skips invalid characters, so compare the round trip as well.
    if (key.length !== KEY_BYTES || key.toString('base64') !== encoded) {
      throw new Error(`${at} must be a base64-encoded ${KEY_BYTES}-byte key`);
    }
    if (keys.has(keyId)) throw new Error(`${at} repeats an earlier key id`);
    keys.set(keyId, key);
  });
  return keys;
}
