# EXP-0013 Local Runner

Safe local execution harness for `EXP-0013_MILLENNIUM_ORGANISM`.

The runner records candidate branches, falsification checks, verification status, provenance and security-gate results. It does **not** claim to solve a Millennium Problem.

## Modes

Fixture smoke test:

```bash
python3 RUNNER/runner.py --fixture
```

Explicit local provider:

```bash
python3 RUNNER/runner.py --provider path/to/provider.py --problem NAVIER_STOKES --max-candidates 16 --provider-timeout 30
```

The provider receives one JSON request on stdin and must write exactly one JSON object to stdout:

```json
{"candidates":[{"id":"C-1","claim":"...","argument":"...","dependencies":[],"status":"CANDIDATE"}]}
```

The provider cannot assign VERIFIED status, authorization, execution capability or canonical write-back. Unknown candidates remain NOT_PROVEN unless an independent verifier establishes otherwise. Contract: `RUNNER/provider_contract.json`.

## Security boundary

- Provider invocation is explicit; no provider is selected by default.
- The runner uses a subprocess without a shell, a timeout and bounded input/output.
- **This is not a sandbox.** The provider runs with the current operating-system user's permissions. Do not execute untrusted provider code on a host containing secrets or privileged credentials. Use a separately restricted container/VM for genuinely untrusted code.
- The runner itself makes no network calls.
- Results are written only below the selected run directory.
- No writes to canonical SPACE or `--AGI`.
- Provider output is untrusted evidence, never proof or authority.

## Outputs

Each run creates `manifest.json`, `candidates.jsonl`, `falsification.jsonl`, `verification.jsonl`, `security.jsonl`, `evidence-ledger.jsonl` and `conclusion.md`.

Fixture mode intentionally includes planted logical errors. The fixture verifier checks lifecycle behavior and known failure modes; it is not a formal proof checker.

## Tests

```bash
python3 -m unittest discover -s RUNNER -p 'test_*.py' -v
```
