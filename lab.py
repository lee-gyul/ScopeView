import csv, math,time,shutil
from pathlib import Path
from PySide6.QtCore import Qt,QRectF,QPointF,QTimer
from PySide6.QtGui import QImage,QPainter,QTransform,QPen,QColor,QImageReader
from PySide6.QtWidgets import QFileDialog,QInputDialog,QMessageBox
import optics
from measure import *

photos='사진 (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)'
def read_photo(path):
    reader=QImageReader(path)
    reader.setAutoTransform(True)
    s=reader.size()
    if s.width()*s.height()>16000000:raise ValueError('1600만 픽셀 이하의 사진을 선택하세요.')
    img=reader.read()
    if img.isNull():raise ValueError('사진을 열 수 없습니다.')
    return img

class Lab:
    def init_lab(self):
        self.m=Marks()
        self.tool=MOVE
        self.frozen=self.file_mode=False
        self.raw=self.reference=self.gains=self.peaking=None
        self.peak_time=0
        self.interval=QTimer(self)
        self.interval.setTimerType(Qt.PreciseTimer)
        self.interval.timeout.connect(self.interval_shot)

    def orient(self,img):
        if self.angle:img=img.transformed(QTransform().rotate(self.angle))
        if self.flipx.isChecked():img=img.flipped(Qt.Horizontal)
        if self.flipy.isChecked():img=img.flipped(Qt.Vertical)
        return img

    def corrected(self,img):
        return optics.correct(img,[s.value() for s in self.sliders],self.gains,self.mono.isChecked(),self.negative.isChecked())

    def redraw(self):
        if self.raw is not None:self.view.img=self.corrected(self.raw)
        self.view.update()

    def reset_adjust(self):
        self.gains=None
        for s in self.sliders:s.setValue(0)
        self.negative.setChecked(False)
        self.mono.setChecked(False)
        self.redraw()

    def update_peak(self):
        self.peaking=None
        self.peak_time=time.monotonic()
        if self.peak.isChecked() and self.raw is not None:
            score,self.peaking=optics.focus(self.raw)
            self.score.setText(f'초점 {score:.1f}   ·   같은 구도에서 비교하세요.')
        else:self.score.setText('같은 대상을 보면서 초점 수치가 높은 지점을 찾으세요.')
        self.view.update()

    def geometry_change(self,fn,transform):
        if self.raw is None:return
        self.m.transform(fn)
        self.raw=transform(self.raw)
        if self.reference is not None:self.reference=transform(self.reference)
        self.redraw()
        self.update_peak()
        self.mark_update()

    def mirror(self,h):
        if self.raw is None:return
        w,t=self.raw.width(),self.raw.height()
        self.geometry_change(lambda p:QPointF(w-p.x(),p.y()) if h else QPointF(p.x(),t-p.y()),
                             lambda img:img.flipped(Qt.Horizontal if h else Qt.Vertical))

    def set_reference(self,img=None):
        if self.raw is None:return
        img=img if img is not None else self.view.img
        if img.size()!=self.raw.size():
            self.warn('비교 사진은 현재 영상과 크기와 방향이 같아야 합니다.')
            return
        self.reference=img.copy()
        self.compare.setEnabled(True)
        self.compare.setChecked(True)
        self.view.update()

    def open_reference(self):
        name,_=QFileDialog.getOpenFileName(self,'비교할 사진',str(self.folder),photos)
        if name:
            try:self.set_reference(read_photo(name))
            except ValueError as e:self.warn(e)

    def compare_changed(self):
        if self.compare.isChecked():self.set_tool(MOVE)
        self.view.update()

    def reset_scene(self):
        self.compare.setChecked(False)
        self.compare.setEnabled(False)
        self.reference=None
        self.m=Marks()
        self.set_tool(MOVE)
        self.mark_update()
        self.view.zoom()

    def freeze(self):
        if not self.hold.isEnabled():return
        if self.file_mode:
            self.file_mode=self.frozen=False
            self.raw=self.view.img=None
            self.reset_scene()
            self.update_peak()
            self.controls()
            return
        self.frozen=not self.frozen
        self.controls()

    def open_image(self):
        if self.clip or self.interval.isActive():
            self.warn('촬영을 마친 뒤 사진을 여세요.')
            return
        name,_=QFileDialog.getOpenFileName(self,'측정할 사진',str(self.folder),photos)
        if not name:return
        try:img=read_photo(name)
        except ValueError as e:self.warn(e);return
        self.frozen=self.file_mode=True
        self.reset_scene()
        self.reset_adjust()
        self.raw=self.view.img=img
        self.update_peak()
        self.controls()
        self.tabs.setCurrentIndex(1)
        self.notice(Path(name).name)

    def stack(self,focus):
        if self.clip or self.interval.isActive():
            self.warn('촬영을 마친 뒤 사진을 합성하세요.')
            return
        files,_=QFileDialog.getOpenFileNames(self,'같은 구도의 사진 선택',str(self.folder),photos)
        if not files:return
        if not 2<=len(files)<=20:self.warn('사진 2~20장을 선택하세요.');return
        def images():
            for f in files:
                img=read_photo(f)
                if img.width()*img.height()>4200000:raise ValueError('합성은 한 장당 420만 픽셀까지 지원합니다.')
                yield img
        try:
            img=optics.merge(images(),focus)
            self.save_image(img,'초점 합성' if focus else '평균 합성','_focus' if focus else '_avg')
        except Exception as e:self.warn(e)

    def set_tool(self,n):
        self.tool=n
        self.m.draft.clear()
        self.m.cursor=None
        self.tool_box.setCurrentIndex(n if n<WHITE else MOVE)
        self.tip.setText(tips[n])
        if n:self.compare.setChecked(False)
        self.view.zoom(1)
        self.hint.setText(tips[n] if n else '회전·보정 적용  ·  화면 확대와 주석은 제외')

    def escape(self):
        if self.tool:self.set_tool(MOVE)
        elif self.isFullScreen():self.full()
        elif self.frozen:self.freeze()
        else:self.show_tools(False)

    def show_tools(self,visible=None):
        if visible is None:visible=self.tabs.isHidden()
        self.tabs.setVisible(visible)
        self.tools.setChecked(visible)
        if not visible:self.set_tool(MOVE)

    def point(self,pt,u):
        n=self.tool
        if n==WHITE:
            try:self.gains=optics.balance(self.raw,min(int(pt.x()),self.raw.width()-1),min(int(pt.y()),self.raw.height()-1))
            except ValueError as e:self.warn(e);return
            self.redraw()
            self.set_tool(MOVE)
            return
        pts=self.m.draft
        if n==POLY and len(pts)>=3 and dist(pt,pts[0])<9*u:
            self.complete()
            return
        if pts and dist(pt,pts[-1])<0.01:return
        pts.append(pt)
        self.m.cursor=None
        self.view.update()
        if n!=POLY and len(pts)==(3 if n==ANGLE else 1 if n in (COUNT,NOTE) else 2):self.complete()

    def complete(self):
        n=self.tool
        pts=self.m.draft[:]
        if not pts or (n==POLY and len(pts)<3):return
        self.m.draft.clear()
        self.view.update()
        if n==CAL:
            d=dist(*pts)
            if d<5:self.warn('눈금 사이를 더 넓게 지정하세요.');return
            unit=self.unit.currentText()
            v,ok=QInputDialog.getDouble(self,'눈금 보정',f'두 점 사이의 실제 거리 ({unit})',1,.000001,1e6,6)
            if ok and self.raw is not None:
                self.calibrate(v/d/(1000 if unit=='µm' else 1))
                self.settings.setValue(self.cal_key(),self.m.mm)
                self.set_tool(LENGTH)
            return
        if n==ROI:
            rect=QRectF(*pts).normalized().toAlignedRect().intersected(self.view.img.rect())
            if not rect.isEmpty():self.save_image(self.view.img.copy(rect),'영역','_crop')
            self.set_tool(MOVE)
            return
        text=''
        if n==NOTE:
            text,ok=QInputDialog.getText(self,'메모','사진에 표시할 글')
            if not ok or not text.strip():return
        self.m.items.append((n,pts,text))
        self.mark_update()

    def cal_key(self):
        w,h=sorted((self.raw.width(),self.raw.height()))
        return f"scale/{'file' if self.file_mode else self.key}/{w}x{h}"

    def calibrate(self,mm):
        self.m.mm=mm
        self.mark_update()

    def recall(self):
        if self.raw is None:return
        val=self.settings.value(self.cal_key(),0,type=float)
        if not (0<val<1e7):self.warn('이 영상 크기에 저장된 보정값이 없습니다.');return
        if QMessageBox.question(self,'보정값 적용',f'1 px = {val:.5g} mm\n이전과 본체 배율·거리가 같습니까?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:self.calibrate(val)

    def mark_update(self):
        self.m.micro=self.unit.currentIndex()==1
        k,unit=self.m.factor()
        self.cal_label.setText(f'1 px ≈ {k:.5g} {unit}' if self.m.mm else '미보정 · 픽셀 단위')
        self.bar.setEnabled(bool(self.m.mm))
        self.results.clear()
        for n,pts,s in self.m.rows():self.results.addItem(names[n]+'   '+s)
        self.results.scrollToBottom()
        self.view.update()

    def undo(self):
        if self.m.draft:self.m.draft.pop()
        elif self.m.items:self.m.items.pop()
        self.mark_update()

    def remove_item(self):
        i=self.results.currentRow()
        if i>=0:self.m.items.pop(i)
        self.mark_update()

    def clear_marks(self):
        self.m.draft.clear()
        self.m.items.clear()
        self.mark_update()

    def export(self):
        if not self.m.items:self.warn('먼저 측정하거나 주석을 추가하세요.');return
        try:
            path=self.target('_measure.csv')
            with path.open('x',encoding='utf-8-sig',newline='') as f:
                out=csv.writer(f)
                out.writerow(['종류','결과','mm/px','좌표 (x y, px)'])
                for n,pts,s in self.m.rows():
                    if n==NOTE:s="'"+s
                    out.writerow([names[n],s,self.m.mm,' | '.join(f'{p.x():.2f} {p.y():.2f}' for p in pts)])
            self.notice('측정 저장 완료  ·  '+path.name)
        except OSError as e:self.warn(e)

    def export_marks(self):
        if self.view.img is None:return
        img=self.view.img.convertToFormat(QImage.Format_RGB32)
        p=QPainter(img)
        self.m.draw(p,QRectF(img.rect()),max(1,max(img.width(),img.height())/1000),self.bar.isChecked())
        p.end()
        self.save_image(img,'주석 사진','_mark')

    def toggle_interval(self):
        if self.interval.isActive():self.stop_interval();return
        if self.frozen or self.view.img is None:return
        self.done=0
        self.interval.start(self.seconds.value()*1000)
        self.controls()
        self.countdown()

    def countdown(self):
        if self.interval.isActive():
            self.progress.setText(f'{self.done} / {self.total.value()}장  ·  다음 촬영까지 {math.ceil(self.interval.remainingTime()/1000)}초')

    def interval_shot(self):
        if self.view.img is None or time.monotonic()-self.last>1.5 or not self.save_image(self.view.img,'간격 촬영','_auto'):
            self.stop_interval()
            self.notice('간격 촬영 중단 · 영상과 저장 공간을 확인하세요.')
            return
        self.done+=1
        if self.done>=self.total.value():self.stop_interval()
        else:self.countdown()

    def stop_interval(self):
        if not self.interval.isActive():return
        self.interval.stop()
        self.progress.setText(f'간격 촬영 종료  ·  {self.done}장 저장')
        self.controls()
