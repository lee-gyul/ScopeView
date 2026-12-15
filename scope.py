import sys, time, shutil
from pathlib import Path
from datetime import datetime
from snap import Reader
from lab import Lab
import panel
from measure import MOVE,POLY
from PySide6.QtGui import QImage,QPen
from PySide6.QtCore import Qt, QUrl, QTimer, QRectF, QPointF, QSettings, QStorageInfo, Slot, QSize
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QShortcut, QKeySequence, QDesktopServices, QTransform
from PySide6.QtWidgets import (QApplication,QWidget,QHBoxLayout,QVBoxLayout,QLabel,
                                QPushButton,QComboBox,QFileDialog,QMessageBox)
from PySide6.QtMultimedia import (QCamera,QMediaDevices,QMediaCaptureSession,QVideoSink,
                                  QVideoFrame,QVideoFrameInput,QMediaRecorder,QMediaFormat)

mint="#71e0ce"
paths={
'turn':'M4 5h10a5 5 0 0 1 5 5v3 M15 10l4 4 4-4 M4 11h8v9H4z',
'logo':'M8 3h5v10H8z M10 13v2 M13 7a7 7 0 0 1 0 14 M4 21h16 M5 17h10',
'photo':'M3 7h5l2-3h4l2 3h5v13H3z M16 13a4 4 0 1 0-8 0a4 4 0 1 0 8 0',
'folder':'M3 19V5h7l2 2h8v4 M3 19l3-9h16l-3 9z',
'full':'M4 9V4h5 M15 4h5v5 M20 15v5h-5 M9 20H4v-5',
'retry':'M20 5v6h-6 M20 11a8 8 0 1 0-2 6',
'plus':'M5 12h14 M12 5v14','minus':'M5 12h14',
'record':'M19 12a7 7 0 1 1-14 0a7 7 0 1 1 14 0','stop':'M6 6h12v12H6z'
}
def icon(key,color="#e7eef3"):
    fill=color if key in ('record','stop') else 'none'
    bg='<rect width="24" height="24" rx="6" fill="#18363b"/>' if key=='logo' else ''
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 24 24">{bg}<path d="{paths[key]}" fill="{fill}" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    p=QPixmap()
    p.loadFromData(svg.encode(),'SVG')
    return QIcon(p)

style="""
QWidget {color:#e7eef3;font:14px "Malgun Gothic";}
QWidget#window {background:#141c24;}
QPushButton,QComboBox {background:#222f3a;border:1px solid #344552;border-radius:8px;padding:0 10px;}
QComboBox {padding-left:13px;}
QComboBox QAbstractItemView {background:#222f3a;selection-background-color:#356365;}
QPushButton:hover,QComboBox:hover {background:#30414d;border-color:#6b8997;}
QPushButton:pressed {background:#415765;}
QPushButton#photo {background:#71e0ce;color:#10282b;border:none;font-weight:bold;}
QPushButton#photo:hover {background:#a0f2e5;}
QPushButton#rec {font-weight:bold;}
QPushButton:disabled,QPushButton#photo:disabled,QComboBox:disabled {background:#1b252d;color:#84939f;}
QToolTip {background:#273842;color:white;padding:5px;}
QMessageBox {background:#141c24;}
QMessageBox QPushButton {min-height:32px;min-width:65px;}
"""

