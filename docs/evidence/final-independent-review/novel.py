#!/usr/bin/env python3
"""Bounded independent final review probes; stdlib only, no source changes/builds.
Run: python3 /tmp/dunia-final-independent-review/novel.py
"""
import copy, hashlib, json, pathlib, resource, struct, subprocess, time
P=pathlib.Path(__file__).resolve().parent
F=P/'novel'; F.mkdir(exist_ok=True)
EXE=pathlib.Path('/home/alexander/Dokumente/ChatGPT/dunia-image-pipeline/.qualification/develop-packages/candidate/preview')
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
RESULTS=[]
def dump(p,v): p.write_text(json.dumps(v,indent=2,allow_nan=False)+'\n')
def make_tiff(path,w,h,b,extra=(),next_ifd=0,append=b''):
    # Distinct constant channels support a direct oracle. Single full-height strip.
    tags=[(256,4,[w]),(257,4,[h]),(258,3,[8]*b),(259,3,[1]),(262,3,[2 if b==3 else 1]),
          (273,4,[0]),(277,3,[b]),(278,4,[h]),(279,4,[w*h*b]),(284,3,[1])]+list(extra)
    tags.sort(key=lambda t:t[0]); end=8+2+12*len(tags)+4; payload=bytearray(); entries=[]
    for tag,typ,values in tags:
        raw=struct.pack('<'+{2:'B',3:'H',4:'I'}[typ]*len(values),*values)
        loc=struct.pack('<I',end+len(payload)) if len(raw)>4 else raw.ljust(4,b'\0')
        if len(raw)>4: payload+=raw
        entries.append([tag,typ,len(values),loc])
    for e in entries:
        if e[0]==273: e[3]=struct.pack('<I',end+len(payload))
    pixels=bytes([40,80,120] if b==3 else [255])*(w*h)
    directory=b''.join(struct.pack('<HHI',*e[:3])+e[3] for e in entries)
    path.write_bytes(b'II*\0'+struct.pack('<I',8)+struct.pack('<H',len(tags))+directory+struct.pack('<I',next_ifd)+payload+pixels+append)

Q=dict(schema='dunia-preview-1',source='novel-independent-constant',revision='novel-v1',
       roles=['red','green','blue','nearInfrared'],rgb_unit='unit-reflectance',nir_unit='unit-reflectance',
       sample_encoding='u8-divided-by-255',presentation='numeric-channels',alpha='absent',
       nodata='external-binary-mask',pixel_interpretation='PixelIsArea',spatial_unit='m',crs='caller:local-m',
       levels=[],roi=[1,1,3,2],coarse_target=[3,2],brightness=0,contrast=0,gamma=1)
for i,(w,h) in enumerate([(5,3),(3,2)]):
    for role,b in [('rgb',3),('nir',1),('mask',1)]: make_tiff(F/f'{role}-{i}.tif',w,h,b)
    Q['levels'].append(dict(width=w,height=h,rgb=f'rgb-{i}.tif',nir=f'nir-{i}.tif',mask=f'mask-{i}.tif',
       grid=f'grid-{i}',nir_grid=f'grid-{i}',mask_grid=f'grid-{i}',revision=f'level-{i}',nir_revision=f'level-{i}',
       mask_revision=f'level-{i}',affine=[1000000000,30/w,0,-1000000000,0,-12/h]))

def run(name,q=None,expect=1,raw=None,out=None):
    q=copy.deepcopy(Q if q is None else q); output=F/(out or name); q['output_directory']=str(output)
    manifest=F/f'{name}.json'; manifest.write_bytes(raw if raw is not None else json.dumps(q,allow_nan=False).encode())
    start=time.monotonic()
    try:
        p=subprocess.run([str(EXE),str(manifest)],capture_output=True,timeout=40,cwd=P)
        code=p.returncode; stdout=p.stdout.decode(errors='replace'); stderr=p.stderr.decode(errors='replace')
    except subprocess.TimeoutExpired as e:
        code='timeout'; stdout=(e.stdout or b'').decode(errors='replace'); stderr=(e.stderr or b'').decode(errors='replace')
    (F/f'{name}.stdout').write_text(stdout); (F/f'{name}.stderr').write_text(stderr)
    r=dict(case=name,expected_exit=expect,actual_exit=code,matches_expected=code==expect,seconds=time.monotonic()-start,
           output_exists=output.exists(),output_files=sorted(x.name for x in output.iterdir()) if output.is_dir() else [],stderr=stderr[:2500])
    RESULTS.append(r)
    return r,output

r,o=run('odd-dimensions-dual-origin-boundary',expect=0)
assert r['actual_exit']==0,r
for name,index,roi in [('coarse.json',1,[0,0,3,2]),('current.json',0,[1,1,3,2])]:
    f=json.loads((o/name).read_text()); x,y,w,h=roi; a=Q['levels'][index]['affine']; dx=a[0]+x*a[1]; dy=a[3]+y*a[5]
    assert f['roi']==roi and f['affine']==[dx,a[1],0,dy,0,a[5]]
    assert f['extent']==[dx,dy+h*a[5],dx+w*a[1],dy]
    assert f['first_pixel_center']==[dx+a[1]/2,dy+a[5]/2]
    assert f['revision']=='novel-v1' and f['level_revision']==f'level-{index}' and f['grid']==f'grid-{index}'
    assert f['planes']==[[struct.unpack('<f',struct.pack('<f',n/255))[0]]*(w*h) for n in [40,80,120]]
    assert all(abs(n-(255-40)/(255+40))<5e-16 for n in f['vegetation_response'])
