"""Local synthetic sources/artifacts only; no native/runtime/publication claims."""
from pathlib import Path
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

from kcv.release_inputs import ReleaseError,canonical,digest,inventory
from kcv import release_pipeline as pipeline
from kcv import release_publication as publication
from scripts import build_release,build_apexlang_zip,build_apex_worksheet,curate_apex_sql
from scripts.release_profiles import release_profile

ROOT=Path(__file__).resolve().parents[1]


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(canonical(value));return path


def fixture_source(base):
    """Track explicit public source, with all legacy native/active acceptance absent."""
    source=base/'source';source.mkdir()
    rows=set(pipeline.git(ROOT,'ls-files','-z').decode().split('\0'))
    rows.update(('scripts/sql_transport.py','scripts/curate_apex_sql.py'))
    rows.update('release-docs/'+name for name in build_release.selected_documents(release_profile('2.3.0')))
    excluded={'apex/kcv-explorer.sql','apex/export-validation.json',release_profile('2.3.0').acceptance_path}
    for name in rows:
        if not name or name in excluded or name.startswith(('experiments/','agent-work/','work/')):continue
        path=ROOT/name
        if path.is_file():
            dest=source/name;dest.parent.mkdir(parents=True,exist_ok=True)
            raw=path.read_bytes();dest.write_bytes(raw.replace(b'\r\n',b'\n') if b'\0' not in raw else raw)
    # Approved source-owned overrides are explicit inputs, even before this task is committed.
    profile=release_profile('2.3.0')
    for name in build_release.selected_documents(profile):
        override=ROOT/'release-docs/artifact-mode'/name
        if override.is_file():
            dest=source/'release-docs/artifact-mode'/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(override.read_bytes())
    pipeline.git(source,'init','--quiet');pipeline.git(source,'add','--all')
    env={'GIT_AUTHOR_NAME':'Synthetic Test','GIT_AUTHOR_EMAIL':'test@example.invalid',
         'GIT_COMMITTER_NAME':'Synthetic Test','GIT_COMMITTER_EMAIL':'test@example.invalid'}
    pipeline.git(source,'commit','--quiet','-m','Synthetic pinned source',env=env)
    origin=base/'origin.git';origin.mkdir();pipeline.git(origin,'init','--bare','--quiet')
    pipeline.git(source,'push','--quiet',str(origin),'HEAD:refs/heads/dev')
    identity={'repository':'synthetic/project','commit':pipeline.git(source,'rev-parse','HEAD').decode().strip(),
              'tree':pipeline.git(source,'rev-parse','HEAD^{tree}').decode().strip(),'remote':str(origin),'ref':'refs/heads/dev'}
    pipeline.git(source,'checkout','--quiet','--detach')
    return source,identity


