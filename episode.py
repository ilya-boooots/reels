"""Episode 001 production library v1.3. Centered, large, approved glyphs only."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape
import json
import numpy as np
import approved as a
from finance import projection, scenario_data
from graph_morph import GraphMorph
from motion import Field, vector_cells, text_cells

FPS=60
SEED=20261208
WIDTH=900
PADDING=16


def label(value,x,y,size=48,anchor='middle',fill=a.W):
    advance=size*1233/2048+1.7
    width=len(value)*advance-1.7
    left=x-width/2 if anchor=='middle' else (x-width if anchor=='end' else x)
    result=[]
    for i,char in enumerate(value):
        if char in '0123456789%₽+,':
            result.append(a.dt(left+i*advance,y-size*.73,char,size*.73,fill))
        elif not char.isspace():
            result.append(a.text(left+i*advance,y,char,size,fill,'start',0))
    return ''.join(result)


def money_cells(value,y,height=150):
    # One dynamic field, including currency; no timing reset at whitespace.
    number_width=a.digits(0,0,value,height)[1]
    rub_height=height*82/165
    rub_width=a.digits(0,0,'₽',rub_height)[1]
    gap=26
    x=(WIDTH-number_width-gap-rub_width)/2
    assert x>=40,(value,x)
    return vector_cells(value,x,y,height)+vector_cells('₽',x+number_width+gap,y+2,rub_height)


def numeric_cells(value,y,height=160):
    width=a.digits(0,0,value,height)[1]
    assert width<=WIDTH-80
    return vector_cells(value,(WIDTH-width)/2,y,height)


def literal_cells(value,y,size):
    width=len(value)*(size*1233/2048+1.7)-1.7
    assert width<=WIDTH-80
    return text_cells(value,(WIDTH-width)/2,y,size)


@dataclass
class Scene:
    field: Field
    end: int
    static: str


class Plate:
    def __init__(self,id,title,height,scene_specs,hold=72):
        self.id,self.title,self.height=id,title,height
        self.scenes=[]
        start=12
        for index,(cells,static) in enumerate(scene_specs):
            field=Field(cells,start_frame=start,seed=SEED,field_id=f'{id}_{index}')
            end=field.settle_frame+hold
            self.scenes.append(Scene(field,end,static))
            start=end
        self.duration=start+12
        self.hold=hold

    def active(self,frame):
        return next((s for s in self.scenes if frame<s.end),self.scenes[-1])

    def opacity(self,frame):
        return max(0,min(1,frame/12,(self.duration-1-frame)/11))

    def content(self,frame):
        scene=self.active(frame)
        return scene.static+(scene.field.svg(frame) if frame>=scene.field.start_frame else '')

    def svg(self,frame):
        # Reuse the approved paths and their clipping masks, overriding only visible ink.
        content = self.content(frame)
        for paint in (a.W, a.M, a.L):
            content = content.replace(paint, '#000000')
        return a.svg(WIDTH+32,self.height+32,f'<g opacity="{self.opacity(frame)}" transform="translate(16 16)">{content}</g>')

    @property
    def proof_frame(self):
        return self.scenes[-1].field.settle_frame

    def manifest(self):
        return {'id':self.id,'title':self.title,'size':[WIDTH+32,self.height+32],
                'duration_frames':self.duration,'duration_seconds':self.duration/FPS,
                'padding':16,'fps':FPS,'alpha':True,'audio':False,
                'scenes':[{'t0':s.field.start_frame,'lock_frames':s.field.lock_frames,
                           'settle_frame':s.field.settle_frame,'end_frame':s.end,
                           'hold_frames':s.end-s.field.settle_frame,
                           'dynamic_value':''.join(c.char for c in s.field.cells)} for s in self.scenes]}


class Forecast(Plate):
    def __init__(self,years):
        self.years=years
        id=f'0{6 if years==5 else 7}_forecast_{years}years'
        value='5,36' if years==5 else '24,25'
        main=numeric_cells(value,300,160)
        mln_width=3*(64*1233/2048+1.7)-1.7
        rub_width=a.digits(0,0,'₽',70)[1]
        row_x=(WIDTH-mln_width-28-rub_width)/2
        rub=vector_cells('₽',row_x+mln_width+28,513,70)
        self.mln_x=row_x+mln_width/2
        static=label('ПРОГНОЗ',450,75,56)+self.year_heading(years)
        static+=label('ПРИ 12% ГОДОВЫХ',450,710,44)+label('ЕЖЕДНЕВНАЯ КАПИТАЛИЗАЦИЯ',450,775,38)
        self.result_static=static+label('МЛН',self.mln_x,575,64)
        self.graph_static=static
        self.grow_start=12
        self.grow_end=102
        self.morph_start=120
        self.morph_end=162
        field=Field(main+rub,start_frame=self.morph_end,seed=SEED,field_id=id)
        self.id,self.title,self.height=id,f'Прогноз на {years} лет — график в цифры',850
        self.hold=90
        self.scenes=[Scene(field,field.settle_frame+90,self.result_static)]
        self.duration=self.scenes[-1].end+12
        series=projection(10)
        # Shared axes: 0..10 years and 0..25 million rubles in both clips.
        self.points=[(120+660*(d/3650),550-300*(series[d]/25000000))
                     for d in np.linspace(0,365*years,121).astype(int)]
        self.morph=GraphMorph(self.points,field)

    @staticmethod
    def year_heading(years):
        value=str(years)
        width=a.digits(0,0,value,65)[1]
        letters_width=3*(60*1233/2048+1.7)-1.7
        x=(WIDTH-width-28-letters_width)/2
        return a.dt(x,112,value,65)+label('ЛЕТ',x+width+28,170,60,'start')

    def graph(self,progress):
        count=1+progress*(len(self.points)-1)
        whole=int(count)
        points=self.points[:whole]
        if whole<len(self.points):
            t=count-whole
            x,y=self.points[whole-1];X,Y=self.points[whole]
            points=points+[(x+(X-x)*t,y+(Y-y)*t)]
        path='M'+' L'.join(f'{x:.4f} {y:.4f}' for x,y in points)
        return f'<path d="{path}" fill="none" stroke="{a.W}" stroke-width="4" stroke-linecap="butt"/>'

    def axes(self):
        result=a.line(120,235,120,550)+a.line(120,550,780,550)
        for value,x in [('0',120),('5',450),('10',780)]:
            width=a.digits(0,0,value,38)[1]
            result+=a.dt(x-width/2,573,value,38)
        result+=label('ЛЕТ',450,660,38)
        result+=a.dt(120,195,'25',36)+label('МЛН ₽',193,230,36,'start')
        return result

    def content(self,frame):
        field=self.scenes[0].field
        if frame<self.morph_start:
            progress=max(0,min(1,(frame-self.grow_start)/(self.grow_end-self.grow_start)))
            return self.graph_static+self.axes()+self.graph(progress)
        if frame<self.morph_end:
            t=(frame-self.morph_start)/(self.morph_end-self.morph_start)
            return (self.graph_static+
                    f'<g opacity="{max(0,1-t*3)}">{self.axes()}</g>'+self.morph.svg(t))
        return self.result_static+field.svg(frame)

    def manifest(self):
        result=super().manifest()
        result.update({'years':self.years,'projection_rub':round(projection(self.years)[-1],2),
                       'graph_axes':{'years':[0,10],'balance_rub':[0,25000000]},
                       'graph_grow_frames':[self.grow_start,self.grow_end],
                       'morph_frames':[self.morph_start,self.morph_end],
                       'morph_type':'geometric closed-contour interpolation from graph ribbon to first clipped rolling glyph frame',
                       'data_status':'conditional_projection'})
        return result


@lru_cache(maxsize=1)
def plates():
    hook=Plate('01_coffee_to_goal','Цена кофе → миллион',560,[
        (money_cells('500',165,160),label('НАЧАЛО',450,100,52)),
        (money_cells('1 000 000',185,102),label('ЦЕЛЬ',450,105,56))])
    horizon=Plate('02_five_years','Пять лет',470,[(numeric_cells('5',90,190),label('ЛЕТ ЭКСПЕРИМЕНТА',450,390,56))])
    steps=Plate('03_daily_steps','500 → 502 → 504',550,[
        (money_cells(v,180,165),label(day,450,100,52))
        for v,day in [('500','СЕГОДНЯ'),('502','ЗАВТРА'),('504','ПОСЛЕЗАВТРА')]],hold=60)
    increment=Plate('04_plus2_daily','Плюс два рубля в день',500,[(money_cells('+2',95,165),label('КАЖДЫЙ ДЕНЬ',450,410,60))])
    rate=Plate('05_annual_rate','12% годовых',500,[(numeric_cells('12%',90,180),label('ГОДОВЫХ',450,410,64))])
    monthly=Plate('08_fifth_year_burden','Нагрузка на пятом году',600,[(money_cells('103 470',230,116),
        label('ВЗНОСЫ НА ПЯТОМ ГОДУ',450,100,48)+label('ЗА ПЕРВЫЕ 30 ДНЕЙ',450,505,48))],hold=108)
    capital=Plate('09_capital_daily_interest','Капитал и проценты в день',820,[(money_cells('500',75,165)+money_cells('0,16',435,118),
        label('КАПИТАЛ',450,325,56)+label('ПРОЦЕНТЫ В ДЕНЬ',450,665,48)+label('РАСЧЁТ ПРИ 12% ГОДОВЫХ',450,755,36))],hold=108)
    weekly=Plate('10_weekly_results','Еженедельные итоги',470,[(literal_cells('ИТОГИ',115,124),label('КАЖДУЮ НЕДЕЛЮ',450,370,58))])
    telegram=Plate('11_telegram_daily','Ежедневные отчёты',470,[(literal_cells('ЕЖЕДНЕВНО',125,110),label('В TELEGRAM',450,370,62))])
    remaining=Plate('12_remaining','До миллиона',540,[(money_cells('999 500',185,116),label('ДО МИЛЛИОНА',450,105,58))],hold=90)
    return [hook,horizon,steps,increment,rate,Forecast(5),Forecast(10),monthly,capital,weekly,telegram,remaining]


def manifest():
    return {'project':'plus2','episode':'001','style_version':'1.3','ink':'#000000','background':'transparent','seed':SEED,'fps':FPS,
            'canvas':[1080,1920],'placement':'center','finance':scenario_data(),
            'excluded':['УДАЧИ, ИЛЬЯ'],'combined_forecast':JointForecast().manifest(),'components':[p.manifest() for p in plates()]}

class JointForecast(Forecast):
    """One uninterrupted ten-year trajectory that resolves into both totals."""
    def __init__(self):
        super().__init__(10)
        self.id='forecast_5_and_10_years'
        self.title='Прогноз — 5 и 10 лет'
        self.morph_start,self.morph_end=204,252
        self.height=850
        self.header=label('ПРОГНОЗ',450,87,60)
        self.foot=label('ПРИ 12% ГОДОВЫХ',450,725,46)+label('ЕЖЕДНЕВНАЯ КАПИТАЛИЗАЦИЯ',450,797,38)
        self.rows=[]
        self.segments=[]
        for i,(value,y) in enumerate([('5,36',226),('24,25',484)]):
            field=Field(numeric_cells(value,y,126),start_frame=self.morph_end,
                        seed=SEED,field_id=f'joint_{i}')
            self.rows.append(field)
            self.segments.append(GraphMorph(self.points[:61] if i==0 else self.points[60:],field))
        self.legend=label('5 ЛЕТ  ·  МЛН ₽',450,188,50)+label('10 ЛЕТ  ·  МЛН ₽',450,445,50)
        self.duration=self.rows[-1].settle_frame+108+12
        self.scenes=[Scene(f,self.duration-12,'') for f in self.rows]

    def content(self,frame):
        base=self.header+self.foot
        if frame<self.morph_start:
            if frame<84: t=max(0,(frame-12)/72)*.5
            elif frame<112: t=.5
            else: t=.5+.5*min(1,(frame-112)/72)
            dots=''
            if frame>=84:
                x,y=self.points[60];dots=a.rect(x-4,y-4,8,8,a.W)
            return base+self.axes()+self.graph(t)+dots
        if frame<self.morph_end:
            t=(frame-self.morph_start)/(self.morph_end-self.morph_start)
            return (base+f'<g opacity="{max(0,1-4*t)}">{self.axes()}</g>'+
                    ''.join(s.svg(t) for s in self.segments)+
                    f'<g opacity="{max(0,(t-.65)/.35)}">{self.legend}</g>')
        return base+self.legend+''.join(row.svg(frame) for row in self.rows)

    def manifest(self):
        item=Plate.manifest(self)
        item.update({'years':[5,10],'graph_axes':{'years':[0,10],'balance_rub':[0,25000000]},
                     'growth_frames':[[12,84],[112,184]],'morph_frames':[204,252]})
        return item
