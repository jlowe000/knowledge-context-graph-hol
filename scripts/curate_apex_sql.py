"""Derive portable SQL from a reviewed APEX26.1 definition-only export.

The raw export remains immutable. Only four installation-default fields and the
exporter attribution header change; a required-context preflight is prepended.
This is a derived artifact, not an unchanged native export or runtime acceptance.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re

TRANSFORM = 'apex-installation-context/v1'
CATEGORIES = ['workspace_default', 'schema_default', 'schema_fallback', 'alias_fallback', 'exporter_header', 'required_context_preflight']
MAX_BYTES = 16 * 1024 * 1024
PREFLIGHT = b"""-- Derived SQL: explicit installation context is required before any app change.
set define off verify off feedback off
whenever sqlerror exit sql.sqlcode rollback
BEGIN
 IF APEX_APPLICATION_INSTALL.GET_APPLICATION_ID IS NULL
  OR APEX_APPLICATION_INSTALL.GET_APPLICATION_ID<=0
  OR APEX_APPLICATION_INSTALL.GET_APPLICATION_ID<>TRUNC(APEX_APPLICATION_INSTALL.GET_APPLICATION_ID)
  OR APEX_APPLICATION_INSTALL.GET_WORKSPACE_ID IS NULL
  OR APEX_APPLICATION_INSTALL.GET_WORKSPACE_ID<=0
  OR APEX_APPLICATION_INSTALL.GET_WORKSPACE_ID<>TRUNC(APEX_APPLICATION_INSTALL.GET_WORKSPACE_ID)
  OR APEX_APPLICATION_INSTALL.GET_SCHEMA IS NULL
  OR NOT REGEXP_LIKE(APEX_APPLICATION_INSTALL.GET_SCHEMA,'^KCV_[A-Z0-9_]{1,26}$','c')
  OR APEX_APPLICATION_INSTALL.GET_APPLICATION_ALIAS IS NULL
  OR NOT REGEXP_LIKE(APEX_APPLICATION_INSTALL.GET_APPLICATION_ALIAS,'^[A-Z][A-Z0-9-]{0,50}$','c') THEN
  RAISE_APPLICATION_ERROR(-20167,'Set explicit application ID, workspace, project schema and alias before importing this derived SQL');
 END IF;
