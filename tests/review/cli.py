#!/usr/bin/env python3
"""Independent frozen CLI probes. Python stdlib TIFF encoder and scalar oracle.
Run: python3 /tmp/dunia-preview-independent-review/check.py
"""
import copy, hashlib, json, math, os, pathlib, struct, subprocess, sys
P = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv)>2 else pathlib.Path(__file__).resolve().parent
P.mkdir(parents=True,exist_ok=True)
F = P/'cases'; F.mkdir(exist_ok=True)
EXE = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv)>1 else P/'preview'
RESULTS = []

def dump(p, v): p.write_text(json.dumps(v, indent=2, allow_nan=False)+'\n')
def f32(v): return struct.unpack('<f', struct.pack('<f', v))[0]

def tiff(p,w,h,b,data,tags=(),next_ifd=0):
    # One strip per row, offsets patched after the directory and arrays.
    fields=[(256,4,[w]),(257,4,[h]),(258,3,[8]*b),(259,3,[1]),
            (262,3,[2 if b==3 else 1]),(273,4,[0]*h),(277,3,[b]),
            (278,4,[1]),(279,4,[w*b]*h),(284,3,[1])]+list(tags)
    fields.sort(); start=8+2+12*len(fields)+4
    extras=bytearray(); directory=[]; offset_patch=None
    for tag,kind,values in fields:
        raw=struct.pack('<'+({2:'B',3:'H',4:'I'}[kind])*len(values),*values)
        if len(raw)>4:
            field=struct.pack('<I',start+len(extras))
            if tag==273: offset_patch=len(extras)
            extras.extend(raw)
        else: field=raw.ljust(4,b'\0')
        directory.append([tag,kind,len(values),field])
    offsets=[start+len(extras)+y*w*b for y in range(h)]
    if offset_patch is not None:
        extras[offset_patch:offset_patch+4*h]=struct.pack('<'+'I'*h,*offsets)
    else: next(e for e in directory if e[0]==273)[3]=struct.pack('<I',offsets[0])
    raw=b'II*\0'+struct.pack('<I',8)+struct.pack('<H',len(fields))
    raw+=b''.join(struct.pack('<HHI',*e[:3])+e[3] for e in directory)
    p.write_bytes(raw+struct.pack('<I',next_ifd)+extras+bytes(data))

def pixel(level,x,y):
    rgb=[(x*51+y*17+level*13)%256,(x*3+y*71+level*5)%256,(255-x*11-y*23)%256]
    nir=(y*63+x*19+level*31)%256
    # Valid zero denominator and masked nonzero pixels are separate cases.
    if x==1 and y==1: rgb[0]=nir=0
    return rgb,nir,0 if (x+y)%3==0 else 255

levels=[]
for i,(w,h) in enumerate([(6,4),(3,2)]):
    data=[pixel(i,x,y) for y in range(h) for x in range(w)]
    for role,b,pixels in [('rgb',3,[c for a,_,_ in data for c in a]),
                           ('nir',1,[n for _,n,_ in data]),('mask',1,[m for _,_,m in data])]:
        tiff(F/f'{role}-{i}.tif',w,h,b,pixels)
    levels.append(dict(width=w,height=h,rgb=f'rgb-{i}.tif',nir=f'nir-{i}.tif',mask=f'mask-{i}.tif',
                       grid=f'g{i}',nir_grid=f'g{i}',mask_grid=f'g{i}',revision=f'l{i}',
                       nir_revision=f'l{i}',mask_revision=f'l{i}',affine=[100,12/w,0,200,0,-8/h]))
Q=dict(schema='dunia-preview-1',source='independent-stdlib',revision='review-v1',
       roles=['red','green','blue','nearInfrared'],rgb_unit='unit-reflectance',nir_unit='unit-reflectance',
       sample_encoding='u8-divided-by-255',presentation='numeric-channels',alpha='absent',
       nodata='external-binary-mask',pixel_interpretation='PixelIsArea',spatial_unit='m',crs='caller:local-m',
       levels=levels,roi=[1,1,4,3],coarse_target=[3,2],brightness=-.125,contrast=1,gamma=.5)

def run(name,q,expected=0,out=None):
    q=copy.deepcopy(q); output=F/(out or name); q['output_directory']=str(output)
    dump(F/f'{name}.json',q)
    proc=subprocess.run([str(EXE),str(F/f'{name}.json')],capture_output=True,text=True,timeout=40,cwd=P)
    (F/f'{name}.stdout').write_text(proc.stdout); (F/f'{name}.stderr').write_text(proc.stderr)
    RESULTS.append(dict(case=name,expected_exit=expected,actual_exit=proc.returncode,
                        matches_expected=proc.returncode==expected,stderr=proc.stderr.strip()))
    return proc,output

