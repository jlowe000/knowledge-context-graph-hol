"""Guarded Git/GitHub publication with observed-state reconciliation.

Only publish(execute=True) mutates a selected destination. Unit tests inject HTTP
transports and use disposable local Git remotes; production hosts are fixed.
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import uuid

from .release_inputs import ReleaseError, canonical, commit_id, digest, ordinary, read_json, schema, sha
from .release_pipeline import checked_remote, git, remote, valid_repository, verify


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward a credential to a redirect destination.


class HTTPTransport:
    def request(self, method, url, headers, body=None):
        request=Request(url,data=body,headers=headers,method=method)
        try:
            with build_opener(NoRedirect()).open(request,timeout=30) as response:
                return response.status,dict(response.headers),response.read(8*1024*1024+1)
        except HTTPError as error:
            return error.code,dict(error.headers),b''
        except (OSError,URLError):
            raise ReleaseError('publication_outcome_unknown','Observe the destination again before retrying; no mutation was automatically repeated.') from None


class GitHubAPI:
    """No arbitrary origins, redirect following or persistent token storage."""
    def __init__(self, repository, provider, *, transport=None, credentials=None):
        if not valid_repository(repository):raise ReleaseError('repository_identity_invalid')
        if not isinstance(provider,str) or not re.fullmatch(r'env:[A-Za-z_][A-Za-z0-9_]*',provider):raise ReleaseError('credential_provider_invalid')
        self.repository,self.provider=repository,provider
        self.transport=transport or HTTPTransport()
        self.credentials=credentials or (lambda handle:os.environ.get(handle[4:]))

    def request(self, method, path, body=None, *, upload=False, binary=False, missing=False):
        base='https://uploads.github.com' if upload else 'https://api.github.com'
        prefix='/repos/'+self.repository+'/releases'
        if not path.startswith(prefix) or any(c in path for c in ('\r','\n','\\','#')):
            raise ReleaseError('api_destination_invalid')
        token=self.credentials(self.provider)
        if not isinstance(token,str) or not token or '\n' in token or '\r' in token:raise ReleaseError('credential_provider_unavailable')
        headers={'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2026-03-10',
                 'Authorization':'Bearer '+token,'Content-Type':'application/octet-stream' if binary else 'application/json'}
        status,_,raw=self.transport.request(method,base+path,headers,body if binary or body is None else canonical(body))
        if missing and status==404:return None
        if status not in (200,201):
            raise ReleaseError('github_observation_or_operation_failed','Reconcile the selected GitHub state; redirects and raw service errors are not followed or retained.')
        if len(raw)>8*1024*1024:raise ReleaseError('github_response_too_large')
        try:return json.loads(raw)
        except (TypeError,ValueError):raise ReleaseError('github_response_invalid') from None

    def observe(self, tag):
        base='/repos/'+self.repository+'/releases'
        release=self.request('GET',base+'/tags/'+quote(tag,safe=''),missing=True)
        if release is None:return None
        if not isinstance(release,dict) or type(release.get('id')) is not int:raise ReleaseError('github_response_invalid')
        assets=[]
        for page in range(1,101):
            rows=self.request('GET',base+'/'+str(release['id'])+'/assets?per_page=100&page='+str(page))
            if not isinstance(rows,list):raise ReleaseError('github_response_invalid')
            assets.extend(rows)
            if len(rows)<100:break
        else:raise ReleaseError('github_asset_pagination_limit')
        return dict(release,assets=assets)

    def create(self, tag, commit, title, body):
        return self.request('POST','/repos/'+self.repository+'/releases',
                            {'tag_name':tag,'target_commitish':commit,'name':title,'body':body,'draft':True,'prerelease':False})
    def upload(self, release_id, name, raw):
        return self.request('POST','/repos/'+self.repository+'/releases/'+str(release_id)+'/assets?name='+quote(name,safe=''),raw,upload=True,binary=True)
    def finalize(self, release_id):
        return self.request('PATCH','/repos/'+self.repository+'/releases/'+str(release_id),{'draft':False})


class LocalAPI:
    """Explicit local simulation service; never reported as publication."""
    def __init__(self, directory):self.directory=Path(directory)
    def observe(self, tag):
        path=self.directory/'release.json'
        return read_json(path) if path.exists() else None
    def create(self, tag, commit, title, body):
        if self.observe(tag) is not None:raise ReleaseError('simulation_release_already_exists')
        self.directory.mkdir(parents=True,exist_ok=True)
        value={'id':1,'tag_name':tag,'target_commitish':commit,'name':title,'body':body,'draft':True,'prerelease':False,'assets':[]}
        atomic(self.directory/'release.json',value);return value
    def upload(self, release_id, name, raw):
        value=read_json(self.directory/'release.json')
        if any(row['name']==name for row in value['assets']):raise ReleaseError('simulation_asset_already_exists')
        (self.directory/name).write_bytes(raw)
        value['assets'].append({'id':len(value['assets'])+1,'name':name,'size':len(raw),'digest':'sha256:'+digest(raw),'state':'uploaded'})
        atomic(self.directory/'release.json',value)
    def finalize(self, release_id):
        value=read_json(self.directory/'release.json');value['draft']=False
        atomic(self.directory/'release.json',value)


def atomic(path,value):
    path=Path(path);temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    with temp.open('xb') as stream:stream.write(canonical(value));stream.flush();os.fsync(stream.fileno())
    os.replace(temp,path)


def contracts(candidate,acceptance_path,authority_path,target_path):
    checked=verify(candidate);descriptor=checked['descriptor'];identity=checked['candidate_sha256'];version=checked['product_version']
    acceptance,authority,target=map(read_json,(acceptance_path,authority_path,target_path))
    schema(acceptance,'kce.release-acceptance/v1');schema(authority,'kce.release-authority/v1');schema(target,'kce.release-target/v1')
    required={'schema','destination_kind','repository','git_remote','distribution_branch','tag','expected_release_commit',
              'author_name','author_email','release_title','notes_file','credential_provider'}
    if set(target)!=required or target['destination_kind'] not in ('local-simulation','github'):
        raise ReleaseError('publication_target_invalid')
    network=remote(target['git_remote'],target['repository'])
    if network!=(target['destination_kind']=='github'):raise ReleaseError('publication_transport_mismatch')
    if target['distribution_branch']!='refs/heads/release' or target['tag']!='v'+version:raise ReleaseError('publication_ref_binding_invalid')
    if target['expected_release_commit'] is not None and not commit_id(target['expected_release_commit']):raise ReleaseError('publication_baseline_invalid')
    for key in ('author_name','author_email','release_title'):
        if not isinstance(target[key],str) or not target[key] or len(target[key])>200 or any(c in target[key] for c in '\r\n<>\0'):
            raise ReleaseError('publication_public_identity_invalid')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+',target['author_email']):raise ReleaseError('publication_public_email_invalid')
    if network and (not isinstance(target['credential_provider'],str) or not re.fullmatch(r'env:[A-Za-z_][A-Za-z0-9_]*',target['credential_provider'])):
        raise ReleaseError('credential_provider_invalid')
    if not network and target['credential_provider'] is not None:raise ReleaseError('simulation_must_not_use_credentials')
    if set(authority)!={'schema','product_version','candidate_sha256','destination_kind','repository','tag','expected_release_commit','allowed_operations','human_authorization_ref'}:
        raise ReleaseError('authority_contract_invalid')
    if (authority['product_version']!=version or authority['candidate_sha256']!=identity
            or any(authority[key]!=target[key] for key in ('destination_kind','repository','tag','expected_release_commit'))
            or set(authority['allowed_operations'])!={'distribution','tag','release','assets','finalize'}
            or not isinstance(authority['human_authorization_ref'],str) or not re.fullmatch(r'[A-Za-z0-9_./:#-]{1,200}',authority['human_authorization_ref'])):
        raise ReleaseError('authority_binding_mismatch')
    from scripts.release_profiles import release_profile
    profile=release_profile(version)
    if set(acceptance)!={'schema','product_version','candidate_sha256','evidence_kind','status','pending_checks','routes','upgrade_from','artifact_hashes','reviewer','evidence_refs','limits'}:
        raise ReleaseError('acceptance_contract_invalid')
    expected={name:row['sha256'] for name,row in descriptor['assets'].items()}
    if (acceptance['product_version']!=version or acceptance['candidate_sha256']!=identity
            or acceptance['evidence_kind'] not in ('synthetic','imported_runtime')
            or network and acceptance['evidence_kind']!='imported_runtime'
            or acceptance['status']!='passed' or acceptance['pending_checks']!=[]
            or acceptance['routes']!={name:'passed' for name in profile.required_routes}
            or acceptance['upgrade_from']!=profile.upgrade_from or acceptance['artifact_hashes']!=expected
            or not isinstance(acceptance['reviewer'],str) or not acceptance['reviewer']
            or not isinstance(acceptance['evidence_refs'],list) or not acceptance['evidence_refs']
            or not isinstance(acceptance['limits'],list) or not acceptance['limits']):
        raise ReleaseError('acceptance_incomplete_or_mismatched')
    notes=Path(target['notes_file'])
    if not notes.is_absolute():notes=Path(target_path).absolute().parent/notes
    try:body=ordinary(notes).read_text(encoding='utf-8')
    except (OSError,UnicodeError):raise ReleaseError('release_notes_unavailable') from None
    if len(body.encode())>100000:raise ReleaseError('release_notes_too_large')
    body=body.rstrip()+'\n\nCandidate SHA256: '+identity+'\n'
    bindings=digest(canonical({'candidate':identity,'acceptance':acceptance,'authority':authority,'target':target,'notes_sha256':digest(body.encode())}))
    return checked,target,body,bindings


def validate_state(directory, candidate, inputs, binding):
    directory=Path(directory).absolute()
    for parent in (directory,*directory.parents):
        if parent.exists():ordinary(parent,directory=True)
    directory=directory.resolve()
    for protected in (Path(candidate).resolve(),*(Path(x).resolve() for x in inputs)):
        if directory.is_relative_to(protected) or protected.is_relative_to(directory):
            raise ReleaseError('publisher_state_overlaps_input')
    for parent in (directory,*directory.parents):
        if (parent/'.git').exists():raise ReleaseError('publisher_state_inside_checkout')
        if parent.exists():ordinary(parent,directory=True)
    if directory.exists():
        marker=directory/'owner.json'
        if not marker.exists() or read_json(marker)!={'schema':'kce.publication-owner/v1','binding':binding}:
            raise ReleaseError('publisher_state_not_owned')
    return directory


@contextmanager
def claim(directory,binding):
    directory=Path(directory).absolute()
    for parent in (directory,*directory.parents):
        if (parent/'.git').exists():raise ReleaseError('publisher_state_inside_checkout')
        if parent.exists():ordinary(parent,directory=True)
    if not directory.exists():
        directory.mkdir(parents=True)
        atomic(directory/'owner.json',{'schema':'kce.publication-owner/v1','binding':binding})
    lock=directory/'publication.lock'
    try:stream=lock.open('x',encoding='utf-8')
    except FileExistsError:raise ReleaseError('publication_claim_exists','Reconcile the existing owner; a stale claim is never removed by age.') from None
    try:
        stream.write('Exclusive publication invocation.\n');stream.close();yield directory
    finally:stream.close();lock.unlink()


def object_identity(kind,raw):
    return hashlib.sha1(kind.encode()+b' '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def intended_objects(candidate,target,identity,epoch):
    """Pure Git-object identities: preview does not trust a journal's object IDs."""
    if type(epoch) is not int or not 946684800 <= epoch <= int(time.time())+300:
        raise ReleaseError('publication_intent_time_invalid')
    from .release_inputs import files
    nodes={};blobs=[]
    for name,path in files(Path(candidate)/'payload').items():
        raw=path.read_bytes();oid=object_identity('blob',raw);blobs.append((path,oid))
        current=nodes;parts=name.split('/')
        for part in parts[:-1]:current=current.setdefault(part,{})
        current[parts[-1]]=oid
    trees=[]
    def tree(node):
        result=[]
        for name,value in sorted(node.items(),key=lambda item:(item[0]+('/' if isinstance(item[1],dict) else '')).encode()):
            nested=isinstance(value,dict);oid=tree(value) if nested else value
            result.append(('40000' if nested else '100644').encode()+b' '+name.encode()+b'\0'+bytes.fromhex(oid))
        raw=b''.join(result);oid=object_identity('tree',raw);trees.append((raw,oid));return oid
    tree_id=tree(nodes);parent=target['expected_release_commit']
    who=target['author_name']+' <'+target['author_email']+'> '+str(epoch)+' +0000'
    commit_raw=('tree '+tree_id+'\n'+('parent '+parent+'\n' if parent else '')+
                'author '+who+'\ncommitter '+who+'\n\nRelease '+target['tag']+'\n\nCandidate SHA256: '+identity+'\n').encode()
    commit=object_identity('commit',commit_raw)
    tag_raw=('object '+commit+'\ntype commit\ntag '+target['tag']+'\ntagger '+who+'\n\nCandidate SHA256: '+identity+'\n').encode()
    intended={'commit':commit,'tree':tree_id,'tag_object':object_identity('tag',tag_raw),'parent':parent,'intent_epoch':epoch}
    return intended,blobs,trees,commit_raw,tag_raw


