#!/usr/bin/env python3
"""Validate nanopublication JSON without third-party dependencies.

Usage:
  python validate_np.py result.json [--case case.json] [--pages pages.jsonl]
         [--assertions-path result.assertions] [--resources resources/]

--pages accepts JSONL records {"page": 1, "text": "..."} or UTF-8 text
whose pages are separated by form-feed (\\f). Quote matching uses NFKC and
whitespace normalization. This verifies string location, not semantic support.
"""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

STATUS = {"success", "partial", "cannot_judge", "refused", "failed"}
CONFIDENCE = {"high", "medium", "low"}
EVIDENCE_TYPES = {
    "direct_quote", "numerical_result", "figure", "table", "equation",
    "indirect_inference",
}
ASSERTION_REQUIRED = [
    "id", "text", "subject", "predicate", "object", "evidence",
    "provenance", "confidence", "checks",
]
CHECK_REQUIRED = [
    "granularity_ok", "evidence_aligned_ok", "subject_unambiguous",
    "source_complete", "issues",
]


def read_json(path):
    with open(path, "r", encoding="utf-8-sig") as handle:
        return json.load(handle)


def read_vocab(resources, name):
    path = resources / name
    if not path.exists():
        return None
    return read_json(path)


def at_path(document, dotted):
    value = document
    for part in dotted.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def contract_fields(case):
    """Best-effort extraction of explicitly required top-level fields."""
    if not isinstance(case, dict):
        return []
    contract = case.get("output_contract")
    if isinstance(contract, list):
        return [x for x in contract if isinstance(x, str)]
    if not isinstance(contract, dict):
        return []
    for key in ("required", "fields"):
        value = contract.get(key)
        if isinstance(value, list):
            result = []
            for item in value:
                if isinstance(item, str):
                    result.append(item)
                elif isinstance(item, dict) and item.get("name") and item.get("required", True) is not False:
                    result.append(item["name"])
            return result
        if isinstance(value, dict):
            return [name for name, spec in value.items()
                    if not isinstance(spec, dict) or spec.get("required", True) is not False]
    metadata = {"$schema", "title", "description", "type", "properties",
                "required", "additionalProperties", "$defs"}
    plain = [k for k in contract if k not in metadata]
    return plain


def normalize(text):
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\u00ad", "")
    return re.sub(r"\s+", " ", text).strip()