def oracle(frame,index,all_invalid=False):
    w,h=levels[index]['width'],levels[index]['height']
    # Hand-derived outward regions for ROI [1,1,4,3] on 6x4 -> 3x2.
    rect=[1,1,4,3] if index==0 else [0,0,3,2]
    assert frame['roi']==rect
    x0,y0,rw,rh=rect
    values=[pixel(index,x,y) for y in range(y0,y0+rh) for x in range(x0,x0+rw)]
    masks=[0 if all_invalid else m for _,_,m in values]
    assert frame['validity']==masks
    for c in range(3):
        for i,(rgb,nir,m) in enumerate(values):
            if masks[i]:
                staged=f32(min(1,max(0,2*rgb[c]/255-.625)))
                expected=f32(staged*staged)
            else: expected=f32(rgb[c]/255)
            assert abs(frame['planes'][c][i]-expected)<1e-7,(index,c,i,expected,frame['planes'][c][i])
        included=[rgb[c] for (rgb,_,_),m in zip(values,masks) if m]
        stats=frame['statistics']
        assert stats['minimum'][c]==min(included,default=0)
        assert stats['maximum'][c]==max(included,default=0)
        assert abs(stats['mean'][c]-(sum(included)/len(included) if included else 0))<1e-13
    for actual,(rgb,nir,_),m in zip(frame['vegetation_response'],values,masks):
        if not m or rgb[0]+nir==0: assert actual is None
        else: assert abs(actual-(nir-rgb[0])/(nir+rgb[0]))<5e-16
    assert frame['statistics']['included']==sum(m!=0 for m in masks)
    assert frame['statistics']['excluded']==sum(m==0 for m in masks)
    a=[100+x0*12/w,12/w,0,200-y0*8/h,0,-8/h]
    assert frame['affine']==a
    assert frame['extent']==[a[0],a[3]-rh*8/h,a[0]+rw*12/w,a[3]]

p,out=run('oracle',Q); assert p.returncode==0,p.stderr
coarse=json.loads((out/'coarse.json').read_text()); fine=json.loads((out/'current.json').read_text())
oracle(coarse,1); oracle(fine,0)
for point in ['before-read','after-read','after-statistics','after-presentation','before-publish']:
    q=copy.deepcopy(Q); q['cancel_at']='fine-'+point
    p,out=run('cancel-'+point,q); assert p.returncode==0
    receipt=json.loads(p.stdout); assert receipt['status']=='cancelled' and receipt['current_stage']=='coarse'
    assert receipt['progress'][-1]=='fine-'+point
    assert json.loads((out/'coarse.json').read_text())==coarse
    assert json.loads((out/'current.json').read_text())==coarse

q=copy.deepcopy(Q)
for i,l in enumerate(q['levels']):
    tiff(F/f'zero-mask-{i}.tif',l['width'],l['height'],1,[0]*(l['width']*l['height']))
    l['mask']=f'zero-mask-{i}.tif'
p,out=run('all-invalid',q); assert p.returncode==0,p.stderr
oracle(json.loads((out/'current.json').read_text()),0,True)

# Fine failure after completed coarse: prior files must remain byte-identical.
_,old=run('old-seed',Q,out='old-publications'); old_bytes={x.name:x.read_bytes() for x in old.iterdir()}
q=copy.deepcopy(Q); q['levels'][0]['nir']='missing.tif'
p,out=run('fine-missing-preserves-old',q,1,out='old-publications')
assert p.returncode==1 and 'coarse-published' in p.stderr and 'fine-published' not in p.stderr
assert old_bytes=={x.name:x.read_bytes() for x in old.iterdir()}
p,out=run('fine-missing-fresh-output',q,1); assert p.returncode==1 and not out.exists()
tiff(F/'fine-mask-128.tif',6,4,1,[128]*24)
q=copy.deepcopy(Q);q['levels'][0]['mask']='fine-mask-128.tif'
p,out=run('fine-mask-128',q,1);assert p.returncode==1 and 'coarse-published' in p.stderr and not out.exists()

for name,change in [
    ('unequal-units',lambda q:q.update(nir_unit='radiance')),
    ('unequal-roles',lambda q:q.update(roles=['red','blue','green','nearInfrared'])),
    ('unequal-grid',lambda q:q['levels'][0].update(nir_grid='other')),
    ('overflow-uint64',lambda q:q.update(roi=[18446744073709551615,0,1,1])),
    ('zero-coarse-target',lambda q:q.update(coarse_target=[0,1])),
    ('source-budget',lambda q:q['levels'][0].update(width=4096,height=4096)),
    ('roi-budget',lambda q:q.update(levels=[dict(q['levels'][0],width=129,height=129)],roi=[0,0,129,129])),
]:
    q=copy.deepcopy(Q);change(q);p,out=run(name,q,1);assert p.returncode==1 and not out.exists()

