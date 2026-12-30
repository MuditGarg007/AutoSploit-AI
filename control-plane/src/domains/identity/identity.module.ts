import { Module } from '@nestjs/common';
import { IdentityController } from './identity.controller.js';
import { IdentityService } from './identity.service.js';
import { TokenCipherService } from './token-cipher.service.js';

// A · Identity — GitHub OAuth handshake (login IS the consent record), session
// issuance, and GitHub-token encryption. Other slices read a token only through
// IdentityService.getGithubToken, so the cipher is not exported — no other slice
// writes a user or token (docs/control-plane.md §4.A).
@Module({
  controllers: [IdentityController],
  providers: [IdentityService, TokenCipherService],
  exports: [IdentityService],
})
export class IdentityModule {}
