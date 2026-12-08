"""Deterministic, frame-addressable vertical reels shared by all components."""
from dataclasses import dataclass
from math import floor
from random import Random
from xml.sax.saxutils import escape
from approved import G, W

CYR = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
LAT = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'


def alphabet(ch):
    if ch in '0123456789':
        return '0123456789'
    if ch in CYR + CYR.lower():
        return CYR if ch.isupper() else CYR.lower()
    if ch in LAT + LAT.lower():
        return LAT if ch.isupper() else LAT.lower()
    if ch in '₽%+,':
        return ch  # repeat the same approved symbol; no new currency glyphs
    raise ValueError(f'No approved glyph/alphabet for {ch!r}')


@dataclass(frozen=True)
class Cell:
    char: str
    x: float
    y: float
    height: float
    width: float
    static: bool = False
    kind: str = 'vector'
    origin_x: float = 0
    offset: float = 0

    def glyph(self, char):
        if self.kind == 'text':
            return (f'<text y="{self.height * .95}" font-family="DejaVu Sans Mono" '
                    f'font-size="{self.height}" fill="{W}">{escape(char)}</text>')
        path, width = G[char]
        scale = min(self.height / 130, self.width / width)
        return f'<path fill="{W}" d="{path}" transform="scale({scale})"/>'

    @property
    def window_height(self):
        if self.kind == 'text':
            return self.height * 1.3  # Include Cyrillic accents and lowercase descenders.
        return self.height * (149 / 130 if self.char == ',' else 1)


class Field:
    def __init__(self, cells, *, start_frame=0, fps=60, seed=0, previous=None, field_id='field'):
        if fps not in (30, 60):
            raise ValueError('Use 30 or 60 FPS for exact 0.2 second slots')
        if start_frame < 0:
            raise ValueError('start_frame must be nonnegative')
        self.cells = tuple(cells)
        if previous is not None and len(previous) != len(self.cells):
            raise ValueError('Previous value must match the prepared fixed layout')
        self.start_frame, self.fps, self.seed = start_frame, fps, seed
        self.field_id = field_id
        self.slot_frames = fps // 5
        self.reels = {}
        for index, cell in enumerate(self.cells):
            if cell.static or cell.char.isspace():
                continue
            chars = alphabet(cell.char)
            slot = len(self.reels)
            duration = (slot + 1) * self.slot_frames
            # The total travel gives approximately 16 symbols/second.
            steps = max(3, round(16 * duration / fps))
            rng = Random(f'{seed}:{field_id}:{index}')
            reel = [rng.choice(chars) for _ in range(steps)] + [cell.char]
            if previous is not None and previous[index] in chars:
                reel[0] = previous[index]
            # First appearances begin in motion; updates begin at the previous exact value.
            phase = 0 if previous is not None else .35
            self.reels[index] = (slot, duration, tuple(reel), phase)

    @property
    def lock_frames(self):
        return tuple(self.start_frame + r[1] for r in self.reels.values())

    @property
    def settle_frame(self):
        return self.start_frame + len(self.reels) * self.slot_frames

    def state(self, index, frame):
        if index not in self.reels:
            return {'locked': True, 'position': 0, 'glyph': self.cells[index].char}
        slot, duration, reel, phase = self.reels[index]
        elapsed = max(0, frame - self.start_frame)
        if elapsed >= duration:
            return {'locked': True, 'position': len(reel) - 1, 'glyph': self.cells[index].char}
        ramp = self.fps // 10  # final 6 frames at 60 FPS, 3 at 30
        tail = max(0, elapsed - (duration - ramp))
        travel = elapsed - tail * tail / (2 * ramp)
        position = phase + (len(reel) - 1 - phase) * travel / (duration - ramp / 2)
        return {'locked': False, 'position': position, 'glyph': reel[floor(position)]}

    def svg(self, frame):
        parts = []
        for index, cell in enumerate(self.cells):
            if cell.char.isspace():
                continue
            state = self.state(index, frame)
            if cell.kind == 'vector':
                parts.append(self._vector_svg(index, cell, state))
                continue
            if state['locked']:
                content = cell.glyph(cell.char)
            else:
                _, _, reel, _ = self.reels[index]
                position = state['position']
                current = floor(position)
                pitch = cell.window_height * 1.18
                content = ''.join(
                    f'<g transform="translate(0 {(j-position)*pitch:.9f})">{cell.glyph(reel[j])}</g>'
                    for j in (current, current + 1) if j < len(reel))
            clip = f'{self.field_id}_{index}'
            # Fixed masks; coordinates and neighbor positions never depend on reel state.
            parts.append(f'<g transform="translate({cell.x} {cell.y})">'
                         f'<defs><clipPath id="{clip}"><rect width="{cell.width}" '
                         f'height="{cell.window_height}"/></clipPath></defs>'
                         f'<g clip-path="url(#{clip})">{content}</g></g>')
        return ''.join(parts)


    def _vector_svg(self, index, cell, state):
        # Preserve Appendix A's transform chain, avoiding subpixel roundoff from
        # flattening glyph advances into separately rounded canvas coordinates.
        scale = cell.height / 130
        prefix = (f'<g fill="{W}" transform="translate({cell.origin_x} {cell.y}) '
                  f'scale({scale})">')
        def path(char, shift=0):
            data, width = G[char]
            fit = min(1, G[cell.char][1] / width)
            transform = f'translate({cell.offset} {shift})'
            if fit != 1:
                transform += f' scale({fit})'
            return f'<path d="{data}" transform="{transform}"/>'
        if state['locked']:
            return prefix + path(cell.char) + '</g>'
        reel = self.reels[index][2]
        position = state['position']
        current = floor(position)
        window_height = cell.window_height / scale
        pitch = window_height * 1.18
        content = ''.join(path(reel[j], (j-position)*pitch)
                          for j in (current,current+1) if j<len(reel))
        clip = f'{self.field_id}_{index}'
        return (prefix + f'<defs><clipPath id="{clip}"><rect x="{cell.offset}" '
                f'y="0" width="{G[cell.char][1]}" height="{window_height}"/>'
                f'</clipPath></defs><g clip-path="url(#{clip})">{content}</g></g>')


def vector_cells(value, x, y, height, *, static_indices=()):
    """Use the exact approved digits() advances, including fixed whitespace."""
    cells = []
    origin_x, offset = x, 0
    for i, char in enumerate(value):
        if char not in G:
            raise ValueError(f'No approved vector glyph: {char!r}')
        width = G[char][1] * height / 130
        cells.append(Cell(char, x, y, height, width, i in static_indices, 'vector', origin_x, offset))
        offset += G[char][1] + 6
        x = origin_x + offset * height / 130
    return cells


def text_cells(value, x, y, size, *, static_indices=()):
    """Service alphabet only: DejaVu Sans Mono, regular, 1.7-unit spacing."""
    # DejaVu Sans Mono advance = 1233 / 2048 em; confirmed against bundled TTF.
    width = size * 1233 / 2048
    return [Cell(ch, x + i * (width + 1.7), y, size, width,
                 i in static_indices, 'text') for i, ch in enumerate(value)]
