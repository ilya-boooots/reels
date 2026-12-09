"""Render separate RGBA masters, transparent ProRes overlays, and preview videos."""
import argparse
import io
import json
from pathlib import Path
import shutil
import subprocess
import zipfile
from PIL import Image, ImageDraw
from episode import plates, manifest, FPS
from render import ROOT, raster, run_ffmpeg
import imageio_ffmpeg

OUT=ROOT/'exports/episode001_v04'
PROOFS=ROOT/'proofs/episode001_v04'


def static_proofs():
    PROOFS.mkdir(parents=True,exist_ok=True)
    collection=plates()
    sheet=Image.new('RGB',(1200,6*620),'#D4D3CD')
    for i,p in enumerate(collection):
        source=p.svg(p.proof_frame)
        (PROOFS/f'{p.id}.svg').write_text(source)
        raster(source).save(PROOFS/f'{p.id}.png')
        im=raster(source);im.thumbnail((560,560))
        x=i%2*600+(600-im.width)//2;y=i//2*620+45
        sheet.paste(im,(x,y),im)
        ImageDraw.Draw(sheet).text((i%2*600+20,i//2*620+16),p.id,fill='#080808')
        if hasattr(p,'morph'):
            for kind,frame in [('graph',110),('morph',141)]:
                raster(p.svg(frame)).save(PROOFS/f'{p.id}_{kind}.png')
    sheet.save(PROOFS/'overview.png')
    (ROOT/'manifests/ep001_production_v04.json').write_text(json.dumps(manifest(),ensure_ascii=False,indent=2)+'\n')


def render_one(p):
    folder=OUT/p.id
    frames=folder/'frames'
    frames.mkdir(parents=True,exist_ok=True)
    # The source frames are the lossless RGBA master. Independent frame access;
    # repeated hold states are cached without changing their actual frame numbers.
    last_svg=None
    last_png=None
    for frame in range(p.duration):
        svg=p.svg(frame)
        if svg!=last_svg:
            buf=io.BytesIO();raster(svg).save(buf,format='PNG');last_png=buf.getvalue();last_svg=svg
        (frames/f'frame_{frame:06d}.png').write_bytes(last_png)
    stem=f'plus2_ep001_{p.id}_v04'
    w,h=900+32,p.height+32
    tight=folder/f'{stem}_60fps_alpha.mov'
    common=['-framerate','60','-start_number','0','-i',str(frames/'frame_%06d.png'),'-frames:v',str(p.duration)]
    prores=['-c:v','prores_ks','-profile:v','4','-pix_fmt','yuva444p10le','-alpha_bits','16','-an']
    run_ffmpeg(common+prores+[str(tight)])
    x,y=(1080-w)//2,(1920-h)//2
    full=folder/f'{stem}_1080x1920_alpha.mov'
    run_ffmpeg(common+['-vf',f'pad=1080:1920:{x}:{y}:color=black@0']+prores+[str(full)])
    preview=folder/f'{stem}_preview.mp4'
    run_ffmpeg(['-f','lavfi','-i','color=c=0xD4D3CD:s=1080x1920:r=60',
        '-i',str(tight),'-filter_complex',f'[0:v][1:v]overlay={x}:{y}:shortest=1:format=auto',
        '-frames:v',str(p.duration),'-c:v','libx264','-crf','18','-preset','fast','-pix_fmt','yuv420p',
        '-movflags','+faststart','-an',str(preview)])
    for ext in ('svg','png'):
        shutil.copyfile(PROOFS/f'{p.id}.{ext}',folder/f'{stem}.{ext}')
    item=p.manifest();item.update({'files':{'tight_alpha':str(tight.relative_to(OUT)),
        'vertical_alpha':str(full.relative_to(OUT)),'preview':str(preview.relative_to(OUT))},
        'vertical_layout_bbox':[x+16,y+16,x+916,y+16+p.height]})
    (folder/'manifest.json').write_text(json.dumps(item,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'rendered':p.id,'frames':p.duration,'seconds':p.duration/FPS}),flush=True)
    return item


def concat_video(paths,dest):
    listing=dest.with_suffix('.concat.txt')
    listing.write_text(''.join("file '"+str(p).replace("'", "'\\''")+"'\n" for p in paths))
    run_ffmpeg(['-f','concat','-safe','0','-i',str(listing),'-c','copy','-an',str(dest)])


def finish():
    items=[json.loads((OUT/p.id/'manifest.json').read_text()) for p in plates()]
    from joint_forecast import produce
    produce()
    concat_video([OUT/item['files']['preview'] for item in items],OUT/'plus2_ep001_all_plates_v04_preview.mp4')
    combined=manifest();combined['components']=items
    (OUT/'manifest.json').write_text(json.dumps(combined,ensure_ascii=False,indent=2)+'\n')
    print('Combined previews and forecasts saved',flush=True)


if __name__=='__main__':
    arg=argparse.ArgumentParser();arg.add_argument('--proofs-only',action='store_true');arg.add_argument('--only');arg.add_argument('--finish-only',action='store_true')
    args=arg.parse_args()
    static_proofs()
    OUT.mkdir(exist_ok=True,parents=True)
    if args.proofs_only: raise SystemExit()
    if not args.finish_only:
        for p in plates():
            if args.only is None or p.id==args.only:render_one(p)
    if args.only is None:finish()
