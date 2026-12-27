"""主窗口：提醒 / 健康小提示 / 深呼吸 / 设置。"""

import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import health_tips, storage
from .config import APP_NAME, APP_VERSION

C_BG = '#f2f2f7'
C_CARD = '#ffffff'
C_BORDER = '#e3e3e8'
C_PRIMARY = '#007aff'
C_PRIMARY_DARK = '#0063d1'
C_BLUE = '#007aff'
C_TEXT = '#1c1c1e'
C_SUB = '#8e8e93'
C_FILL = '#f2f2f7'
C_DANGER = '#ff3b30'


def _btn(text, bg=C_PRIMARY, fg='#ffffff', radius=10):
    """iOS 风格胶囊按钮（实心）。"""
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet(
        f'QPushButton {{ background:{bg}; color:{fg}; border:none; border-radius:{radius}px; '
        f'padding:8px 16px; font-size:13px; font-weight:600; }} '
        f'QPushButton:hover {{ background:{C_PRIMARY_DARK if bg == C_PRIMARY else bg}; }} '
        f'QPushButton:pressed {{ background:{C_PRIMARY_DARK if bg == C_PRIMARY else bg}; }}'
    )
    return b


def _btn_ghost(text, fg=C_PRIMARY):
    """iOS 风格浅底按钮。"""
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet(
        f'QPushButton {{ background:{C_FILL}; color:{fg}; border:none; border-radius:10px; '
        f'padding:8px 16px; font-size:13px; font-weight:600; }} '
        f'QPushButton:hover {{ background:#e9e9ee; }} '
        f'QPushButton:pressed {{ background:#e3e3e8; }}'
    )
    return b


def _btn_small(text, bg=C_PRIMARY, fg='#ffffff'):
    """提醒卡片里的紧凑实心按钮。"""
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet(
        f'QPushButton {{ background:{bg}; color:{fg}; border:none; border-radius:8px; '
        f'padding:6px 12px; font-size:12px; font-weight:600; }} '
        f'QPushButton:hover {{ background:{C_PRIMARY_DARK if bg == C_PRIMARY else bg}; }} '
        f'QPushButton:pressed {{ background:{C_PRIMARY_DARK if bg == C_PRIMARY else bg}; }}'
    )
    return b


def _btn_ghost_small(text, fg=C_PRIMARY):
    """提醒卡片里的紧凑浅底按钮。"""
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setStyleSheet(
        f'QPushButton {{ background:{C_FILL}; color:{fg}; border:none; border-radius:8px; '
        f'padding:6px 12px; font-size:12px; font-weight:600; }} '
        f'QPushButton:hover {{ background:#e9e9ee; }} '
        f'QPushButton:pressed {{ background:#e3e3e8; }}'
    )
    return b


def _card_frame():
    """SwiftUI 风格白色卡片容器（大圆角、无边框）。"""
    f = QFrame()
    f.setStyleSheet(f'QFrame {{ background:{C_CARD}; border:none; border-radius:16px; }}')
    return f


def _section_title(text):
    """分组小标题。"""
    lbl = QLabel(text)
    lbl.setStyleSheet(f'font-size:13px; color:{C_SUB}; padding:0 2px; font-weight:500;')
    return lbl


