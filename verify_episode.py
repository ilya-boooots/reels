"""Inspect decoded alpha at hold, check frame counts and prepare the editor pack."""
import io
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

import imageio_ffmpeg
import numpy as np
from PIL import Image
from episode import plates, JointForecast
from produce_episode import OUT, PROOFS
from render import ROOT, raster


def check(p, item, key):
    path=OUT/item['files'][key]
    probe=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-i',str(path),
                          '-map','0:v','-c','copy','-f','null','-'],capture_output=True,check=True)
    log=probe.stderr.decode()
    assert 'prores (4444)' in log and 'yuva444p' in log and '60 fps' in log
    assert int(re.findall(r'frame=\s*(\d+)',log)[-1])==p.duration
    samples={0,p.proof_frame,p.duration-1}
    if hasattr(p,'morph_start'):
        samples.update([p.grow_end,(p.morph_start+p.morph_end)//2])
    else:
        samples.add(p.scenes[0].field.start_frame+5)
    for frame in sorted(samples):
        data=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-ss',
            f'{frame/60:.8f}','-i',str(path),'-frames:v','1','-f','image2pipe','-c:v','png','-pix_fmt','rgba','-'])
        decoded=Image.open(io.BytesIO(data)).convert('RGBA')
        original=raster(p.svg(frame))
        if key=='vertical_alpha':
            expected=Image.new('RGBA',(1080,1920))
            expected.paste(original,((1080-original.width)//2,(1920-original.height)//2))
        else:
            expected=original
        assert decoded.size==expected.size
        alpha=np.asarray(decoded.getchannel('A')).astype(int)
        source=np.asarray(expected.getchannel('A')).astype(int)
        assert np.max(np.abs(alpha-source))<=2,(p.id,frame,'alpha mismatch')
        if frame in (0,p.duration-1):
            assert alpha.max()==0
            continue
        assert alpha.max()>128 and np.count_nonzero(alpha)<original.width*original.height*.6
        assert np.asarray(decoded)[:,:,:3][alpha>0].max()<=2,(p.id,frame,'non-black ink')
        if frame==p.proof_frame:
            # Alternating bright strips must show through all the empty space.
            background=Image.new('RGBA',decoded.size,'#F5F2E8')
            background.paste('#D3E8F1',(0,0,decoded.width//2,decoded.height))
            actual=np.asarray(Image.alpha_composite(background,decoded)).astype(int)
            target=np.asarray(Image.alpha_composite(background,expected)).astype(int)
            assert np.max(np.abs(actual-target))<=4
    return {'frames':p.duration,'black_ink':True,'verified_alpha_frames':sorted(samples),
            'dimensions':decoded.size,'light_composite_verified':True}


def main():
    result={}
    all_plates=[*plates(),JointForecast()]
    for p in all_plates:
        item=json.loads((OUT/p.id/'manifest.json').read_text())
        result[p.id]={key:check(p,item,key) for key in ('tight_alpha','vertical_alpha')}
    (OUT/'qa.json').write_text(json.dumps(result,indent=2))
    with ZipFile(OUT/'plus2_day01_black_alpha.zip','w',ZIP_DEFLATED,compresslevel=2) as z:
        for p in all_plates:
            item=json.loads((OUT/p.id/'manifest.json').read_text())
            path=OUT/item['files']['vertical_alpha']
            z.write(path,'MOV/'+path.name)
        z.write(OUT/'manifest.json','manifest.json')
        z.write(OUT/'qa.json','qa.json')
        z.write(PROOFS/'overview.png','overview.png')
        z.write(OUT/'forecast_5_and_10_years/manifest.json','forecast_manifest.json')
        z.writestr('Монтаж.txt','Вертикальный проект 1080 × 1920, 60 кадров/с. Добавьте нужный MOV поверх видео. Плашки пронумерованы по ходу сценария. Для непрерывного графика используйте forecast_5_and_10_years вместо 06 и 07. Время входа привяжите к своей реплике. Условия расчёта указаны в manifest.json.')
    print('Verified',len(result)*2,'MOV files. ZIP ready.',flush=True)

if __name__=='__main__':
    main()