class View(QWidget):
    def __init__(self,w):
        super().__init__()
        self.w=w
        self.img=None
        self.message=''
        self.z=1
        self.offset=QPointF()
        self.drag=None
        self.setMouseTracking(True)
    def zoom(self,ratio=0,pos=None):
        anchor=pos-QRectF(self.rect()).center() if pos is not None else QPointF()
        z=max(1,min(8,self.z*ratio))
        self.offset=anchor+(self.offset-anchor)*(z/self.z) if z>1 else QPointF()
        self.z=z
        self.w.scale.setText(f'{z:.2f}×'.replace('.00',''))
        self.setCursor(Qt.CrossCursor if self.w.tool else Qt.OpenHandCursor if z>1 else Qt.ArrowCursor)
        self.update()
    def paintEvent(self,event):
        p=QPainter(self)
        p.fillRect(self.rect(),QColor('#080d12'))
        if self.img is None:
            p.setPen(QColor('#b3c4d1'))
            p.drawText(self.rect().adjusted(30,0,-30,0),Qt.AlignCenter|Qt.TextWordWrap,self.message)
            return
        s,origin=self.mapping()
        p.translate(origin)
        p.scale(s,s)
        area=QRectF(self.img.rect())
        visible=area.intersected(QRectF(-origin.x()/s,-origin.y()/s,self.width()/s,self.height()/s))
        p.setClipRect(area)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(area,self.img)
        w=self.w
        if w.peaking is not None:p.drawImage(area,w.peaking)
        if w.compare.isChecked() and w.reference is not None:
            x=visible.left()+visible.width()*w.divider.value()/100
            p.save()
            p.setClipRect(QRectF(0,0,x,area.height()))
            p.drawImage(area,w.reference)
            p.restore()
            p.setPen(QPen(QColor(mint),2/s))
            p.drawLine(QPointF(x,0),QPointF(x,area.height()))
        for color,width in [(QColor(0,0,0,95),3),(QColor(255,255,255,175),1)]:
            p.setPen(QPen(color,width/s))
            for fraction in ([1/3,2/3] if w.grid.isChecked() else [])+([.5] if w.cross.isChecked() else []):
                x,y=area.width()*fraction,area.height()*fraction
                p.drawLine(QPointF(x,0),QPointF(x,area.height()))
                p.drawLine(QPointF(0,y),QPointF(area.width(),y))
        w.m.draw(p,visible,1/s,w.bar.isChecked(),w.tool,True)
        p.resetTransform()
        tags=[]
        if w.compare.isChecked():tags.append('왼쪽 기준 사진')
        if w.interval.isActive():tags.append(f'간격 촬영 {w.done}/{w.total.value()}')
        if w.peaking is not None:tags.append(w.score.text().split('   ')[0])
        if w.saved_at and time.monotonic()-w.saved_at<1.6:tags.append(w.saved_label+' 저장됨')
        if tags:
            msg='  ·  '.join(tags)
            p.setClipping(False)
            rect=QRectF(12,12,p.fontMetrics().horizontalAdvance(msg)+24,32)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(12,27,34,224))
            p.drawRoundedRect(rect,7,7)
            p.setPen(QColor(mint))
            p.drawText(rect,Qt.AlignCenter,msg)
    def mapping(self):
        iw,ih=self.img.width(),self.img.height()
        s=min(self.width()/iw,self.height()/ih)*self.z
        dx,dy=(iw*s-self.width())/2,(ih*s-self.height())/2
        def clamp(v,d): return max(-d,min(v,d)) if d>0 else 0
        x,y=clamp(self.offset.x(),dx),clamp(self.offset.y(),dy)
        self.offset=QPointF(x,y)
        return s,QPointF(x-dx,y-dy)
    def wheelEvent(self,e):
        self.zoom(1.25**(e.angleDelta().y()/120),e.position())
    def mousePressEvent(self,e):
        if self.img is None:return
        if e.button()==Qt.RightButton:self.w.set_tool(MOVE);return
        if e.button()==Qt.LeftButton and self.w.tool:
            s,origin=self.mapping()
            pt=(e.position()-origin)/s
            if QRectF(self.img.rect()).contains(pt):self.w.point(pt,1/s)
        elif e.button() in (Qt.LeftButton,Qt.MiddleButton) and self.z>1:
            self.drag=e.position()
            self.setCursor(Qt.ClosedHandCursor)
    def mouseMoveEvent(self,e):
        if self.drag is not None:
            self.offset+=e.position()-self.drag
            self.drag=e.position()
            self.update()
        elif self.img is not None and self.w.m.draft:
            s,origin=self.mapping()
            self.w.m.cursor=(e.position()-origin)/s
            self.update()
    def mouseReleaseEvent(self,e):
        self.drag=None
        self.zoom(1)
    def mouseDoubleClickEvent(self,e):
        if self.w.tool==POLY:self.w.complete()
        elif not self.w.tool:self.w.full()

def format_name(f):
    sz=f.resolution()
    return f"{sz.width()} × {sz.height()}   ·   {f.maxFrameRate():g} fps"

