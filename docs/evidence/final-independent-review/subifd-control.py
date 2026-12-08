#!/usr/bin/env python3
import json,pathlib,resource,struct,subprocess
p=pathlib.Path(__file__).resolve().parent; f=p/'novel'; resource.setrlimit(resource.RLIMIT_CORE,(0,0))
exe='/home/alexander/Dokumente/ChatGPT/dunia-image-pipeline/.qualification/develop-packages/candidate/preview'
b=bytearray((f/'subifd-real.tif').read_bytes());count=struct.unpack_from('<H',b,8)[0]
for i in range(count):
    if struct.unpack_from('<H',b,10+12*i)[0]==330:
        suboffset=struct.unpack_from('<I',b,18+12*i)[0]
        # Same real second directory, now linked as NextIFD as well.
        struct.pack_into('<I',b,10+12*count,suboffset)
        break
(f/'subifd-next-link-control.tif').write_bytes(b)
q=json.loads((f/'subifd-real.json').read_text());q['levels'][0]['rgb']='subifd-next-link-control.tif';q['output_directory']=str(f/'subifd-next-link-control')
manifest=f/'subifd-next-link-control.json';manifest.write_text(json.dumps(q,indent=2)+'\n')
r=subprocess.run([exe,str(manifest)],capture_output=True,text=True,timeout=40)
(f/'subifd-next-link-control.stdout').write_text(r.stdout);(f/'subifd-next-link-control.stderr').write_text(r.stderr)
result={'case':'subifd-next-link-control','actual_exit':r.returncode,'expected_exit':1,'output_exists':pathlib.Path(q['output_directory']).exists(),'stderr':r.stderr,'second_ifd_offset':suboffset}
assert r.returncode==1 and not result['output_exists'],result
(p/'subifd-control-results.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
