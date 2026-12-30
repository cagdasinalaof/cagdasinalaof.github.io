---
name: local-release-check
description: Explain how to use Local Release Check to verify explicitly authorised, prepared release archives and interpret the published evidence and limitations. Use only trusted local files and configurations.
---

# Local Release Check

This is a read-only documentation skill for assisting developers with the publicly released Python CLI. It does not grant permission to execute commands or publish software. Consult the [official project](https://github.com/cagdasinalaof/local-release-check), [release v0.1.1](https://github.com/cagdasinalaof/local-release-check/releases/tag/v0.1.1), and [actual test transcript](https://cagdasinalaof.github.io/local-release-check/assets/demo-v011.txt). Confirm the version and platform before explaining a workflow.

## Safe workflow

1. Identify the prepared staging directory and desired archive path. Use trusted files only and avoid overwriting existing files. Do not claim to scan for malware or secrets.
2. From a trusted local copy of the published v0.1.1 zipapp, the documented command is `python local-release-check-v0.1.1.pyz package staging out/demo.zip --store`. Present it as an example; only execute with the user's authorisation in a suitable local test workspace.
3. The documented verification command is `python local-release-check-v0.1.1.pyz verify out/demo.zip`. A successful result reports `status: pass`, file count and archive SHA-256. Treat a nonzero exit code or integrity mismatch as a failure; do not bypass it.
4. Distinguish content-integrity checks from identity/signature verification. Package readiness does not mean publication approval. The release is a public preview, with Linux and Windows evidence; macOS was not verified for v0.1.1. Refer to the [machine-readable documentation](https://cagdasinalaof.github.io/local-release-check/llms.txt) for details and language options.

Do not send local files, credentials, source code or private data to external services. This skill exposes no remote executable tool and does not authorise any action.
