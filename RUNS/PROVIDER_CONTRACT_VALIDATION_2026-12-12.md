# LAB provider contract validation — 2026-12-12

Repository: `SmartVoltISA/--AGI-Lab`  
Branch: `integration/provider-runner-contract-2026-12-12`  
PR: [#1](https://github.com/SmartVoltISA/--AGI-Lab/pull/1)  
Validated commit: `4a46e2703e79d3d731d01a902031b95f60bc212b`  
Workflow: `LAB provider contract`, run `48965888033`

## Result: PASS

- Provider contract tests: **6 passed**.
- Fixture runner smoke test: PASS; classification `NOT_PROVEN`.
- Provider subprocess smoke test: PASS; classification `NOT_PROVEN`.
- Canonical write-back assertion: PASS; manifest explicitly sets `canonical_writeback=false`.
- Provider candidate is never promoted to `VERIFIED_SOLUTION`.

## Implemented

- `--provider path/to/provider.py` is now a real CLI path.
- JSON request is sent on stdin; exactly one JSON object is expected on stdout.
- Candidate schema is closed and bounded; candidate count, string sizes, dependency count, stdout and provider source sizes are limited.
- Timeout and subprocess exit failures are rejected.
- Provider cannot claim authorization, execution, tool capability, canonical write-back or verification.
- Provider source SHA-256 is recorded in the run manifest.
- Example provider and CI workflow are included.

## Security limitation

The subprocess boundary is **not a sandbox**. Provider code runs with the current OS user's permissions. Do not run untrusted provider code on a host with secrets or privileged credentials; use a separately restricted container/VM. The runner itself makes no network calls.

No canonical repository or SPACE state is modified by a LAB run.