# Contradictory signed NIR tag: valid signed-int8 data, outside u8 profile.
tiff(F/'signed-nir.tif',6,4,1,[255]*24,tags=[(339,3,[2])])
q=copy.deepcopy(Q);q['levels'][0]['nir']='signed-nir.tif'
p,out=run('signed-nir-must-reject',q,1)
if p.returncode==0:
    frame=json.loads((out/'current.json').read_text())
    RESULTS[-1]['observed_first_spectral']=frame['vegetation_response'][0]
    RESULTS[-1]['expected']='Reject signed SampleFormat=2; do not reinterpret 0xff (-1) as reflectance 1'

tiff(F/'unsigned-nir.tif',6,4,1,[255]*24,tags=[(339,3,[1])])
q=copy.deepcopy(Q);q['levels'][0]['nir']='unsigned-nir.tif'
p,out=run('explicit-unsigned-control',q);assert p.returncode==0

# TIFF GDAL_NODATA contradicts manifest-only authority even with valid bytes.
# ASCII zero followed by NUL is packed inline in the IFD's four-byte field.
tiff(F/'embedded-nodata.tif',6,4,1,[255]*24,tags=[(42113,2,[48,0])])
q=copy.deepcopy(Q);q['levels'][0]['nir']='embedded-nodata.tif'
p,out=run('embedded-nodata-reject',q,1);assert p.returncode==1 and not out.exists()
tiff(F/'wrong-dimension.tif',5,4,1,[255]*20)
q=copy.deepcopy(Q);q['levels'][0]['nir']='wrong-dimension.tif'
p,out=run('actual-nir-dimension-mismatch',q,1);assert p.returncode==1 and 'coarse-published' in p.stderr
with (F/'oversize.tif').open('wb') as f:f.truncate(2*1024*1024+1)
q=copy.deepcopy(Q);q['levels'][0]['nir']='oversize.tif'
p,out=run('file-budget',q,1);assert p.returncode==1 and not out.exists()

# Parent affine origin is admitted; translating an ROI must not reapply the
# parent-input origin bound to a correctly derived coordinate.
q=copy.deepcopy(Q)
for l in q['levels']:l['affine'][0]=1000000000
p,out=run('translated-origin-boundary',q,0)
if p.returncode!=0:
    RESULTS[-1]['expected']='Complete; fine ROI origin 1000000002 is finite and exactly representable'

# Single first IFD with a self-linked successor is outside separate-level profile.
tiff(F/'cyclic-rgb.tif',6,4,3,[c for y in range(4) for x in range(6) for c in pixel(0,x,y)[0]],next_ifd=8)
q=copy.deepcopy(Q);q['levels'][0]['rgb']='cyclic-rgb.tif'
run('linked-ifd-profile',q,1)

# Full permitted ROI boundary, independent constant scalar expected values.
q=copy.deepcopy(Q);q['levels']=[dict(q['levels'][0],width=128,height=128)];q['roi']=[0,0,128,128]
q['coarse_target']=[128,128];q.update(brightness=0,contrast=0,gamma=1)
for role,b,data in [('rgb',3,[0,128,255]*16384),('nir',1,[255]*16384),('mask',1,[255]*16384)]:
    tiff(F/f'boundary-{role}.tif',128,128,b,data);q['levels'][0][role]=f'boundary-{role}.tif'
p,out=run('roi-boundary-16384',q);assert p.returncode==0,p.stderr
frame=json.loads((out/'current.json').read_text())
assert all(a==[v]*16384 for a,v in zip(frame['planes'],[0,f32(128/255),1]))
assert frame['vegetation_response']==[1]*16384 and frame['validity']==[255]*16384

dump(P/'results.json',RESULTS)
# Author adaptation: bind replay evidence to current package sources and the
# actual executable, instead of assuming the original reader's /tmp layout.
R = pathlib.Path(__file__).resolve().parents[2]
dump(P/'sha256.json',{str(x):hashlib.sha256(x.read_bytes()).hexdigest()
                      for x in [*sorted((R/'preview/source').rglob('*.d')),EXE,pathlib.Path(__file__).resolve()]})
assert all(x['matches_expected'] for x in RESULTS), 'Independent case expectation mismatch'
print(json.dumps([dict(case=x['case'],exit=x['actual_exit'],expected=x['expected_exit']) for x in RESULTS],indent=2))