def explicit_inputs(source,identity,base,*,runtime_driver=False):
    external=base/'explicit';external.mkdir();profile=release_profile('2.3.0')
    # Synthetic engine-shaped input; only the metadata curator is exercised.
    from tests.test_apex_sql_portability import RAW
    derived, derivation = curate_apex_sql.curate(RAW)
    sql=external/'native.sql';sql.write_bytes(derived)
    native=write_json(external/'native-receipt.json',{'fixture_only':True,'product_version':'2.3.0',
        'application_source_sha256':build_apex_worksheet.application_source_hash(source),
        'export_sql_sha256':digest(sql.read_bytes()),'engine_import_export_verified':True,
        'engine':{'supporting_objects_exported':False},'artifact_derivation':derivation})
    schema=json.loads((source/'db/manifest.json').read_text());canonical_dir=external/'canonical';canonical_dir.mkdir()
    manifest={'product_version':'2.3.0','canonical_manifest_sha256':digest((source/'db/manifest.json').read_bytes()),
              'ready_checkpoint':schema['migrations'][-1]['id'],'project_migrations':len(schema['migrations']),
              'transport':'trusted-native-apex-builder','routes':{}}
    members={'application.apx':b'app KCV-EXPLORER (\n name: Synthetic fixture\n version: 2.3.0\n)\n',
             '.apex/apexlang.json':b'{"mmdVersion":"26.1.0+3102"}\n',
             'deployments/default.json':b'{"app":{"id":143}}\n',
             'supporting-objects/supporting-objects.apx':b'supportingObject ()\n'}
    for route,kind in [('install','installScript'),('upgrade','upgradeScript')]:
        raw=b"BEGIN DBMS_OUTPUT.PUT_LINE('synthetic only'); END;\n/\n"
        (canonical_dir/(route+'.sql')).write_bytes(raw)
        manifest['routes'][route]=[{'ordinal':1,'step_id':'bootstrap','sequence':10,'path':route+'.sql','sha256':digest(raw)}]
        members[f'supporting-objects/{route}-scripts.apx']=(f'{kind} {route}-001-bootstrap (\n execution {{ sequence: 10 }}\n script {{ contentFile: step.sql }}\n)\n').encode()
        members[f'supporting-objects/{route}-scripts/step.sql']=raw.rstrip(b'\n')
    if runtime_driver:
        from scripts import build_apex_supporting
        driver_raw=b'BEGIN NULL; END;\n/\n'
        driver=build_apex_supporting.static_driver_asset('upgrade',driver_raw)
        manifest['driver_assets']={'upgrade':driver};manifest['static_loader_max_bytes']=32768
        driver_path=canonical_dir/driver['path'];driver_path.parent.mkdir(parents=True);driver_path.write_bytes(driver_raw)
        members[driver['path']]=driver_raw
    write_json(canonical_dir/'manifest.json',manifest)
    static=source/'apex/application/shared-components/static-files'
    for name,path in __import__('kcv.release_inputs',fromlist=['files']).files(static).items():members['shared-components/static-files/'+name]=path.read_bytes()
    members['shared-components/static-files.apx']=(source/'apex/application/shared-components/static-files.apx').read_bytes()
    if runtime_driver:
        members['shared-components/static-files.apx']+=(f'file "{driver["file_name"]}" (\n mimeType: application/octet-stream\n)\n').encode()
    archive=external/'native.apx.zip';archive.write_bytes(build_apexlang_zip.archive_bytes(members))
    receipt=write_json(external/'zip-receipt.json',{'format_version':1,'fixture_only':True,'product_version':'2.3.0',
        'archive_sha256':digest(archive.read_bytes()),'application_source_sha256':build_apex_worksheet.application_source_hash(source),
        'schema_manifest_sha256':manifest['canonical_manifest_sha256'],
        'canonical_supporting_manifest_sha256':digest((canonical_dir/'manifest.json').read_bytes()),
        'native_export':{'status':'passed','format':'APEXLANG','apex_version':'26.1.6'},
        'native_zip_validation':{'status':'passed','apex_version':'26.1.6','archive_sha256':digest(archive.read_bytes())},
        'security_review':{'status':'passed','private_deployment_metadata':False}})
    if runtime_driver:
        sections=[]
        for index,(name,path) in enumerate(sorted(__import__('kcv.release_inputs',fromlist=['files']).files(static).items()),1):
            sections.append(curate_apex_sql.asset_section(name,'application/octet-stream',path.read_bytes(),str(100000+index)))
        sections.append(curate_apex_sql.asset_section(driver['file_name'],driver['mime_type'],driver_raw,'200000'))
        derived,derivation=curate_apex_sql.curate(RAW+b''.join(sections),canonical=canonical_dir,
            runtime_assets=static,apexlang_zip=archive)
        sql.write_bytes(derived)
        record=json.loads(native.read_bytes());record.update(export_sql_sha256=digest(derived),artifact_derivation=derivation)
        write_json(native,record)
    # Metadata-only synthetic basis exercises identity/locator checks without private source text.
    summaries=json.loads((source/'data/public-content-summaries.json').read_text(encoding='utf-8'))['summaries'];basis={}
    for summary in summaries:
        for index,(identifier,sha) in enumerate(zip(summary['basis_passage_ids'],summary['basis_text_sha256'])):
            locator=summary['basis_locators'][min(index,len(summary['basis_locators'])-1)]
            basis[identifier]={'id':identifier,'text_sha256':sha,'source_id':summary['source_id'],
                               'version_id':summary['version_id'],'source_sha256':summary['source_sha256'],**locator}
    basis_path=external/'basis.json';basis_path.write_bytes(canonical(list(basis.values())))
    templates={}
    for name in build_release.selected_documents(profile):
        relative='release-docs/artifact-mode/'+name
        if not (source/relative).exists():relative='release-docs/'+name
        raw=(source/relative).read_bytes()
        templates[name]={'source_path':relative,'source_sha256':digest(raw),
                         'output_sha256':digest(build_release.render_document(name,raw.decode()).encode())}
    docs=write_json(external/'docs.json',{'schema':'kce.release-documentation/v1','product_version':'2.3.0',
        'status':'passed','pending_checks':[],'lifecycle_neutral':True,'requirements_links_are_not_acceptance':True,'templates':templates})
    requirements=write_json(external/'requirements.json',{'schema':'kce.release-requirements/v1','product_version':'2.3.0',
        'capabilities':list(profile.capabilities),'required_routes':list(profile.required_routes),'upgrade_from':profile.upgrade_from})
    paths={'native_sql':sql,'native_sql_receipt':native,'apexlang_zip':archive,'apexlang_receipt':receipt,
           'canonical':canonical_dir,'editorial_basis':basis_path,'documentation_review':docs,'release_record':requirements}
    record={'schema':'kce.release-inputs/v1','product_version':'2.3.0','source':identity,'inputs':{}}
    for name,path in paths.items():record['inputs'][name]={'path':str(path),**({'manifest_sha256':digest((path/'manifest.json').read_bytes())} if name=='canonical' else {'sha256':digest(path.read_bytes())})}
    return write_json(base/'inputs.json',record)


