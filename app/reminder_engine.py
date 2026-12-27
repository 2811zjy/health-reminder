"""定时提醒引擎：从数据库读取健康提醒类型，动态调度。

- 提醒类型从 reminders 表读取（可增删改，删到 0 个也允许）。
- 每个提醒有独立倒计时；到达提醒时间 → 触发弹窗。
- 弹窗 3 秒后自动关闭（由 UI 层控制）。
- 用户未点「已完成」→ 按「未响应重提延迟」设置（默认 5 分钟）重新弹出一次提醒。
- 用户点「已完成」→ 重置该提醒下次时间 = now + interval。
- 支持提醒音（由 UI 层根据 sound_enabled 设置播放）。
"""

import datetime

from PySide6.QtCore import QObject, QTimer, Signal

from . import storage

REPOP_INTERVAL_SECONDS = 300


class ReminderEngine(QObject):
    reminders_due = Signal(list)
    global_pause_changed = Signal(bool)
    reminder_resolved = Signal(str)
    auto_resumed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._next = {}
        self._start = {}
        self._repop = {}
        self._paused = {}
        self._pause_remaining = {}
        self._manual_all_paused = False
        self._manual_all_paused_at = None
        self._schedule_override_until = None
        self._global_pause_remaining = {}
        self._last_global_paused = False
        self._last_all_paused = False
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_manual_all_paused(self, paused: bool):
        """手动设置「全部暂停」开关。

        手动暂停会记录开始时间，超过「暂停所有提醒后自动恢复」设定的分钟数后
        由 _tick 自动解除；单条提醒的暂停不受该设置影响，不会自动恢复。
        """
        if self._manual_all_paused == paused:
            return
        self._manual_all_paused = paused
        self._manual_all_paused_at = datetime.datetime.now() if paused else None
        self._sync_global_pause()
        self.global_pause_changed.emit(self.has_any_pause())

    def is_manual_all_paused(self) -> bool:
        return self._manual_all_paused

    def manual_pause_auto_resume_minutes(self) -> int:
        """返回手动「全部暂停」自动恢复的分钟数；<=0 表示不自动恢复。"""
        try:
            return int(storage.get_settings().get('pause_auto_resume_min', 60))
        except (TypeError, ValueError):
            return 60

    def _raw_schedule_paused(self, now=None) -> bool:
        """严格按设置计算当前是否处于时间段外（不考虑临时恢复）。"""
        s = storage.get_settings()
        if not s.get('reminder_schedule_enabled', False):
            return False
        now = now or datetime.datetime.now()
        cur_min = now.hour * 60 + now.minute
        try:
            start = int(s.get('reminder_start_min', 570))
            end = int(s.get('reminder_end_min', 1290))
        except (TypeError, ValueError):
            return False
        if start <= end:
            return not (start <= cur_min < end)
        return not (cur_min >= start or cur_min < end)

    def _next_schedule_start(self, now):
        """返回下一次进入提醒时间段的时间点。"""
        s = storage.get_settings()
        try:
            start = int(s.get('reminder_start_min', 570)) % 1440
        except (TypeError, ValueError):
            start = 570
        h, m = divmod(start, 60)
        candidate = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if candidate <= now:
            candidate += datetime.timedelta(days=1)
        return candidate

    def schedule_override_until(self):
        """返回临时忽略时间段限制的截止时间；未处于临时恢复时返回 None。"""
        return self._schedule_override_until

    def is_schedule_paused(self) -> bool:
        """当前是否因「不在启用时间段内」而应暂停（启用时间段功能时才生效）。

        用户手动点「恢复所有提醒」时允许临时忽略时间段限制，直到下一次进入
        提醒时间段为止，避免时间段外点击恢复无效。
        """
        s = storage.get_settings()
        if not s.get('reminder_schedule_enabled', False):
            self._schedule_override_until = None
            return False
        now = datetime.datetime.now()
        if self._schedule_override_until is not None:
            if now < self._schedule_override_until:
                return False
            self._schedule_override_until = None
        return self._raw_schedule_paused(now)

    def is_globally_paused(self) -> bool:
        """是否全局暂停（手动暂停 或 时间段外），任一为真即全局暂停。"""
        return self._manual_all_paused or self.is_schedule_paused()

    def resume_all(self):
        """清除所有可解除的暂停原因，强制恢复全部提醒。

        - 关闭手动「全部暂停」；
        - 若因时间段外暂停，临时忽略时间段限制，直到下一次进入提醒时间段；
        - 恢复所有单条暂停的提醒。
        """
        now = datetime.datetime.now()
        global_changed = False
        if self._manual_all_paused:
            self._manual_all_paused = False
            self._manual_all_paused_at = None
            global_changed = True
        if self._raw_schedule_paused(now):
            self._schedule_override_until = self._next_schedule_start(now)
            global_changed = True
        if global_changed:
            self._sync_global_pause()
        for rid in list(self._paused.keys()):
            self.resume(rid)
        if global_changed:
            self.global_pause_changed.emit(self.has_any_pause())

    def is_all_individually_paused(self) -> bool:
        """是否所有提醒都处于「单条暂停」状态（用于图标变红提示）。

        只有当存在至少一条提醒、且每一条都被逐条暂停时返回 True。
        与 is_globally_paused() 相互独立，不改变倒计时冻结语义。
        """
        reminders = storage.list_reminders()
        if not reminders:
            return False
        return all(self.is_paused(r['id']) for r in reminders)

    def has_any_pause(self) -> bool:
        """是否存在任何形式的暂停（全局暂停 或 全部单条暂停）。用于驱动图标红绿切换。"""
        return self.is_globally_paused() or self.is_all_individually_paused()

    def _sync_global_pause(self):
        """全局暂停状态切换时，冻结/恢复所有提醒的倒计时。

        进入全局暂停：记录每条提醒当前剩余秒数（冻结）。
        退出全局暂停：用记录的剩余秒数重建 _next（从剩余时间继续走）。
        保证「暂停时读秒停止、恢复后继续」的语义，与单条暂停一致。
        """
        paused = self.is_globally_paused()
        if paused and not self._last_global_paused:
            self._global_pause_remaining = {}
            self._repop.clear()
            for rid in list(self._next.keys()):
                remaining = max(0, int((self._next[rid] - datetime.datetime.now()).total_seconds()))
                self._global_pause_remaining[rid] = remaining
        elif not paused and self._last_global_paused:
            now = datetime.datetime.now()
            for rid, remaining in self._global_pause_remaining.items():
                if rid in self._next:
                    self._next[rid] = now + datetime.timedelta(seconds=remaining)
            self._global_pause_remaining = {}
        self._last_global_paused = paused

    def remaining_seconds(self, rid: str) -> int:
        """返回某提醒的剩余秒数（负数表示已到期）。"""
        if rid not in self._next:
            return 0
        if self.is_paused(rid):
            return self._pause_remaining.get(rid, 0)
        if self.is_globally_paused():
            return self._global_pause_remaining.get(rid, 0)
        delta = (self._next[rid] - datetime.datetime.now()).total_seconds()
        return int(delta)

    def is_due(self, rid: str) -> bool:
        return self.remaining_seconds(rid) <= 0

    def is_paused(self, rid: str) -> bool:
        return rid in self._paused

    def pause(self, rid: str):
        """暂停某提醒：冻结剩余时间，停止倒计时与重弹。"""
        if rid not in self._next or rid in self._paused:
            return
        remaining = max(0, int((self._next[rid] - datetime.datetime.now()).total_seconds()))
        self._pause_remaining[rid] = remaining
        self._paused[rid] = datetime.datetime.now()
        self._repop.pop(rid, None)
        self._check_all_paused_flip()
        self.reminder_resolved.emit(rid)

    def resume(self, rid: str):
        """恢复某提醒：从冻结的剩余时间继续倒计时。"""
        if rid not in self._paused:
            return
        remaining = self._pause_remaining.pop(rid, 0)
        self._paused.pop(rid, None)
        self._next[rid] = datetime.datetime.now() + datetime.timedelta(seconds=remaining)
        self._repop.pop(rid, None)
        self._check_all_paused_flip()

    def reset(self, rid: str):
        """点「已完成」后调用：重置该提醒下次时间，停止重弹。"""
        r = next((x for x in storage.list_reminders() if x['id'] == rid), None)
        if r is None:
            return
        now = datetime.datetime.now()
        self._next[rid] = now + datetime.timedelta(minutes=r['interval_min'])
        self._start[rid] = now
        self._repop.pop(rid, None)
        self._paused.pop(rid, None)
        self._pause_remaining.pop(rid, None)
        self._check_all_paused_flip()
        self.reminder_resolved.emit(rid)

    def snooze(self, rids, minutes=None):
        """稍后提醒：立即结束本轮弹窗，并在指定分钟后重新提醒。

        与「已完成」不同，不会重置提醒周期；只调整未响应重提时间。
        未指定 minutes 时读取设置项「未响应重提延迟（分钟）」。
        """
        if isinstance(rids, str):
            rids = [rids]
        if minutes is None:
            try:
                minutes = int(storage.get_settings().get('remind_retry_min', 5))
            except (TypeError, ValueError):
                minutes = 5
        minutes = max(1, minutes)
        repop_at = datetime.datetime.now() + datetime.timedelta(minutes=minutes)
        for rid in rids:
            if rid in self._next:
                self._repop[rid] = repop_at

    def remove(self, rid: str):
        """删除提醒后调用：从内存计时器中移除，避免残留。"""
        self._next.pop(rid, None)
        self._start.pop(rid, None)
        self._repop.pop(rid, None)
        self._paused.pop(rid, None)
        self._pause_remaining.pop(rid, None)
        self._check_all_paused_flip()
        self.reminder_resolved.emit(rid)

    def _check_all_paused_flip(self):
        """检测「全部单条暂停」状态是否翻转，翻转时驱动图标变色。"""
        all_paused = self.is_all_individually_paused()
        if all_paused != self._last_all_paused:
            self._last_all_paused = all_paused
            self.global_pause_changed.emit(self.has_any_pause())

    def _auto_resume_expired_manual_pause(self, now) -> bool:
        """手动「暂停所有提醒」超过设定分钟数后自动解除全局暂停。

        只解除手动全局暂停；逐条暂停的提醒不会自动恢复，时间段外暂停仍由时间段控制。
        """
        if not self._manual_all_paused or self._manual_all_paused_at is None:
            return False
        minutes = self.manual_pause_auto_resume_minutes()
        if minutes <= 0:
            return False
        if now - self._manual_all_paused_at >= datetime.timedelta(minutes=minutes):
            self._manual_all_paused = False
            self._manual_all_paused_at = None
            return True
        return False

    def ensure_loaded(self):
        """加载数据库中的提醒到内存计时器。"""
        reminders = storage.list_reminders()
        for r in reminders:
            if r['id'] not in self._next:
                self.reset(r['id'])

    def _tick(self):
        self.ensure_loaded()
        now = datetime.datetime.now()
        auto_resumed = self._auto_resume_expired_manual_pause(now)
        global_paused = self.is_globally_paused()
        if global_paused != self._last_global_paused:
            self._sync_global_pause()
            self.global_pause_changed.emit(self.has_any_pause())
        if auto_resumed:
            self.auto_resumed.emit()
        if self.is_globally_paused():
            return
        due_batch = []
        settings = storage.get_settings()
        try:
            repop_seconds = max(60, int(settings.get('remind_retry_min', 5)) * 60)
        except Exception:
            repop_seconds = REPOP_INTERVAL_SECONDS
        for rid in list(self._next.keys()):
            r = next((x for x in storage.list_reminders() if x['id'] == rid), None)
            if r is None:
                continue
            if self.is_paused(rid):
                continue
            due = now >= self._next[rid]
            if due:
                repop_at = self._repop.get(rid)
                if repop_at is None:
                    self._repop[rid] = now + datetime.timedelta(seconds=repop_seconds)
                    due_batch.append((rid, r['label']))
                    continue
                if now >= repop_at:
                    self._repop[rid] = now + datetime.timedelta(seconds=repop_seconds)
                    due_batch.append((rid, r['label']))
            else:
                self._repop.pop(rid, None)
        if due_batch:
            self.reminders_due.emit(due_batch)

    def on_completed(self, rid: str):
        self.reset(rid)

    def stop(self):
        """停止调度计时器（退出程序时调用）。"""
        self._timer.stop()