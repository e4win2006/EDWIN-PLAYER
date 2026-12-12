# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in **Edwin Media Player**—especially in the **Document Media Decoder**, archive extraction, path handling, or **EMP Media Server**—please **do not** open a public GitHub issue.

Instead, report it privately to:
- **Email**: `edwintomjoseph41@gmail.com`

Include reproduction steps, affected version/commit, and impact assessment.

## Security Design Commitments

- Every document, archive, encoded payload, and stream URL is treated as untrusted input ([emp/core/security.py](emp/core/security.py)).
- Extracted payloads are never executed; decompression bombs and path traversal are actively blocked.
- Unknown ciphertext is never claimed to be decryptable with a password alone.
