#!/usr/bin/env python3
"""Export result.json assertions as local, unsigned Nanopublication TriG.

The output has Head/assertion/provenance/publication-info named graphs.
It deliberately does not claim a Trusty URI, signature, or network publication.
Only Python's standard library is required.
"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote


def literal(value):
    text = "" if value is None else str(value)
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def local(*parts):
    return "<urn:nanopub:" + ":".join(quote(str(p), safe="-._~") for p in parts) + ">"


def source_uri(source):
    if source.get("uri"):
        return f"<{source['uri']}>"
    if source.get("doi"):
        return "<https://doi.org/" + quote(source["doi"], safe="/()") + ">"
    return local("source", source.get("source_id", "unknown"))


def entity(value, assertion_id, role):
    if isinstance(value, dict) and value.get("uri"):
        return f"<{value['uri']}>"
    name = value.get("name", role) if isinstance(value, dict) else str(value)
    return local(assertion_id, role, name)


def object_text(value):
    if not isinstance(value, dict):
        return str(value)
    text = str(value.get("name", ""))
    if value.get("value") is not None:
        text += " = " + str(value["value"])
        if value.get("unit"):
            text += " " + str(value["unit"])
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("result", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--assertions-path", default="result.assertions")
    args = parser.parse_args()
    doc = json.loads(args.result.read_text(encoding="utf-8-sig"))
    assertions = doc
    for part in args.assertions_path.split("."):
        assertions = assertions.get(part, {}) if isinstance(assertions, dict) else {}
    if not isinstance(assertions, dict):  # support a top-level list too
        pass
    if isinstance(assertions, list):
        items = assertions
    else:
        items = doc.get("assertions", [])
    if not isinstance(items, list):
        raise ValueError("assertions must be a list")

    sources = {s.get("source_id"): s for s in doc.get("sources", [])
               if isinstance(s, dict)}
    case_id = doc.get("case_id", "unknown")
    created = doc.get("created_at") or datetime.now(timezone.utc).isoformat()
    lines = [
        "@prefix np: <http://www.nanopub.org/nschema#> .",
        "@prefix prov: <http://www.w3.org/ns/prov#> .",
        "@prefix dct: <http://purl.org/dc/terms/> .",
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .",
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
        "",
        "# Local unsigned export; no Trusty URI or publication claim.",
        "",
    ]
    for index, assertion in enumerate(items):
        aid = assertion.get("id") or f"A{index + 1:03d}"
        this = local(case_id, aid)
        head = local(case_id, aid, "head")
        ag = local(case_id, aid, "assertion")
        pg = local(case_id, aid, "provenance")
        ig = local(case_id, aid, "pubinfo")
        source_id = (assertion.get("provenance") or {}).get("source_id", "unknown")
        source = sources.get(source_id, {"source_id": source_id})
        src = source_uri(source)
        subject = entity(assertion.get("subject", {}), aid, "subject")
        predicate_name = assertion.get("predicate", "related_to")
        predicate = "<urn:nanopublication:relation:" + quote(predicate_name, safe="-._~") + ">"
        obj = assertion.get("object", {})
        obj_node = (f"<{obj['uri']}>" if isinstance(obj, dict) and obj.get("uri")
                    else literal(object_text(obj)))
        evidences = assertion.get("evidence", [])
        if isinstance(evidences, dict):
            evidences = [evidences]

        lines += [f"{head} {{", f"  {this} a np:Nanopublication ;",
                  f"    np:hasAssertion {ag} ;", f"    np:hasProvenance {pg} ;",
                  f"    np:hasPublicationInfo {ig} .", "}", "",
                  f"{ag} {{", f"  {subject} {predicate} {obj_node} .",
                  f"  {subject} rdfs:label {literal((assertion.get('subject') or {}).get('name'))} ."]
        for condition in assertion.get("conditions", []):
            lines.append(f"  {subject} <urn:nanopublication:condition> {literal(condition)} .")
        if assertion.get("scope"):
            lines.append(f"  {subject} <urn:nanopublication:scope> {literal(assertion['scope'])} .")
        lines += ["}", "", f"{pg} {{", f"  {ag} prov:wasDerivedFrom {src} ;",
                  f"    rdfs:comment {literal(assertion.get('text'))} ."]
        for evidence in evidences:
            if evidence.get("quoted_text"):
                lines.append(f"  {ag} <urn:nanopublication:evidenceQuote> {literal(evidence['quoted_text'])} .")
            location = evidence.get("location") or {}
            if location.get("page") is not None:
                lines.append(f"  {ag} <urn:nanopublication:sourcePage> {literal(location['page'])} .")
        if source.get("paper_title"):
            lines.append(f"  {src} dct:title {literal(source['paper_title'])} .")
        lines += ["}", "", f"{ig} {{",
                  f"  {this} dct:created {literal(created)}^^xsd:dateTime ;",
                  "    dct:creator <urn:agent:nanopublication-skill> ;",
                  f"    rdfs:label {literal('Nanopublication ' + str(aid))} ;",
                  f"    dct:identifier {literal(aid)} .", "}", ""]
    args.output.write_text("\n".join(lines), encoding="utf-8")
    print(f"OK: wrote {len(items)} unsigned nanopublication(s) to {args.output}")


if __name__ == "__main__":
    main()
