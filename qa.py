"""Check the actual encoded MOV, not just its filename or the source PNGs."""
import io
import json
from pathlib import Path
import subprocess
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw
from render import ROOT, STEM, load, raster, frame_svg


def check(output):
    output=Path(output)
    m,c,field=load(ROOT/'manifests/ep001_balance_v02.json')
    mov=output/f'{STEM}_{m["fps"]}fps_alpha.mov'
    w,h=c['export_size']
    command=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','info',
             '-i',str(mov),'-map','0:v:0','-f','rawvideo','-pix_fmt','rgba','-']
    log=(output/'decode.log').open('wb')
    proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=log)
    count=0
    selected={12,23,24,35,36,47,48,59,60,100,131}
    proofs=[]
    max_opaque_error=0
    while True:
        data=bytearray()
        while len(data)<w*h*4:
            chunk=proc.stdout.read(w*h*4-len(data))
            if not chunk:
                break
            data.extend(chunk)
        if not data:
            break
        assert len(data)==w*h*4,'Incomplete frame'
        image=Image.frombytes('RGBA',(w,h),bytes(data))
        array=np.asarray(image)
        alpha=array[:,:,3]
        assert np.all(alpha[:16,:]==0) and np.all(alpha[-16:,:]==0),'Lost outer transparency'
        assert np.all(alpha[:,:16]==0) and np.all(alpha[:,-16:]==0),'Lost side transparency'
        if 12<=count<132:
            assert alpha[100,100]==255,'Plate interior must be opaque'
        if count in (0,143):
            assert alpha.max()==0,'Entry/exit endpoints must be transparent'
        if count==60:
            source=np.asarray(raster(frame_svg(60,c,field)))
            opaque=source[:,:,3]==255
            max_opaque_error=int(np.abs(array[:,:,:3].astype(int)-source[:,:,:3].astype(int))[opaque].max())
            assert max_opaque_error<=5, f'Unexpected color deviation: {max_opaque_error}'
            for label,color in [('light','#D4D3CD'),('dark','#202020')]:
                bg=Image.new('RGB',(1080,1920),color)
                bg.paste(image,tuple(c['preview_placement']),image)
                bg.save(ROOT/f'proofs/balance_v02_decoded_{label}.png')
        if count in selected:
            bg=Image.new('RGB',(w,h+32),'#D4D3CD')
            bg.paste(image,(0,32),image)
            ImageDraw.Draw(bg).text((16,10),f'FRAME {count:03d} / {count/60:.3f}s',fill='#080808')
            proofs.append(bg)
        count+=1
    assert proc.wait()==0,'Decode failed'
    log.close()
    assert count==c['duration_frames'],f'Wrong frame count {count}'
    metadata=(output/'decode.log').read_text()
    assert 'prores (4444)' in metadata and 'yuva444p' in metadata,metadata[:3000]
    assert '60 fps' in metadata and '722x382' in metadata,metadata[:3000]
    sheet=Image.new('RGB',(w*3,(h+32)*4),'#D4D3CD')
    for i,img in enumerate(proofs):
        sheet.paste(img,((i%3)*w,(i//3)*(h+32)))
    sheet.save(ROOT/'proofs/balance_v02_motion_contact.png')
    full=output/f'{STEM}_{m["fps"]}fps_1080x1920_alpha.mov'
    samples=output/'full_frame_qa'
    samples.mkdir(exist_ok=True)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y',
        '-i',str(full),'-vf',r'select=eq(n\,0)+eq(n\,60)+eq(n\,143)',
        '-fps_mode','passthrough',str(samples/'frame_%02d.png')],check=True)
    first,middle,last=[Image.open(samples/f'frame_{i:02d}.png').convert('RGBA') for i in (1,2,3)]
    assert first.getchannel('A').getextrema()==(0,0)
    assert last.getchannel('A').getextrema()==(0,0)
    assert middle.size==(1080,1920)
    assert middle.getchannel('A').getbbox()==(195,785,885,1135),'Full-frame plate is not centered'
    report={
        'decoded_frames':count,'fps':m['fps'],'size':[w,h],'codec':'ProRes 4444',
        'alpha':'decoded RGBA: transparent margins on all 144 frames; opaque interior during motion/hold',
        'first_and_last_frames':'fully transparent',
        'max_opaque_rgb_error_8bit':max_opaque_error,
        'backgrounds_checked':['#D4D3CD','#202020'],
        'lock_frames':field.lock_frames,
        'capcut_import':json.loads((ROOT/'proofs/balance_v02_capcut.json').read_text()) if (ROOT/'proofs/balance_v02_capcut.json').exists() else 'not_verified',
        'full_frame_overlay':{'size':[1080,1920],'opaque_bbox':[195,785,885,1135],'center':[540,960],'transparent_start_end':True},
        'data_status':'demo'
    }
    (ROOT/'proofs/balance_v02_qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=ROOT/'exports/v02')
    check(p.parse_args().output)