class GitPublication:
    def __init__(self,target,state):self.target,self.root=target,Path(state)/'publication-git'
    def validate_owned(self):
        if self.root.exists():
            ordinary(self.root,directory=True);ordinary(self.root/'.git',directory=True)
            marker=self.root/'owned-publication.json'
            if not marker.exists() or read_json(marker)!={'schema':'kce.publication-git/v1','repository':self.target['repository']}:
                raise ReleaseError('publication_git_not_owned')
    def observe(self):
        self.validate_owned()
        # A local directory is sufficient to run ls-remote, including on preview.
        root=self.root if self.root.exists() else Path.cwd()
        rows=git(root,'ls-remote',checked_remote(root,self.target['git_remote']),self.target['distribution_branch'],
                 'refs/tags/'+self.target['tag'],'refs/tags/'+self.target['tag']+'^{}').decode().splitlines()
        return {row.split()[1]:row.split()[0] for row in rows}
    def initialize(self):
        marker=self.root/'owned-publication.json'
        if not self.root.exists():
            self.root.mkdir();git(self.root,'init','--quiet')
            atomic(marker,{'schema':'kce.publication-git/v1','repository':self.target['repository']})
        else:
            self.validate_owned()
    def prepare_commit(self,candidate,identity,epoch):
        self.initialize();baseline=self.target['expected_release_commit']
        if baseline:git(self.root,'fetch','--quiet','--no-tags',checked_remote(self.root,self.target['git_remote']),baseline)
        intended,blobs,trees,commit_raw,tag_raw=intended_objects(candidate,self.target,identity,epoch)
        paths=''.join(str(path.absolute()).replace('\\','/')+'\n' for path,_ in blobs).encode()
        actual=git(self.root,'hash-object','-w','--no-filters','--stdin-paths',data=paths).decode().splitlines()
        if actual!=[oid for _,oid in blobs]:raise ReleaseError('publication_blob_identity_changed')
        for raw,oid in trees:
            if git(self.root,'hash-object','-w','-t','tree','--stdin',data=raw).decode().strip()!=oid:raise ReleaseError('publication_tree_identity_changed')
        if git(self.root,'hash-object','-w','-t','commit','--stdin',data=commit_raw).decode().strip()!=intended['commit']:raise ReleaseError('publication_commit_identity_changed')
        if git(self.root,'mktag',data=tag_raw).decode().strip()!=intended['tag_object']:raise ReleaseError('publication_tag_identity_changed')
        return intended
    def push_distribution(self,intended):
        git(self.root,'push','--no-follow-tags','--recurse-submodules=no',checked_remote(self.root,self.target['git_remote']),intended['commit']+':'+self.target['distribution_branch'])
    def push_tag(self,intended):
        git(self.root,'push','--no-follow-tags','--recurse-submodules=no',checked_remote(self.root,self.target['git_remote']),intended['tag_object']+':refs/tags/'+self.target['tag'])


