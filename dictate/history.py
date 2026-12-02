"""Local history of completed dictations, independent of clipboard delivery."""
import json
import os
import re
import sqlite3
import time
from datetime import datetime

from .config import DATA, WORKSPACE, profile_choices


def old_dictations(path, workspace):
    pending = None
    with path.open("rb") as source:
        for line in source:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict) or row.get("isSidechain") or row.get("isMeta"):
                continue
            if row.get("cwd") != str(workspace):
                continue
            if row.get("type") == "user":
                pending = row
            elif row.get("type") == "system" and pending and "promptSubmitEnding" in row:
                message, pending = pending, None
                ending = row["promptSubmitEnding"]
                ending = ending.get("ending") if isinstance(ending, dict) else None
                if not isinstance(ending, dict) or ending.get("kind") != "stopped_by_hook":
                    continue
                if ending.get("reason") not in ("Dictation captured", "Dictation receiver unavailable"):
                    continue
                msg = message.get("message")
                if not isinstance(msg, dict) or msg.get("role") != "user":
                    continue
                text, uid, stamp = msg.get("content"), message.get("uuid"), message.get("timestamp")
                if not (isinstance(text, str) and text.strip() and isinstance(uid, str) and isinstance(stamp, str)):
                    continue
                try:
                    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
                    yield int(moment.timestamp() * 1000), text, uid
                except (ValueError, OverflowError, OSError):
                    continue


class History:
    def __init__(self, path=DATA / "claude-dictate/history.sqlite3", workspace=WORKSPACE, profiles=None):
        self.unsaved = []
        self.db = None
        self.warning = ""
        try:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
            self.db = sqlite3.connect(path)
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                self.db.execute("CREATE TABLE IF NOT EXISTS history "
                                "(stamp INTEGER NOT NULL, text TEXT NOT NULL, source TEXT UNIQUE)")
                if self.db.execute("PRAGMA user_version").fetchone()[0] == 0:
                    folder = re.sub(r"[^a-zA-Z0-9]", "-", str(workspace))
                    if profiles is None:
                        profiles = profile_choices()
                    for profile in profiles:
                        for log in sorted((profile / "projects" / folder).glob("*.jsonl")):
                            try:
                                self.db.executemany("INSERT OR IGNORE INTO history VALUES (?, ?, ?)",
                                                    old_dictations(log, workspace))
                            except OSError:
                                self.warning = "部分旧听写会话无法读取"
                    self.db.execute("PRAGMA user_version = 1")
        except (OSError, sqlite3.Error):
            self.close()
            self.warning = "无法打开听写历史，本次记录暂存在内存中"

    def add(self, text):
        stamp = time.time_ns() // 1_000_000
        if self.db is not None:
            try:
                with self.db:
                    self.db.execute("INSERT INTO history (stamp, text) VALUES (?, ?)", (stamp, text))
                return stamp
            except sqlite3.Error:
                self.warning = "未能写入磁盘，本条听写暂存在内存中"
        self.unsaved.insert(0, (stamp, text))
        return stamp

    def entries(self):
        rows = self.unsaved.copy()
        if self.db is not None:
            try:
                rows.extend(self.db.execute("SELECT stamp, text FROM history ORDER BY stamp DESC, rowid DESC"))
            except sqlite3.Error:
                self.warning = "暂时无法读取磁盘上的听写记录"
        if self.unsaved:
            rows.sort(key=lambda row: row[0], reverse=True)
        return rows

    def close(self):
        if self.db is not None:
            self.db.close()
            self.db = None
