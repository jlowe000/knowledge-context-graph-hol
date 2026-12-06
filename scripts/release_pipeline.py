#!/usr/bin/env python3
"""Prepare/verify immutable artifacts; preview or explicitly execute guarded publication."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from kcv.release_inputs import ReleaseError
from kcv.release_pipeline import prepare,verify
from kcv.release_publication import publish


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__,epilog='One final JSON object on stdout. Exit 0: locally verified, observed preview or observed completion. Exit 2: failed or not observed. Published state is distinct from mutation performed by this invocation; no command establishes native/runtime acceptance. See docs/release-pipeline.md.')
    commands=parser.add_subparsers(dest='command',required=True)
    p=commands.add_parser('prepare',help='Build locally from an exact published source commit and explicit reviewed inputs.')
    for name in ('source','inputs','output'):p.add_argument('--'+name,required=True)
    p.add_argument('--allow-network-reads',action='store_true')
    p=commands.add_parser('verify',help='Read-only verification of exact candidate bytes; no native/runtime acceptance claim.')
    p.add_argument('--candidate',required=True)
    for command in ('plan','publish'):
        p=commands.add_parser(command,help='Observe and preview publication; writes require publish --execute and exact external authority.')
        for name in ('candidate','acceptance','authority','target','state'):p.add_argument('--'+name,required=True)
        p.add_argument('--allow-network-reads',action='store_true')
        if command=='publish':p.add_argument('--execute',action='store_true')
    args=vars(parser.parse_args(argv));command=args.pop('command')
    try:
        if command=='prepare':args['input_path']=args.pop('inputs');result=prepare(**args);result['mode']='prepare'
        elif command=='verify':result=verify(**args)
        else:result=publish(**args,mode=command)
        result.pop('descriptor',None)
        print(json.dumps(result,sort_keys=True))
        return 2 if result['result']=='not_observed' else 0
    except ReleaseError as error:
        print(json.dumps({'mode':command,'result':'failed','reason':error.code,'next_action':error.next_action,
                          'candidate_sha256':None,'source':None,'target':None,'observation':'validation_incomplete'},sort_keys=True));return 2
    except (OSError,ValueError,TypeError,KeyError):
        print(json.dumps({'mode':command,'result':'failed','reason':'invalid_local_input_or_operation',
                          'candidate_sha256':None,'source':None,'target':None,'observation':'validation_incomplete',
                          'next_action':'Review exact local inputs and retained owned state; raw errors are not published.'},sort_keys=True));return 2


if __name__=='__main__':raise SystemExit(main())
