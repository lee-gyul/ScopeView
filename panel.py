from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget,QTabWidget,QScrollArea,QVBoxLayout,QHBoxLayout,
    QPushButton,QCheckBox,QComboBox,QLabel,QSlider,QSpinBox,QListWidget)
from measure import *

style="""
QTabWidget::pane {border:0; background:#19232d;}
QTabBar::tab {background:#222f3a;color:#b5c6d4;padding:10px 0;width:90px;}
QTabBar::tab:selected {background:#204041;color:#86ead9;border-bottom:2px solid #71e0ce;}
QScrollArea, QWidget#page {background:#19232d;border:0;}
QCheckBox {spacing:6px;}
QCheckBox::indicator {width:14px;height:14px;border-radius:4px;border:1px solid #688495;background:#15202b;}
QCheckBox::indicator:checked {background:#71e0ce;border:2px solid #4e988e;}
QCheckBox::indicator:disabled {background:#293844;border-color:#40505c;}
QCheckBox:disabled {color:#778993;}
QPushButton:checked {background:#204546;border:1px solid #56bdab;color:#87ecd8;}
QSlider::groove:horizontal {height:4px;background:#425568;border-radius:2px;}
QSlider::handle:horizontal {width:12px;margin:-5px 0;border-radius:6px;background:#71e0ce;}
QListWidget,QLineEdit {background:#111b24;color:#edf6ff;border:1px solid #435365;padding:3px;}
QSpinBox,QDoubleSpinBox {background:#e1edf3;color:#122430;}
QSpinBox QLineEdit,QDoubleSpinBox QLineEdit {color:#122430;background:#e1edf3;}
QInputDialog {background:#19232d;}
QInputDialog QPushButton {min-height:32px; min-width:68px;}
QScrollBar:vertical {width:10px;background:#17212b;}
QScrollBar::handle:vertical {background:#486172;min-height:24px;border-radius:4px;}
QScrollBar::sub-line:vertical,QScrollBar::add-line:vertical {height:0;}
"""
def build(w):
    tabs=w.tabs=QTabWidget()
    tabs.setFixedWidth(290)
    tabs.setFocusPolicy(Qt.NoFocus)
    def page(title):
        sc=QScrollArea()
        sc.setWidgetResizable(True)
        body=QWidget()
        body.setObjectName('page')
        v=QVBoxLayout(body)
        v.setContentsMargins(14,6,14,16)
        v.setSpacing(8)
        sc.setWidget(body)
        tabs.addTab(sc,title)
        return v
    def row():
        h=QHBoxLayout()
        h.setSpacing(6)
        v.addLayout(h)
        return h
    def label(s,title=False):
        t=QLabel(s)
        t.setWordWrap(True)
        t.setStyleSheet('color:#71e0ce;font-weight:bold;padding-top:8px;' if title else 'color:#b4c8d4;font-size:13px;')
        v.addWidget(t)
        return t
    def add(box,r=None):
        box.setFocusPolicy(Qt.NoFocus)
        (v if r is None else r).addWidget(box)
        return box
    def btn(text,func,r=None):
        b=add(QPushButton(text),r)
        b.setMinimumHeight(32)
        b.clicked.connect(lambda:func())
        return b
    def check(text,fn,r=None):
        b=add(QCheckBox(text),r)
        b.toggled.connect(lambda _:fn())
        return b
    def slider(title,lo,hi,n,func):
        h=row()
        t=add(QLabel(title),h)
        t.setFixedWidth(59)
        s=add(QSlider(Qt.Horizontal),h)
        s.setRange(lo,hi)
        s.setValue(n)
        l=add(QLabel(str(n)),h)
        l.setFixedWidth(35)
        l.setAlignment(Qt.AlignRight|Qt.AlignVCenter)
        s.valueChanged.connect(lambda i:(l.setText(str(i)),func()))
        return s
    v=page('관찰')
    label('화면 가이드',True)
    h=row()
    w.grid=check('격자',w.view.update,h)
    w.cross=check('중앙 십자선',w.view.update,h)
    w.peak=check('초점 보조 · 선명한 윤곽 표시',w.update_peak)
    w.score=label('같은 대상을 보면서 초점 수치가 높은 지점을 찾으세요.')
    label('영상 보정  ·  사진과 영상에 적용',True)
    h=row()
    w.flipx=check('좌우 반전',lambda:w.mirror(True),h)
    w.flipy=check('상하 반전',lambda:w.mirror(False),h)
    h=row()
    w.mono=check('흑백',w.redraw,h)
    w.negative=check('색 반전',w.redraw,h)
    w.sliders=[slider(n,l,h,0,w.redraw) for n,l,h in [('밝기',-100,100),('대비',-80,100),('채도',-100,100),('선명도',0,100)]]
    h=row()
    btn('흰색 지정',lambda:w.set_tool(WHITE),h)
    btn('보정 초기화',w.reset_adjust,h)
    label('기준 사진과 비교',True)
    h=row()
    btn('현재 화면',w.set_reference,h)
    btn('사진 열기',w.open_reference,h)
    w.divider=slider('분할 %',0,100,50,w.view.update)
    w.compare=check('왼쪽에 기준 사진 표시',w.compare_changed)
    w.compare.setEnabled(False)
    label('가이드와 비교 화면은 저장되지 않습니다.')
    v.addStretch()

    v=page('측정')
    label('눈금과 단위',True)
    w.cal_label=label('미보정 · 픽셀 단위')
    h=row()
    btn('눈금 보정',lambda:w.set_tool(CAL),h)
    w.unit=add(QComboBox(),h)
    w.unit.addItems(['mm','µm'])
    w.unit.setMinimumHeight(32)
    w.unit.currentIndexChanged.connect(w.mark_update)
    h=row()
    btn('이전 값 적용',w.recall,h)
    btn('보정 해제',lambda:w.calibrate(None),h)
    label('본체 배율·거리를 바꾸면 다시 보정하세요. 보정값은 모든 측정선에 적용됩니다.')
    w.bar=check('축척 막대 표시',w.view.update)
    w.bar.setChecked(True)
    label('측정과 주석',True)
    w.tool_box=add(QComboBox())
    w.tool_box.addItems(names[:WHITE])
    w.tool_box.setMinimumHeight(34)
    w.tool_box.activated.connect(w.set_tool)
    w.tip=label(tips[0])
    w.results=add(QListWidget())
    w.results.setFixedHeight(104)
    h=row()
    btn('되돌리기',w.undo,h)
    btn('선택 삭제',w.remove_item,h)
    h=row()
    btn('전체 지우기',w.clear_marks,h)
    btn('CSV 저장',w.export,h)
    w.marked=btn('측정·주석 포함 PNG 저장',w.export_marks)
    label('우클릭은 도구 해제, 휠 버튼 드래그는 이동입니다. 다시 연결하거나 사진을 열기 전에 측정 결과를 저장하세요.')
    v.addStretch()

    v=page('촬영')
    label('카메라',True)
    w.hardware=label('')
    w.rate=label('')
    w.snap_count=label('')
    label('간격 촬영',True)
    h=row()
    def number(suffix,default,maxval):
        b=QSpinBox()
        h.addWidget(b)
        b.setRange(1,maxval)
        b.setValue(default)
        b.setSuffix(suffix)
        b.setMinimumHeight(33)
        b.setFocusPolicy(Qt.ClickFocus)
        return b
    w.seconds=number(' 초',5,86400)
    w.total=number(' 장',12,9999)
    w.interval_btn=btn('간격 촬영 시작',w.toggle_interval)
    w.progress=label('설정한 간격 후 첫 장을 찍습니다. 1장으로 설정하면 예약 촬영이 됩니다.')
    label('사진 도구',True)
    btn('현재 사진 복사  ·  Ctrl+C',w.copy_image)
    btn('색 보정 전 PNG 저장',w.save_raw)
    btn('사각 영역만 PNG 저장',lambda:w.set_tool(ROI))
    btn('저장한 사진 열어 측정',w.open_image)
    btn('초점 합성',lambda:w.stack(True))
    btn('여러 장 평균으로 노이즈 줄이기',lambda:w.stack(False))
    label('같은 구도로 찍은 사진 2~20장을 선택하세요. 초점 합성은 초점이 서로 다른 사진을 사용합니다. 자동 정렬은 하지 않습니다.')
    label('단축키',True)
    label('Space  사진     R  녹화     F  정지\nT / Shift+T  회전     F11  전체 화면\n0  화면 맞춤     Ctrl+Z  측정 취소')
    v.addStretch()
    tabs.currentChanged.connect(lambda _:w.set_tool(MOVE))
    return tabs