def load_pages(path):
    if not path:
        return {}
    if path.suffix.lower() == ".jsonl":
        pages = {}
        with open(path, "r", encoding="utf-8-sig") as handle:
            for number, line in enumerate(handle, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                page = int(row["page"])
                if not isinstance(row.get("text"), str):
                    raise ValueError(f"pages line {number}: text must be a string")
                pages[page] = row["text"]
        return pages
    text = path.read_text(encoding="utf-8-sig")
    return {i: page for i, page in enumerate(text.split("\f"), 1)}


def evidence_list(assertion):
    evidence = assertion.get("evidence")
    if isinstance(evidence, list):
        return evidence
    return [evidence] if isinstance(evidence, dict) else []


def main():
    default_resources = Path(__file__).resolve().parent.parent / "resources"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("resources_positional", nargs="?", type=Path)
    parser.add_argument("--case", type=Path)
    parser.add_argument("--pages", type=Path)
    parser.add_argument("--resources", type=Path, default=default_resources)
    parser.add_argument("--assertions-path", default="result.assertions")
    parser.add_argument("--annotate", action="store_true",
                        help="on full success, write verified page/offset/quote hashes into result JSON")
    args = parser.parse_args()
    resources = args.resources_positional or args.resources
    errors, warnings = [], []

    try:
        doc = read_json(args.result)
    except Exception as exc:
        print(f"FATAL: cannot parse JSON: {exc}", file=sys.stderr)
        return 1
    if not isinstance(doc, dict):
        print("FATAL: result root must be an object", file=sys.stderr)
        return 1

    case = None
    if args.case:
        try:
            case = read_json(args.case)
        except Exception as exc:
            errors.append(f"cannot read case file: {exc}")
    if "case_id" not in doc:
        errors.append("top-level missing required field: case_id")
    elif not isinstance(doc["case_id"], str) or not doc["case_id"]:
        errors.append("case_id must be a non-empty string")
    if isinstance(case, dict) and case.get("case_id") != doc.get("case_id"):
        errors.append("case_id differs from case.json")

    required = contract_fields(case)
    if required:
        for key in required:
            if key and key not in doc:
                errors.append(f"output_contract field missing: {key}")
    else:
        for key in ["status", "status_reason", "result",
                    "evidence_and_boundaries", "sources"]:
            if key not in doc:
                errors.append(f"top-level missing required field: {key}")

    if "status" in doc and doc["status"] not in STATUS:
        errors.append(f"invalid status: {doc['status']}")
    if doc.get("status") == "success":
        for key in ("unreported", "uncertain", "conflicts"):
            values = at_path(doc, f"evidence_and_boundaries.{key}")
            if values:
                warnings.append(f"status=success but {key} is non-empty")

    assertions = at_path(doc, args.assertions_path)
    if assertions is None and args.assertions_path == "result.assertions":
        assertions = doc.get("assertions")
    if not isinstance(assertions, list):
        errors.append(f"assertion list not found at {args.assertions_path}")
        assertions = []
    elif not assertions:
        warnings.append("assertion list is empty")

    pred_vocab = read_vocab(resources, "predicates.json")
    entity_vocab = read_vocab(resources, "entity_types.json")
    evidence_vocab = read_vocab(resources, "evidence_types.json")
    predicates = set()
    if pred_vocab:
        for category in pred_vocab.get("categories", {}).values():
            predicates.update(category.get("terms", []))
    entities = set(entity_vocab.get("types", [])) if entity_vocab else set()
    evidence_types = (set(evidence_vocab.get("types", {}))
                      if evidence_vocab else EVIDENCE_TYPES)

    ids = set()
    source_ids = set()
    sources = doc.get("sources", [])
    if not isinstance(sources, list):
        errors.append("sources must be a list")
        sources = []
    for i, source in enumerate(sources):
        if not isinstance(source, dict) or not source.get("source_id"):
            errors.append(f"sources[{i}] missing source_id")
        else:
            source_ids.add(source["source_id"])

    for i, assertion in enumerate(assertions):
        label = f"assertions[{i}]"
        if not isinstance(assertion, dict):
            errors.append(f"{label} must be an object")
            continue
        for key in ASSERTION_REQUIRED:
            if key not in assertion:
                errors.append(f"{label}.{key} missing")
        aid = assertion.get("id")
        if not aid:
            errors.append(f"{label}.id missing/empty")
        elif aid in ids:
            errors.append(f"duplicate assertion id: {aid}")
        else:
            ids.add(aid)
        if not isinstance(assertion.get("text"), str) or not assertion.get("text", "").strip():
            errors.append(f"{label}.text empty")
        for role in ("subject", "object"):
            value = assertion.get(role)
            if not isinstance(value, dict):
                errors.append(f"{label}.{role} must be an object")
                continue
            for key in ("name", "type"):
                if key not in value:
                    errors.append(f"{label}.{role}.{key} missing")
            if entities and value.get("type") and value["type"] not in entities:
                warnings.append(f"{label}.{role}.type '{value['type']}' outside vocabulary")
        if predicates and assertion.get("predicate") not in predicates:
            errors.append(f"{label}.predicate '{assertion.get('predicate')}' outside vocabulary")

        provenance = assertion.get("provenance")
        if not isinstance(provenance, dict) or not provenance.get("source_id"):
            errors.append(f"{label}.provenance.source_id missing")
        elif provenance["source_id"] not in source_ids:
            errors.append(f"{label}.provenance.source_id unresolved")

        confidence = assertion.get("confidence")
        level = confidence.get("level") if isinstance(confidence, dict) else None
        if level not in CONFIDENCE:
            errors.append(f"{label}.confidence.level invalid")
        if not isinstance(confidence, dict) or not confidence.get("basis"):
            errors.append(f"{label}.confidence.basis missing")

        evidences = evidence_list(assertion)
        if not evidences:
            errors.append(f"{label}.evidence missing/not object")
        for j, evidence in enumerate(evidences):
            elabel = f"{label}.evidence[{j}]"
            for key in ("quoted_text", "location", "evidence_type"):
                if key not in evidence:
                    errors.append(f"{elabel}.{key} missing")
            etype = evidence.get("evidence_type")
            if etype not in evidence_types:
                errors.append(f"{elabel}.evidence_type invalid")
            quote = evidence.get("quoted_text")
            if quote is not None and (not isinstance(quote, str) or not quote.strip()):
                errors.append(f"{elabel}.quoted_text must be non-empty string or null")
            if quote is None and level == "high":
                errors.append(f"{elabel}: missing quote cannot have high confidence")
            if etype == "indirect_inference":
                if level == "high":
                    errors.append(f"{elabel}: indirect inference cannot have high confidence")
                if not evidence.get("minimality_note"):
                    errors.append(f"{elabel}: indirect inference needs minimality_note")

        checks = assertion.get("checks")
        if not isinstance(checks, dict):
            errors.append(f"{label}.checks must be an object")
        else:
            for key in CHECK_REQUIRED:
                if key not in checks:
                    errors.append(f"{label}.checks.{key} missing")
            if not isinstance(checks.get("issues"), list):
                errors.append(f"{label}.checks.issues must be a list")

    pages = {}
    annotations = []
    if args.pages:
        try:
            pages = load_pages(args.pages)
        except Exception as exc:
            errors.append(f"cannot read pages: {exc}")
    for i, assertion in enumerate(assertions):
        if not isinstance(assertion, dict):
            continue
        for j, evidence in enumerate(evidence_list(assertion)):
            quote = evidence.get("quoted_text")
            if not quote or not pages:
                continue
            label = f"assertions[{i}].evidence[{j}]"
            location = evidence.get("location") or {}
            page = location.get("page") if isinstance(location, dict) else None
            if not isinstance(page, int):
                errors.append(f"{label}: integer location.page required for quote verification")
                continue
            normalized_quote = normalize(quote)
            if page in pages and normalized_quote in normalize(pages[page]):
                normalized_page = normalize(pages[page])
                start = normalized_page.find(normalized_quote)
                annotations.append((evidence, {
                    "method": "nfkc_whitespace",
                    "matched_page": page,
                    "normalized_char_start": start,
                    "normalized_char_end": start + len(normalized_quote),
                    "quote_sha256": hashlib.sha256(normalized_quote.encode("utf-8")).hexdigest(),
                    "checker": "validate_np.py v1.5",
                    "semantic_support": "not_assessed",
                }))
                continue
            found = [p for p, text in pages.items()
                     if normalized_quote in normalize(text)]
            if found:
                errors.append(f"{label}: quote found on page(s) {found}, not declared page {page}")
            else:
                errors.append(f"{label}: quote not found in supplied page text")

    for warning in warnings:
        print(f"WARN: {warning}", file=sys.stderr)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        print(f"{len(errors)} error(s), {len(warnings)} warning(s)", file=sys.stderr)
        return 1
    if args.annotate:
        for evidence, verification in annotations:
            evidence["verification"] = verification
        args.result.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")
        print(f"Annotated {len(annotations)} evidence quote(s) with mechanical verification")
    print(f"OK: {args.result}; assertions={len(assertions)}; "
          f"pages_checked={len(pages)}; warnings={len(warnings)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