END;
/
"""
FIELDS = (
    (rb'(?m)^,p_default_workspace_id=>[1-9][0-9]*$', b',p_default_workspace_id=>APEX_APPLICATION_INSTALL.GET_WORKSPACE_ID'),
    (rb"(?m)^,p_default_owner=>'([A-Z][A-Z0-9_]{0,29})'$", b',p_default_owner=>APEX_APPLICATION_INSTALL.GET_SCHEMA'),
    (rb"(?m)^,p_owner=>nvl\(wwv_flow_application_install\.get_schema,'([A-Z][A-Z0-9_]{0,29})'\)$", b',p_owner=>APEX_APPLICATION_INSTALL.GET_SCHEMA'),
    (rb"(?m)^,p_alias=>nvl\(wwv_flow_application_install\.get_application_alias,'([A-Z][A-Z0-9-]{0,50})'\)$", b',p_alias=>APEX_APPLICATION_INSTALL.GET_APPLICATION_ALIAS'),
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_bytes(raw):
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES or b'\0' in raw:
        raise ValueError('Unsupported SQL export size or encoding')
    raw.decode('utf-8')
    if b'\r' in raw:
        raise ValueError('Use an LF native SQL export; other line endings require review')
    return raw


def scope(raw):
    regions = []
    for name in (b'wwv_flow_imp.import_begin', b'wwv_imp_workspace.create_flow'):
        pattern = rb'(?ms)^' + re.escape(name) + rb'\( ?\n.*?^\);$'
        # Native import_begin has one space before its opening parenthesis.
        if name.endswith(b'import_begin'):
            pattern = rb'(?ms)^wwv_flow_imp\.import_begin \(\n.*?^\);$'
        matches = list(re.finditer(pattern, raw))
        if len(matches) != 1:
            raise ValueError('Unsupported native installation metadata shape')
        regions.append(matches[0].span())
    if regions[0][1] >= regions[1][0]:
        raise ValueError('Native metadata order changed')
    return regions


def curate(raw):
    canonical = checked_bytes(raw)
    if raw.startswith(PREFLIGHT) or b'Derived SQL: explicit installation context' in raw:
        raise ValueError('Use the immutable raw export, not a prior derivative')
    regions = scope(canonical)
    edits, found = [], []
    for index, (pattern, replacement) in enumerate(FIELDS):
        matches = list(re.finditer(pattern, canonical))
        if len(matches) != 1:
            raise ValueError('Expected exactly one native metadata field')
        match = matches[0]; start, end = regions[0 if index < 2 else 1]
        if not start <= match.start() < match.end() <= end:
            raise ValueError('Native metadata field is outside its expected block')
        found.append(match)
        edits.append((match.start(), match.end(), replacement))
    if found[1][1] != found[2][1]:
        raise ValueError('Native schema defaults disagree')
    # Reject additional references to either private target name, never broad-replace.
    if canonical.count(found[1][1]) != 2 or canonical.count(found[3][1]) != 1:
        raise ValueError('Additional target metadata requires independent review')
    headers = list(re.finditer(rb'(?m)^--   Exported By:     [^\n]+\n', canonical))
    if len(headers) != 1 or headers[0].start() <= regions[0][1] or headers[0].end() >= regions[1][0]:
        raise ValueError('Unsupported exporter attribution header')
    edits.append((headers[0].start(), headers[0].end(), b''))
    # Preserve every retained byte; reject unsupported line endings instead of converting them.
    output = raw
    for start, end, replacement in sorted(edits, reverse=True):
        output = output[:start] + replacement + output[end:]
    output = PREFLIGHT + output
    report = {'transform': TRANSFORM, 'raw_sql_sha256': digest(raw),
              'derived_sql_sha256': digest(output), 'field_categories': CATEGORIES,
              'native_bytes_preserved_except_declared_edits': True}
    verify(output, report)
    return output, report


def verify(raw, report):
    checked_bytes(raw)
    keys = {'transform', 'raw_sql_sha256', 'derived_sql_sha256', 'field_categories', 'native_bytes_preserved_except_declared_edits'}
    if (not isinstance(report, dict) or set(report) != keys or report['transform'] != TRANSFORM
            or report['field_categories'] != CATEGORIES or report['native_bytes_preserved_except_declared_edits'] is not True
            or any(not isinstance(report[k], str) or not re.fullmatch('[a-f0-9]{64}', report[k]) for k in ('raw_sql_sha256', 'derived_sql_sha256'))
            or report['raw_sql_sha256'] == report['derived_sql_sha256'] or report['derived_sql_sha256'] != digest(raw)
            or not raw.startswith(PREFLIGHT)):
        raise ValueError('Portable SQL derivation evidence is missing or changed')
    body = checked_bytes(raw[len(PREFLIGHT):]); regions = scope(body)
    for index, (_, expected) in enumerate(FIELDS):
        matches = list(re.finditer(rb'(?m)^' + re.escape(expected) + rb'$', body))
        if len(matches) != 1:
            raise ValueError('Portable installation context changed')
        start, end = regions[0 if index < 2 else 1]
        if not start <= matches[0].start() < matches[0].end() <= end:
            raise ValueError('Portable metadata field moved')
    metadata = b'\n'.join(body[start:end] for start, end in regions)
    actual = re.findall(rb'(?m)^,p_(?:default_workspace_id|default_owner|owner|alias)=>[^\n]+', metadata)
    if actual != [value for _, value in FIELDS] or b'--   Exported By:' in body:
        raise ValueError('Unexpected portable metadata fields')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    from kcv.release_inputs import ordinary
    source = ordinary(args.raw)
    targets = (args.output.absolute(), args.receipt.absolute())
    if targets[0] == targets[1] or any(p.exists() or p.is_symlink() or p == source for p in targets):
        raise ValueError('Use two new output paths; no input or existing file is overwritten')
    for path in targets:
        ordinary(path.parent, directory=True)
    result, report = curate(source.read_bytes())
    with targets[0].open('xb') as stream: stream.write(result)
    with targets[1].open('x', encoding='utf-8', newline='\n') as stream: stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'derived_sql_sha256': report['derived_sql_sha256'], 'transform': TRANSFORM}))


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
