#!/usr/bin/env python3
"""Permanent application regression distilled from independent finding F1."""
from pathlib import Path
import copy
import hashlib
import json
import shutil
import subprocess
import sys

exe = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
out.mkdir(parents=True, exist_ok=False)
source = Path(__file__).resolve().parents[1] / 'fixtures/subifd'
inputs = out / 'inputs'
shutil.copytree(source, inputs)
base = json.loads((inputs / 'manifest.json').read_text())
results = []
for name, filename, expected in [('absent', 'rgb-0.tif', 0),
        ('real-subifd', 'subifd-real.tif', 1), ('self-subifd', 'subifd-self.tif', 1),
        ('zero-count', 'subifd-zero-count.tif', 1), ('next-only', 'next-only.tif', 1)]:
    q = copy.deepcopy(base)
    q['levels'][0]['rgb'] = filename
    destination = out / name
    q['output_directory'] = str(destination)
    manifest = inputs / (name + '.json')
    manifest.write_text(json.dumps(q))
    run = subprocess.run([str(exe), str(manifest)], capture_output=True, text=True, timeout=40)
    results.append(dict(case=name, expected_exit=expected, actual_exit=run.returncode,
                        output_exists=destination.exists(), stderr=run.stderr))
    (out / 'results.json').write_text(json.dumps(results, indent=2)+'\n')
    assert run.returncode == expected, results[-1]
    if expected:
        assert not destination.exists() and 'fine-published' not in run.stderr, results[-1]
        if name != 'next-only': assert 'Embedded SubIFDs' in run.stderr, results[-1]
    else:
        assert json.loads((destination/'receipt.json').read_text())['status'] == 'complete'
(out/'identity.json').write_text(json.dumps(dict(executable_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),
    fixtures={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in source.iterdir() if p.is_file()}),indent=2)+'\n')
print('SUBIFD_PROFILE=PASS; absent positive, real/self/zero-count SubIFD and independent NextIFD controls')
