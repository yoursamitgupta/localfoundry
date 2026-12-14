# Security Policy & Zero-Egress Guarantee

## Data Privacy & Zero-Egress Statement
This repository is engineered for **100% local / private Tailscale-mesh execution** with zero unauthorized external telemetry, outbound cloud LLM calls, or raw PII logging.

## Threat Model & Guardrails
- Private LAN, localhost, and Tailscale (`100.64.0.0/10`) inference traffic automatically bypasses corporate/system HTTP proxies (`trust_env=False`) to prevent unintended egress.
- Never expose `edge-llm-forge serve` (`0.0.0.0:8090`) directly to the public internet without a private VPN (Tailscale / WireGuard) or reverse-proxy authentication.
- Keep private node IPs in local untracked `config/nodes.local.yaml` files rather than committing them to public repos.

## Supported Versions & Vulnerability Disclosure
| Version | Supported |
| :--- | :--- |
| `main` / latest | Yes |

Please report security vulnerabilities privately to **amitgupta.tci@gmail.com** (48-hour acknowledgment SLA).