def external_records(candidate,base):
    checked=pipeline.verify(candidate);descriptor=checked['descriptor'];profile=release_profile(checked['product_version'])
    origin=base/'distribution.git';origin.mkdir();pipeline.git(origin,'init','--bare','--quiet')
    notes=base/'notes.md';notes.write_text('Synthetic release exercise only.\n',encoding='utf-8')
    target={'schema':'kce.release-target/v1','destination_kind':'local-simulation','repository':'synthetic/project',
            'git_remote':str(origin),'distribution_branch':'refs/heads/release','tag':'v2.3.0','expected_release_commit':None,
            'author_name':'Synthetic Test','author_email':'test@example.invalid','release_title':'Synthetic 2.3.0',
            'notes_file':str(notes),'credential_provider':None}
    acceptance={'schema':'kce.release-acceptance/v1','product_version':'2.3.0','candidate_sha256':checked['candidate_sha256'],
                'evidence_kind':'synthetic','status':'passed','pending_checks':[],
                'routes':{r:'passed' for r in profile.required_routes},'upgrade_from':profile.upgrade_from,
                'artifact_hashes':{n:r['sha256'] for n,r in descriptor['assets'].items()},
                'reviewer':'synthetic-test','evidence_refs':['synthetic-fixture'],'limits':['No native/runtime acceptance.']}
    authority={'schema':'kce.release-authority/v1','product_version':'2.3.0','candidate_sha256':checked['candidate_sha256'],
               **{k:target[k] for k in ('destination_kind','repository','tag','expected_release_commit')},
               'allowed_operations':['distribution','tag','release','assets','finalize'],'human_authorization_ref':'synthetic:test'}
    return tuple(write_json(base/(name+'.json'),value) for name,value in [('acceptance',acceptance),('authority',authority),('target',target)])


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='kce-pipeline-synthetic-');cls.addClassCleanup(cls.temp.cleanup)
        cls.base=Path(cls.temp.name);cls.source,cls.identity=fixture_source(cls.base)
        cls.inputs=explicit_inputs(cls.source,cls.identity,cls.base)
        cls.candidate=cls.base/'candidate'
        cls.result=pipeline.prepare(cls.source,cls.inputs,cls.candidate)
    def fresh(self):
        folder=Path(tempfile.mkdtemp(dir=self.base));return folder
    def test_fresh_explicit_assembly_and_no_default_inputs(self):
        self.assertEqual(self.result['result'],'verified')
        for name in ('apex/kcv-explorer.sql','apex/export-validation.json','work/catalog-passages.json',release_profile('2.3.0').acceptance_path):
            self.assertFalse((self.source/name).exists(),name)
        requirement=json.loads((self.candidate/'payload'/release_profile('2.3.0').acceptance_path).read_text())
        self.assertEqual(requirement['schema'],'kce.release-requirements/v1')
    def test_repeat_build_is_deterministic_and_excludes_untracked_canary(self):
        private=self.source/'UNTRACKED-PRIVATE.txt';private.write_text('SECRET-CANARY-SHOULD-NOT-APPEAR')
        result=pipeline.prepare(self.source,self.inputs,self.base/'candidate2')
        self.assertEqual(result['candidate_sha256'],self.result['candidate_sha256'])
        for path in (self.base/'candidate2').rglob('*'):
            if path.is_file():self.assertNotIn(b'SECRET-CANARY-SHOULD-NOT-APPEAR',path.read_bytes())
    def test_dirty_tracked_source_and_wrong_hash_fail(self):
        path=self.source/'VERSION';raw=path.read_bytes()
        try:
            path.write_bytes(b'9.9.9\n')
            with self.assertRaisesRegex(ReleaseError,'source_tracked_content_changed'):pipeline.prepare(self.source,self.inputs,self.base/'bad-dirty')
        finally:path.write_bytes(raw)
        record=json.loads(self.inputs.read_text());record['inputs']['native_sql']['sha256']='0'*64
        path=write_json(self.fresh()/'bad-input.json',record)
        with self.assertRaisesRegex(ReleaseError,'release_input_hash_mismatch'):pipeline.prepare(self.source,path,self.base/'bad-hash')
    def test_verify_rejects_extra_and_changed_bytes(self):
        folder=self.fresh()/'candidate';shutil.copytree(self.candidate,folder)
        (folder/'extra').write_text('extra')
        with self.assertRaises(ReleaseError):pipeline.verify(folder)
        (folder/'extra').unlink();(folder/'payload/VERSION').write_text('bad')
        with self.assertRaisesRegex(ReleaseError,'candidate_bytes_changed'):pipeline.verify(folder)
    def test_preview_then_complete_and_resume_zero_mutations(self):
        base=self.fresh();records=external_records(self.candidate,base);state=base/'state'
        result=publication.publish(self.candidate,*records,state)
        self.assertEqual(result['result'],'preview');self.assertFalse(state.exists())
        self.assertEqual(result['product_version'],'2.3.0')
        self.assertIn('expected_release_commit',result['target'])
        self.assertFalse(result['publication_performed'])
        self.assertFalse(result['mutation_performed_this_invocation'])
        result=publication.publish(self.candidate,*records,state,execute=True)
        self.assertEqual(result['result'],'complete');self.assertTrue(result['simulation_performed']);self.assertFalse(result['publication_performed'])
        self.assertRegex(result['verified_distribution_commit'],r'^[0-9a-f]{40}$')
        self.assertRegex(result['verified_tag_object'],r'^[0-9a-f]{40}$')
        with patch.object(publication.LocalAPI,'upload',side_effect=AssertionError('duplicate upload')),patch.object(publication.GitPublication,'push_distribution',side_effect=AssertionError('duplicate push')):
            self.assertEqual(publication.publish(self.candidate,*records,state,execute=True)['result'],'complete')
    def test_successful_mutation_lost_response_reconciles(self):
        for method in ('create','upload','finalize'):
            with self.subTest(method=method):
                base=self.fresh();records=external_records(self.candidate,base);state=base/'state'
                api=publication.LocalAPI(state/'simulation-service');original=getattr(api,method);calls=[]
                def lost(*args):
                    original(*args);calls.append(True);raise ReleaseError('publication_outcome_unknown')
                with patch.object(api,method,side_effect=lost):
                    with self.assertRaises(ReleaseError):publication.publish(self.candidate,*records,state,execute=True,api=api)
                self.assertEqual(len(calls),1)
                result=publication.publish(self.candidate,*records,state,execute=True,api=api)
                self.assertEqual(result['result'],'complete')
    def test_external_record_change_does_not_mutate_candidate(self):
        before=inventory(self.candidate);base=self.fresh();records=external_records(self.candidate,base)
        authority=json.loads(records[1].read_text());authority['candidate_sha256']='0'*64;write_json(records[1],authority)
        with self.assertRaisesRegex(ReleaseError,'authority_binding_mismatch'):publication.publish(self.candidate,*records,base/'state',execute=True)
        self.assertEqual(before,inventory(self.candidate))
    def test_state_overlap_and_unowned_state_rejected(self):
        base=self.fresh();records=external_records(self.candidate,base)
        with self.assertRaisesRegex(ReleaseError,'publisher_state_overlaps_input'):publication.publish(self.candidate,*records,self.candidate,execute=True)
        state=base/'unowned';state.mkdir();(state/'publication-git').mkdir()
        with self.assertRaisesRegex(ReleaseError,'publisher_state_not_owned'):publication.publish(self.candidate,*records,state,execute=True)
    def test_source_identity_schema_is_required(self):
        folder=self.fresh()/'candidate';shutil.copytree(self.candidate,folder)
        descriptor=json.loads((folder/'candidate.json').read_text(encoding='utf-8'));descriptor['source']={'commit':'unbound'}
        write_json(folder/'candidate.json',descriptor)
        with self.assertRaisesRegex(ReleaseError,'candidate_source_identity_invalid'):pipeline.verify(folder)
    def test_canonical_input_alias_cannot_be_output(self):
        output=self.base/'explicit/canonical/../canonical/new-output'
        with self.assertRaisesRegex(ReleaseError,'candidate_output_overlaps_input'):pipeline.prepare(self.source,self.inputs,output)
        self.assertFalse(output.exists())
    def test_inherited_git_routing_does_not_escape(self):
        base=self.fresh();selected=base/'selected';protected=base/'protected';selected.mkdir();protected.mkdir()
        pipeline.git(protected,'init','--bare','--quiet');before=inventory(protected)
        with patch.dict(os.environ,{'GIT_DIR':str(protected),'GIT_OBJECT_DIRECTORY':str(protected/'objects')}):
            pipeline.git(selected,'init','--quiet')
            self.assertTrue((selected/'.git').is_dir())
        self.assertEqual(before,inventory(protected))
    def test_relative_or_ambiguous_git_origin_rejected(self):
        for value in ('relative/origin','somehost:repo','ext::some-command'):
            with self.assertRaises(ReleaseError):pipeline.remote(value,'synthetic/project')
    def test_push_lost_response_and_tampered_journal(self):
        base=self.fresh();records=external_records(self.candidate,base);state=base/'state'
        original=publication.GitPublication.push_distribution
        def lost(instance,intended):original(instance,intended);raise ReleaseError('publication_outcome_unknown')
        with patch.object(publication.GitPublication,'push_distribution',lost):
            with self.assertRaises(ReleaseError):publication.publish(self.candidate,*records,state,execute=True)
        with patch.object(publication.GitPublication,'push_distribution',side_effect=AssertionError('duplicate push')):
            self.assertEqual(publication.publish(self.candidate,*records,state,execute=True)['result'],'complete')
        journal=json.loads((state/'publication.json').read_text(encoding='utf-8'));journal['intended']['tree']='0'*40
        write_json(state/'publication.json',journal)
        with self.assertRaisesRegex(ReleaseError,'publication_intended_objects_changed'):publication.publish(self.candidate,*records,state)
    def test_conflicting_existing_tag_blocks_before_distribution(self):
        base=self.fresh();records=external_records(self.candidate,base);target=json.loads(records[2].read_text(encoding='utf-8'))
        pipeline.git(self.source,'push','--quiet',target['git_remote'],'HEAD:refs/tags/v2.3.0')
        with self.assertRaisesRegex(ReleaseError,'version_tag_conflict'):publication.publish(self.candidate,*records,base/'state',execute=True)
        refs=pipeline.git(self.source,'ls-remote',target['git_remote'],'refs/heads/release')
        self.assertEqual(refs,b'')
    def test_owned_state_rejects_substituted_git_child_before_api(self):
        base=self.fresh();records=external_records(self.candidate,base);state=base/'state'
        _,_,_,binding=publication.contracts(self.candidate,*records)
        state.mkdir();write_json(state/'owner.json',{'schema':'kce.publication-owner/v1','binding':binding})
        child=state/'publication-git';child.mkdir();pipeline.git(child,'init','--quiet')
        with patch.object(publication.LocalAPI,'observe',side_effect=AssertionError('API reached before ownership rejection')):
            with self.assertRaisesRegex(ReleaseError,'publication_git_not_owned'):publication.publish(self.candidate,*records,state)
    def test_git_url_rewriting_rejected(self):
        base=self.fresh();repo=base/'repo';repo.mkdir();pipeline.git(repo,'init','--quiet')
        pipeline.git(repo,'config','url.https://untrusted.invalid/.insteadOf','https://github.com/')
        with self.assertRaisesRegex(ReleaseError,'git_remote_rewrite_rejected'):
            pipeline.checked_remote(repo,'https://github.com/synthetic/project.git')