class FlatSpinBox(QLineEdit):
    """统一风格的数字输入框：无箭头、长度适中、点击全选、回车/失焦确认、仅允许整数。"""

    def __init__(self, lo, hi, parent=None):
        super().__init__(parent)
        self._lo = lo
        self._hi = hi
        self._suffix = ''
        self._val = lo
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumWidth(72)
        self.setMaximumWidth(120)
        self.setValidator(QIntValidator(lo, hi, self))
        self.setText(str(lo))
        self.setStyleSheet(
            'QLineEdit { background:#ffffff; border:1px solid #e3e3e8; border-radius:8px; padding:6px 10px; }'
            'QLineEdit:focus { border:1px solid #007aff; }'
        )

    def setRange(self, lo, hi):
        self._lo = lo
        self._hi = hi
        self.setValidator(QIntValidator(lo, hi, self))
        self._val = max(lo, min(hi, self._val))
        self._render()

    def setValue(self, v):
        v = int(v)
        self._val = max(self._lo, min(self._hi, v))
        self._render()

    def value(self):
        try:
            if self.text().strip():
                return int(self.text())
        except ValueError:
            pass
        return self._val

    def setSuffix(self, s):
        self._suffix = s
        self._render()

    def suffix(self):
        return self._suffix

    def _render(self):
        self.setText(f'{self._val}{self._suffix}')

    def focusInEvent(self, event):
        super().focusInEvent(event)
        QTimer.singleShot(0, self.selectAll)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._commit()
            self.clearFocus()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event):
        self._commit()
        super().focusOutEvent(event)

    def _commit(self):
        """回车/失焦时：把文本解析回整数并夹紧到范围内。"""
        txt = self.text().strip()
        if self._suffix and txt.endswith(self._suffix):
            txt = txt[:-len(self._suffix)].strip()
        try:
            v = int(txt)
        except ValueError:
            v = self._val
        self._val = max(self._lo, min(self._hi, v))
        self._render()


