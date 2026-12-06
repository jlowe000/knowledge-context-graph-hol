"""Local release contracts and safe, canonical artifact identities.

No network, credential lookup, source mutation or publication happens here.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat


class ReleaseError(ValueError):
    def __init__(self, code, next_action='Check the selected contract and inputs.'):
        self.code, self.next_action = code, next_action
        super().__init__(code)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode('utf-8')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def sha(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{64}', value) is not None


def commit_id(value):
    return isinstance(value, str) and re.fullmatch('[a-f0-9]{40}', value) is not None


def relative(value):
    if (not isinstance(value, str) or not value or '\\' in value or ':' in value
            or value.startswith('/') or any(p in ('', '.', '..') for p in value.split('/'))
            or any(p.casefold() == '.git' or p.endswith((' ', '.')) for p in value.split('/'))
            or any(ord(c) < 32 for c in value)):
        raise ReleaseError('unsafe_relative_path')
    path = PurePosixPath(value)
    if path.is_absolute():
        raise ReleaseError('unsafe_relative_path')
    return path


def ordinary(path, *, directory=False):
    """Reject links/junctions in the path or any existing parent before access."""
    path = Path(path).absolute()
    for parent in (path, *path.parents):
        if parent.exists() or parent.is_symlink():
            metadata = parent.lstat()
            if (stat.S_ISLNK(metadata.st_mode) or getattr(metadata, 'st_file_attributes', 0)
                    & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024)):
                raise ReleaseError('linked_input_or_output')
    if directory and not path.is_dir():
        raise ReleaseError('missing_directory')
    if not directory and not path.is_file():
        raise ReleaseError('missing_file')
    return path.resolve()


def contained(root, name):
    relative(name)
    root = Path(root).resolve()
    path = root.joinpath(*PurePosixPath(name).parts)
    if not path.resolve().is_relative_to(root):
        raise ReleaseError('path_outside_root')
    return path


def read_json(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ReleaseError('duplicate_json_key')
            result[key] = value
        return result
    try:
        value = json.loads(ordinary(path).read_text(encoding='utf-8'), object_pairs_hook=pairs)
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ReleaseError('invalid_json') from None
    if not isinstance(value, dict):
        raise ReleaseError('expected_json_object')
    return value


def schema(value, name):
    if not isinstance(value, dict) or value.get('schema') != name:
        raise ReleaseError('unsupported_schema')


def files(root):
    """Enumerate only an owned output/declared input tree, rejecting escapes."""
    root = ordinary(root, directory=True)
    result, folded = {}, set()
    pending = [root]
    while pending:
        for path in sorted(pending.pop().iterdir()):
            # The root/ancestors were checked once; inspect each enumerated child
            # directly instead of repeatedly statting every already checked parent.
            metadata = path.lstat()
            if (stat.S_ISLNK(metadata.st_mode) or getattr(metadata, 'st_file_attributes', 0)
                    & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 1024)):
                raise ReleaseError('linked_input_or_output')
            is_directory = stat.S_ISDIR(metadata.st_mode)
            if not is_directory and not stat.S_ISREG(metadata.st_mode):
                raise ReleaseError('nonordinary_tree_entry')
            name = path.relative_to(root).as_posix()
            relative(name)
            if name.casefold() in folded:
                raise ReleaseError('case_colliding_paths')
            folded.add(name.casefold())
            if is_directory:
                pending.append(path)
            else:
                result[name] = path
    return dict(sorted(result.items()))


def inventory(root):
    return {name: {'size': path.stat().st_size, 'sha256': digest(path.read_bytes())}
            for name, path in files(root).items()}


def validate_requirements(value, profile):
    schema(value, 'kce.release-requirements/v1')
    expected = {'schema', 'product_version', 'capabilities', 'required_routes', 'upgrade_from'}
    if (set(value) != expected or value['product_version'] != profile.version
            or value['capabilities'] != list(profile.capabilities)
            or value['required_routes'] != list(profile.required_routes)
            or value['upgrade_from'] != profile.upgrade_from):
        raise ReleaseError('release_requirements_mismatch')
    return value


def documentation(root, profile, selected, record):
    schema(record, 'kce.release-documentation/v1')
    if (record.get('product_version') != profile.version or record.get('status') != 'passed'
            or record.get('pending_checks') != [] or record.get('lifecycle_neutral') is not True
            or record.get('requirements_links_are_not_acceptance') is not True
            or not isinstance(record.get('templates'), dict) or set(record['templates']) != set(selected)):
        raise ReleaseError('documentation_review_required', 'Obtain review of the exact source templates and rendered requirements links.')
    result = {}
    for name, item in record['templates'].items():
        relative(name)
        if (not isinstance(item, dict) or set(item) != {'source_path', 'source_sha256', 'output_sha256'}
                or item['source_path'] not in ('release-docs/'+name, 'release-docs/artifact-mode/'+name)
                or not sha(item['source_sha256']) or not sha(item['output_sha256'])):
            raise ReleaseError('documentation_inventory_mismatch')
        path = ordinary(contained(root, item['source_path']))
        if digest(path.read_bytes()) != item['source_sha256']:
            raise ReleaseError('documentation_source_changed')
        result[name] = path
    return result
