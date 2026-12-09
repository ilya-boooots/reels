"""Inspect decoded alpha at hold, check frame counts and prepare the editor pack."""
import io
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

import imageio_ffmpeg
from PIL import Image
from episode import plates, JointForecast
from produce_episode import OUT, PROOFS
from render import ROOT


def check(p, item, key):
    path=OUT/item['files'][key]
    probe=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-i',str(path),
                          '-map','0:v','-c','copy','-f','null','-'],capture_output=True,check=True)
    log=probe.stderr.decode()
    assert 'prores (4444)' in log and 'yuva444p' in log and '60 fps' in log
    assert int(re.findall(r'frame=\s*(\d+)',log)[-1])==p.duration
    result=subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(),'-v','error','-ss',
            str((p.proof_frame+1)/60),'-i',str(path),'-frames:v','1','-f','image2pipe','-c:v','png','-pix_fmt','rgba','-'])
    image=Image.open(io.BytesIO(result))
    if key=='vertical_alpha':
        assert image.size==(1080,1920)
        bounds=tuple(item['vertical_plate_bbox'])
    else:
        assert list(image.size)==item['size']
        bounds=(16,16,916,16+p.height)
    assert image.getchannel('A').getbbox()==bounds
    return {'frames':p.duration,'bbox':bounds,'dimensions':image.size}


def main():
    result={}
    all_plates=[*plates(),JointForecast()]
    for p in all_plates:
        item=json.loads((OUT/p.id/'manifest.json').read_text())
        result[p.id]={key:check(p,item,key) for key in ('tight_alpha','vertical_alpha')}
    (OUT/'qa.json').write_text(json.dumps(result,indent=2))
    with ZipFile(OUT/'plus2_day01_capcut.zip','w',ZIP_DEFLATED,compresslevel=2) as z:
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
