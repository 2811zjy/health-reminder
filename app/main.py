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
        self.engine = ReminderEngine()
        self.engine.ensure_loaded()
        self.window = MainWindow(
            engine=self.engine,
            settings_changed=self._on_settings_changed,
            autostart_callback=self._set_autostart,
            quit_callback=self._quit,
        )
        self.engine.reminders_due.connect(self._on_reminders_due)
        self.engine.global_pause_changed.connect(self._on_global_pause_changed)
        self.engine.reminder_resolved.connect(self._on_reminder_resolved)

        self._setup_tray()
        self.window.show()
        self._on_global_pause_changed(self.engine.is_globally_paused())

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self.icon)
        self.tray.setToolTip(f'{APP_NAME} v{APP_VERSION}')
        menu = QMenu()
        act_show = QAction('打开主界面', self.app)
        act_show.triggered.connect(self._show_window)
        self.act_toggle_pause = QAction('暂停所有提醒', self.app)
        self.act_toggle_pause.triggered.connect(self._toggle_all_pause)
        act_quit = QAction('退出', self.app)
        act_quit.triggered.connect(self._quit)
        menu.addAction(act_show)
        menu.addAction(self.act_toggle_pause)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self._show_window()

    def _show_window(self):
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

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
        self._popups[popup] = [rid for rid, _ in items]
        popup.show_at_corner()
        labels = '、'.join(label for _, label in items)
        self._notify(f'该{labels}啦', '请到提醒界面点击「已完成」')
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
        """手动「全部暂停/恢复」所有提醒。

        若当前是「全部单条暂停」（用户逐条暂停导致），则恢复所有单条暂停的提醒；
        否则切换手动总开关。
        """
        if self.engine.is_all_individually_paused():
            if not self.engine.is_manual_all_paused():
                for r in storage.list_reminders():
                    if self.engine.is_paused(r['id']):
                        self.engine.resume(r['id'])
                self.window.refresh_all()
                self._notify('已恢复提醒', '所有提醒已恢复')
                return
        paused = not self.engine.is_manual_all_paused()
        self.engine.set_manual_all_paused(paused)
        self.window.refresh_all()
        if paused:
            self._notify('已暂停所有提醒', '所有提醒已暂停，图标已变红。记得恢复哦')
            return
        self._notify('已恢复提醒', '所有提醒已恢复')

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