class Window(QWidget,Lab):
    def __init__(self,testdir=None):
        super().__init__()
        self.setWindowTitle("ScopeView  ·  현미경 카메라")
        self.setObjectName('window')
        self.setWindowIcon(icon('logo',mint))
        self.setStyleSheet(style+panel.style)
        self.init_lab()
        self.saved_at=0
        self.base=testdir or Path(sys.executable if getattr(sys,'frozen',False) else __file__).resolve().parent
        self.settings=QSettings(str(self.base/'ScopeView.ini'),QSettings.IniFormat)
        self.folder=self.base/self.settings.value('folder','촬영')
        if not self.folder.parent.exists(): self.folder=self.base/'촬영'
        self.cam=self.sink=self.clip=None
        self.reader=None
        self.snaps=0
        self.quitting=self.refresh_pending=self.stopping=False
        self.frames=0
        self.rate_time=time.monotonic()
        self.rate_n=0
        self.last=0
        self.session=QMediaCaptureSession(self)
        self.rec=QMediaRecorder(self)
        fmt=QMediaFormat(QMediaFormat.MPEG4)
        fmt.setVideoCodec(QMediaFormat.VideoCodec.H264)
        self.rec.setMediaFormat(fmt)
        self.rec.setQuality(QMediaRecorder.VeryHighQuality)
        self.output=QMediaCaptureSession(self)
        self.feed=QVideoFrameInput(self)
        self.output.setVideoFrameInput(self.feed)
        self.output.setRecorder(self.rec)
        self.angle=int(self.settings.value('rotation',0,type=int))//90%4*90
        self.rec.recorderStateChanged.connect(self.record_state)
        self.rec.errorOccurred.connect(self.record_error)
        self.view=View(self)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        def row(top,bottom):
            r=QHBoxLayout()
            r.setContentsMargins(18,top,18,bottom)
            r.setSpacing(8)
            layout.addLayout(r)
            return r
        def button(r,label,action,tip,key=None,color='#e7eef3',width=42,height=38):
            b=QPushButton(label)
            if key:
                b.setIcon(icon(key,color))
                b.setIconSize(QSize(19,19))
            b.setFixedSize(width,height)
            b.setToolTip(tip)
            b.setAccessibleName(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda:action())
            r.addWidget(b)
            return b
        r=row(13,13)
        logo=QLabel()
        logo.setPixmap(self.windowIcon().pixmap(32,32))
        r.addWidget(logo)
        name=QLabel("ScopeView")
        name.setStyleSheet("font:bold 19px 'Segoe UI';")
        r.addWidget(name)
        r.addSpacing(14)
        self.devices=QComboBox()
        self.formats=QComboBox()
        for box,tip in [(self.devices,'카메라 선택'),(self.formats,'해상도 및 프레임 속도')]:
            box.setFixedHeight(38)
            box.setMinimumWidth(160)
            box.setToolTip(tip)
            box.setFocusPolicy(Qt.NoFocus)
            r.addWidget(box)
        self.retry=button(r,'',self.refresh,'카메라 다시 연결','retry')
        r.addStretch()
        self.turn=button(r,f' 회전 {self.angle}°',self.rotate,'시계 방향 90° (T) · 반대 방향 (Shift+T) · 녹화 중에는 방향 고정','turn',width=117)
        r.addSpacing(4)
        self.status=QLabel()
        r.addWidget(self.status)
        button(r,'',self.full,'전체 화면 전환  (F11)','full')
        body=QHBoxLayout()
        body.setSpacing(0)
        body.addWidget(self.view,1)
        body.addWidget(panel.build(self))
        layout.addLayout(body,1)
        r=row(14,10)
        button(r,'',lambda:self.view.zoom(.8),'화면 축소','minus')
        self.scale=button(r,'1×',self.view.zoom,'전체 크기에 맞추기  (0)',width=74)
        button(r,'',lambda:self.view.zoom(1.25),'화면 확대 · 드래그로 이동','plus')
        self.hold=button(r,'정지',self.freeze,'화면 정지 / 실시간 복귀  (F)',width=76)
        r.addStretch()
        self.photo=button(r,'  사진 저장',self.snapshot,'PNG로 저장  (Space)','photo','#10282b',122,46)
        self.photo.setObjectName('photo')
        self.video=button(r,'  녹화 시작',self.toggle,'무음 MP4 녹화 시작 / 종료  (R)','record','#ff747c',122,46)
        self.video.setObjectName('rec')
        r.addStretch()
        button(r,'  저장 폴더',self.open_folder,'탐색기에서 저장 폴더 열기','folder',width=114)
        self.change=button(r,'변경',self.choose,'저장 위치 변경',width=60)
        self.tools=button(r,'도구',self.show_tools,'관찰 · 측정 · 촬영 도구 열기 / 접기',width=76)
        self.tools.setCheckable(True)
        self.tools.setChecked(True)
        r=row(0,12)
        self.info=QLabel()
        self.info.setTextFormat(Qt.PlainText)
        self.info.setStyleSheet("color:#aabdc9;font-size:13px;")
        r.addWidget(self.info,1)
        hint=self.hint=QLabel('회전·보정 적용  ·  화면 확대와 주석은 제외')
        hint.setStyleSheet("color:#aabdc9;font-size:13px;")
        r.addWidget(hint)
        self.reset=QTimer(self)
        self.reset.setSingleShot(True)
        self.reset.timeout.connect(self.notice)
        self.notice()
        for key,fn in [('F',self.freeze),('Ctrl+Z',self.undo),('Return',lambda:self.tool==POLY and self.complete()),('T',self.rotate),('Shift+T',lambda:self.rotate(-90)),('Space',self.snapshot),('R',self.toggle),('F11',self.full),('Esc',self.escape),('0',self.view.zoom)]:
            sc=QShortcut(QKeySequence(key),self)
            sc.setAutoRepeat(False)
            sc.activated.connect(fn)
        QShortcut(QKeySequence('Ctrl+C'),self).activated.connect(self.copy_image)
        self.devices.activated.connect(self.select)
        self.formats.activated.connect(self.start)
        self.monitor=QMediaDevices(self)
        self.monitor.videoInputsChanged.connect(self.hotplug)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        area=self.screen().availableGeometry()
        self.resize(min(1190,area.width()-32),min(850,area.height()-64))
        self.refresh()

    def rotate(self,delta=90):
        if self.clip or self.interval.isActive():return
        self.angle=(self.angle+delta)%360
        self.settings.setValue('rotation',self.angle)
        self.turn.setText(f' 회전 {self.angle}°')
        if self.raw is not None:
            w,h=self.raw.width(),self.raw.height()
            if self.flipx.isChecked()!=self.flipy.isChecked():
                self.flipx.blockSignals(True)
                self.flipy.blockSignals(True)
                self.flipx.toggle()
                self.flipy.toggle()
                self.flipx.blockSignals(False)
                self.flipy.blockSignals(False)
            self.geometry_change(lambda p:QPointF(h-p.y(),p.x()) if delta>0 else QPointF(p.y(),w-p.x()),
                                 lambda img:img.transformed(QTransform().rotate(delta)))
        self.view.zoom()

    def full(self):
        if self.isFullScreen():
            self.showMaximized() if self.was_max else self.showNormal()
        else:
            self.was_max=self.isMaximized()
            self.showFullScreen()

    def notice(self,msg=''):
        value=msg or str(self.folder)
        self.info.setToolTip(value)
        self.info.setText(self.info.fontMetrics().elidedText(value,Qt.ElideMiddle,455))
        if msg: self.reset.start(8000)

    def hotplug(self):
        if self.clip:
            self.refresh_pending=True
            if self.inputs[self.devices.currentIndex()].id() not in [d.id() for d in self.monitor.videoInputs()]:
                self.offline('카메라 연결이 끊겼습니다.')
        else:
            self.refresh()

    def refresh(self):
        if self.clip: return
        self.refresh_pending=False
        self.devices.clear()
        self.inputs=self.monitor.videoInputs()
        wanted=self.settings.value('camera','')
        for d in self.inputs:
            self.devices.addItem(d.description().strip(),bytes(d.id()).hex())
        idx=self.devices.findData(wanted)
        if idx<0:
            idx=next((i for i,d in enumerate(self.inputs) if b'vid_05e3&pid_f12a' in bytes(d.id()).lower()),-1 if wanted else 0)
        self.devices.setPlaceholderText('카메라 선택')
        self.devices.setCurrentIndex(idx if self.inputs else -1)
        self.select()

    def select(self):
        self.formats.clear()
        i=self.devices.currentIndex()
        if i>=0:
            self.key=self.devices.currentData()
            self.settings.setValue('camera',self.key)
            self.modes={}
            def rank(f):
                sz=f.resolution()
                return (f.maxFrameRate()>=25,sz.width()*sz.height(),f.maxFrameRate())
            for f in sorted(self.inputs[i].videoFormats(),key=rank,reverse=True):
                self.modes.setdefault(format_name(f),f)
            self.formats.addItems(list(self.modes) or ['기본 설정'])
            self.formats.setCurrentText(self.settings.value('mode/'+self.key,''))
        self.start()

    def release(self):
        if self.reader:
            reader,self.reader=self.reader,None
            reader.shutdown()
            reader.deleteLater()
        if self.cam:
            self.sink.videoFrameChanged.disconnect(self.frame)
            self.cam.errorOccurred.disconnect(self.camera_error)
            self.cam.stop()
            self.session.setCamera(None)
            self.session.setVideoSink(None)
            self.cam.deleteLater()
            self.sink.deleteLater()
            self.cam=self.sink=None

    def start(self,idx=None,*,fallback=False):
        self.release()
        self.stop_interval()
        if not self.file_mode:self.reset_scene()
        self.view.zoom()
        i=self.devices.currentIndex()
        if i<0:
            self.offline('현미경을 USB에 연결하거나 위에서 카메라를 선택하세요.')
            return
        self.offline('카메라 연결 중…')
        mode=self.formats.currentText()
        path=bytes(self.inputs[i].id()).decode(errors='replace').lower()
        if not fallback and 'vid_05e3&pid_f12a' in path and mode in self.modes and self.modes[mode].resolution()==QSize(640,480):
            try:
                self.reader=Reader(path,self.modes[mode].maxFrameRate(),self)
                self.settings.setValue('mode/'+self.key,mode)
                self.reader.sample.connect(self.sample)
                self.reader.failed.connect(self.reader_error)
                self.last=time.monotonic()
                self.reader.start()
                return
            except OSError:fallback=True
        if fallback:self.notice('SNAP 연결 실패 · 일반 카메라 모드로 전환합니다.')
        self.cam=QCamera(self.inputs[i],self)
        if mode in self.modes:
            self.cam.setCameraFormat(self.modes[mode])
            self.settings.setValue('mode/'+self.key,mode)
        self.sink=QVideoSink(self)
        self.session.setVideoSink(self.sink)
        self.session.setCamera(self.cam)
        self.sink.videoFrameChanged.connect(self.frame)
        self.cam.errorOccurred.connect(self.camera_error)
        self.last=time.monotonic()
        self.cam.start()

    def camera_error(self,err,msg):
        self.offline('카메라를 열 수 없습니다. 다른 카메라 앱을 닫고 Windows 카메라 권한을 확인한 뒤 다시 연결하세요.\n'+msg)

    def offline(self,msg):
        self.last=0
        self.stop_interval()
        if not self.file_mode:
            self.raw=self.view.img=self.peaking=None
            self.frozen=False
        self.view.message=msg
        self.view.update()
        if self.clip: self.stop()
        self.controls()

    @Slot(QVideoFrame)
    def frame(self,f):
        if self.sender()!=self.sink or not f.isValid(): return
        self.present(f.toImage(),f.startTime())

    @Slot()
    def reader_error(self):
        if self.sender()!=self.reader:return
        if self.clip:
            self.refresh_pending=True
            self.offline('카메라 연결이 끊겼습니다.')
        else:self.start(fallback=True)

    @Slot(int,object,QImage)
    def sample(self,kind,stamp,img):
        if not self.reader or self.sender()!=self.reader:return
        self.reader.pending-=1
        self.present(img,stamp,kind)

    def present(self,img,stamp,still=False):
        if img.isNull(): return
        if still:
            if self.save_image(self.corrected(self.orient(img)),'본체 SNAP','_snap'):
                self.snaps+=1
                self.snap_count.setText(f'본체 SNAP으로 저장한 사진   {self.snaps}장')
            return
        self.last=time.monotonic()
        self.frames+=1
        if self.frozen:return
        self.raw=self.orient(img)
        img=self.corrected(self.raw)
        if self.peak.isChecked() and self.last-self.peak_time>.12:self.update_peak()
        if self.clip and not self.stopping:
            out=QVideoFrame(img)
            out.setStreamFrameRate(self.fps)
            if stamp<0:stamp=time.monotonic_ns()//1000
            if self.origin is None:self.origin=stamp
            out.setStartTime(stamp-self.origin)
            out.setEndTime(stamp-self.origin+round(1e6/self.fps))
            self.feed.sendVideoFrame(out)
        first=self.view.img is None
        self.view.img=img
        self.view.update()
        if first:self.controls()

    def controls(self):
        live=self.view.img is not None
        busy=bool(self.clip)
        interval=self.interval.isActive()
        for widget in [self.devices,self.formats,self.retry,self.change,self.turn,self.flipx,self.flipy]:
            widget.setEnabled(not busy and not interval)
        self.hold.setEnabled(live and not busy and not interval)
        self.hold.setText('실시간' if self.frozen else '정지')
        self.interval_btn.setEnabled(live and not self.frozen)
        self.interval_btn.setText('간격 촬영 중지' if interval else '간격 촬영 시작')
        self.seconds.setEnabled(not interval)
        self.total.setEnabled(not interval)
        self.marked.setEnabled(live)
        self.hardware.setText('본체 SNAP 연결 · 화면 정지 중에도 본체 버튼은 현재 대상을 찍습니다.' if self.reader and self.last else '일반 모드 · 본체 SNAP 미연결')
        self.snap_count.setText(f'본체 SNAP으로 저장한 사진   {self.snaps}장')
        self.photo.setEnabled(live)
        self.video.setEnabled((live or busy) and not self.stopping and not self.frozen)
        self.video.setIcon(icon('stop' if busy else 'record','#ff747c'))
        self.video.setText('  녹화 종료' if busy else '  녹화 시작')
        self.status.setStyleSheet('font-weight:bold;color:'+('#ff858d' if busy else mint if live else '#aabdc9'))
        self.status.setText('●  녹화 중' if busy else ('●  실시간'+(' · SNAP' if self.reader else '')) if live else '○  연결 대기')
        if self.frozen:self.status.setText('저장 사진' if self.file_mode else 'Ⅱ  화면 정지')

    def tick(self):
        self.countdown()
        now=time.monotonic()
        if now-self.rate_time>=1.4:
            rate=(self.frames-self.rate_n)/(now-self.rate_time)
            self.rate_time,self.rate_n=now,self.frames
            self.rate.setText(f'실제 입력   {rate:.1f} fps'+('  ·  30 → 15' if self.reader and self.modes[self.formats.currentText()].maxFrameRate()==15 else ''))
        if self.saved_at and time.monotonic()-self.saved_at>=1.6:
            self.saved_at=0
            self.view.update()
        if self.last and time.monotonic()-self.last>6:
            self.offline('영상이 들어오지 않습니다. USB 연결을 확인하고 위의 다시 연결 버튼을 누르세요.')
        if self.clip and not self.stopping:
            n=self.rec.duration()//1000
            self.status.setText(f'●  {n//3600:02}:{n//60%60:02}:{n%60:02}')
            try:
                if self.fat and self.clip.exists() and self.clip.stat().st_size>=3900*1024**2:
                    self.stop()
                    self.warn('USB의 파일 크기 제한(4 GB)에 가까워 녹화를 중지했습니다. 새 녹화를 시작하세요.')
                    return
                if shutil.disk_usage(self.folder).free>128*1024**2:return
            except OSError: pass
            self.stop()
            self.warn('저장 공간이나 드라이브 연결을 확인하세요. 녹화를 중지했습니다.')

    def warn(self,msg):
        QTimer.singleShot(0,lambda:QMessageBox.warning(self,'ScopeView',str(msg)))

    def choose(self):
        path=QFileDialog.getExistingDirectory(self,'사진 및 영상 저장 위치',str(self.folder))
        if path:
            self.folder=Path(path)
            self.settings.setValue('folder',str(self.folder.relative_to(self.base)) if self.folder.is_relative_to(self.base) else path)
            self.notice()

    def open_folder(self):
        try:
            self.folder.mkdir(parents=True,exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder))):
                self.warn('폴더를 열 수 없습니다.')
        except OSError as e:self.warn(e)

    def target(self,ext):
        self.folder.mkdir(parents=True,exist_ok=True)
        return self.folder/(datetime.now().strftime('Scope_%Y%m%d_%H%M%S_%f')+ext)

    def snapshot(self):
        if not self.photo.isEnabled():return
        return self.save_image(self.view.img)

    def save_raw(self):
        if self.raw is not None:self.save_image(self.raw,'보정 전 사진','_original')

    def copy_image(self):
        if self.view.img is not None:
            QApplication.clipboard().setImage(self.view.img)
            self.notice('사진을 클립보드에 복사했습니다.')

    def save_image(self,img,label='사진',suffix=''):
        try:
            p=self.target(suffix+'.png')
            if shutil.disk_usage(self.folder).free<img.sizeInBytes()+16*1024**2:
                self.warn('저장 공간이 부족합니다.')
                return False
            if img.save(str(p),'PNG',85):
                self.notice(label+' 저장 완료   ·   '+p.name)
                self.saved_at=time.monotonic()
                self.saved_label=label
                self.view.update()
                return True
            else:self.warn('사진을 저장하지 못했습니다. 저장 위치와 여유 공간을 확인하세요.')
        except OSError as e:self.warn(e)

    def toggle(self):
        if not self.video.isEnabled():return
        if self.clip:
            self.stop()
            return
        try:
            p=self.target('.mp4')
            if shutil.disk_usage(self.folder).free<150*1024**2:
                self.warn('저장 공간이 부족합니다. 다른 폴더를 선택하세요.')
                return
        except OSError as e:
            self.warn(e)
            return
        self.clip=p
        self.fat=bytes(QStorageInfo(str(self.folder)).fileSystemType()).upper().startswith(b'FAT')
        self.failed=False
        self.origin=None
        self.fps=(self.modes[self.formats.currentText()] if self.reader else self.cam.cameraFormat()).maxFrameRate()
        if self.fps<=0:self.fps=30
        self.rec.setVideoResolution(self.view.img.size())
        self.rec.setVideoFrameRate(self.fps)
        self.rec.setOutputLocation(QUrl.fromLocalFile(str(p)))
        self.controls()
        self.rec.record()

    def stop(self):
        if self.stopping:return
        self.stopping=True
        self.video.setEnabled(False)
        self.status.setText('저장 중…')
        self.rec.stop()

    def record_error(self,err,msg):
        self.failed=True
        self.quitting=False
        self.notice('녹화 오류')
        self.warn('영상을 정상적으로 저장하지 못했습니다.\n'+msg)
        if self.clip:
            if self.rec.recorderState()==QMediaRecorder.StoppedState:self.finish()
            else:self.stop()

    def record_state(self,state):
        if state==QMediaRecorder.StoppedState and self.clip:
            self.finish()

    def finish(self):
        p=self.clip
        self.clip=None
        self.stopping=False
        if not self.failed:
            try: ok=p.stat().st_size>0 and self.rec.duration()>0
            except OSError:ok=False
            if ok:self.notice('영상 저장 완료   ·   '+p.name)
            else:
                self.quitting=False
                self.warn('저장된 영상을 확인할 수 없습니다. 녹화 시간과 저장 폴더를 확인하세요.')
        self.controls()
        if self.quitting:QTimer.singleShot(0,self.close)
        elif self.refresh_pending:QTimer.singleShot(0,self.refresh)

    def closeEvent(self,e):
        self.stop_interval()
        if self.clip:
            e.ignore()
            self.quitting=True
            self.stop()
        else:
            self.timer.stop()
            self.release()
            e.accept()

