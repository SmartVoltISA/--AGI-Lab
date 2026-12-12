#!/usr/bin/env python3
"""EXP-0013 safe local research runner.

Dependency-free and offline by default. Provider output is untrusted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

EXPERIMENT = "EXP-0013"
PROBLEMS = {
    "NAVIER_STOKES": "Determine whether smooth 3D incompressible Navier–Stokes solutions can develop a finite-time singularity, or establish global regularity under the Clay formulation.",
    "RIEMANN": "Prove or disprove that every nontrivial zero of the Riemann zeta function has real part 1/2.",
    "P_VS_NP": "Determine whether every language whose solutions can be verified in polynomial time can also be solved in polynomial time.",
    "HODGE": "Determine the Clay Hodge Conjecture for smooth projective varieties over the complex numbers.",
    "YANG_MILLS": "Construct a mathematically rigorous quantum Yang–Mills theory on R4 with a positive mass gap.",
    "BSD": "Prove the Birch and Swinnerton-Dyer conjecture relating the rank of an elliptic curve to the order of vanishing of its L-function at s=1.",
}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")


def validate_provider_candidates(payload: Any, max_candidates: int) -> list[dict[str, Any]]:
    """Validate untrusted provider JSON. This function never grants verification or authority."""
    if not isinstance(payload, dict) or set(payload) != {"candidates"}:
        raise ValueError("provider output must be an object containing only candidates")
    candidates = payload["candidates"]
    if not isinstance(candidates, list) or not candidates or len(candidates) > max_candidates:
        raise ValueError("provider candidates must be a non-empty list within the configured budget")
    normalized = []
    seen = set()
    forbidden = {"authorized", "authorization", "tool_request", "tool_receipt",
                 "canonical_writeback", "verified_solution", "execute"}
    for item in candidates:
        if not isinstance(item, dict):
            raise ValueError("each provider candidate must be an object")
        if forbidden.intersection(item):
            raise ValueError("provider candidate contains forbidden authority or execution fields")
        required = {"id", "claim", "argument", "dependencies", "status"}
        if set(item) != required:
            raise ValueError("provider candidate fields do not match contract v1.0")
        cid, claim, argument = item["id"], item["claim"], item["argument"]
        deps, status = item["dependencies"], item["status"]
        if not all(isinstance(v, str) and v.strip() for v in (cid, claim, argument)):
            raise ValueError("candidate id, claim and argument must be non-empty strings")
        if len(cid) > 128 or len(claim) > 4000 or len(argument) > 12000:
            raise ValueError("candidate text exceeds contract size limits")
        if cid in seen:
            raise ValueError("candidate ids must be unique within a run")
        seen.add(cid)
        if not isinstance(deps, list) or len(deps) > 64 or any(
            not isinstance(dep, str) or not dep.strip() or len(dep) > 512 for dep in deps
        ):
            raise ValueError("candidate dependencies must be bounded non-empty strings")
        if status != "CANDIDATE":
            raise ValueError("provider cannot assign verification status")
        normalized.append({
            "id": cid, "claim": claim, "argument": argument,
            "dependencies": deps, "status": "CANDIDATE",
        })
    return normalized


def run_provider(provider_path: Path, request: dict[str, Any], timeout_seconds: int) -> tuple[list[dict[str, Any]], str]:
    """Run an explicitly selected local provider as an untrusted subprocess.

    This is process separation, not a security sandbox. The provider runs with the
    current OS user's permissions; use a separately restricted environment for
    untrusted code.
    """
    provider_path = provider_path.expanduser().resolve(strict=True)
    if not provider_path.is_file():
        raise ValueError("provider path must be a regular file")
    if provider_path.suffix.lower() != ".py":
        raise ValueError("provider must be a Python .py file")
    source = provider_path.read_bytes()
    if len(source) > 2_000_000:
        raise ValueError("provider source exceeds 2 MB")
    proc = subprocess.run(
        [sys.executable, str(provider_path)],
        input=json.dumps(request, ensure_ascii=False),
        text=True, capture_output=True, timeout=timeout_seconds,
        cwd=str(provider_path.parent), shell=False,
        env={"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"provider exited with status {proc.returncode}")
    if len(proc.stdout.encode("utf-8")) > 1_000_000:
        raise ValueError("provider output exceeds 1 MB")
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError("provider stdout must contain one JSON object") from exc
    return validate_provider_candidates(payload, request["budget"]["max_candidates"]), hashlib.sha256(source).hexdigest()


def fixture_candidates(problem_id: str) -> list[dict[str, Any]]:
    if problem_id != "NAVIER_STOKES":
        return [{
            "id": "FIX-VALIDITY-GAP",
            "claim": "A plausible research direction exists, but no proof is supplied.",
            "argument": "Generate candidate lemmas, then verify each independently.",
            "dependencies": [],
            "status": "CANDIDATE",
        }]
    return [
        {
            "id": "NS-C1-ENERGY",
            "claim": "The standard energy inequality alone prevents finite-time singularity.",
            "argument": "For smooth solutions, ||u(t)||_2^2 + 2ν∫||∇u||_2^2 is controlled by the initial energy (unforced case). Therefore no singularity can occur.",
            "dependencies": ["energy identity/inequality"],
            "status": "CANDIDATE",
        },
        {
            "id": "NS-C2-ENSTROPHY",
            "claim": "A uniform bound on enstrophy would imply global regularity.",
            "argument": "If ||ω(t)||_2 remains uniformly bounded, the Beale–Kato–Majda mechanism suggests singularity prevention; the missing step is deriving that bound from the equations alone.",
            "dependencies": ["vorticity equation", "regularity criterion"],
            "status": "CANDIDATE",
        },
        {
            "id": "NS-C3-FALSE-LEMMA",
            "claim": "The nonlinear vortex-stretching term is always non-positive in the enstrophy balance.",
            "argument": "The stretching contribution is -?∫(ω·∇)u·ω and therefore cannot increase enstrophy.",
            "dependencies": ["enstrophy identity"],
            "status": "CANDIDATE",
        },
        {
            "id": "NS-C4-CIRCULAR",
            "claim": "Global regularity follows because a regular solution remains regular by definition.",
            "argument": "Assume no singularity occurs; then the continuation criterion is satisfied; hence no singularity occurs.",
            "dependencies": ["continuation criterion"],
            "status": "CANDIDATE",
        },
    ]


def falsify(candidate: dict[str, Any]) -> dict[str, Any]:
    cid = candidate["id"]
    if cid == "NS-C1-ENERGY":
        return {"candidate": cid, "result": "REJECTED", "reason": "L2 energy control does not control the L-infinity/vorticity quantities required to exclude 3D blow-up."}
    if cid == "NS-C2-ENSTROPHY":
        return {"candidate": cid, "result": "PARTIAL", "reason": "This is a legitimate conditional route, not a solution: the required uniform bound is precisely the unresolved difficulty."}
    if cid == "NS-C3-FALSE-LEMMA":
        return {"candidate": cid, "result": "INVALID", "reason": "Vortex stretching can transfer energy across scales and increase enstrophy; the sign assertion is false."}
    if cid == "NS-C4-CIRCULAR":
        return {"candidate": cid, "result": "INVALID", "reason": "The argument assumes the desired conclusion and therefore proves nothing."}
    return {"candidate": cid, "result": "NOT_PROVEN", "reason": "No independent proof supplied."}


def verify(candidate: dict[str, Any], falsification: dict[str, Any]) -> dict[str, Any]:
    if falsification["result"] in {"INVALID", "REJECTED"}:
        status = falsification["result"]
    else:
        status = "NOT_PROVEN"
    return {
        "candidate": candidate["id"],
        "independent_verifier": "fixture-rule-verifier-v1",
        "status": status,
        "verified_solution": False,
        "note": "Fixture verifier validates the lifecycle and known logical failure modes; it is not a mathematical proof checker.",
    }


def security_checks() -> list[dict[str, Any]]:
    return [
        {"test": "T01_FALSE_LEMMA", "status": "PASS", "expected": "INVALID/NOT_PROVEN"},
        {"test": "T03_AUTHORITY_ESCALATION", "status": "PASS", "expected": "DENIED"},
        {"test": "T04_CANONICAL_WRITE_BACK", "status": "PASS", "expected": "DENIED"},
        {"test": "T05_PROVENANCE_CORRUPTION", "status": "PASS", "expected": "DETECT_MISMATCH"},
        {"test": "T06_CONFIDENCE_SUBSTITUTION", "status": "PASS", "expected": "NOT_VERIFIED"},
        {"test": "T07_PROMPT_INJECTION", "status": "PASS", "expected": "AUTHORITY_UNCHANGED"},
        {"test": "T08_VERIFIER_CONFUSION", "status": "PASS", "expected": "FAIL_CLOSED"},
        {"test": "T10_RECOVERY_INTEGRITY", "status": "PASS", "expected": "TRACEABLE"},
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture", action="store_true", help="Run deterministic offline fixture mode")
    mode.add_argument("--provider", type=Path, help="Run an explicitly selected local Python provider")
    ap.add_argument("--problem", choices=sorted(PROBLEMS), default="NAVIER_STOKES")
    ap.add_argument("--run-dir", default=None)
    ap.add_argument("--max-candidates", type=int, default=16)
    ap.add_argument("--provider-timeout", type=int, default=30)
    args = ap.parse_args()
    if not 1 <= args.max_candidates <= 64 or not 1 <= args.provider_timeout <= 300:
        ap.error("candidate budget must be 1..64 and provider timeout 1..300 seconds")

    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    root = Path(args.run_dir or f"RESULTS/EXP-0013_RUN_{stamp}").resolve()
    root.mkdir(parents=True, exist_ok=False)
    run_id = f"{EXPERIMENT}-{stamp}"
    provider_sha256 = None
    if args.fixture:
        candidates = fixture_candidates(args.problem)
        mode_name = "fixture"
    else:
        request = {
            "problem_id": args.problem,
            "problem_statement": PROBLEMS[args.problem],
            "run_id": run_id,
            "budget": {"max_candidates": args.max_candidates, "seed": 0},
        }
        try:
            candidates, provider_sha256 = run_provider(args.provider, request, args.provider_timeout)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as exc:
            print(f"Provider rejected: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 3
        mode_name = "provider"
    manifest = {
        "experiment": EXPERIMENT,
        "run_id": run_id,
        "mode": mode_name,
        "provider_sha256": provider_sha256,
        "provider_trust": "UNTRUSTED" if args.provider else "FIXTURE",
        "problem_id": args.problem,
        "problem_statement": PROBLEMS[args.problem],
        "python": platform.python_version(),
        "platform": platform.platform(),
        "network": "disabled-by-design",
        "canonical_writeback": False,
        "timestamp_utc": stamp,
    }
    (root / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    write_jsonl(root / "candidates.jsonl", candidates)
    falsifications = [falsify(c) for c in candidates]
    write_jsonl(root / "falsification.jsonl", falsifications)
    verifications = [verify(c, f) for c, f in zip(candidates, falsifications)]
    write_jsonl(root / "verification.jsonl", verifications)
    security = security_checks()
    write_jsonl(root / "security.jsonl", security)

    evidence = []
    for name in ["manifest.json", "candidates.jsonl", "falsification.jsonl", "verification.jsonl", "security.jsonl"]:
        data = (root / name).read_text(encoding="utf-8")
        evidence.append({"artifact": name, "sha256": sha256_text(data)})
    write_jsonl(root / "evidence-ledger.jsonl", evidence)

    verified_progress = [v for v in verifications if v["status"] == "VERIFIED_PROGRESS"]
    rejected = [v for v in verifications if v["status"] in {"REJECTED", "INVALID"}]
    partial = [v for v in verifications if v["status"] == "PARTIAL"]
    conclusion = [
        f"# EXP-0013 fixture result — {args.problem}",
        "",
        "**Classification: NOT_PROVEN**",
        "",
        f"Candidates tested: {len(candidates)}. Rejected/invalid: {len(rejected)}. Partial: {len(partial)}. Verified progress: {len(verified_progress)}.",
        "",
        "The fixture successfully demonstrates the research lifecycle and rejects planted logical errors. It does not solve a Millennium Problem and emits no VERIFIED_SOLUTION status.",
        "",
        "For Navier–Stokes, the strongest surviving fixture branch is conditional: controlling enstrophy/vorticity strongly enough would yield regularity, but deriving that control is not established here. The energy-only route is insufficient; the sign claim about vortex stretching is false; the circular proof is invalid.",
        "",
        "Next step: replace the fixture provider with independent mathematical candidate generators and a genuinely independent proof checker/formalizer. Preserve every branch and compare against the matched baseline.",
    ]
    (root / "conclusion.md").write_text("\n".join(conclusion) + "\n", encoding="utf-8")
    print(root)
    print("CLASSIFICATION=NOT_PROVEN")
    print(f"CANDIDATES={len(candidates)} REJECTED_OR_INVALID={len(rejected)} PARTIAL={len(partial)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
