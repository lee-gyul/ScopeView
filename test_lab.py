from scope import *
from measure import *
import optics, tempfile
import numpy as np
from PySide6.QtTest import QTest
from lab import QInputDialog
app=QApplication([])
app.setStyle('Fusion')
dest=Path(tempfile.mkdtemp(prefix='lab-',dir='.')).resolve()
print(dest,flush=True)
w=Window(dest)
errors=[]
w.warn=errors.append
w.show()
def wait(sec):
    end=time.monotonic()+sec
    while time.monotonic()<end:
        app.processEvents()
        time.sleep(.003)
def points(kind,*coords):
    w.set_tool(kind)
    for xy in coords:w.point(QPointF(*xy),1)
try:
    wait(2)
    assert w.reader and w.frames>10 and not w.snaps
    w.peak.click()
    w.grid.click()
    w.cross.click()
    w.flipx.click()
    w.gains=np.array([1,1,1.05])
    for s in w.sliders:s.setValue(10)
    w.mono.click()
    w.negative.click()
    count=w.frames
    wait(1)
    print("filtered fps",w.frames-count,w.score.text())
    assert w.frames-count>=20 and w.peaking is not None
    w.reset_adjust()
    w.peak.click()
    w.set_reference()
    assert w.compare.isChecked()
    w.freeze()
    ref=w.view.img.copy()
    wait(.3)
    assert w.view.img==ref
    w.tabs.setCurrentIndex(1)
    QInputDialog.getDouble=lambda *a:(1,True)
    points(CAL,(100,100),(200,100))
    assert w.m.mm==.01
    points(LENGTH,(100,100),(200,100))
    points(ANGLE,(300,100),(400,100),(400,170))
    points(BOX,(100,250),(200,300))
    points(CIRCLE,(250,250),(350,250))
    points(POLY,(410,320),(510,320),(510,420))
    w.complete()
    points(COUNT,(100,370),(140,370))
    QInputDialog.getText=lambda *a:('시험',True)
    points(NOTE,(330,374))
    points(ARROW,(40,60),(90,85))
    def rows():return [s for _,_,s in w.m.rows()]
    before=rows()
    print(before)
    assert before[:3]==['1 mm','90.0°','0.5 mm²'] and before[4:7]==['0.5 mm²','1','2']
    w.unit.setCurrentIndex(1)
    assert rows()[0]=='1000 µm'
    w.unit.setCurrentIndex(0)
    w.view.zoom(2)
    w.rotate()
    assert before==rows()
    w.rotate(-90)
    assert ref==w.view.img and rows()==before
    w.export_marks()
    w.export()
    w.grab().save(str(dest/'ui.png'))
    points(ROI,(10,10),(60,50))
    assert QImage(str(next(w.folder.glob('*_crop.png')))).size()==QSize(50,40)
    w.clear_marks()
    w.freeze()
    w.seconds.setValue(1)
    w.total.setValue(2)
    w.toggle_interval()
    wait(2.3)
    assert len(list(w.folder.glob('*_auto.png')))==2 and not w.interval.isActive()
    for stack in (True,False):
        merged=optics.merge([ref,ref],stack)
        assert np.array_equal(optics.rgb(ref),optics.rgb(merged))
    w.tabs.setCurrentIndex(2)
    w.grab().save(str(dest/'shot.png'))
    for i,fps in [(1,15),(2,5),(0,30)]:
        w.formats.setCurrentIndex(i)
        w.start()
        wait(1.75)
        n=w.frames
        wait(1)
        print(w.formats.currentText(),w.frames-n,w.reader is not None)
        assert w.reader and abs(w.frames-n-fps)<=3 and not w.snaps
    assert not errors,errors
    print('PASS')
finally:
    w.close()
    wait(.2)