if __name__=='__main__':
    app=QApplication(sys.argv)
    app.setStyle('Fusion')
    test=Path(sys.argv[2]).resolve() if len(sys.argv)==3 and sys.argv[1]=='--test' else None
    w=Window(None if getattr(sys,'frozen',False) else test)
    w.show()
    if test:
        test.mkdir(parents=True,exist_ok=True)
        errors=[]
        w.warn=lambda m:errors.append(str(m))
        QTimer.singleShot(1300,w.turn.click)
        QTimer.singleShot(1600,w.video.click)
        QTimer.singleShot(2100,w.rotate)
        QTimer.singleShot(2300,lambda:w.view.zoom(2))
        QTimer.singleShot(2600,w.photo.click)
        QTimer.singleShot(3000,w.view.zoom)
        QTimer.singleShot(3300,lambda:w.grab().save(str(test/'ui.png')))
        QTimer.singleShot(4600,w.video.click)
        QTimer.singleShot(5400,w.retry.click)
        QTimer.singleShot(6900,lambda:w.rotate(-90))
        QTimer.singleShot(7300,w.video.click)
        QTimer.singleShot(9300,w.close)
        QTimer.singleShot(12500,app.quit)
    result=app.exec()
    if test:
        (test/'result.txt').write_text(f'{w.frames} frames, errors={errors}, pending={w.clip}, {w.hardware.text()}',encoding='utf-8')
    sys.exit(result)

