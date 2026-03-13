
from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import Iterable, Any

class Database:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(str(db_path), timeout=30, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_pragmas()

    def _init_pragmas(self) -> None:
        cur = self.conn.cursor()
        cur.execute('PRAGMA journal_mode=WAL;')
        cur.execute('PRAGMA synchronous=NORMAL;')
        cur.execute('PRAGMA foreign_keys=ON;')
        cur.execute('PRAGMA busy_timeout=5000;')
        self.conn.commit()

    def exec(self, sql: str, params: Iterable[Any] = ()):
        cur = self.conn.cursor()
        cur.execute(sql, params)
        return cur
    
    def exec_script(self, sql: str):
        cur = self.conn.cursor()
        cur.executescript(sql)     # <-- allows multiple statements
        return cur

    def executemany(self, sql: str, seq_of_params: Iterable[Iterable[Any]]):
        cur = self.conn.cursor()
        cur.executemany(sql, seq_of_params)
        return cur

    def begin_immediate(self):
        self.conn.execute('BEGIN IMMEDIATE;')

    def commit(self):
        self.conn.commit()

    def rollback(self):
        self.conn.rollback()

    def close(self):
        self.conn.close()
