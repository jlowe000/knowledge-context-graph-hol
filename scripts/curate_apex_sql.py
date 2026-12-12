"""Derive portable SQL from a reviewed APEX26.1 definition-only export.

The raw export remains immutable. Context curation changes four defaults and
the exporter header. Canonical-aware SQL-first curation additionally omits only
the verified installer-only upgrade driver. The complete APEXlang ZIP is retained.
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
# Native SQL hex-encodes static binary assets, unlike the APEXlang ZIP.
# Bound both raw and derived SQL, allowing the reviewed driver plus export
# and context-preflight overhead. ZIP and decoded SQL limits are separate.
MAX_BYTES = 32 * 1024 * 1024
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


def _context_curate(raw):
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
    _context_verify(output, report)
    return output, report


def _context_verify(raw, report):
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


RUNTIME_TRANSFORM = 'apex-sql-first-runtime/v1.0.0'
RUNTIME_CATEGORIES = CATEGORIES + ['canonical_upgrade_driver_asset']
ASSET_PREFIX = b'prompt --application/shared_components/files/'
RESET = b'wwv_flow_imp.g_varchar2_table := wwv_flow_imp.empty_varchar2_table;\n'
ASSIGNMENT = re.compile(rb"wwv_flow_imp\.g_varchar2_table\(([1-9][0-9]*)\) := '([0-9A-F]+)';\n")
REGISTRATION = re.compile(
    rb"wwv_flow_imp_shared\.create_app_static_file\(\n p_id=>wwv_flow_imp\.id\(([1-9][0-9]{0,29})\)\n"
    rb",p_file_name=>'([A-Za-z0-9_./-]+)'\n,p_mime_type=>'([A-Za-z0-9.+/-]+)'\n"
    rb"(?:,p_file_charset=>'([A-Za-z0-9_-]+)'\n)?"
    rb",p_file_content=>wwv_flow_imp\.varchar2_to_blob\(wwv_flow_imp\.g_varchar2_table\)\n\);\nend;\n/\n\Z")


def asset_section(name, mime, content, component_id, charset=None):
    """The bounded observed APEX26.1 hex-section grammar, not arbitrary SQL."""
    if (not re.fullmatch('[1-9][0-9]{0,29}', component_id)
            or not re.fullmatch('[A-Za-z0-9_./-]+', name)
            or not re.fullmatch('[A-Za-z0-9.+/-]+', mime)
            or charset is not None and not re.fullmatch('[A-Za-z0-9_-]+', charset)
            or not 0 < len(content) <= 10 * 1024 * 1024):
        raise ValueError('Unsupported native static asset identity')
    header = re.sub('[^a-z0-9]', '_', name.lower())
    lines = [f'prompt --application/shared_components/files/{header}\nbegin\n', RESET.decode()]
    for index, offset in enumerate(range(0, len(content), 100), 1):
        if index > 1 and (index - 1) % 1500 == 0:
            lines.append('null;\nend;\n/\nbegin\n')
        lines.append(f"wwv_flow_imp.g_varchar2_table({index}) := '{content[offset:offset+100].hex().upper()}';\n")
    lines.append(f"wwv_flow_imp_shared.create_app_static_file(\n p_id=>wwv_flow_imp.id({component_id})\n,p_file_name=>'{name}'\n,p_mime_type=>'{mime}'\n")
    if charset is not None:
        lines.append(f",p_file_charset=>'{charset}'\n")
    lines.append(',p_file_content=>wwv_flow_imp.varchar2_to_blob(wwv_flow_imp.g_varchar2_table)\n);\nend;\n/\n')
    return ''.join(lines).encode()


def native_assets(raw):
    """Validate complete dedicated sections, including every byte to omit."""
    headings = list(re.finditer(rb'(?m)^prompt --application/[^\n]+\n', raw))
    result = {}
    for index, heading in enumerate(headings):
        if not heading.group().startswith(ASSET_PREFIX):
            continue
        start, end = heading.start(), headings[index + 1].start() if index + 1 < len(headings) else len(raw)
        section = raw[start:end]
        registration = REGISTRATION.search(section)
        if registration is None:
            raise ValueError('Unsupported or mixed native static asset section')
        identifier, name, mime, charset = [x.decode() if x is not None else None for x in registration.groups()]
        if name in result:
            raise ValueError('Duplicate native static asset')
        prefix = heading.group() + b'begin\n' + RESET
        if not section.startswith(prefix):
            raise ValueError('Native static asset reset or boundary changed')
        encoded = section[len(prefix):registration.start()]
        encoded = encoded.replace(b'null;\nend;\n/\nbegin\n', b'')
        fragments = []
        position = 0
        for expected, assignment in enumerate(ASSIGNMENT.finditer(encoded), 1):
            if assignment.start() != position or int(assignment[1]) != expected or len(assignment[2]) % 2:
                raise ValueError('Native static asset hex sequence changed')
            fragments.append(bytes.fromhex(assignment[2].decode()))
            position = assignment.end()
        if position != len(encoded):
            raise ValueError('Unknown native static asset statement')
        content = b''.join(fragments)
        if section != asset_section(name, mime, content, identifier, charset):
            raise ValueError('Native static asset grammar or chunk boundaries changed')
        result[name] = {'content': content, 'mime_type': mime, 'charset': charset,
                        'component_id': identifier, 'start': start, 'end': end, 'section': section}
    if raw.count(b'wwv_flow_imp_shared.create_app_static_file(') != len(result):
        raise ValueError('Unattributed native static file registration')
    if len({x['component_id'] for x in result.values()}) != len(result):
        raise ValueError('Native static component IDs are not unique')
    return result


def runtime_inputs(canonical, runtime_assets, apexlang_zip):
    """Revalidate real canonical, complete ZIP and maintained asset bytes."""
    if any(x is None for x in (canonical, runtime_assets, apexlang_zip)):
        raise ValueError('Runtime SQL requires canonical, runtime assets and complete APEXlang ZIP')
    import io
    import zipfile
    from scripts import build_apexlang_zip as packaging
    from kcv.release_inputs import ordinary, files as source_files
    canonical = ordinary(canonical, directory=True)
    archive = ordinary(apexlang_zip).read_bytes()
    if not 0 < len(archive) <= packaging.ZIP_TOTAL_LIMIT:
        raise ValueError('Complete APEXlang ZIP exceeds bounds')
    files = {}
    with zipfile.ZipFile(io.BytesIO(archive)) as zipped:
        entries = zipped.infolist()
        if len(entries) > packaging.ZIP_COUNT_LIMIT or sum(x.file_size for x in entries) > packaging.ZIP_TOTAL_LIMIT:
            raise ValueError('Complete APEXlang ZIP exceeds bounds')
        folded = set()
        for entry in entries:
            packaging.safe_relative(entry.filename)
            mode = entry.external_attr >> 16
            if (entry.is_dir() or entry.flag_bits & 1 or (mode & 0o170000) not in (0, 0o100000)
                    or entry.filename.casefold() in folded or entry.file_size > packaging.ZIP_ENTRY_LIMIT
                    or entry.file_size / max(1, entry.compress_size) > 200):
                raise ValueError('Unsafe complete APEXlang ZIP entry')
            folded.add(entry.filename.casefold())
            files[entry.filename] = zipped.read(entry)
    manifest_raw = (canonical / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    if set(manifest.get('driver_assets', {})) != {'upgrade'}:
        raise ValueError('Runtime SQL requires the canonical upgrade driver profile')
    generated = packaging.verify_canonical(files, packaging.supporting_scripts(files), canonical)
    packaging.static_assets(files, Path(runtime_assets), generated)
    expected = {name: path.read_bytes() for name, path in source_files(Path(runtime_assets)).items()}
    driver = manifest['driver_assets']['upgrade']
    return driver, generated[driver['path']], expected, {
        'canonical_manifest_sha256': digest(manifest_raw), 'apexlang_zip_sha256': digest(archive)}


def retained_assets(assets, expected):
    if set(assets) != set(expected) or any(assets[n]['content'] != expected[n] for n in expected):
        raise ValueError('Native SQL runtime assets differ from maintained assets')
    return {n: {'sha256': digest(assets[n]['content']), 'bytes': len(assets[n]['content']),
                'mime_type': assets[n]['mime_type']} for n in sorted(assets)}


def no_external_reference(raw, name, identifier):
    if name.encode() in raw or re.search(rb'(?<![0-9])' + identifier.encode() + rb'(?![0-9])', raw):
        raise ValueError('Omitted asset has an external filename or component-ID reference')


def curate(raw, *, canonical=None, runtime_assets=None, apexlang_zip=None):
    selected = (canonical, runtime_assets, apexlang_zip)
    if all(x is None for x in selected):
        if b'kcv-upgrade-driver-' in raw or b'kcv_upgrade_driver_' in raw:
            raise ValueError('Generated upgrade driver requires the runtime SQL derivation')
        return _context_curate(raw)
    checked_bytes(raw)
    driver, content, expected, identities = runtime_inputs(*selected)
    assets = native_assets(raw)
    omitted = assets.pop(driver['file_name'], None)
    if (omitted is None or omitted['content'] != content or omitted['mime_type'] != driver['mime_type']
            or omitted['charset'] is not None):
        raise ValueError('Native upgrade driver differs from canonical asset')
    kept = raw[:omitted['start']] + raw[omitted['end']:]
    no_external_reference(kept, driver['file_name'], omitted['component_id'])
    retained = retained_assets(assets, expected)
    result, report = _context_curate(kept)
    report.update(transform=RUNTIME_TRANSFORM, raw_sql_sha256=digest(raw), field_categories=RUNTIME_CATEGORIES,
                  **identities, omitted_asset={**driver, 'component_id': omitted['component_id'],
                      'section_sha256': digest(omitted['section']), 'section_bytes': len(omitted['section'])},
                  retained_runtime_assets=retained)
    verify(result, report, canonical=canonical, runtime_assets=runtime_assets, apexlang_zip=apexlang_zip)
    return result, report


def verify(raw, report, *, canonical=None, runtime_assets=None, apexlang_zip=None):
    checked_bytes(raw)
    selected = (canonical, runtime_assets, apexlang_zip)
    if any(x is not None for x in selected) and any(x is None for x in selected):
        raise ValueError('Supply all runtime SQL verification inputs together')
    if not isinstance(report, dict) or report.get('transform') != RUNTIME_TRANSFORM:
        if b'kcv-upgrade-driver-' in raw or b'kcv_upgrade_driver_' in raw:
            raise ValueError('Legacy context receipt cannot retain the generated upgrade driver')
        if canonical is not None and json.loads((Path(canonical) / 'manifest.json').read_bytes()).get('driver_assets'):
            raise ValueError('Canonical upgrade driver requires the runtime SQL receipt')
        return _context_verify(raw, report)
    base_keys = {'transform', 'raw_sql_sha256', 'derived_sql_sha256', 'field_categories', 'native_bytes_preserved_except_declared_edits'}
    if set(report) != base_keys | {'canonical_manifest_sha256', 'apexlang_zip_sha256', 'omitted_asset', 'retained_runtime_assets'} or report['field_categories'] != RUNTIME_CATEGORIES:
        raise ValueError('Runtime SQL derivation evidence shape changed')
    driver, content, expected, identities = runtime_inputs(*selected)
    omitted = report['omitted_asset']
    if (not isinstance(omitted, dict) or set(omitted) != set(driver) | {'component_id', 'section_sha256', 'section_bytes'}
            or any(omitted[k] != value for k, value in driver.items())
            or not isinstance(omitted['component_id'], str)):
        raise ValueError('Runtime omitted asset identity changed')
    section = asset_section(driver['file_name'], driver['mime_type'], content, omitted['component_id'])
    if (omitted['section_sha256'] != digest(section) or omitted['section_bytes'] != len(section)
            or any(report[k] != value for k, value in identities.items())):
        raise ValueError('Runtime SQL canonical, ZIP or omitted-section binding changed')
    no_external_reference(raw, driver['file_name'], omitted['component_id'])
    if report['retained_runtime_assets'] != retained_assets(native_assets(raw), expected):
        raise ValueError('Runtime SQL retained asset evidence changed')
    base = {k: report[k] for k in base_keys}
    base.update(transform=TRANSFORM, field_categories=CATEGORIES)
    _context_verify(raw, base)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--canonical', type=Path, help='Reviewed canonical Supporting Objects directory')
    parser.add_argument('--runtime-assets', type=Path, help='Maintained runtime static-files directory')
    parser.add_argument('--apexlang-zip', type=Path, help='Complete paired reviewed APEXlang ZIP')
    args = parser.parse_args()
    from kcv.release_inputs import ordinary
    source = ordinary(args.raw)
    targets = (args.output.absolute(), args.receipt.absolute())
    if targets[0] == targets[1] or any(p.exists() or p.is_symlink() or p == source for p in targets):
        raise ValueError('Use two new output paths; no input or existing file is overwritten')
    for path in targets:
        ordinary(path.parent, directory=True)
    result, report = curate(source.read_bytes(), canonical=args.canonical,
                            runtime_assets=args.runtime_assets, apexlang_zip=args.apexlang_zip)
    with targets[0].open('xb') as stream: stream.write(result)
    with targets[1].open('x', encoding='utf-8', newline='\n') as stream: stream.write(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'derived_sql_sha256': report['derived_sql_sha256'], 'transform': report['transform']}))


if __name__ == '__main__':
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
