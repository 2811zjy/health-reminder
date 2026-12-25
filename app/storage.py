"""本地 SQLite 数据存储层。

数据仅保存在本机，不涉及账号或云同步。
表结构：
  settings    - 用户设置（key-value）
  reminders   - 健康提醒（可增删改，含内置与自定义）
  tips        - 健康小提示（可增删改）
"""

import json
import sqlite3
import uuid

from .config import DB_PATH, DEFAULT_SETTINGS, DEFAULT_REMINDERS, DEFAULT_TIPS


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = _connect()
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS reminders (
            id TEXT PRIMARY KEY,
            label TEXT NOT NULL,
            interval_min INTEGER NOT NULL,
            builtin INTEGER DEFAULT 0
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS tips (
            id TEXT PRIMARY KEY,
            text TEXT NOT NULL,
            sort_order INTEGER DEFAULT 0
        )
    ''')
    for k, v in DEFAULT_SETTINGS.items():
        cur.execute('INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)', (k, json.dumps(v)))
    cnt = cur.execute('SELECT COUNT(*) FROM reminders').fetchone()[0]
    if cnt == 0:
        for r in DEFAULT_REMINDERS:
            cur.execute(
                'INSERT INTO reminders (id, label, interval_min, builtin) VALUES (?, ?, ?, ?)',
                (r['key'], r['label'], r['interval_min'], 1 if r['builtin'] else 0),
            )
    tcnt = cur.execute('SELECT COUNT(*) FROM tips').fetchone()[0]
    if tcnt == 0:
        for i, t in enumerate(DEFAULT_TIPS):
            cur.execute('INSERT INTO tips (id, text, sort_order) VALUES (?, ?, ?)', (uuid.uuid4().hex, t, i))
    conn.commit()
    conn.close()


def get_settings() -> dict:
    conn = _connect()
    rows = conn.execute('SELECT key, value FROM settings').fetchall()
    conn.close()
    out = dict(DEFAULT_SETTINGS)
    for r in rows:
        try:
            out[r['key']] = json.loads(r['value'])
        except Exception:
            out[r['key']] = r['value']
    return out


def set_setting(key, value) -> None:
    conn = _connect()
    conn.execute(
        'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
        (key, json.dumps(value)),
    )
    conn.commit()
    conn.close()


def update_settings(d: dict) -> None:
    conn = _connect()
    for k, v in d.items():
        conn.execute(
            'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
            (k, json.dumps(v)),
        )
    conn.commit()
    conn.close()


def list_reminders() -> list:
    conn = _connect()
    rows = conn.execute('SELECT * FROM reminders ORDER BY builtin DESC, id').fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_reminder(label: str, interval_min: int) -> str:
    rid = uuid.uuid4().hex
    conn = _connect()
    conn.execute(
        'INSERT INTO reminders (id, label, interval_min, builtin) VALUES (?, ?, ?, 0)',
        (rid, label, interval_min),
    )
    conn.commit()
    conn.close()
    return rid


def update_reminder(rid: str, label: str = None, interval_min: int = None) -> None:
    conn = _connect()
    r = conn.execute('SELECT * FROM reminders WHERE id=?', (rid,)).fetchone()
    if not r:
        conn.close()
        return
    new_label = label if label is not None else r['label']
    new_interval = interval_min if interval_min is not None else r['interval_min']
    conn.execute('UPDATE reminders SET label=?, interval_min=? WHERE id=?', (new_label, new_interval, rid))
    conn.commit()
    conn.close()


def delete_reminder(rid: str) -> None:
    conn = _connect()
    conn.execute('DELETE FROM reminders WHERE id=?', (rid,))
    conn.commit()
    conn.close()


def list_tips() -> list:
    conn = _connect()
    rows = conn.execute('SELECT * FROM tips ORDER BY sort_order, id').fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_tip(text: str) -> str:
    tid = uuid.uuid4().hex
    conn = _connect()
    max_order = conn.execute('SELECT COALESCE(MAX(sort_order), -1) FROM tips').fetchone()[0]
    conn.execute('INSERT INTO tips (id, text, sort_order) VALUES (?, ?, ?)', (tid, text, max_order + 1))
    conn.commit()
    conn.close()
    return tid


def update_tip(tid: str, text: str) -> None:
    conn = _connect()
    conn.execute('UPDATE tips SET text=? WHERE id=?', (text, tid))
    conn.commit()
    conn.close()


def delete_tip(tid: str) -> None:
    conn = _connect()
    conn.execute('DELETE FROM tips WHERE id=?', (tid,))
    conn.commit()
    conn.close()