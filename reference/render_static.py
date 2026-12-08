import cairosvg
from pathlib import Path
from xml.sax.saxutils import escape
D=Path(__file__).resolve().parent / 'proofs'
D.mkdir(parents=True, exist_ok=True)
# Modular glyph system. All primary numerals are drawn as paths, not font text.
G={
'0':('M47 0 C19 0 0 20 0 48 V82 C0 110 19 130 47 130 V96 C37 94 33 88 33 77 V53 C33 43 37 36 47 34 Z M53 0 C81 0 100 20 100 48 V82 C100 110 81 130 53 130 V96 C63 94 67 88 67 77 V53 C67 43 63 36 53 34 Z',100),
'1':('M7 0 H66 V30 H7 Z M34 37 H66 V91 H34 Z M7 98 H99 V130 H7 Z',99),
'2':('M0 49 C0 18 20 0 50 0 C81 0 100 20 100 47 C100 65 91 78 74 91 L47 97 L20 84 L57 67 C64 61 67 56 67 49 C67 39 60 33 50 33 C40 33 33 39 33 49 Z M0 103 H75 V91 H100 V130 H0 Z',100),
'3':('M4 0 H100 V27 H67 L41 48 H16 L43 27 H4 Z M59 34 C85 38 100 55 100 79 C100 111 79 130 49 130 C19 130 0 112 0 84 H33 C33 93 39 97 50 97 C60 97 67 91 67 81 C67 72 60 65 49 65 H34 V49 Z',100),
'4':('M50 0 H82 V64 H100 V94 H0 V65 L25 19 L50 35 L32 64 H50 Z M35 101 H82 V130 H35 Z',100),
'5':('M4 0 H100 V31 H4 Z M4 37 H35 V47 H53 C83 47 100 63 100 87 C100 113 79 130 49 130 C19 130 0 113 0 89 H32 C34 96 40 100 50 100 C61 100 67 94 67 85 C67 76 61 70 50 70 H4 Z',100),
'6':('M47 0 C19 0 0 22 0 52 V84 C0 111 19 130 47 130 V99 C37 98 32 91 32 82 C32 73 37 67 47 66 V37 C38 38 34 42 32 49 V0 Z M53 0 C80 0 96 14 100 35 H66 C64 31 60 30 53 30 Z M53 37 C83 37 100 55 100 83 C100 110 80 130 53 130 V99 C63 98 68 92 68 83 C68 74 63 67 53 66 Z',100),
'7':('M0 0 H100 V30 H31 V48 H0 Z M65 38 L96 49 L55 130 H20 Z',100),
'8':('M46 0 C18 0 3 14 3 36 C3 49 10 58 19 64 C7 71 0 82 0 96 C0 116 19 130 46 130 V101 C37 100 32 96 32 89 C32 82 37 78 46 77 V53 C38 52 34 47 34 41 C34 34 38 30 46 29 Z M54 0 C82 0 97 14 97 36 C97 49 90 58 81 64 C93 71 100 82 100 96 C100 116 81 130 54 130 V101 C63 100 68 96 68 89 C68 82 63 78 54 77 V53 C62 52 66 47 66 41 C66 34 62 30 54 29 Z',100),
'9':('M47 0 C19 0 0 19 0 47 C0 74 19 92 47 92 V63 C37 62 32 56 32 47 C32 38 37 32 47 31 Z M53 0 C81 0 100 19 100 47 V81 C100 109 80 130 53 130 V99 C64 98 68 92 68 80 V76 C64 80 58 82 53 83 V63 C63 62 68 56 68 47 C68 38 63 32 53 31 Z M47 100 V130 C23 130 7 117 2 97 H35 C38 99 42 100 47 100 Z',100),
'₽':('M12 0 H48 C72 0 85 15 85 36 C85 57 70 72 48 72 H38 V47 H47 C54 47 59 42 59 36 C59 29 54 25 47 25 H36 V78 H12 Z M0 84 H72 V101 H36 V130 H12 V101 H0 Z',85),
',':('M0 104 H25 V130 L11 149 H0 L8 130 H0 Z',25),
'%':('M17 0 C6 0 0 9 0 23 V33 C0 47 6 56 17 56 V40 C12 39 12 35 12 31 V25 C12 21 12 17 17 16 Z M21 0 C32 0 38 9 38 23 V33 C38 47 32 56 21 56 V40 C26 39 26 35 26 31 V25 C26 21 26 17 21 16 Z M68 0 H86 L18 105 H0 Z M67 49 C56 49 50 58 50 72 V82 C50 96 56 105 67 105 V89 C62 88 62 84 62 80 V74 C62 70 62 66 67 65 Z M71 49 C82 49 88 58 88 72 V82 C88 96 82 105 71 105 V89 C76 88 76 84 76 80 V74 C76 70 76 66 71 65 Z',88),
'+':('M35 10 H65 V50 H100 V80 H65 V120 H35 V80 H0 V50 H35 Z',100),
' ':('',40)}
W='#FAFAF8'; M='#B5B5AD'; L='#777772'; K='#080808'
def rect(x,y,w,h,fill='none',stroke=None,sw=1):
 return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"'+(f' stroke="{stroke}" stroke-width="{sw}"' if stroke else '')+'/>'
