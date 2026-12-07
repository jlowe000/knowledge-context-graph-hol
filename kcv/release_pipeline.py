"""Fresh, pinned-source release artifacts. No publisher or credential side effects."""
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit
import zipfile

from .release_inputs import (ReleaseError, canonical, commit_id, contained, digest, files,
                             inventory, ordinary, read_json, relative, schema, sha)


INPUT_NAMES = {'native_sql','native_sql_receipt','apexlang_zip','apexlang_receipt',
               'canonical','editorial_basis','documentation_review','release_record'}


def git(root, *args, data=None, env=None, allow_missing=False):
    # Inherited repository/index/object/config routing must never escape -C.
    environment = {k:v for k,v in os.environ.items() if not k.upper().startswith('GIT_')}
    environment.update(GIT_TERMINAL_PROMPT='0', GIT_CONFIG_NOSYSTEM='1')
    if env: environment.update(env)
    if args and args[0]=='init':args=(*args,'--template=')
    try:
        result = subprocess.run(['git','-c','core.hooksPath=/dev/null','-c','protocol.ext.allow=never',
                                 '-c','core.fsmonitor=false','-C',str(root),*args], input=data,
                                capture_output=True, timeout=60, shell=False, env=environment)
    except (OSError, subprocess.TimeoutExpired):
        raise ReleaseError('git_operation_unavailable') from None
    if allow_missing and result.returncode==1:return b''
    if result.returncode:
        raise ReleaseError('git_operation_failed', 'Reconcile the exact selected local Git inputs or observed destination; raw Git errors are not retained.')
    return result.stdout


def checked_remote(root,value):
    """Reject configured URL rewrites before any network/remote operation."""
    rewriting=git(root,'config','--null','--get-regexp',r'^url\..*\.(insteadof|pushinsteadof)$',allow_missing=True)
    if rewriting:raise ReleaseError('git_remote_rewrite_rejected','Use an invocation without Git URL rewriting, including pushInsteadOf; existing credential providers need not change.')
    observed=git(root,'ls-remote','--get-url',value).decode().strip()
    if observed!=value:raise ReleaseError('git_remote_rewrite_rejected')
    return value


def valid_repository(repository):
    """A logical owner/name cannot contain URL-normalized dot segments."""
    return (isinstance(repository,str)
            and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repository) is not None
            and all(part not in {'.','..'} for part in repository.split('/')))


def remote(value, repository):
    if not valid_repository(repository):
        raise ReleaseError('repository_identity_invalid')
    if not isinstance(value,str) or not value or value.startswith('-') or any(ord(c)<32 for c in value):
        raise ReleaseError('remote_invalid')
    parsed=urlsplit(value)
    if parsed.scheme == 'https':
        if (parsed.netloc != 'github.com' or parsed.query or parsed.fragment
                or parsed.path not in ('/'+repository,'/'+repository+'.git')):
            raise ReleaseError('remote_destination_mismatch')
        return True
    if ('://' in value or '::' in value or value.startswith('git@') or not Path(value).is_absolute()
            or ':' in value.replace(Path(value).drive,'')):
        raise ReleaseError('remote_transport_not_supported')
    ordinary(value,directory=True)
    return False


