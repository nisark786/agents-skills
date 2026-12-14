---
name: security
description: Threat model and secure applications, identity, authorization, uploads, webhooks, secrets, dependencies and CI supply chain.
---

# security

Read [governance](../../AGENTS.md), [frontend auth](../../frontend/authentication-patterns.md), [backend auth](../../backend/authentication.md). Inventory assets, actors, trust boundaries, abuse cases and control owners. Use OWASP ASVS as risk-based verification, not an unsupported compliance claim. Default deny, authorize each object/tenant, validate untrusted input, protect CSRF/XSS/SSRF, restrict egress, use established crypto and secure session lifecycles. Never store browser credentials in persistent storage or log secrets. Use Argon2id for new password hashes, MFA/recovery policy, rate limits and replay detection. Apply least privilege, rotated secrets, audited privileged actions and tamper-evident logs where required. Check dependency source, license, maintenance and advisories; lock versions, pin CI actions to reviewed SHAs, generate SBOM and verify provenance where applicable. Test negative cases, race conditions and failure behavior. References: [ASVS](https://owasp.org/www-project-application-security-verification-standard/), [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), [NIST SSDF](https://csrc.nist.gov/projects/ssdf), [SLSA](https://slsa.dev/).
