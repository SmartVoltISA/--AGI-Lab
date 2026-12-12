#!/usr/bin/env python3
"""Minimal provider protocol example; emits a research candidate, never a proof."""
import json
import sys

request = json.load(sys.stdin)
candidate = {
    "id": f"{request['problem_id']}-EXAMPLE-001",
    "claim": "A candidate research direction requiring independent review.",
    "argument": "This example demonstrates transport and provenance only; it contains no proof.",
    "dependencies": ["independent-lemma-check"],
    "status": "CANDIDATE",
}
print(json.dumps({"candidates": [candidate]}, ensure_ascii=False))