def source_snapshot(root, declared, allow_network_reads=False):
    root=ordinary(root,directory=True)
    if set(declared) != {'repository','commit','tree','remote','ref'} or not commit_id(declared.get('commit')) or not commit_id(declared.get('tree')):
        raise ReleaseError('source_identity_invalid')
    if declared['ref'] != 'refs/heads/dev': raise ReleaseError('source_ref_must_be_dev')
    network=remote(declared['remote'],declared['repository'])
    if network and not allow_network_reads:
        raise ReleaseError('source_not_observed','Select --allow-network-reads to observe the explicitly selected source origin.')
    head=git(root,'rev-parse','HEAD').decode().strip()
    tree=git(root,'rev-parse','HEAD^{tree}').decode().strip()
    if head != declared['commit'] or tree != declared['tree']: raise ReleaseError('source_head_or_tree_mismatch')
    rows=git(root,'ls-tree','-rz',head).split(b'\0')
    entries, folded={},set()
    for row in rows:
        if not row: continue
        meta,rawname=row.split(b'\t',1)
        mode,kind,oid=meta.decode().split()
        name=rawname.decode('utf-8');relative(name)
        if mode not in ('100644','100755') or kind != 'blob': raise ReleaseError('source_links_or_submodules_not_supported')
        if name.casefold() in folded: raise ReleaseError('source_case_collision')
        folded.add(name.casefold());entries[name]=(mode,oid)
    index={}
    for row in git(root,'ls-files','--stage','-z').split(b'\0'):
        if not row:continue
        meta,rawname=row.split(b'\t',1);mode,oid,stage=meta.decode().split()
        if stage!='0':raise ReleaseError('source_index_conflict')
        index[rawname.decode('utf-8')]=(mode,oid)
    if index!=entries:raise ReleaseError('source_index_changed')
    batch=git(root,'cat-file','--batch',data=('\n'.join(oid for _,oid in entries.values())+'\n').encode())
    stream=BytesIO(batch); blobs={}
    for name,(mode,oid) in entries.items():
        header=stream.readline().decode().split()
        if len(header)!=3 or header[:2]!=[oid,'blob']:raise ReleaseError('source_blob_invalid')
        raw=stream.read(int(header[2]));stream.read(1)
        local=ordinary(contained(root,name)).read_bytes()
        # Git's Windows text checkout convention is the sole permitted byte difference.
        if local!=raw and (b'\0' in raw or local.replace(b'\r\n',b'\n')!=raw):
            raise ReleaseError('source_tracked_content_changed')
        blobs[name]=raw
    observed=git(root,'ls-remote','--refs',checked_remote(root,declared['remote']),declared['ref']).decode().splitlines()
    if len(observed)!=1 or observed[0].split()[1:]!=[declared['ref']]:raise ReleaseError('source_origin_ref_unavailable')
    tip=observed[0].split()[0]
    if not commit_id(tip):raise ReleaseError('source_origin_identity_invalid')
    try:git(root,'merge-base','--is-ancestor',head,tip)
    except ReleaseError:raise ReleaseError('source_commit_not_observed_reachable','Fetch/reconcile the selected origin outside this command, then retry the pinned source.') from None
    return {'repository':declared['repository'],'commit':head,'tree':tree,'dirty':False},blobs


def load_inputs(path):
    path=ordinary(path);record=read_json(path);schema(record,'kce.release-inputs/v1')
    if set(record)!={'schema','product_version','source','inputs'} or set(record.get('inputs',{}))!=INPUT_NAMES:
        raise ReleaseError('release_input_inventory_invalid')
    from scripts.release_profiles import release_profile
    try:release_profile(record['product_version'])
    except ValueError:raise ReleaseError('unsupported_product_version') from None
    resolved={}; identities={}
    for name,item in record['inputs'].items():
        field='manifest_sha256' if name=='canonical' else 'sha256'
        if not isinstance(item,dict) or set(item)!={'path',field} or not sha(item[field]) or not isinstance(item['path'],str):
            raise ReleaseError('release_input_descriptor_invalid')
        value=Path(item['path']);value=value if value.is_absolute() else path.parent/value
        value=ordinary(value,directory=name=='canonical')
        if name=='canonical':
            # The canonical directory is explicitly selected input, not a source-tree scan.
            manifest=ordinary(value/'manifest.json')
            actual=digest(manifest.read_bytes());identities[name]=inventory(value)
        else:actual=digest(value.read_bytes());identities[name]=actual
        if actual!=item[field]:raise ReleaseError('release_input_hash_mismatch','Reconcile the declared hash and reviewed bytes for input '+name+'; no fallback input is used.')
        resolved[name]=value
    return record,resolved,identities


