import math
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QPainter,QPen,QColor,QPolygonF,QFont

MOVE,CAL,LENGTH,ANGLE,BOX,CIRCLE,POLY,COUNT,NOTE,ARROW,WHITE,ROI=range(12)
names=['이동','눈금 보정','거리','각도','사각형 면적','원 지름·면적','다각형 면적','개수','메모','화살표','색 보정','영역 저장']
tips=['휠로 확대하고 드래그로 이동하세요.','눈금자의 두 점을 찍고 실제 거리를 입력하세요.',
      '시작점과 끝점을 찍으세요.','첫 점, 꼭짓점, 마지막 점 순서로 찍으세요.',
      '마주 보는 두 꼭짓점을 찍으세요.','지름의 양 끝을 찍으세요.',
      '둘레를 따라 점을 찍고 첫 점이나 Enter를 누르세요.',
      '대상을 차례로 클릭하면 번호가 붙습니다.','메모를 놓을 위치를 클릭하세요.',
      '시작점과 화살촉 위치를 찍으세요.','흰색 또는 회색 부분을 클릭하세요.',
      '저장할 영역의 마주 보는 두 꼭짓점을 찍으세요.']
def dist(a,b):
    return math.hypot(a.x()-b.x(),a.y()-b.y())

def result(kind,pts,k,unit,text=''):
    if kind in (NOTE,COUNT):return text
    if kind==ARROW:return ''
    a,b=pts[:2]
    d=dist(a,b)*k
    if kind==ANGLE:
        c=pts[2]
        t=math.atan2(a.y()-b.y(),a.x()-b.x())-math.atan2(c.y()-b.y(),c.x()-b.x())
        return f'{abs((math.degrees(t)+180)%360-180):.1f}°'
    if kind==BOX:area=abs((a.x()-b.x())*(a.y()-b.y()))*k*k
    elif kind==POLY:area=abs(sum(p.x()*q.y()-q.x()*p.y() for p,q in zip(pts,pts[1:]+pts[:1])))*.5*k*k
    elif kind==CIRCLE:return f'Ø {d:.4g} {unit} · {math.pi*d*d/4:.4g} {unit}²'
    else:return f'{d:.4g} {unit}'
    return f'{area:.4g} {unit}²'

class Marks:
    def __init__(self):
        self.items=[]
        self.draft=[]
        self.cursor=None
        self.mm=None
        self.micro=False
    def factor(self):
        if self.mm is None:return 1,'px'
        return (self.mm*1000,'µm') if self.micro else (self.mm,'mm')
    def rows(self):
        n=0
        for kind,pts,text in self.items:
            if kind==COUNT:
                n+=1
                text=str(n)
            yield kind,pts,result(kind,pts,*self.factor(),text)
    def transform(self,fn):
        self.items=[(kind,list(map(fn,pts)),s) for kind,pts,s in self.items]
        self.draft.clear()
        self.cursor=None
    def draw(self,p,area,u,bar,tool=MOVE,preview=False):
        # Coordinates are in image pixels. u is the size of one UI pixel.
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        font=QFont('Malgun Gothic')
        font.setPixelSize(14)
        font.setBold(True)
        p.setFont(font)
        def label(anchor,s,tint):
            if not s:return
            p.save()
            p.scale(u,u)
            fm=p.fontMetrics()
            s=fm.elidedText(s,Qt.ElideRight,max(24,int(area.width()/u)-20))
            width=fm.horizontalAdvance(s)+14
            x=min(max(anchor.x()/u+6,area.left()/u+3),area.right()/u-width-3)
            y=min(max(anchor.y()/u-29,area.top()/u+3),area.bottom()/u-27)
            r=QRectF(x,y,width,24)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(8,18,25,225))
            p.drawRoundedRect(r,5,5)
            p.setPen(QColor(tint))
            p.drawText(r,Qt.AlignCenter,s)
            p.restore()
        rows=list(self.rows())
        if preview and self.draft:
            pts=self.draft+([self.cursor] if self.cursor else [])
            rows.append((tool,pts,''))
        for i,(kind,pts,s) in enumerate(rows):
            a,b=pts[0],pts[-1]
            color='#ffe082' if i<len(self.items) else '#71e0ce'
            for tint,thick in [('#202831',4),(color,1.8)]:
                p.setPen(QPen(QColor(tint),thick*u))
                p.setBrush(Qt.NoBrush)
                if len(pts)>1:
                    if kind in (BOX,ROI):p.drawRect(QRectF(a,b).normalized())
                    elif kind==CIRCLE:p.drawEllipse((a+b)*.5,dist(a,b)*.5,dist(a,b)*.5)
                    elif kind==POLY and i<len(self.items):p.drawPolygon(QPolygonF(pts))
                    else:p.drawPolyline(QPolygonF(pts))
                    if kind==ARROW:
                        t=math.atan2(b.y()-a.y(),b.x()-a.x())
                        for side in [-.5,.5]:p.drawLine(b,b-QPointF(math.cos(t+side),math.sin(t+side))*14*u)
            p.setPen(QPen(QColor('#192533'),u))
            p.setBrush(QColor(color))
            for pt in pts:p.drawEllipse(pt,3.5*u,3.5*u)
            mid=pts[1] if kind==ANGLE and len(pts)>1 else (a+b)*.5
            if area.contains(mid):label(mid,s,color)
        if bar and self.mm and area.width()>100*u:
            k,unit=self.factor()
            maxlen=area.width()*.32*k
            base=10**math.floor(math.log10(maxlen))
            length=max(n*base for n in (1,2,5) if n*base<=maxlen*(1+1e-10))
            a=area.bottomLeft()+QPointF(15,-17)*u
            b=a+QPointF(length/k,0)
            for tint,thick in [('#18242c',5),('#ffffff',2)]:
                p.setPen(QPen(QColor(tint),thick*u))
                p.drawLine(a,b)
                for pt in (a,b):p.drawLine(pt-QPointF(0,5*u),pt+QPointF(0,5*u))
            label(a-QPointF(5,4)*u,f'{length:g} {unit}','#ffffff')
        p.restore()
