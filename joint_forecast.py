"""Render the continuous forecast as a single overlay and standalone preview."""
from shutil import copyfile
from episode import JointForecast
from produce_episode import PROOFS,OUT,render_one
from render import raster

def produce():
    plate=JointForecast()
    source=plate.svg(plate.proof_frame)
    (PROOFS/f'{plate.id}.svg').write_text(source)
    raster(source).save(PROOFS/f'{plate.id}.png')
    item=render_one(plate)
    for key,suffix in [('vertical_alpha','1080x1920_alpha.mov'),('preview','preview.mp4')]:
        copyfile(OUT/item['files'][key],OUT/f'plus2_ep001_forecast_5_and_10_years_v03_{suffix}')

if __name__=='__main__':
    produce()