def zip_bytes(root):
    output=BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,path in files(root).items():
            item=zipfile.ZipInfo(name,(1980,1,1,0,0,0));item.create_system=3
            item.external_attr=0o100644<<16;item.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(item,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    return output.getvalue()


def asset_names(version):
    stem='kcv-explorer-'+version
    return {'distribution':stem+'-distribution.zip','apex':stem+'.apx.zip',
            'provenance':stem+'-provenance.json','checksums':stem+'-SHA256SUMS.txt'}


def prepare(source, input_path, output, *, allow_network_reads=False):
    source=ordinary(source,directory=True);record,inputs,identities=load_inputs(input_path)
    snapshot,blobs=source_snapshot(source,record['source'],allow_network_reads)
    version=record['product_version']
    if blobs.get('VERSION',b'').decode().strip()!=version:raise ReleaseError('source_version_mismatch')
    output=Path(output).absolute()
    if output.exists():raise ReleaseError('candidate_output_already_exists')
    for parent in output.parents:
        if parent.exists():ordinary(parent,directory=True)
        if (parent/'.git').exists():raise ReleaseError('candidate_output_inside_checkout')
    output=output.resolve()
    for protected in (source,*inputs.values()):
        if output.is_relative_to(protected) or protected.is_relative_to(output):raise ReleaseError('candidate_output_overlaps_input')
    output.mkdir(parents=True)
    (output/'INCOMPLETE').write_text('Owned preparation output; candidate.json is written only after verification.\n',encoding='utf-8')
    from scripts import build_release
    with tempfile.TemporaryDirectory(prefix='kce-release-source-') as temporary:
        clean=Path(temporary)
        for name,raw in blobs.items():
            dest=contained(clean,name);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        build_release.build(output/'payload',source_root=clean,artifact_mode=True,source_identity=snapshot,
            native_sql=inputs['native_sql'],native_receipt=inputs['native_sql_receipt'],
            apexlang_archive=inputs['apexlang_zip'],apexlang_receipt=inputs['apexlang_receipt'],
            apexlang_canonical=inputs['canonical'],editorial_basis=inputs['editorial_basis'],
            documentation_review=inputs['documentation_review'],release_record=inputs['release_record'])
    after_record,_,after_identities=load_inputs(input_path)
    if source_snapshot(source,record['source'],allow_network_reads)[0]!=snapshot or after_record!=record or after_identities!=identities:
        raise ReleaseError('inputs_changed_during_preparation')
    payload=inventory(output/'payload');names=asset_names(version);assets=output/'assets';assets.mkdir()
    (assets/names['distribution']).write_bytes(zip_bytes(output/'payload'))
    from scripts.build_release import APEX_LED_ARCHIVE
    (assets/names['apex']).write_bytes((output/'payload'/APEX_LED_ARCHIVE).read_bytes())
    implementation=Path(__file__).resolve().parents[1]
    tools={name:digest((implementation/name).read_bytes()) for name in
           ('kcv/release_pipeline.py','kcv/release_inputs.py','scripts/build_release.py',
            'scripts/build_apex_worksheet.py','scripts/curate_apex_sql.py','kcv/editorial.py')}
    provenance={'schema':'kce.release-provenance/v1','product_version':version,'source':snapshot,
        'tooling_sha256':tools,'inputs':{name:{k:v for k,v in item.items() if k!='path'} for name,item in record['inputs'].items()},
        'payload_sha256':digest(canonical(payload)),
        'native_acceptance':'external; preparation does not execute native installation or tests'}
    (assets/names['provenance']).write_bytes(canonical(provenance))
    sums=''.join(digest((assets/name).read_bytes())+'  '+name+'\n' for name in sorted(names.values()) if name!=names['checksums'])
    (assets/names['checksums']).write_text(sums,encoding='utf-8',newline='\n')
    descriptor={'schema':'kce.release-candidate/v1','product_version':version,'source':snapshot,
                'payload':payload,'assets':inventory(assets)}
    (output/'INCOMPLETE').unlink()
    (output/'candidate.json').write_bytes(canonical(descriptor))
    return verify(output)


def verify(candidate):
    root=ordinary(candidate,directory=True);descriptor=read_json(root/'candidate.json')
    schema(descriptor,'kce.release-candidate/v1')
    if set(descriptor)!={'schema','product_version','source','payload','assets'}:raise ReleaseError('candidate_descriptor_invalid')
    source=descriptor['source']
    if (not isinstance(source,dict) or set(source)!={'repository','commit','tree','dirty'}
            or not valid_repository(source['repository'])
            or not commit_id(source['commit']) or not commit_id(source['tree']) or source['dirty'] is not False):
        raise ReleaseError('candidate_source_identity_invalid')
    from scripts.release_profiles import release_profile
    from scripts.build_release import APEX_LED_ARCHIVE
    try:release_profile(descriptor['product_version'])
    except ValueError:raise ReleaseError('unsupported_product_version') from None
    names=asset_names(descriptor['product_version'])
    if set(descriptor['assets'])!=set(names.values()):raise ReleaseError('candidate_asset_set_mismatch')
    expected={'candidate.json',*('payload/'+p for p in descriptor['payload']),*('assets/'+p for p in descriptor['assets'])}
    found=files(root)
    if set(found)!=expected:raise ReleaseError('candidate_inventory_changed')
    raw={name:path.read_bytes() for name,path in found.items()}
    def records(prefix):return {name[len(prefix):]:{'size':len(value),'sha256':digest(value)} for name,value in raw.items() if name.startswith(prefix)}
    if records('payload/')!=descriptor['payload'] or records('assets/')!=descriptor['assets']:
        raise ReleaseError('candidate_bytes_changed')
    if raw['candidate.json']!=canonical(descriptor):raise ReleaseError('candidate_not_canonical')
    assets=root/'assets'
    try:
        with zipfile.ZipFile(BytesIO(raw['assets/'+names['distribution']])) as archive:
            entries=archive.infolist()
            if [entry.filename for entry in entries]!=sorted(descriptor['payload']):raise ReleaseError('distribution_zip_mismatch')
            for entry in entries:
                if (entry.date_time!=(1980,1,1,0,0,0) or entry.create_system!=3 or entry.external_attr!=0o100644<<16
                        or entry.compress_type!=zipfile.ZIP_DEFLATED or entry.flag_bits&1
                        or archive.read(entry)!=raw['payload/'+entry.filename]):raise ReleaseError('distribution_zip_mismatch')
    except zipfile.BadZipFile:raise ReleaseError('distribution_zip_invalid') from None
    if raw['assets/'+names['apex']]!=raw['payload/'+APEX_LED_ARCHIVE]:raise ReleaseError('apex_asset_mismatch')
    provenance=read_json(assets/names['provenance']);schema(provenance,'kce.release-provenance/v1')
    if provenance.get('source')!=descriptor['source'] or provenance.get('product_version')!=descriptor['product_version'] or provenance.get('payload_sha256')!=digest(canonical(descriptor['payload'])):
        raise ReleaseError('provenance_identity_mismatch')
    sums=''.join(descriptor['assets'][name]['sha256']+'  '+name+'\n' for name in sorted(names.values()) if name!=names['checksums'])
    if (assets/names['checksums']).read_text(encoding='utf-8')!=sums:raise ReleaseError('asset_checksums_mismatch')
    return {'mode':'verify','candidate_sha256':digest(canonical(descriptor)),'source':descriptor['source'],
            'target':None,'observation':'local_bytes_verified','result':'verified',
            'next_action':'Obtain independent native/runtime acceptance for these exact artifacts before publication.',
            'product_version':descriptor['product_version'],'descriptor':descriptor}
