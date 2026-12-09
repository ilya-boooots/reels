"""Actual geometric graph-to-reel morph. No image generation or crossfade substitute."""
from functools import lru_cache
from math import hypot, floor
import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.svgLib.path import parse_path
from approved import G, W


class FlattenPen(BasePen):
    def __init__(self):
        super().__init__(None)
        self.contours = []
        self.points = []
    def _moveTo(self, p):
        self.points = [p]
    def _lineTo(self, p):
        self.points.append(p)
    def _curveToOne(self, p1, p2, p3):
        p0 = self.points[-1]
        for t in np.linspace(0,1,21)[1:]:
            self.points.append(tuple((1-t)**3*p0[k]+3*(1-t)**2*t*p1[k]+3*(1-t)*t*t*p2[k]+t**3*p3[k] for k in (0,1)))
    def _qCurveToOne(self, p1, p2):
        p0=self.points[-1]
        for t in np.linspace(0,1,21)[1:]:
            self.points.append(tuple((1-t)**2*p0[k]+2*(1-t)*t*p1[k]+t*t*p2[k] for k in (0,1)))
    def _closePath(self):
        if len(self.points)>=3:
            self.contours.append(self.points)
        self.points=[]
    def _endPath(self):
        self._closePath()


@lru_cache(maxsize=None)
def contours(char):
    pen=FlattenPen()
    parse_path(G[char][0],pen)
    return pen.contours


def clip_polygon(poly, width, height):
    # Sutherland-Hodgman against the same fixed window used by Field.svg().
    for axis,limit,keep_less in [(0,0,False),(0,width,True),(1,0,False),(1,height,True)]:
        out=[]
        if not poly: break
        prev=poly[-1]
        inside=lambda p: p[axis]<=limit if keep_less else p[axis]>=limit
        for point in poly:
            a,b=inside(prev),inside(point)
            if a!=b:
                t=(limit-prev[axis])/(point[axis]-prev[axis])
                out.append(tuple(prev[k]+t*(point[k]-prev[k]) for k in (0,1)))
            if b: out.append(point)
            prev=point
        poly=out
    return poly


def resample(points, count, closed=True):
    p=np.array(points,dtype=float)
    if closed: p=np.vstack([p,p[0]])
    dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    if dist[-1]<1e-9: return np.repeat(p[:1],count,axis=0)
    ticks=np.linspace(0,dist[-1],count,endpoint=not closed)
    return np.column_stack([np.interp(ticks,dist,p[:,k]) for k in (0,1)])


def reel_polygons(field):
    polygons=[]
    for index,cell in enumerate(field.cells):
        if cell.char.isspace(): continue
        assert cell.kind=='vector'
        state=field.state(index,field.start_frame)
        position=state['position']
        reel=field.reels[index][2]
        scale=cell.height/130
        window=cell.window_height/scale
        pitch=window*1.18
        for j in (floor(position),floor(position)+1):
            if j>=len(reel): continue
            fit=min(1,G[cell.char][1]/G[reel[j]][1])
            shift=(j-position)*pitch
            for contour in contours(reel[j]):
                points=clip_polygon([(x*fit,y*fit+shift) for x,y in contour],G[cell.char][1],window)
                if len(points)>=3:
                    polygons.append([(cell.x+x*scale,cell.y+y*scale) for x,y in points])
    return polygons


def area(p):
    return sum(p[i-1][0]*p[i][1]-p[i][0]*p[i-1][1] for i in range(len(p)))/2


class GraphMorph:
    def __init__(self,graph_points,field):
        targets=reel_polygons(field)
        self.pairs=[]
        # Contours become segments of a continuous 4px ribbon before spreading
        # into clipped vector glyphs. Hole winding is retained throughout.
        targets=sorted(targets,key=lambda p:sum(x for x,y in p)/len(p))
        dense=resample(graph_points, max(300,len(targets)*30),False)
        for i,target in enumerate(targets):
            start=int(i*(len(dense)-1)/len(targets))
            stop=max(start+1,int((i+1)*(len(dense)-1)/len(targets)))
            segment=resample(dense[start:stop+1],32,False)
            tangent=np.gradient(segment,axis=0)
            normals=np.column_stack([-tangent[:,1],tangent[:,0]])
            normals/=np.maximum(np.linalg.norm(normals,axis=1)[:,None],1e-9)
            ribbon=np.vstack([segment+normals*2,(segment-normals*2)[::-1]])
            final=resample(target,64)
            if area(ribbon)*area(final)<0: ribbon=ribbon[::-1]
            # Minimal cyclic matching keeps contours from twisting unnecessarily.
            offset=min(range(64),key=lambda j:np.square(ribbon-np.roll(final,j,axis=0)).sum())
            self.pairs.append((ribbon,np.roll(final,offset,axis=0)))

    def svg(self,progress):
        t=max(0,min(1,progress));t=t*t*(3-2*t)
        paths=[]
        for source,target in self.pairs:
            p=source*(1-t)+target*t
            paths.append('M'+' L'.join(f'{x:.4f} {y:.4f}' for x,y in p)+' Z')
        return f'<path fill="{W}" fill-rule="nonzero" d="'+ ' '.join(paths)+'"/>'
