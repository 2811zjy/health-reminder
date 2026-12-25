'''提醒弹窗：右下角弹出，展示「该X啦」，3 秒后自动关闭。

支持多个提醒同时到期时合并展示：列出所有到期提醒名。
无按钮，纯展示 + 自动关闭；用户需到提醒界面点「已完成」完成提醒。
'''

from PySide6.QtCore import (Qt, Signal, QTimer)
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QWidget, QLabel, QVBoxLayout, QFrame, QGraphicsDropShadowEffect)

class ReminderPopup(QFrame):
    closed_auto = Signal()
    def __init__(self, items, duration_sec=3, parent=None):
        '''items: [(reminder_id, label), ...]，支持单个或多个。

        duration_sec: 弹窗存在时长（秒），到期后自动关闭。
        '''

        super().__init__(parent)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(340)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QFrame()
        card.setObjectName('card')
        card.setStyleSheet('#card { background:#ffffff; border:1px solid #e3e3e8; border-radius:20px; }')
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 40))
        card.setGraphicsEffect(shadow)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(26, 26, 26, 26)
        lay.setSpacing(14)
        icon_lbl = QLabel('⏰')
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet('font-size:34px;')
        lay.addWidget(icon_lbl)
        if len(items) == 1:
            title_txt = f'该{items[0][1]}啦'
        else:
            title_txt = '该休息啦'
        title_lbl = QLabel(title_txt)
        title_lbl.setStyleSheet('font-size:20px; font-weight:700; color:#1c1c1e;')
        title_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(title_lbl)
        if len(items) > 1:
            names = '、'.join((label for _, label in items))
            names_lbl = QLabel(f'记得：{names}')
            names_lbl.setWordWrap(True)
            names_lbl.setAlignment(Qt.AlignCenter)
            names_lbl.setStyleSheet('font-size:14px; color:#3c3c43;')
            lay.addWidget(names_lbl)
        sub = QLabel('请到提醒界面点击「已完成」')
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet('font-size:12px; color:#8e8e93;')
        lay.addWidget(sub)
        outer.addWidget(card)
        self._auto_close = QTimer(self)
        self._auto_close.setSingleShot(True)
        self._auto_close.timeout.connect(self._close_auto)
        self._auto_close.start(int(duration_sec) * 1000)

    def _close_auto(self):
        self.closed_auto.emit()
        self.close()

    def close_now(self):
        """立即关闭并停止自动关闭计时器（暂停/完成/退出时使用）。"""
        self._auto_close.stop()
        self.close()

    def show_at_corner(self):
        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.adjustSize()
        self.move(geo.right() - self.width() - 20, geo.bottom() - self.height() - 20)
        self.show()
        self.raise_()
        self.activateWindow()


