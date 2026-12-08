"""Approved balance test: SVG -> RGBA PNG master -> ProRes 4444 and H.264 preview."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
from importlib.metadata import version
from functools import lru_cache
from fontTools.ttLib import TTFont
import imageio_ffmpeg
from PIL import Image
import resvg_py
import approved as a
from motion import Field, vector_cells
from components import balance_layout, balance_frame, balance_static

ROOT = Path(__file__).resolve().parent
FONT = ROOT / 'assets/DejaVuSansMono.ttf'
STEM = 'plus2_ep001_balance_v02'


@lru_cache(maxsize=1)
def validate_font():
    if not FONT.is_file():
        raise FileNotFoundError('Approved DejaVu Sans Mono is required; no font substitution allowed')
    expected = json.loads((ROOT/'assets/font.json').read_text())['sha256']
    if hashlib.sha256(FONT.read_bytes()).hexdigest() != expected:
        raise ValueError('Bundled font hash differs from the pinned approved font')
    cmap = TTFont(FONT).getBestCmap()
    for char in 'НАКОПЛЕНОДЕНЬПРОЕКТВЗНОС№0123456789+2₽':
        if ord(char) not in cmap:
            raise ValueError(f'Approved font lacks required character {char!r}')


def raster(svg):
    validate_font()
    return Image.open(io.BytesIO(resvg_py.svg_to_bytes(
        svg_string=svg, skip_system_fonts=True, font_files=[str(FONT)]))).convert('RGBA')


def load(path):
    m = json.loads(Path(path).read_text())
    c = m['components'][0]
    # This first composition is approved for this value only. Do not silently overflow for new data.
    if len(m['components']) != 1 or c['id'] != 'balance' or c['data'] != {
            'day': 1, 'balance_rub': 500, 'contribution_number': 1}:
        raise ValueError('This renderer implements the approved 500 RUB test composition only')
    fps = m['fps']
    if c['slot_frames'] != fps // 5 or c['reel_start_frame'] != c['in_frames']:
        raise ValueError('Manifest timing contradicts exact 0.2 second slots')
    if m['style_version'] != '1.1' or c.get('small_text') is not False or c.get('content_alignment') != 'center':
        raise ValueError('Current layout requires style 1.1, no small text, and centered content')
    number, currency = balance_layout()
    cells = vector_cells('500', *number) + vector_cells('₽', *currency)
    field = Field(cells, start_frame=c['reel_start_frame'], fps=fps,
                  seed=m['seed'], field_id=c['instance'])
    if c['duration_frames'] != field.settle_frame + c['hold_frames'] + c['out_frames']:
        raise ValueError('Manifest duration must include settlement, hold, and exit')
    if c['hold_frames'] < .8 * fps:
        raise ValueError('Insufficient reading time')
    if c['scale'] != 1 or c['logical_size'] != [690, 350]:
        raise ValueError('First test retains approved geometry at 1:1 scale')
    padding = c['transparent_padding']
    if c['export_size'] != [690 + 2*padding, 350 + 2*padding]:
        raise ValueError('Export dimensions must match composition plus transparent padding')
    return m, c, field


def static_svg():
    w, h, content = balance_static()
    return a.svg(w, h, content)


def frame_svg(frame, c, field):
    # Current owner-requested frame: no service text or obsolete dividers.
    content = balance_frame()
    opacity = min(1, frame / c['in_frames']) if c['in_frames'] else 1
    exit_start = field.settle_frame + c['hold_frames']
    if c['out_frames'] and frame >= exit_start:
        opacity = max(0, (c['duration_frames'] - 1 - frame) / (c['out_frames'] - 1))
    # Hide dynamic field until t0; all four reels start together on frame t0.
    if frame >= field.start_frame:
        content += field.svg(frame)
    p = c['transparent_padding']
    w, h = c['export_size']
    return a.svg(w, h, f'<g opacity="{opacity:.9f}" transform="translate({p} {p})">{content}</g>')


def run_ffmpeg(args):
    return subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel', 'error',
                           '-y'] + args, check=True)


def render(manifest, output):
    m, c, field = load(manifest)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    frames = output / 'frames'
    frames.mkdir(exist_ok=True)
    baseline = ROOT / 'proofs/balance_v02_static.svg'
    original = static_svg()
    if baseline.exists() and baseline.read_text() != original:
        raise ValueError('Approved static baseline changed; refusing to overwrite')
    if not baseline.exists():
        baseline.write_text(original)
        raster(original).save(ROOT / 'proofs/balance_v02_static.png')
    for frame in range(c['duration_frames']):
        raster(frame_svg(frame, c, field)).save(frames / f'frame_{frame:06d}.png')
    final = raster(frame_svg(field.settle_frame, c, field))
    final.save(output / f'{STEM}.png')
    (output / f'{STEM}.svg').write_text(frame_svg(field.settle_frame, c, field))
    mov = output / f'{STEM}_{m["fps"]}fps_alpha.mov'
    run_ffmpeg(['-framerate', str(m['fps']), '-start_number', '0', '-i', str(frames/'frame_%06d.png'),
                '-frames:v', str(c['duration_frames']), '-c:v', 'prores_ks', '-profile:v', '4',
                '-pix_fmt', 'yuva444p10le', '-alpha_bits', '16', '-an', str(mov)])
    # Full-frame alpha overlay: centered and ready for a vertical 1080x1920 timeline.
    full = output / f'{STEM}_{m["fps"]}fps_1080x1920_alpha.mov'
    px, py = c['preview_placement']
    run_ffmpeg(['-framerate', str(m['fps']), '-start_number', '0', '-i', str(frames/'frame_%06d.png'),
                '-frames:v', str(c['duration_frames']), '-vf', f'pad=1080:1920:{px}:{py}:color=black@0',
                '-c:v', 'prores_ks', '-profile:v', '4', '-pix_fmt', 'yuva444p10le',
                '-alpha_bits', '16', '-an', str(full)])
    # Preview both light and dark backgrounds at final phone resolution; these backgrounds
    # are proofing surfaces only, never baked into the transparent master.
    previews = {}
    for label, color in [('light', '#D4D3CD'), ('dark', '#202020')]:
        dest = output / f'{STEM}_preview_{label}.mp4'
        proc = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-loglevel',
            'error', '-y', '-f', 'rawvideo', '-pixel_format', 'rgb24', '-video_size', '1080x1920',
            '-framerate', str(m['fps']), '-i', '-', '-c:v', 'libx264', '-crf', '18',
            '-preset', 'fast', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', str(dest)],
            stdin=subprocess.PIPE)
        for frame in range(c['duration_frames']):
            image = Image.open(frames/f'frame_{frame:06d}.png').convert('RGBA')
            canvas = Image.new('RGB', tuple(m['canvas']), color)
            canvas.paste(image, tuple(c['preview_placement']), image)
            proc.stdin.write(canvas.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Preview encode failed')
        previews[label] = str(dest)
    report = {
        'manifest': m, 'lock_frames': field.lock_frames, 'settle_frame': field.settle_frame,
        'lock_seconds_from_t0': [(i+1)/5 for i in range(len(field.lock_frames))],
        'duration_seconds': c['duration_frames']/m['fps'],
        'font_sha256': hashlib.sha256(FONT.read_bytes()).hexdigest(),
        'renderer': {p: version(p) for p in ['resvg-py', 'pillow', 'imageio-ffmpeg']},
        'ffmpeg': subprocess.check_output([imageio_ffmpeg.get_ffmpeg_exe(), '-version'], text=True).splitlines()[0],
        'capcut_import': 'not_verified', 'preview_files': previews
    }
    (output/'render_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({'mov': str(mov), 'locks': field.lock_frames, 'frames': c['duration_frames']}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', type=Path, default=ROOT/'manifests/ep001_balance_v02.json')
    parser.add_argument('--output', type=Path, default=ROOT/'exports/v02')
    args = parser.parse_args()
    render(args.manifest, args.output)