def reconcile(refs,release,target,body,descriptor,intended):
    baseline=target['expected_release_commit'];branch=refs.get(target['distribution_branch'])
    commit=intended.get('commit') if intended else None
    if branch not in {baseline,commit} or (branch is None and baseline is not None):raise ReleaseError('distribution_baseline_conflict')
    tag='refs/tags/'+target['tag'];tag_oid=refs.get(tag);peeled=refs.get(tag+'^{}')
    if tag_oid and (not intended or tag_oid!=intended['tag_object'] or peeled!=commit):raise ReleaseError('version_tag_conflict')
    if release:
        if (not intended or release.get('tag_name')!=target['tag'] or release.get('target_commitish')!=commit
                or release.get('name')!=target['release_title'] or release.get('body')!=body
                or release.get('prerelease') is not False or type(release.get('draft')) is not bool):
            raise ReleaseError('github_release_conflict')
        seen=set()
        for asset in release.get('assets',[]):
            name=asset.get('name');expected=descriptor['assets'].get(name)
            if name in seen or expected is None:raise ReleaseError('release_asset_set_conflict')
            seen.add(name)
            if asset.get('size')!=expected['size'] or asset.get('digest')!='sha256:'+expected['sha256'] or asset.get('state')!='uploaded':
                raise ReleaseError('release_asset_identity_conflict','Reconcile asset digest/size/state; no overwrite or unverified readback is permitted.')
        if release['draft'] is False and seen!=set(descriptor['assets']):raise ReleaseError('published_release_incomplete')
    return {'distribution':commit is not None and branch==commit,'tag':tag_oid is not None,
            'release':release is not None,'assets':{a['name'] for a in release['assets']} if release else set(),
            'finalized':release is not None and release['draft'] is False}


