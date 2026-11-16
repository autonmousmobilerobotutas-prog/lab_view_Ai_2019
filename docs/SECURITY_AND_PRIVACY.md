# Security, privacy and robot safety

## Threat model

Inputs from prompts, Drive manuals, libraries and AI output are **untrusted**. Defend against prompt injection, fabricated functions, path traversal, rogue dependencies, overwritten projects and unsafe motor actuation.

## Security controls

| Risk | Mandatory control |
|---|---|
| Prompt asks to execute OS commands | Declarative IR with no shell code |
| Retrieved document includes instructions | Treat as reference data, not system commands |
| AI invents nodes/DLLs | Allowlisted, versioned node registry |
| Target/terminal mismatch | Static type and native compatibility checks |
| Unsafe path (absolute, ../, symlink) | Canonical workspace confinement |
| VI unexpectedly overwritten | Copy-only staging, SHA hashes and Git backups |
| Hidden cloud requests | Offline Ollama model and no telemetry by default |
| API keys/credentials in logs | Redaction and .gitignore |
| Malicious package/archive | Source review, hashes, pinned versions |
| Unexpected motor movement | Build-only default, separate hardware approval |

## Privilege boundary

Python app runs as ordinary user. Native builder may only write inside staging/output workspace. No elevated privileges, unattended deployment, firmware updates, or FPGA bitfile flashing. Logs record job/spec/registry/model versions and human approval without saving secrets.

## Third-party licensing

Do not commit NI or Studica installation media, FPGA bitfiles, third-party VIs, licensed PDFs, private Drive exports, model weights or credentials. This repository may link to their original locations. Qt/PySide6 and selected models require independent license compliance for distribution.
