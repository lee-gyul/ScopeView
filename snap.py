"""DirectShow capture + still pin for the 640 x 480 Genesys microscope."""
import subprocess, struct
from pathlib import Path
from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QImage

class Reader(QThread):
    sample=Signal(int,object,QImage)
    failed=Signal()
    def __init__(self,path,fps,parent):
        super().__init__(parent)
        self.pending=0
        self.proc=subprocess.Popen([str(Path(__file__).with_name('SnapCam.exe')),
            path.split('#{')[0]+'#',str(round(fps))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    def run(self):
        first=None
        previous=-1000000
        stream=self.proc.stdout
        try:
            while True:
                header=stream.read(9)
                if len(header)!=9:break
                kind,stamp=struct.unpack('<Bq',header)
                payload=stream.read(921600)
                if len(payload)!=921600 or kind not in (0,1):break
                if self.isInterruptionRequested():continue
                if not kind:
                    if first is None:first=stamp
                    if self.pending>=4:continue
                else:
                    # Driver sends a priming still on graph start. Ignore switch bounce.
                    if first is None or stamp-first<250000 or stamp-previous<180000:continue
                    previous=stamp
                image=QImage(payload,640,480,1920,QImage.Format_BGR888).flipped(Qt.Vertical)
                self.pending+=1
                self.sample.emit(kind,stamp,image)
        finally:
            stream.close()
            if not self.isInterruptionRequested():self.failed.emit()
    def shutdown(self):
        self.requestInterruption()
        self.proc.stdin.close()
        try:self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait()
        self.wait()