class RuntimeInputPipelineTests(unittest.TestCase):
    def test_explicit_pipeline_revalidates_runtime_derivative_and_keeps_complete_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);source,identity=fixture_source(base)
            inputs=explicit_inputs(source,identity,base,runtime_driver=True)
            candidate=base/'runtime-candidate'
            result=pipeline.prepare(source,inputs,candidate)
            self.assertEqual(result['result'],'verified')
            self.assertEqual(pipeline.verify(candidate)['candidate_sha256'],result['candidate_sha256'])
            record=json.loads(inputs.read_bytes());paths=record['inputs']
            original_zip=Path(paths['apexlang_zip']['path']).read_bytes()
            self.assertEqual((candidate/'payload/apex/kcv-explorer.apx.zip').read_bytes(),original_zip)
            receipt=json.loads((candidate/'payload/apex/export-validation.json').read_bytes())
            self.assertEqual(receipt['artifact_derivation']['transform'],curate_apex_sql.RUNTIME_TRANSFORM)
            omitted=receipt['artifact_derivation']['omitted_asset']['file_name'].encode()
            for mode in ('install','upgrade'):
                for suffix in ('','_script'):
                    raw=(candidate/f'payload/sql/install/20_{mode}_apex{suffix}.sql').read_bytes()
                    self.assertNotIn(omitted,raw)
                    self.assertIn(b'SET_AUTO_INSTALL_SUP_OBJ(FALSE)',raw)
            self.assertEqual(len(receipt['artifact_derivation']['retained_runtime_assets']),16)


