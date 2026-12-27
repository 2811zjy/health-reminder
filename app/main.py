"""应用主入口：系统托盘 + 各模块接线。"""

import os
import sys

from PySide6.QtCore import QObject, Qt, Slot
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QAction
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from . import storage
from .config import APP_NAME, APP_VERSION, BASE_DIR
from .main_window import MainWindow
from .reminder_engine import ReminderEngine
from .reminder_popup import ReminderPopup


def _make_icon(color='#2f9e44') -> QIcon:
    """生成圆形图标，中间一个「健」字。color 控制背景色（绿=正常，红=已暂停）。"""
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(color))
    p.setPen(Qt.NoPen)
    p.drawEllipse(4, 4, 56, 56)
    p.setPen(QColor('#ffffff'))
    font = p.font()
    font.setPixelSize(36)
    font.setBold(True)
    p.setFont(font)
    p.drawText(pm.rect(), Qt.AlignCenter, '健')
    p.end()
    return QIcon(pm)


class App(QObject):
    def __init__(self):
        super().__init__()
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        self.icon_green = _make_icon('#2f9e44')
        self.icon_red = _make_icon('#e03131')
        self.icon = self.icon_green
        self.app.setWindowIcon(self.icon)

        storage.init_db()
        storage.set_setting('start_at_login', self._get_autostart())

        self._popups = {}
        self._quitting = False
        self._hidden_hint_shown = False
        self.engine = ReminderEngine()
        self.engine.ensure_loaded()
        self.window = MainWindow(
            engine=self.engine,
            settings_changed=self._on_settings_changed,
            autostart_callback=self._set_autostart,
            hidden_callback=self._on_hidden_to_tray,
        )
        self.engine.reminders_due.connect(self._on_reminders_due)
        self.engine.global_pause_changed.connect(self._on_global_pause_changed)
        self.engine.reminder_resolved.connect(self._on_reminder_resolved)
        self.engine.auto_resumed.connect(self._on_auto_resumed)

        self._setup_tray()
        self.window.show()
        self._on_global_pause_changed(self.engine.has_any_pause())

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self.icon)
        self.tray.setToolTip(f'{APP_NAME} v{APP_VERSION}')
        self._tray_menu = QMenu()
        self._tray_menu.aboutToShow.connect(self._rebuild_tray_menu)
        self._act_show = QAction('打开主界面', self.app)
        self._act_show.triggered.connect(self._show_window)
        self.act_toggle_pause = QAction('暂停所有提醒', self.app)
        self.act_toggle_pause.triggered.connect(self._toggle_all_pause)
        self._act_quit = QAction('退出', self.app)
        self._act_quit.triggered.connect(self._quit)
        self._rebuild_tray_menu()
        self.tray.setContextMenu(self._tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _due_reminders_for_quick_complete(self):
        """返回当前已到期且未暂停的提醒，用于托盘右键菜单快捷完成。"""
        if self._quitting or self.engine.is_globally_paused():
            return []
        result = []
        for r in storage.list_reminders():
            rid = r['id']
            if self.engine.is_paused(rid):
                continue
            if self.engine.is_due(rid):
                result.append(r)
        return result

    def _rebuild_tray_menu(self):
        """每次弹出托盘菜单前重建：到期的提醒优先显示「完成」入口。"""
        menu = self._tray_menu
        menu.clear()
        due = self._due_reminders_for_quick_complete()
        if due:
            for r in due:
                act = QAction(f'✓ 完成：{r["label"]}', menu)
                act.triggered.connect(lambda checked=False, rid=r['id']: self._complete_reminder(rid))
                menu.addAction(act)
            if len(due) > 1:
                rids = [r['id'] for r in due]
                act_all = QAction('✓ 全部完成', menu)
                act_all.triggered.connect(lambda checked=False, x=rids: self._complete_reminders(x))
                menu.addAction(act_all)
            menu.addSeparator()
        self.act_toggle_pause.setText('恢复所有提醒' if self.engine.has_any_pause() else '暂停所有提醒')
        menu.addAction(self._act_show)
        menu.addAction(self.act_toggle_pause)
        menu.addSeparator()
        menu.addAction(self._act_quit)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._show_window()

    def _show_window(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def _on_hidden_to_tray(self):
        """主窗口关闭按钮隐藏到托盘后，首次给出托盘驻留提示。"""
        if self._hidden_hint_shown or self._quitting:
            return
        self._hidden_hint_shown = True
        self._notify('已最小化到系统托盘', '提醒会继续运行；右键托盘图标选择「退出」才会真正退出')

    def _on_settings_changed(self):
        self.window.refresh_all()

    def _on_reminders_due(self, items):
        """items: [(rid, label), ...]，多个提醒同时到期时合并为一个弹窗。

        弹窗按设置的时长自动关闭；未点「已完成」则按「未响应重提延迟」设置（默认 5 分钟）重新提醒。
        同一时间最多只保留一个提醒弹窗，避免窗口堆叠。
        """
        if self._quitting or self.engine.is_globally_paused():
            return
        self._close_all_popups()
        s = storage.get_settings()
        duration = s.get('popup_duration_sec', 3)
        popup = ReminderPopup(items, duration_sec=duration)
        popup.closed_auto.connect(self._on_popup_closed)
        popup.completed.connect(self._complete_reminder)
        popup.completed_all.connect(self._complete_reminders)
        popup.snoozed.connect(self._snooze_reminders)
        self._popups[popup] = [rid for rid, _ in items]
        popup.show_at_corner()
        labels = '、'.join(label for _, label in items)
        self._notify(f'该{labels}啦', '可直接在弹窗点「已完成」；想晚点再提醒就点「稍后提醒」')
        self._play_sound()
        self.window.refresh_all()

    def _close_popup(self, popup):
        """立即关闭单个提醒弹窗，并清理引用。"""
        self._popups.pop(popup, None)
        try:
            popup.close_now()
        except Exception:
            try:
                popup.close()
            except Exception:
                pass
        popup.deleteLater()

    def _close_all_popups(self):
        for popup in list(self._popups.keys()):
            self._close_popup(popup)

    def _on_popup_closed(self):
        """弹窗自动关闭后，清理引用。"""
        sender = self.sender()
        if sender in self._popups:
            self._popups.pop(sender, None)
            sender.deleteLater()

    def _snooze_reminders(self, rids):
        """点击「稍后提醒」：立即收起弹窗，并按「未响应重提延迟」稍后再次提醒。"""
        popup = self.sender()
        try:
            minutes = max(1, int(storage.get_settings().get('remind_retry_min', 5)))
        except (TypeError, ValueError):
            minutes = 5
        self.engine.snooze(rids, minutes)
        if popup in self._popups:
            self._close_popup(popup)
        else:
            for p, prids in list(self._popups.items()):
                if any(rid in prids for rid in rids):
                    self._close_popup(p)
        self.window.refresh_all()
        self._notify('已稍后提醒', f'{minutes} 分钟后再次提醒')

    def _on_reminder_resolved(self, rid: str):
        """提醒被暂停/完成/删除时，立即关闭包含该提醒的弹窗。"""
        for popup, rids in list(self._popups.items()):
            if rid in rids:
                self._close_popup(popup)

    def _play_sound(self):
        s = storage.get_settings()
        if not s.get('sound_enabled', True):
            return
        try:
            QApplication.beep()
        except Exception:
            return

    def _complete_reminder(self, rid: str):
        """完成单条提醒（弹窗按钮或托盘右键快捷完成共用）。"""
        r = next((x for x in storage.list_reminders() if x['id'] == rid), None)
        if r is None:
            return
        self.engine.on_completed(rid)
        self.window.refresh_all()
        self._notify('已完成', f'「{r["label"]}」已完成，已重新开始计时')

    def _complete_reminders(self, rids):
        """一次性完成多条提醒。"""
        labels = []
        for rid in list(rids):
            r = next((x for x in storage.list_reminders() if x['id'] == rid), None)
            if r is None:
                continue
            self.engine.on_completed(rid)
            labels.append(r['label'])
        if labels:
            self.window.refresh_all()
            self._notify('已完成', f'已完成：{"、".join(labels)}')

    def _notify(self, title, msg):
        self.tray.showMessage(title, msg, QSystemTrayIcon.Information, 8000)

    def _set_autostart(self, enabled: bool):
        """通过注册表 HKCU Run 设置/取消开机自启。"""
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                'Software\\Microsoft\\Windows\\CurrentVersion\\Run',
                0,
                winreg.KEY_SET_VALUE,
            )
            try:
                if enabled:
                    if getattr(sys, 'frozen', False):
                        command = f'"{sys.executable}"'
                    else:
                        command = f'"{sys.executable}" "{os.path.join(BASE_DIR, "run.py")}"'
                    winreg.SetValueEx(key, '健康提醒', 0, winreg.REG_SZ, command)
                else:
                    try:
                        winreg.DeleteValue(key, '健康提醒')
                    except FileNotFoundError:
                        pass
            finally:
                winreg.CloseKey(key)
            storage.set_setting('start_at_login', enabled)
        except Exception as e:
            QMessageBox.warning(self.window, '自启设置失败', str(e))
            if hasattr(self.window, '_load_settings'):
                self.window._load_settings()

    def _get_autostart(self) -> bool:
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                'Software\\Microsoft\\Windows\\CurrentVersion\\Run',
                0,
                winreg.KEY_READ,
            )
        except Exception:
            return False
        try:
            winreg.QueryValueEx(key, '健康提醒')
            return True
        except FileNotFoundError:
            return False
        except Exception:
            return False
        finally:
            winreg.CloseKey(key)

    def _on_global_pause_changed(self, paused: bool):
        """全局暂停状态变化：切换托盘图标颜色，并立即关闭已弹出的提醒框。"""
        if paused:
            self._close_all_popups()
        self.icon = self.icon_red if paused else self.icon_green
        self.app.setWindowIcon(self.icon)
        if self.tray is not None:
            self.tray.setIcon(self.icon)
            self.tray.setToolTip(
                f'{APP_NAME} v{APP_VERSION}（已暂停提醒）' if paused else f'{APP_NAME} v{APP_VERSION}'
            )
        if hasattr(self, 'act_toggle_pause'):
            self.act_toggle_pause.setText('恢复所有提醒' if paused else '暂停所有提醒')

    def _toggle_all_pause(self):
        """托盘「暂停所有提醒 / 恢复所有提醒」总开关。

        只要当前存在任何暂停（手动暂停、时间段外暂停或逐条暂停），点击恢复都会
        把全部暂停原因解除；时间段外会临时忽略时间段限制，直到下一次进入时间段。
        """
        if self.engine.has_any_pause():
            self.engine.resume_all()
            self.window.refresh_all()
            until = self.engine.schedule_override_until()
            if until is not None:
                self._notify(
                    '已临时恢复提醒',
                    f'当前不在提醒时间段，已临时恢复至 {until.strftime("%H:%M")}',
                )
            else:
                self._notify('已恢复提醒', '所有提醒已恢复')
            return
        self.engine.set_manual_all_paused(True)
        self.window.refresh_all()
        minutes = self.engine.manual_pause_auto_resume_minutes()
        if minutes > 0:
            self._notify('已暂停所有提醒', f'所有提醒已暂停，{minutes} 分钟后自动恢复')
        else:
            self._notify('已暂停所有提醒', '所有提醒已暂停，图标已变红。记得恢复哦')

    def _on_auto_resumed(self):
        """手动「暂停所有提醒」到点自动恢复后刷新界面并提示。"""
        self.window.refresh_all()
        if self.engine.is_globally_paused():
            self._notify('暂停计时已结束', '当前不在提醒时间段，仍保持暂停')
        elif self.engine.has_any_pause():
            self._notify('已自动恢复提醒', '暂停时间已到；仍有提醒处于单独暂停')
        else:
            self._notify('已自动恢复提醒', '暂停时间已到，所有提醒已恢复')

    def _quit(self):
        """彻底退出：停止所有计时器、关闭弹窗与托盘，然后退出事件循环。"""
        if self._quitting:
            return
        self._quitting = True
        try:
            self.engine.stop()
        except Exception:
            pass
        try:
            self.window.shutdown()
        except Exception:
            pass
        self._close_all_popups()
        try:
            self.tray.hide()
        except Exception:
            pass
        self.app.exit(0)
        self.app.quit()

    def run(self):
        return self.app.exec()


def main():
    app = App()
    sys.exit(app.run())


if __name__ == '__main__':
    main()