def line(x,y,X,Y,c=L,sw=1):return f'<path d="M{x} {y}H{X}" stroke="{c}" stroke-width="{sw}"/>' if Y==y else f'<path d="M{x} {y}L{X} {Y}" stroke="{c}" stroke-width="{sw}"/>'
def text(x,y,t,size=20,fill=M,anchor='start',spacing=1.7):return f'<text x="{x}" y="{y}" font-family="DejaVu Sans Mono" font-size="{size}" text-anchor="{anchor}" letter-spacing="{spacing}" fill="{fill}">{escape(t)}</text>'
def digits(x,y,t,height,fill=W):
 s=height/130; a=[]; xx=0
 for ch in t:
  path,ww=G[ch];
  if path:a.append(f'<path d="{path}" transform="translate({xx} 0)"/>')
  xx+=ww+6
 return f'<g fill="{fill}" transform="translate({x} {y}) scale({s})">'+''.join(a)+'</g>', (xx-6)*s

def dt(x,y,t,height,fill=W):return digits(x,y,t,height,fill)[0]
def frame(w,h,tag,number):
 # thin outline and aligned small technical masthead
 return rect(0,0,w,h,K)+rect(.75,.75,w-1.5,h-1.5,'none','#8E8E88',1.5)+text(29,39,tag,16,W)+text(w-29,39,number,16,M,'end')+line(29,58,w-29,58)
def card1():
 w,h=690,350
 a=frame(w,h,'НАКОПЛЕНО','ДЕНЬ 001')
 a+=dt(32,85,'500',165)
 a+=dt(454,87,'₽',82)
 a+=line(29,274,w-29,274)+text(29,317,'ПРОЕКТ +2 ₽',18,W)+text(w-29,317,'ВЗНОС № 001',18,M,'end')
 return w,h,a

def card2():
 w,h=690,350
 a=frame(w,h,'ПРОГРЕСС','ЦЕЛЬ 01')
 a+=dt(31,83,'0,05',151)+dt(438,85,'%',125)
 a+=line(29,262,w-29,262)+text(29,301,'ЦЕЛЬ',16,M)+text(w-29,301,'1 000 000 ₽',23,W,'end')
 a+=rect(29,320,w-58,5,'#3D3D3A')+rect(29,320,(w-58)*.0005,5,W)
 return w,h,a

def card3():
 w,h=1420,305
 a=frame(w,h,'ЕЖЕДНЕВНЫЙ ВЗНОС','+2 ₽ / ДЕНЬ')
 for i,(v,lab) in enumerate([('500','ДЕНЬ 001'),('502','ДЕНЬ 002'),('504','ДЕНЬ 003')]):
  x=29+i*467
  a+=dt(x+15,87,v,137)+dt(x+346,89,'₽',58)+text(x+15,269,lab,18,M)
  if i<2:a+=line(x+437,78,x+437,276)
 return w,h,a

def svg(w,h,content):return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{content}</svg>'
cs=[card1(),card2(),card3()]
for i,(w,h,c) in enumerate(cs,1):
 s=svg(w,h,c); (D/f'plate_{i:02}.svg').write_text(s); cairosvg.svg2png(bytestring=s.encode(),write_to=str(D/f'plate_{i:02}.png'),scale=2)
# preview: the plates alone, on a muted neutral proofing surface
w,h=1500,755
s=rect(0,0,w,h,'#D4D3CD')
for (cw,ch,c),(x,y) in zip(cs,[(40,30),(770,30),(40,420)]):s+=f'<g transform="translate({x} {y})">{c}</g>'
s=svg(w,h,s); (D/'plates_preview.svg').write_text(s); cairosvg.svg2png(bytestring=s.encode(),write_to=str(D/'plates_preview.png'))

