import ast
import io
import json
from pathlib import Path
import random
import unittest
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops
import approved
from motion import Field, vector_cells, text_cells
from components import balance_static, balance_layout
from render import ROOT, FONT, load, raster, static_svg, frame_svg


class MotionTests(unittest.TestCase):
    def test_reference_contours_and_composition_are_unchanged(self):
        source = (ROOT/'AGENTS.md').read_text().split('## Приложение A.')[1].split('```python\n')[1].split('```')[0]
        tree = ast.parse(source)
        expected = next(n.value for n in tree.body if isinstance(n, ast.Assign) and
                        isinstance(n.targets[0], ast.Name) and n.targets[0].id == 'G')
        self.assertEqual(approved.G, ast.literal_eval(expected))
        funcs = {n.name: ast.dump(n) for n in tree.body if isinstance(n, ast.FunctionDef)}
        actual = ast.parse((ROOT/'approved.py').read_text())
        for n in actual.body:
            if isinstance(n, ast.FunctionDef):
                self.assertEqual(ast.dump(n), funcs[n.name], n.name)

    def test_no_small_text_and_centered_layout(self):
        import xml.etree.ElementTree as ET
        root=ET.fromstring(static_svg())
        self.assertEqual(len(root.findall('.//{http://www.w3.org/2000/svg}text')),0)
        number,currency=balance_layout()
        right=currency[0]+approved.digits(0,0,'₽',currency[2])[1]
        self.assertAlmostEqual((number[0]+right)/2,345)
        self.assertAlmostEqual(number[1]+number[2]/2,175)
        m,c,f=load(ROOT/'manifests/ep001_balance_v02.json')
        self.assertEqual([c['preview_placement'][i]+c['export_size'][i]/2 for i in (0,1)],[540,960])
        self.assertTrue(all('<text' not in frame_svg(frame,c,f) for frame in range(144)))
        # The live component is also reproduced verbatim in the specification.
        spec=(ROOT/'AGENTS.md').read_text().split('## Приложение B.')[1].split('```python\n')[1].split('```')[0]
        self.assertEqual(spec,(ROOT/'components.py').read_text())

    def test_slot_boundaries_both_frame_rates(self):
        for fps in (30, 60):
            field = Field(vector_cells('500 ₽', 0, 0, 130), fps=fps, start_frame=12, seed=20261208)
            self.assertEqual(field.lock_frames, tuple(12+(i+1)*fps//5 for i in range(4)))
            for slot, index in enumerate((0, 1, 2, 4)):
                lock = field.lock_frames[slot]
                self.assertFalse(field.state(index, lock-1)['locked'])
                self.assertTrue(field.state(index, lock)['locked'])
                for frame in range(lock, lock+100):
                    self.assertEqual(field.state(index, frame), field.state(index, lock))
            for index in field.reels:
                self.assertGreater(field.state(index, 13)['position'], field.state(index, 12)['position'])

    def test_whitespace_static_and_letters(self):
        f = Field(vector_cells('1 000 000 ₽', 0, 0, 130), fps=60)
        self.assertEqual(f.settle_frame, 96)
        self.assertEqual(Field(text_cells('ДЕНЬ', 0, 0, 24)).settle_frame, 48)
        self.assertEqual(Field(vector_cells('500 ₽', 0, 0, 130, static_indices=(4,))).settle_frame, 36)
        self.assertEqual(Field(vector_cells('0,05%', 0, 0, 130)).settle_frame, 60)
        letter = Field(text_cells('ДЕНЬ', 0, 0, 24))
        for slot, duration, reel, phase in letter.reels.values():
            self.assertTrue(all(c in 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ' for c in reel))

    def test_monotonic_reels_and_order_independent_render(self):
        f = Field(vector_cells('500 ₽', 0, 0, 130), seed=1234)
        expected = {frame: f.svg(frame) for frame in range(100)}
        frames = list(range(100))
        random.Random(1).shuffle(frames)
        for frame in frames:
            self.assertEqual(f.svg(frame), expected[frame])
        for index in f.reels:
            positions = [f.state(index, i)['position'] for i in range(100)]
            self.assertEqual(positions, sorted(positions))
        different = Field(vector_cells('500 ₽', 0, 0, 130), seed=4321)
        self.assertNotEqual(f.svg(0), different.svg(0))
        update = Field(vector_cells('500', 0, 0, 130), previous='499')
        for index, char in enumerate('499'):
            self.assertEqual(update.state(index, 0)['glyph'], char)
            self.assertEqual(update.state(index, 0)['position'], 0)

    def test_font_includes_every_required_character(self):
        font = TTFont(FONT)
        cmap = font.getBestCmap()
        for char in 'НАКОПЛЕНОДЕНЬПРОЕКТВЗНОС№0123456789+2₽':
            self.assertTrue(ord(char) in cmap, char)
        self.assertEqual(font['hmtx'][cmap[ord('Д')]][0], 1233)
        self.assertEqual(font['head'].unitsPerEm, 2048)

    def test_final_frame_matches_static_original_pixel_for_pixel(self):
        m,c,f = load(ROOT/'manifests/ep001_balance_v02.json')
        frame = raster(frame_svg(f.settle_frame,c,f))
        p = c['transparent_padding']
        cropped = frame.crop((p,p,p+690,p+350))
        reference = approved.svg(722,382,'<g transform="translate(16 16)">'+balance_static()[2]+'</g>')
        self.assertEqual(frame.tobytes(),raster(reference).tobytes())
        self.assertEqual(frame.getpixel((0,0))[3],0)
        self.assertEqual(frame.getpixel((100,100))[3],255)
        self.assertEqual(raster(frame_svg(0,c,f)).getchannel('A').getextrema(),(0,0))
        self.assertEqual(raster(frame_svg(143,c,f)).getchannel('A').getextrema(),(0,0))

    def test_rendered_lock_cells_are_stable_and_changed_before_lock(self):
        m,c,f = load(ROOT/'manifests/ep001_balance_v02.json')
        p=c['transparent_padding']
        for i,cell in enumerate(f.cells):
            lock=f.lock_frames[i]
            box=(int(cell.x)+p,int(cell.y)+p,int(cell.x+cell.width+1)+p,int(cell.y+cell.height+1)+p)
            target=raster(frame_svg(lock,c,f)).crop(box).tobytes()
            self.assertNotEqual(raster(frame_svg(lock-1,c,f)).crop(box).tobytes(),target)
            for frame in (lock+1,60,100,131):
                self.assertEqual(raster(frame_svg(frame,c,f)).crop(box).tobytes(),target)

    def test_comma_window_includes_descender(self):
        cell = vector_cells(',',0,0,130)[0]
        self.assertEqual(cell.window_height,149)
        f=Field([cell])
        result=raster(approved.svg(30,160,f.svg(12)))
        self.assertGreater(result.getpixel((10,140))[3],0)

if __name__ == '__main__':
    unittest.main()
