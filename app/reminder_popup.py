'''提醒弹窗：右下角弹出，展示「该X啦」，到期自动关闭或直接点击完成。

支持多个提醒同时到期时合并展示：可逐条点击「完成」，也可一次「全部完成」。
鼠标移入弹窗时暂停自动关闭倒计时，方便点击按钮。
'''

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

_BTN_PRIMARY = (
    'QPushButton { background:#007aff; color:#ffffff; border:none; border-radius:10px; '
    'padding:9px 14px; font-size:13px; font-weight:600; } '
    'QPushButton:hover { background:#0063d1; } '
    'QPushButton:pressed { background:#0063d1; }'
)
_BTN_GHOST = (
    'QPushButton { background:#f2f2f7; color:#007aff; border:none; border-radius:10px; '
    'padding:8px 14px; font-size:13px; font-weight:600; } '
    'QPushButton:hover { background:#e9e9ee; } '
    'QPushButton:pressed { background:#e3e3e8; }'
)


class ReminderPopup(QFrame):
    closed_auto = Signal()
    completed = Signal(str)
    completed_all = Signal(list)

    def __init__(self, items, duration_sec=3, parent=None):
        '''items: [(reminder_id, label), ...]，支持单个或多个。

        duration_sec: 弹窗存在时长（秒），到期后自动关闭。
        '''
        super().__init__(parent)
        self.setWindowFlags(Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(340)
        self._rids = [rid for rid, _ in items]
        self._remaining_ms = max(1, int(duration_sec)) * 1000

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
        lay.setContentsMargins(24, 22, 24, 22)
        lay.setSpacing(12)

        icon_lbl = QLabel('⏰')
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet('font-size:32px; background:transparent;')
        lay.addWidget(icon_lbl)

        if len(items) == 1:
            title_txt = f'该{items[0][1]}啦'
        else:
            title_txt = '该休息啦'
        title_lbl = QLabel(title_txt)
        title_lbl.setStyleSheet('font-size:20px; font-weight:700; color:#1c1c1e; background:transparent;')
        title_lbl.setAlignment(Qt.AlignCenter)
        lay.addWidget(title_lbl)

        if len(items) > 1:
            names = '、'.join(label for _, label in items)
            names_lbl = QLabel(f'记得：{names}')
            names_lbl.setWordWrap(True)
            names_lbl.setAlignment(Qt.AlignCenter)
            names_lbl.setStyleSheet('font-size:14px; color:#3c3c43; background:transparent;')
            lay.addWidget(names_lbl)

        btn_col = QVBoxLayout()
        btn_col.setSpacing(8)
        for rid, label in items:
            text = '✓ 已完成' if len(items) == 1 else f'✓ 完成：{label}'
            btn = QPushButton(text)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(_BTN_PRIMARY)
            btn.clicked.connect(lambda checked=False, x=rid: self._complete_one(x))
            btn_col.addWidget(btn)

        if len(items) > 1:
            all_btn = QPushButton('✓ 全部完成')
            all_btn.setCursor(Qt.PointingHandCursor)
            all_btn.setStyleSheet(_BTN_GHOST)
            all_btn.clicked.connect(self._complete_all)
            btn_col.addWidget(all_btn)
        lay.addLayout(btn_col)

        sub = QLabel('点击按钮即可完成；鼠标移入时不会自动关闭')
        sub.setAlignment(Qt.AlignCenter)
        sub.setWordWrap(True)
        sub.setStyleSheet('font-size:12px; color:#8e8e93; background:transparent;')
        lay.addWidget(sub)
        outer.addWidget(card)

        self._auto_close = QTimer(self)
        self._auto_close.setSingleShot(True)
        self._auto_close.timeout.connect(self._close_auto)
        self._auto_close.start(self._remaining_ms)

    def _complete_one(self, rid: str):
        """点击某条提醒的完成按钮：停止自动关闭并通知应用完成该提醒。"""
        self._auto_close.stop()
        self.completed.emit(rid)

    def _complete_all(self):
        """点击「全部完成」：一次性完成本弹窗内所有到期提醒。"""
        self._auto_close.stop()
        self.completed_all.emit(list(self._rids))

    def _close_auto(self):
        self.closed_auto.emit()
        self.close()

    def close_now(self):
        """立即关闭并停止自动关闭计时器（暂停/完成/退出时使用）。"""
        self._auto_close.stop()
        self.close()

    def enterEvent(self, event):
        """鼠标移入时暂停自动关闭倒计时，避免来不及点击按钮。"""
        if self._auto_close.isActive():
            self._remaining_ms = max(1, self._auto_close.remainingTime())
            self._auto_close.stop()
        super().enterEvent(event)

    def leaveEvent(self, event):
        """鼠标移出后恢复剩余的自动关闭时间。"""
        if self._remaining_ms > 0 and self.isVisible() and not self._auto_close.isActive():
            self._auto_close.start(self._remaining_ms)
        super().leaveEvent(event)

    def show_at_corner(self):
        from PySide6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.adjustSize()
        self.move(geo.right() - self.width() - 20, geo.bottom() - self.height() - 20)
        self.show()
        self.raise_()
        self.activateWindow()