# Security policy

## Supported versions

| Version | Supported |
|---|---|
| `v1.x` (latest minor) | ✅ |
| previous major | security fixes for 90 days after a new major |

## Reporting a vulnerability

Please **do not open a public issue**. Use GitHub's private vulnerability
reporting (Security tab → "Report a vulnerability") on this repository.
Include the affected workflow/action, version, and a minimal reproduction.
You will get an acknowledgement within 7 days.

## Scope

In scope: anything that lets a caller, a pull request author or a compromised
dependency obtain secrets or write tokens, bypass a security gate silently,
inject commands through inputs, or push/deploy unscanned artifacts.

The platform's own controls are described in [docs/security.md](docs/security.md).