class MainWindow(QWidget):
    def __init__(self, engine=None, settings_changed=None, autostart_callback=None, hidden_callback=None, parent=None):
        super().__init__(parent)
        self.engine = engine
        self._settings_changed = settings_changed
        self._autostart_callback = autostart_callback
        self._hidden_callback = hidden_callback
        self.setWindowTitle(f'{APP_NAME} v{APP_VERSION}')
        self.resize(640, 680)
        self.setMinimumSize(560, 600)
        self.setStyleSheet(
            f'''
            QWidget {{ background:{C_BG}; color:{C_TEXT}; font-family:"Microsoft YaHei","PingFang SC",sans-serif; }}
            QTabWidget::pane {{ border:none; background:transparent; top:0px; }}
            QTabBar {{ background:transparent; }}
            QTabBar::tab {{ background:transparent; color:{C_SUB}; padding:10px 16px; margin-right:4px;
                           border-radius:10px; font-size:13px; }}
            QTabBar::tab:hover {{ color:{C_TEXT}; }}
            QTabBar::tab:selected {{ color:{C_PRIMARY}; font-weight:600; background:#e5f1ff; }}
            QListWidget {{ background:{C_CARD}; border:1px solid {C_BORDER}; border-radius:14px; padding:6px;
                          outline:0; }}
            QListWidget::item {{ padding:10px 12px; border-radius:10px; }}
            QListWidget::item:hover {{ background:{C_FILL}; }}
            QListWidget::item:selected {{ background:#e5f1ff; color:{C_TEXT}; }}
            QLineEdit {{ background:{C_CARD}; border:1px solid {C_BORDER}; border-radius:10px;
                         padding:8px 12px; font-size:13px; }}
            QLineEdit:focus {{ border:1px solid {C_PRIMARY}; }}
            QCheckBox {{ spacing:8px; font-size:13px; }}
            QCheckBox::indicator {{ width:18px; height:18px; border-radius:5px;
                                    border:1px solid {C_BORDER}; background:{C_CARD}; }}
            QCheckBox::indicator:checked {{ background:{C_PRIMARY}; border:1px solid {C_PRIMARY};
                                            image:url(none); }}
            QScrollBar:vertical {{ background:transparent; width:8px; margin:2px; }}
            QScrollBar::handle:vertical {{ background:#c7c7cc; border-radius:4px; min-height:30px; }}
            QScrollBar::handle:vertical:hover {{ background:#b1b1b8; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; background:transparent; }}
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
            QScrollBar:horizontal {{ background:transparent; height:8px; margin:2px; }}
            QScrollBar::handle:horizontal {{ background:#c7c7cc; border-radius:4px; min-width:30px; }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width:0; background:transparent; }}
            QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background:transparent; }}
            '''
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        self.reminder_page = self._build_reminder_page()
        self.tips_page = self._build_tips_page()
        self.breathing_page = self._build_breathing_page()
        self.settings_page = self._build_settings_page()
        self.tabs.addTab(self.reminder_page, '提醒')
        self.tabs.addTab(self.tips_page, '健康小提示')
        self.tabs.addTab(self.breathing_page, '深呼吸')
        self.tabs.addTab(self.settings_page, '设置')

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(1000)
        self._refresh_timer.timeout.connect(self._refresh_reminder_page)
        self._refresh_timer.start()
        self.refresh_all()

    # ------------------------------------------------------------------ 提醒页

    def _build_reminder_page(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet(f'QScrollArea {{ background:{C_BG}; border:none; }}')
        container = QWidget()
        container.setStyleSheet(f'background:{C_BG};')
        lay = QVBoxLayout(container)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(8)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel('健康提醒')
        title.setStyleSheet(f'font-size:17px; font-weight:700; color:{C_TEXT};')
        subtitle = QLabel('所有提醒都在这里添加、编辑和删除')
        subtitle.setStyleSheet(f'font-size:12px; color:{C_SUB};')
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header.addLayout(title_col)
        header.addStretch()
        self.add_reminder_btn = _btn('＋ 添加提醒')
        self.add_reminder_btn.clicked.connect(self._add_reminder)
        header.addWidget(self.add_reminder_btn)
        lay.addLayout(header)

        self.pause_banner = QFrame()
        self.pause_banner.setObjectName('pauseBanner')
        self.pause_banner.setStyleSheet(
            'QFrame#pauseBanner { background:#fff4e5; border:1px solid #ffd8a8; border-radius:12px; }'
        )
        banner_lay = QHBoxLayout(self.pause_banner)
        banner_lay.setContentsMargins(14, 10, 12, 10)
        banner_lay.setSpacing(10)
        self.pause_banner_label = QLabel('')
        self.pause_banner_label.setWordWrap(True)
        self.pause_banner_label.setStyleSheet('font-size:13px; color:#8a4b00; background:transparent;')
        banner_lay.addWidget(self.pause_banner_label, 1)
        self.pause_resume_btn = _btn_small('恢复所有提醒')
        self.pause_resume_btn.clicked.connect(self._on_resume_all_clicked)
        banner_lay.addWidget(self.pause_resume_btn)
        self.pause_banner.hide()
        lay.addWidget(self.pause_banner)

        self.reminder_cards_box = QVBoxLayout()
        self.reminder_cards_box.setSpacing(10)
        lay.addLayout(self.reminder_cards_box)

        tip_card = _card_frame()
        tl = QVBoxLayout(tip_card)
        tl.setContentsMargins(18, 16, 18, 16)
        tl.setSpacing(6)
        tip_title = QLabel('💡 健康小提示')
        tip_title.setStyleSheet(f'font-size:13px; font-weight:600; color:{C_PRIMARY};')
        self.tip_label = QLabel('')
        self.tip_label.setWordWrap(True)
        self.tip_label.setStyleSheet(f'font-size:14px; color:{C_TEXT};')
        self.tip_label.setMinimumHeight(40)
        tl.addWidget(tip_title)
        tl.addWidget(self.tip_label)
        lay.addWidget(tip_card)
        lay.addStretch()

        scroll.setWidget(container)
        outer.addWidget(scroll)
        return w

    def _update_pause_banner(self):
        """更新提醒页暂停横幅，保证全局暂停时在页面内也能一键恢复。"""
        if not self.engine or not self.engine.has_any_pause():
            self.pause_banner.hide()
            return
        if self.engine.is_schedule_paused() and not self.engine.is_manual_all_paused():
            s = storage.get_settings()
            try:
                start = int(s.get('reminder_start_min', 570))
                end = int(s.get('reminder_end_min', 1290))
            except (TypeError, ValueError):
                start, end = 570, 1290
            sched = f'{start // 60:02d}:{start % 60:02d}–{end // 60:02d}:{end % 60:02d}'
            self.pause_banner_label.setText(
                f'当前不在提醒时间段（{sched}），已自动暂停。点击「临时恢复」可忽略时间段限制，'
                f'直到下一次进入该时间段。'
            )
            self.pause_resume_btn.setText('临时恢复')
        elif self.engine.is_manual_all_paused():
            minutes = self.engine.manual_pause_auto_resume_minutes()
            if minutes > 0:
                self.pause_banner_label.setText(
                    f'已暂停所有提醒，将在 {minutes} 分钟后自动恢复；点击右侧按钮可立即恢复。'
                )
            else:
                self.pause_banner_label.setText('已暂停所有提醒，点击右侧按钮即可恢复。')
            self.pause_resume_btn.setText('恢复所有提醒')
        else:
            self.pause_banner_label.setText('所有提醒均已暂停，点击右侧按钮可一次性恢复。')
            self.pause_resume_btn.setText('恢复全部')
        self.pause_banner.show()

    def _on_resume_all_clicked(self):
        """提醒页横幅按钮：解除手动/时间段外/单条暂停并恢复提醒。"""
        if self.engine:
            self.engine.resume_all()
        self._refresh_reminder_page()

    def _refresh_reminder_page(self):
        """重建提醒卡片列表（显示倒计时、管理操作与快捷完成）。"""
        self._update_pause_banner()
        while self.reminder_cards_box.count():
            item = self.reminder_cards_box.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        reminders = storage.list_reminders()
        if not reminders:
            empty = QLabel('暂无健康提醒，点击右上角「添加提醒」创建。')
            empty.setStyleSheet(f'color:{C_SUB}; font-size:14px; padding:24px;')
            empty.setAlignment(Qt.AlignCenter)
            self.reminder_cards_box.addWidget(empty)
        else:
            for r in reminders:
                self.reminder_cards_box.addWidget(self._make_reminder_card(r))
        self.tip_label.setText(health_tips.get_current_tip())

    def _make_reminder_card(self, r: dict) -> QFrame:
        rid = r['id']
        label = r['label']
        card = _card_frame()
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(10)
        dot = QLabel('●')
        dot.setFixedWidth(14)
        dot.setStyleSheet(f'color:{C_PRIMARY}; font-size:13px;')
        top.addWidget(dot, 0, Qt.AlignVCenter)

        name_col = QVBoxLayout()
        name_col.setSpacing(2)
        name_lbl = QLabel(label)
        name_lbl.setStyleSheet(f'font-size:15px; font-weight:600; color:{C_TEXT};')
        meta = f'每 {r["interval_min"]} 分钟' + (' · 内置' if r.get('builtin') else '')
        meta_lbl = QLabel(meta)
        meta_lbl.setStyleSheet(f'font-size:12px; color:{C_SUB};')
        name_col.addWidget(name_lbl)
        name_col.addWidget(meta_lbl)
        top.addLayout(name_col)
        top.addStretch()

        paused = self.engine.is_paused(rid) if self.engine else False
        global_paused = self.engine.is_globally_paused() if self.engine else False
        due = self.engine.is_due(rid) if self.engine else False
        remaining = self.engine.remaining_seconds(rid) if self.engine else 0

        def _fmt(sec):
            m, s = divmod(max(0, sec), 60)
            h, m = divmod(m, 60)
            if h > 0:
                return f'{h}小时{m}分'
            if m > 0:
                return f'{m}分{s}秒'
            return f'{s}秒'

        if global_paused or paused:
            status_lbl = QLabel(f'已暂停 · 剩余 {_fmt(remaining)}')
            status_lbl.setStyleSheet('color:#ff9500; font-size:13px; font-weight:600;')
        elif due:
            status_lbl = QLabel('⏰ 已到时间')
            status_lbl.setStyleSheet(f'color:{C_DANGER}; font-size:13px; font-weight:600;')
        else:
            status_lbl = QLabel(f'剩余 {_fmt(remaining)}')
            status_lbl.setStyleSheet(f'color:{C_SUB}; font-size:13px;')
        top.addWidget(status_lbl, 0, Qt.AlignVCenter)
        lay.addLayout(top)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch()
        if not global_paused:
            if paused:
                resume_btn = _btn_small('继续')
                resume_btn.clicked.connect(lambda checked=False, x=rid: self._on_reminder_resume(x))
                actions.addWidget(resume_btn)
            else:
                pause_btn = _btn_ghost_small('暂停')
                pause_btn.clicked.connect(lambda checked=False, x=rid: self._on_reminder_pause(x))
                actions.addWidget(pause_btn)
        if not paused and not due and not global_paused:
            early_btn = _btn_ghost_small('提前完成', fg=C_PRIMARY)
            early_btn.clicked.connect(lambda checked=False, x=rid: self._on_reminder_done(x))
            actions.addWidget(early_btn)
        if due and not paused and not global_paused:
            done_btn = _btn_small('已完成')
            done_btn.clicked.connect(lambda checked=False, x=rid: self._on_reminder_done(x))
            actions.addWidget(done_btn)

        edit_btn = _btn_ghost_small('编辑')
        edit_btn.clicked.connect(lambda checked=False, x=rid: self._edit_reminder(x))
        actions.addWidget(edit_btn)
        del_btn = _btn_ghost_small('删除', fg=C_DANGER)
        del_btn.clicked.connect(lambda checked=False, x=rid: self._delete_reminder(x))
        actions.addWidget(del_btn)
        lay.addLayout(actions)
        return card

    def _on_reminder_done(self, rid: str):
        if self.engine:
            self.engine.on_completed(rid)
        self._refresh_reminder_page()

    def _on_reminder_pause(self, rid: str):
        if self.engine:
            self.engine.pause(rid)
        self._refresh_reminder_page()

    def _on_reminder_resume(self, rid: str):
        if self.engine:
            self.engine.resume(rid)
        self._refresh_reminder_page()

    def _reminder_form(self, title: str, label: str = '', interval: int = 60):
        """统一的添加/编辑提醒表单，返回 (名称, 间隔分钟) 或 None。"""
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.setMinimumWidth(320)
        form = QFormLayout(dlg)
        name_edit = QLineEdit(label)
        name_edit.setPlaceholderText('提醒名称，如：拉伸脖子')
        interval_spin = FlatSpinBox(1, 240)
        interval_spin.setValue(interval)
        interval_spin.setSuffix(' 分钟')
        form.addRow('名称', name_edit)
        form.addRow('间隔', interval_spin)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.button(QDialogButtonBox.Ok).setText('确定')
        btns.button(QDialogButtonBox.Cancel).setText('取消')
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        form.addRow(btns)
        if dlg.exec() != QDialog.Accepted:
            return None
        label_text = name_edit.text().strip()
        if not label_text:
            QMessageBox.information(self, '提示', '请输入提醒名称')
            return None
        return label_text, interval_spin.value()

    def _add_reminder(self):
        """在提醒页直接新增提醒，并立即开始该提醒的倒计时。"""
        result = self._reminder_form('添加提醒')
        if result is None:
            return
        label, interval = result
        rid = storage.add_reminder(label, interval)
        if self.engine:
            self.engine.reset(rid)
        self._refresh_reminder_page()

    def _edit_reminder(self, rid: str):
        r = next((x for x in storage.list_reminders() if x['id'] == rid), None)
        if not r:
            return
        result = self._reminder_form('编辑提醒', r['label'], r['interval_min'])
        if result is None:
            return
        label, interval = result
        storage.update_reminder(rid, label=label, interval_min=interval)
        if self.engine:
            self.engine.reset(rid)
        self._refresh_reminder_page()

    def _delete_reminder(self, rid: str):
        r = next((x for x in storage.list_reminders() if x['id'] == rid), None)
        if not r:
            return
        reply = QMessageBox.question(
            self,
            '确认删除',
            f'确定删除提醒「{r["label"]}」吗？',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        storage.delete_reminder(rid)
        if self.engine:
            self.engine.remove(rid)
        self._refresh_reminder_page()

    # ------------------------------------------------------------------ 健康小提示页

    def _build_tips_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        top = QHBoxLayout()
        self.tip_input = QLineEdit()
        self.tip_input.setPlaceholderText('输入新的健康小提示…')
        self.tip_input.returnPressed.connect(self._add_tip)
        add_btn = _btn('添加')
        add_btn.clicked.connect(self._add_tip)
        top.addWidget(self.tip_input)
        top.addWidget(add_btn)
        lay.addLayout(top)
        self.tips_list = QListWidget()
        self.tips_list.setWordWrap(True)
        lay.addWidget(self.tips_list)
        bottom = QHBoxLayout()
        edit_btn = _btn_ghost('编辑选中')
        edit_btn.clicked.connect(self._edit_tip)
        del_btn = _btn('删除选中', bg=C_DANGER)
        del_btn.clicked.connect(self._delete_tip)
        bottom.addStretch()
        bottom.addWidget(edit_btn)
        bottom.addWidget(del_btn)
        lay.addLayout(bottom)
        return w

    def _refresh_tips_page(self):
        self.tips_list.clear()
        for t in storage.list_tips():
            it = QListWidgetItem(t['text'])
            it.setData(Qt.UserRole, t['id'])
            self.tips_list.addItem(it)

    def _add_tip(self):
        text = self.tip_input.text().strip()
        if not text:
            QMessageBox.information(self, '提示', '请输入内容')
            return
        storage.add_tip(text)
        self.tip_input.clear()
        self._refresh_tips_page()
        self._refresh_reminder_page()

    def _edit_tip(self):
        item = self.tips_list.currentItem()
        if not item:
            QMessageBox.information(self, '提示', '请先选中一条')
            return
        tid = item.data(Qt.UserRole)
        text, ok = QInputDialog.getText(self, '编辑健康小提示', '内容：', text=item.text())
        if ok and text.strip():
            storage.update_tip(tid, text.strip())
            self._refresh_tips_page()
            self._refresh_reminder_page()

    def _delete_tip(self):
        item = self.tips_list.currentItem()
        if not item:
            QMessageBox.information(self, '提示', '请先选中一条')
            return
        if len(storage.list_tips()) <= 1:
            QMessageBox.information(self, '提示', '至少保留一条健康小提示')
            return
        tid = item.data(Qt.UserRole)
        storage.delete_tip(tid)
        self._refresh_tips_page()
        self._refresh_reminder_page()

    # ------------------------------------------------------------------ 深呼吸页

    def _build_breathing_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(16)
        intro = QLabel('跟随引导呼吸，帮助放松身心\n采用 4-7-8 呼吸法：吸气 4 秒 · 憋气 7 秒 · 呼气 8 秒')
        intro.setAlignment(Qt.AlignCenter)
        intro.setWordWrap(True)
        intro.setStyleSheet(f'font-size:13px; color:{C_SUB}; line-height:1.6;')
        lay.addWidget(intro)
        self.breath_stage_lbl = QLabel('准备开始')
        self.breath_stage_lbl.setAlignment(Qt.AlignCenter)
        self.breath_stage_lbl.setMinimumHeight(120)
        self.breath_stage_lbl.setStyleSheet(f'font-size:48px; font-weight:600; color:{C_PRIMARY};')
        lay.addWidget(self.breath_stage_lbl)
        self.breath_count_lbl = QLabel('')
        self.breath_count_lbl.setAlignment(Qt.AlignCenter)
        self.breath_count_lbl.setStyleSheet(f'font-size:20px; color:{C_SUB};')
        lay.addWidget(self.breath_count_lbl)
        self.breath_progress_lbl = QLabel('')
        self.breath_progress_lbl.setAlignment(Qt.AlignCenter)
        self.breath_progress_lbl.setStyleSheet(f'font-size:12px; color:{C_SUB};')
        lay.addWidget(self.breath_progress_lbl)
        cfg_row = QHBoxLayout()
        cfg_row.addStretch()
        cfg_row.addWidget(QLabel('时长（分钟）'))
        self.breath_minutes_spin = FlatSpinBox(1, 60)
        self.breath_minutes_spin.setValue(1)
        self.breath_minutes_spin.setSuffix(' 分钟')
        cfg_row.addWidget(self.breath_minutes_spin)
        cfg_row.addStretch()
        lay.addLayout(cfg_row)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.breath_start_btn = _btn('开始呼吸')
        self.breath_start_btn.clicked.connect(self._start_breathing)
        btn_row.addWidget(self.breath_start_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)
        lay.addStretch()
        self._breath_timer = QTimer(self)
        self._breath_timer.setInterval(1000)
        self._breath_timer.timeout.connect(self._breath_tick)
        self._breath_running = False
        self._breath_phase = 0
        self._breath_phase_left = 0
        self._breath_total_left = 0
        return w

    def _start_breathing(self):
        """开始/停止深呼吸引导。"""
        if self._breath_running:
            self._stop_breathing()
            return
        total_min = self.breath_minutes_spin.value()
        self._breath_total_left = total_min * 60
        self._breath_phase = 0
        self._breath_phase_left = 4
        self._breath_running = True
        self._breath_timer.start()
        self.breath_start_btn.setText('停止')
        self.breath_minutes_spin.setEnabled(False)
        self._render_breath()

    def _stop_breathing(self):
        self._breath_running = False
        self._breath_timer.stop()
        self.breath_start_btn.setText('开始呼吸')
        self.breath_minutes_spin.setEnabled(True)
        self.breath_stage_lbl.setText('准备开始')
        self.breath_stage_lbl.setStyleSheet(f'font-size:48px; font-weight:600; color:{C_PRIMARY};')
        self.breath_count_lbl.setText('')
        self.breath_progress_lbl.setText('')

    def _breath_tick(self):
        """每秒推进呼吸节奏。"""
        if not self._breath_running:
            return
        self._breath_phase_left -= 1
        self._breath_total_left -= 1
        if self._breath_total_left <= 0:
            self._stop_breathing()
            self.breath_stage_lbl.setText('完成 🎉')
            self.breath_stage_lbl.setStyleSheet(f'font-size:40px; font-weight:600; color:{C_PRIMARY};')
            QMessageBox.information(self, '深呼吸完成', '本次深呼吸练习已结束，感觉放松一些了吗？')
            return
        if self._breath_phase_left <= 0:
            self._breath_phase = (self._breath_phase + 1) % 3
            self._breath_phase_left = (4, 7, 8)[self._breath_phase]
        self._render_breath()

    def _render_breath(self):
        """渲染当前呼吸阶段与倒计时。"""
        phases = ('吸气', '憋气', '呼气')
        colors = ('#007aff', '#5e5ce6', '#ff9500')
        name = phases[self._breath_phase]
        color = colors[self._breath_phase]
        self.breath_stage_lbl.setText(name)
        self.breath_stage_lbl.setStyleSheet(f'font-size:48px; font-weight:600; color:{color};')
        self.breath_count_lbl.setText(f'{self._breath_phase_left} 秒')
        m, s = divmod(max(0, self._breath_total_left), 60)
        self.breath_progress_lbl.setText(f'剩余 {m} 分 {s} 秒')

    # ------------------------------------------------------------------ 设置页

    def _build_settings_page(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet(f'QScrollArea {{ background:{C_BG}; border:none; }}')
        container = QWidget()
        container.setStyleSheet(f'background:{C_BG};')
        lay = QVBoxLayout(container)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(14)

        gen_title = _section_title('通用设置')
        form = QFormLayout()
        form.setSpacing(10)
        self.sp_retry = self._mk_spin(1, 60)
        form.addRow('未响应重提延迟（分钟）', self.sp_retry)
        self.sp_pause_resume = self._mk_spin(1, 720)
        form.addRow('暂停所有提醒后自动恢复（分钟）', self.sp_pause_resume)
        self.sp_rotate = self._mk_spin(1, 24)
        form.addRow('健康小提示轮换间隔（小时）', self.sp_rotate)
        self.sp_popup_duration = self._mk_spin(1, 60)
        form.addRow('提醒框存在时长（秒）', self.sp_popup_duration)
        self.chk_sound = QCheckBox('提醒时播放提示音')
        form.addRow('', self.chk_sound)
        self.chk_autostart = QCheckBox('开机自动启动')
        form.addRow('', self.chk_autostart)
        self.chk_autostart.toggled.connect(self._on_autostart_toggled)

        sched_title = _section_title('提醒时间段（总开关）')
        sched_hint = QLabel(
            '启用后，仅在设定时间段内弹出提醒；时间段外自动暂停所有提醒，\n'
            '托盘图标会变为红色提示。到时间段外仍想使用时，可在提醒页点「临时恢复」，\n'
            '或使用托盘菜单「恢复所有提醒」临时忽略时间段限制。'
        )
        sched_hint.setWordWrap(True)
        sched_hint.setStyleSheet(f'font-size:12px; color:{C_SUB};')
        self.chk_schedule = QCheckBox('仅在时间段内提醒')
        self.sp_start_h = self._mk_spin(0, 23)
        self.sp_start_m = self._mk_spin(0, 59)
        self.sp_end_h = self._mk_spin(0, 23)
        self.sp_end_m = self._mk_spin(0, 59)
        start_row = QHBoxLayout()
        start_row.addWidget(QLabel('开始'))
        start_row.addWidget(self.sp_start_h)
        start_row.addWidget(QLabel(':'))
        start_row.addWidget(self.sp_start_m)
        start_row.addStretch()
        end_row = QHBoxLayout()
        end_row.addWidget(QLabel('结束'))
        end_row.addWidget(self.sp_end_h)
        end_row.addWidget(QLabel(':'))
        end_row.addWidget(self.sp_end_m)
        end_row.addStretch()
        save_btn = _btn('保存设置', bg=C_BLUE)
        save_btn.clicked.connect(self._save_settings)

        def _sep():
            s = QLabel('')
            s.setFixedHeight(1)
            s.setStyleSheet(f'background:{C_BORDER};')
            return s

        lay.addWidget(gen_title)
        lay.addLayout(form)
        lay.addWidget(_sep())
        lay.addWidget(sched_title)
        lay.addWidget(sched_hint)
        lay.addWidget(self.chk_schedule)
        lay.addLayout(start_row)
        lay.addLayout(end_row)
        lay.addWidget(save_btn)
        lay.addSpacing(8)
        footer = QLabel(f'{APP_NAME} v{APP_VERSION} · 数据仅保存在本机')
        footer.setAlignment(Qt.AlignCenter)
        footer.setStyleSheet(f'font-size:12px; color:{C_SUB};')
        lay.addWidget(footer)
        lay.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)
        return w

    def _on_autostart_toggled(self, checked: bool):
        """开关自启：通过回调通知 App 写注册表。"""
        if self._autostart_callback:
            self._autostart_callback(checked)

    def _mk_spin(self, lo, hi):
        return FlatSpinBox(lo, hi)

    def _load_settings(self):
        s = storage.get_settings()
        self.sp_retry.setValue(s['remind_retry_min'])
        self.sp_pause_resume.setValue(s.get('pause_auto_resume_min', 60))
        self.sp_rotate.setValue(s['tip_rotate_hours'])
        self.sp_popup_duration.setValue(s.get('popup_duration_sec', 3))
        self.chk_sound.setChecked(s.get('sound_enabled', True))
        self.chk_autostart.blockSignals(True)
        self.chk_autostart.setChecked(s.get('start_at_login', False))
        self.chk_autostart.blockSignals(False)
        self.chk_schedule.setChecked(s.get('reminder_schedule_enabled', False))
        start_min = s.get('reminder_start_min', 570)
        end_min = s.get('reminder_end_min', 1290)
        self.sp_start_h.setValue(start_min // 60)
        self.sp_start_m.setValue(start_min % 60)
        self.sp_end_h.setValue(end_min // 60)
        self.sp_end_m.setValue(end_min % 60)

    def _save_settings(self):
        storage.update_settings({
            'remind_retry_min': self.sp_retry.value(),
            'pause_auto_resume_min': self.sp_pause_resume.value(),
            'tip_rotate_hours': self.sp_rotate.value(),
            'popup_duration_sec': self.sp_popup_duration.value(),
            'sound_enabled': self.chk_sound.isChecked(),
            'reminder_schedule_enabled': self.chk_schedule.isChecked(),
            'reminder_start_min': self.sp_start_h.value() * 60 + self.sp_start_m.value(),
            'reminder_end_min': self.sp_end_h.value() * 60 + self.sp_end_m.value(),
        })
        if self._settings_changed:
            self._settings_changed()
        QMessageBox.information(self, '已保存', '设置已保存')

    def refresh_all(self):
        self._refresh_reminder_page()
        self._refresh_tips_page()
        self._load_settings()

    def shutdown(self):
        """停止窗口内所有计时器（退出程序时调用）。"""
        self._refresh_timer.stop()
        self._breath_timer.stop()

    def closeEvent(self, event):
        """点击窗口关闭按钮时隐藏到系统托盘，提醒继续运行；只有托盘「退出」才真正退出。"""
        event.ignore()
        self.hide()
        if self._hidden_callback:
            self._hidden_callback()

    def goto_reminder_tab(self):
        self.tabs.setCurrentWidget(self.reminder_page)