RESULTS[-1]['oracle']='RGB float32, spectral scalar, provenance, both translated origin bounds, odd outward ROI, affine/extent/center'

# Structural JSON probes exercise normal failure without sampling any TIFF.
for name,field,value in [
 ('coarse-empty','coarse_target',[]),('coarse-one','coarse_target',[3]),('coarse-null','coarse_target',None),
 ('coarse-scalar','coarse_target',3),('coarse-three','coarse_target',[3,2,7]),
 ('roi-short','roi',[1,1,3]),('roi-null','roi',None),('affine-short','affine',[0]),
 ('number-string','gamma','1'),('number-bool','gamma',True),('number-null','brightness',None),
 ('levels-empty','levels',[]),('levels-object','levels',{}),('roles-null','roles',None)]:
    q=copy.deepcopy(Q)
    if field=='affine': q['levels'][0][field]=value
    else: q[field]=value
    run(name,q,expect=0 if name=='coarse-three' else 1)
for name,raw in [('root-null',b'null'),('root-array',b'[]'),('root-integer',b'1'),('truncated-json',b'{"schema":'),
                 ('invalid-utf8',b'{"schema":"\xff"}'),('oversized-json',b' '*65537),('deep-json',b'['*2000+b'0'+b']'*2000)]:
    run(name,raw=raw)
for key in ['source','crs','roi','coarse_target','gamma','levels']:
    q=copy.deepcopy(Q); del q[key]; run('missing-'+key,q)

# TIFF tag/data mutations remain bounded to a few hundred bytes.
for name,extra in [
 ('orientation-bottom-left',[(274,3,[4])]),('orientation-rotated',[(274,3,[6])]),
 ('subifd-self',[(330,4,[8])]),('extra-alpha-tag',[(338,3,[2])]),
 ('signed-rgb',[(339,3,[2,2,2])]),('mixed-sample-format',[(339,3,[1,2,1])]),
 ('duplicate-sample-format',[(339,3,[1,1,1]),(339,3,[1,1,1])]),
 ('bad-sample-format-count',[(339,3,[1])]),('bad-sample-format-type',[(339,4,[1,1,1])]),
 ('predictor-unsupported',[(317,3,[3])])]:
    make_tiff(F/f'{name}.tif',5,3,3,extra=extra)
    q=copy.deepcopy(Q);q['levels'][0]['rgb']=f'{name}.tif'
    run(name,q,expect=0 if name.startswith('orientation-') else 1)

# A real SubIFD, not just a cyclic or dangling tag. Its valid 3x2 RGB IFD
# points to the same constant parent pixels; it is a smaller embedded overview.
make_tiff(F/'subifd-real.tif',5,3,3,extra=[(330,4,[0])])
b=bytearray((F/'subifd-real.tif').read_bytes()); suboffset=len(b)+(len(b)%2); b+=b'\0'*(len(b)%2)
n=struct.unpack_from('<H',b,8)[0]; entries=[]
for i in range(n):
    off=10+12*i; tag,typ,count,value=struct.unpack_from('<HHII',b,off)
    if tag==330: struct.pack_into('<I',b,off+8,suboffset)
    else:
        if tag==256:value=3
        elif tag==257:value=2
        elif tag==278:value=2
        elif tag==279:value=18
        entries.append(struct.pack('<HHII',tag,typ,count,value))
entries.insert(0,struct.pack('<HHII',254,4,1,1)) # NewSubfileType: reduced-resolution image
b+=struct.pack('<H',len(entries))+b''.join(entries)+struct.pack('<I',0)
(F/'subifd-real.tif').write_bytes(b)
q=copy.deepcopy(Q);q['levels'][0]['rgb']='subifd-real.tif';run('subifd-real',q)
for name,raw in [('empty-tiff',b''),('truncated-header',b'II*\0'),('bad-ifd-offset',b'II*\0\xff\xff\xff\xff'),
                 ('truncated-directory',b'II*\0\x08\0\0\0\xff\xff')]:
    (F/f'{name}.tif').write_bytes(raw);q=copy.deepcopy(Q);q['levels'][0]['rgb']=f'{name}.tif';run(name,q)
# Missing fine data leaves earlier complete exports byte-for-byte unchanged.
_,o=run('seed-complete',expect=0,out='preservation')
before={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in o.iterdir()}
q=copy.deepcopy(Q);q['levels'][0]['rgb']='truncated-header.tif'
r,o=run('bad-fine-preserves-files',q,out='preservation')
assert before=={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in o.iterdir()}
RESULTS[-1]['prior_exports_preserved']=True
# Deliberate second-rename failure shows only the already documented lack of
# bundle atomicity. It is an observation, not an expectation of bundle rollback.
_,o=run('io-seed',expect=0,out='export-io-failure')
old={x.name:x.read_bytes() for x in o.iterdir()}
(o/'current.json').unlink();(o/'current.json').mkdir()
q=copy.deepcopy(Q);q['revision']='novel-v2'
r,o=run('io-second-file-failure',q,out='export-io-failure')
assert r['actual_exit']==1 and (o/'receipt.json').read_bytes()==old['receipt.json']
assert json.loads((o/'coarse.json').read_text())['revision']=='novel-v2'
RESULTS[-1]['documented_bundle_limit']='coarse replaced; current remains blocking directory; old receipt preserved; current.json.tmp remains'
dump(P/'novel-results.json',RESULTS)
print(json.dumps({'cases':len(RESULTS),'unexpected':[dict(case=r['case'],exit=r['actual_exit'],expected=r['expected_exit'],stderr=r['stderr'][:350]) for r in RESULTS if not r['matches_expected']]},indent=2))