class HTTPTests(unittest.TestCase):
    def test_dot_only_repository_segments_fail_before_provider_or_transport(self):
        class NeverTransport:
            def request(self,*args):raise AssertionError('transport reached')
        def never_credentials(handle):raise AssertionError('credential provider reached')
        for repository in ('../repo','./repo','owner/..','owner/.','../..'):
            with self.subTest(repository=repository):
                self.assertFalse(pipeline.valid_repository(repository))
                with self.assertRaisesRegex(ReleaseError,'repository_identity_invalid'):
                    pipeline.remote('https://github.com/'+repository+'.git',repository)
                with self.assertRaisesRegex(ReleaseError,'repository_identity_invalid'):
                    publication.GitHubAPI(repository,'env:SYNTHETIC',transport=NeverTransport(),credentials=never_credentials)
        self.assertTrue(pipeline.valid_repository('synthetic/project.name'))
        self.assertTrue(pipeline.remote('https://github.com/synthetic/project.name.git','synthetic/project.name'))
        publication.GitHubAPI('synthetic/project.name','env:SYNTHETIC',transport=NeverTransport(),credentials=never_credentials)
    def test_push_only_rewriting_fails_before_git_write(self):
        with tempfile.TemporaryDirectory(prefix='kce-push-guard-') as temporary:
            state=Path(temporary);target={'repository':'synthetic/project','git_remote':'https://github.com/synthetic/project.git',
                                         'distribution_branch':'refs/heads/release','tag':'v2.3.0'}
            adapter=publication.GitPublication(target,state);adapter.initialize()
            pipeline.git(adapter.root,'config','url.https://untrusted.invalid/.pushInsteadOf','https://github.com/')
            with self.assertRaisesRegex(ReleaseError,'git_remote_rewrite_rejected'):
                adapter.push_distribution({'commit':'a'*40})
    def test_input_hash_recovery_names_only_logical_input(self):
        with tempfile.TemporaryDirectory(prefix='kce-input-guard-') as temporary:
            root=Path(temporary);value=write_json(root/'value.json',{});folder=root/'canonical';write_json(folder/'manifest.json',{})
            record={'schema':'kce.release-inputs/v1','product_version':'2.3.0','source':{},'inputs':{}}
            for name in pipeline.INPUT_NAMES:
                record['inputs'][name]=({'path':str(folder),'manifest_sha256':digest(value.read_bytes())} if name=='canonical'
                    else {'path':str(value),'sha256':('0'*64 if name=='native_sql' else digest(value.read_bytes()))})
            path=write_json(root/'inputs.json',record)
            with self.assertRaises(ReleaseError) as caught:pipeline.load_inputs(path)
            self.assertIn('native_sql',caught.exception.next_action)
            self.assertNotIn(str(root),caught.exception.next_action)
    def test_actual_http_mutation_methods_and_headers(self):
        calls=[]
        class Transport:
            def request(self,method,url,headers,body=None):
                calls.append((method,url,headers,body));return 201,{},canonical({'id':7})
        api=publication.GitHubAPI('synthetic/project','env:FAKE',transport=Transport(),credentials=lambda h:'synthetic-token')
        api.create('v2.3.0','a'*40,'Synthetic title','Synthetic notes')
        api.upload(7,'test.zip',b'zip-fixture')
        api.finalize(7)
        self.assertEqual([c[0] for c in calls],['POST','POST','PATCH'])
        self.assertTrue(calls[1][1].startswith('https://uploads.github.com/repos/synthetic/project/releases/7/assets?name='))
        self.assertEqual(json.loads(calls[0][3])['target_commitish'],'a'*40)
        self.assertEqual(calls[1][3],b'zip-fixture')
        self.assertEqual(calls[2][2]['X-GitHub-Api-Version'],'2026-03-10')
    def test_fixed_destination_and_no_redirect_token_forwarding(self):
        class Transport:
            def __init__(self):self.calls=[]
            def request(self,*args):self.calls.append(args);return 302,{'Location':'https://untrusted.invalid'},b''
        transport=Transport();api=publication.GitHubAPI('synthetic/project','env:FAKE',transport=transport,credentials=lambda h:'synthetic-token')
        with self.assertRaises(ReleaseError):api.observe('v2.3.0')
        self.assertEqual(len(transport.calls),1)
        self.assertTrue(transport.calls[0][1].startswith('https://api.github.com/repos/synthetic/project/'))
    def test_paginated_assets_and_exact_digest(self):
        calls=[]
        class Transport:
            def request(self,method,url,headers,body=None):
                calls.append(url)
                if '/tags/' in url:value={'id':1}
                elif url.endswith('&page=1'):value=[{'id':n} for n in range(100)]
                else:value=[{'id':100}]
                return 200,{},canonical(value)
        api=publication.GitHubAPI('synthetic/project','env:FAKE',transport=Transport(),credentials=lambda h:'synthetic-token')
        self.assertEqual(len(api.observe('v2.3.0')['assets']),101);self.assertEqual(len(calls),3)


if __name__=='__main__':unittest.main()
