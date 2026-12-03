"""Adversarial release checkpoint pairing tests against the same real archives."""
import argparse
import json
from pathlib import Path
from runpy import run_path


def main(root, lock_path):
    api=run_path(str(Path(__file__).with_name('release-preflight.py')))
    lock=json.loads(lock_path.read_text())
    a={k:api['archive'](root,v) for k,v in lock['archives'].items()}
    probes=[
        ('wrong archive digest',lambda:api['archive'](root,{**lock['archives']['baseline'],'sha256':'0'*64})),
        ('mixed browser proof',lambda:api['browser'](a['art-firefox'],a['baseline'],lock,'firefox')),
        ('wrong DEV context',lambda:api['site'](a['baseline'],{**lock,'contextId':'0'*64},a['geometry'])),
        ('successor instead of frozen architecture',lambda:api['site'](a['baseline'],lock,a['successor'])),
    ]
    results=[]
    for name,fn in probes:
        try:fn()
        except ValueError as exc:results.append({'name':name,'rejected':True,'error':str(exc)})
        else:raise RuntimeError('accepted '+name)
    print(json.dumps(results,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lock',type=Path);p.add_argument('archive_dir',type=Path);args=p.parse_args()
    main(args.archive_dir,args.lock)