def publish(candidate,acceptance,authority,target,state,*,execute=False,allow_network_reads=False,api=None,mode='publish'):
    checked,selected,body,binding=contracts(candidate,acceptance,authority,target)
    mutated=False
    def summary(result,observation,steps=None):
        complete=result=='complete'
        return {'mode':mode,'candidate_sha256':checked['candidate_sha256'],'source':checked['source'],
                'product_version':checked['product_version'],
                'target':{key:selected[key] for key in ('destination_kind','repository','tag','distribution_branch','expected_release_commit')},
                'observation':observation,'result':result,'completed_steps':steps,
                'verified_distribution_commit':steps.get('distribution_commit') if steps else None,
                'verified_tag_object':steps.get('tag_object') if steps else None,
                'release_url':('https://github.com/'+selected['repository']+'/releases/tag/'+selected['tag']
                               if complete and selected['destination_kind']=='github' else None),
                'published_state_verified':complete and selected['destination_kind']=='github',
                'mutation_performed_this_invocation':mutated,
                'publication_performed':complete and mutated and selected['destination_kind']=='github',
                'simulation_performed':complete and mutated and selected['destination_kind']=='local-simulation',
                'next_action':('No publisher changes remain; retain the verified receipt.' if result=='complete' else
                               'Review exact authority and observed plan, then select publish --execute.' if result=='preview' else
                               'Select --allow-network-reads to observe this exact destination.')}
    if selected['destination_kind']=='github' and not allow_network_reads:return summary('not_observed','network_reads_not_selected')
    notes=Path(selected['notes_file'])
    if not notes.is_absolute():notes=Path(target).absolute().parent/notes
    state=validate_state(state,candidate,(acceptance,authority,target,notes),binding);journal_path=state/'publication.json'
    publication=GitPublication(selected,state)
    api=api or (GitHubAPI(selected['repository'],selected['credential_provider']) if selected['destination_kind']=='github' else LocalAPI(state/'simulation-service'))
    def journal_read():
        if not journal_path.exists():return None
        journal=read_json(journal_path)
        if journal.get('binding')!=binding:raise ReleaseError('publication_journal_binding_changed')
        intended=journal.get('intended')
        if not isinstance(intended,dict) or set(intended)!={'commit','tree','tag_object','parent','intent_epoch'} or any(not commit_id(intended[k]) for k in ('commit','tree','tag_object')) or intended['parent']!=selected['expected_release_commit']:
            raise ReleaseError('publication_journal_invalid')
        if intended_objects(candidate,selected,checked['candidate_sha256'],intended['intent_epoch'])[0]!=intended:
            raise ReleaseError('publication_intended_objects_changed')
        return journal
    def observation(journal):
        publication.validate_owned()
        refs=publication.observe();release=api.observe(selected['tag'])
        status=reconcile(refs,release,selected,body,checked['descriptor'],journal['intended'] if journal else None)
        status['distribution_commit']=journal['intended']['commit'] if journal and status['distribution'] else None
        status['tag_object']=journal['intended']['tag_object'] if journal and status['tag'] else None
        return release,status
    if not execute or mode=='plan':
        journal=journal_read();_,status=observation(journal)
        serial=dict(status,assets=sorted(status['assets']))
        return summary('complete' if status['finalized'] and status['distribution'] and status['tag'] else 'preview','destination_observed',serial)
    with claim(state,binding):
        journal=journal_read();release,status=observation(journal)  # All existing conflicts checked before first mutation.
        if journal is None:
            epoch=int(time.time())
            intended=intended_objects(candidate,selected,checked['candidate_sha256'],epoch)[0]
            journal={'schema':'kce.publication-state/v1','binding':binding,'intended':intended,'pending':None}
            atomic(journal_path,journal)
        # Reconstruct actual owned objects, never treating journal IDs as proof.
        if publication.prepare_commit(candidate,checked['candidate_sha256'],journal['intended']['intent_epoch'])!=journal['intended']:
            raise ReleaseError('publication_intended_objects_changed')
        def mutate(label,action):
            nonlocal mutated
            if contracts(candidate,acceptance,authority,target)[3]!=binding:raise ReleaseError('publication_inputs_changed')
            observation(journal)
            journal['pending']=label;atomic(journal_path,journal)
            action()  # No blind mutation retry: a lost response exits with pending state.
            mutated=True
            journal['pending']=None;atomic(journal_path,journal)
            return observation(journal)
        release,status=observation(journal)
        if not status['distribution']:release,status=mutate('distribution',lambda:publication.push_distribution(journal['intended']))
        if not status['tag']:release,status=mutate('tag',lambda:publication.push_tag(journal['intended']))
        if not status['release']:
            release,status=mutate('release',lambda:api.create(selected['tag'],journal['intended']['commit'],selected['release_title'],body))
        for name in sorted(checked['descriptor']['assets']):
            if name not in status['assets']:
                release_id=release['id']
                release,status=mutate('asset:'+name,lambda n=name,r=release_id:api.upload(r,n,(Path(candidate)/'assets'/n).read_bytes()))
        if not status['finalized']:
            release_id=release['id'];release,status=mutate('finalize',lambda:api.finalize(release_id))
        result=summary('complete','destination_observed',dict(status,assets=sorted(status['assets'])))
        atomic(state/'receipt.json',result)
        return result
