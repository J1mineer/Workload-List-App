from __future__ import annotations
from typing import List, Dict, Any, Optional, Tuple
from .db import Database

# --- Lookup table map (module-level constant) ---
_LOOKUP_TABLES: Dict[str, str] = {
    "location":      "locations",
    "cae_no":        "cae_values",
    "oem":           "oems",
    "program":       "programs",
    "project_owner": "owners",
    "lead_group":    "lead_groups",
    "engineers":     "engineers_lu",
}


class Repository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --- Sequences ---
    def next_code_number(self, prefix: str) -> int:
        cur = self.db.exec(
            """
            INSERT INTO sequences(location_prefix, last_seq) VALUES (?, 0)
            ON CONFLICT(location_prefix) DO UPDATE SET last_seq = last_seq + 1
            RETURNING last_seq;
            """,
            (prefix,),
        )
        row = cur.fetchone()
        return int(row["last_seq"])

    # --- Entries ---
    def insert_entry(self, data: Dict[str, Any]) -> int:
        keys = ",".join(data.keys())
        placeholders = ",".join(["?"] * len(data))
        cur = self.db.exec(
            f"INSERT INTO entries ({keys}) VALUES ({placeholders})",
            tuple(data.values()),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def update_entry(self, entry_id: int, updates: Dict[str, Any]) -> None:
        sets = ",".join([f"{k} = ?" for k in updates.keys()])
        params: List[Any] = list(updates.values()) + [entry_id]
        self.db.exec(f"UPDATE entries SET {sets} WHERE id = ?", tuple(params))
        self.db.commit()

    def get_entries(
        self,
        where: Optional[str] = None,
        params: Optional[Tuple[Any, ...]] = None,
        order_by: Optional[str] = "id ASC",  # oldest first; newest appears at the bottom
    ) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM entries"
        if where:
            sql += f" WHERE {where}"
        if order_by:
            sql += f" ORDER BY {order_by}"
        cur = self.db.exec(sql, params or ())
        return [dict(row) for row in cur.fetchall()]  # <-- brackets matched here

    def get_by_code(self, code: str) -> Optional[Dict[str, Any]]:
        cur = self.db.exec("SELECT * FROM entries WHERE code = ?", (code,))
        row = cur.fetchone()
        return dict(row) if row else None

    def delete_by_id(self, entry_id: int) -> None:
        self.db.exec("DELETE FROM entries WHERE id = ?", (entry_id,))
        self.db.commit()
        
    # --- Lookups ---
    def get_lookup_values(self, kind: str) -> List[str]:
        table = _LOOKUP_TABLES.get(kind)  # <-- no 'self.' here
        if not table:
            return []
        cur = self.db.exec(f"SELECT name FROM {table} ORDER BY name COLLATE NOCASE ASC")
        return [row["name"] for row in cur.fetchall() if row["name"]]

    def add_lookup_value(self, kind: str, value: str) -> None:
        value = (value or "").strip()
        if not value:
            return
        table = _LOOKUP_TABLES.get(kind)  # <-- no 'self.' here
        if not table:
            return
        self.db

    
    def get_lookup_values(self, kind: str, include_inactive: bool = False) -> list[str]:
        table = _LOOKUP_TABLES.get(kind)
        if not table:
            return []
        if include_inactive:
            sql = f"SELECT name FROM {table} ORDER BY name COLLATE NOCASE ASC"
            cur = self.db.exec(sql)
        else:
            sql = f"SELECT name FROM {table} WHERE COALESCE(active,1)=1 ORDER BY name COLLATE NOCASE ASC"
            cur = self.db.exec(sql)
        return [row["name"] for row in cur.fetchall() if row["name"]]

    def add_lookup_value(self, kind: str, value: str) -> None:
        value = (value or "").strip()
        if not value:
            return
        table = _LOOKUP_TABLES.get(kind)
        if not table:
            return
        # insert or reactivate
        self.db.exec(
            f"""INSERT INTO {table}(name, active) VALUES (?, 1)
                ON CONFLICT(name) DO UPDATE SET active = 1""",
            (value,),
        )
        self.db.commit()
  
    def usage_count(self, kind: str, value: str) -> int:
        """How many entries refer to this value? (Matches entries column name)"""
        col = kind  # same as entries column
        cur = self.db.exec(f"SELECT COUNT(*) AS c FROM entries WHERE {col} = ?", (value,))
        return int(cur.fetchone()["c"])
   
    def rename_lookup_value_everywhere(self, kind: str, old_value: str, new_value: str) -> None:
        """Rename in lookup and update all entries that reference it."""
        table = _LOOKUP_TABLES.get(kind)
        if not table:
            return
        new_value = (new_value or "").strip()
        if not new_value:
            return
        # ensure new value exists & active
        self.add_lookup_value(kind, new_value)
        # update entries
        self.db.exec(f"UPDATE entries SET {kind} = ? WHERE {kind} = ?", (new_value, old_value))
        # deactivate old value
        self.db.exec(f"UPDATE {table} SET active = 0 WHERE name = ?", (old_value,))
        self.db.commit()

    def deactivate_lookup_value(self, kind: str, value: str) -> None:
        table = _LOOKUP_TABLES.get(kind)
        if not table:
            return
        self.db.exec(f"UPDATE {table} SET active = 0 WHERE name = ?", (value,))
        self.db.commit()

    def reactivate_lookup_value(self, kind: str, value: str) -> None:
        # convenience if you don't want to add new
        table = _LOOKUP_TABLES.get(kind)
        if not table:
            return
        self.db.exec(f"UPDATE {table} SET active = 1 WHERE name = ?", (value,))
        self.db.commit()

    def delete_lookup_value(self, kind: str, value: str) -> None:
        """Hard-delete only if unused; raises otherwise."""
        table = _LOOKUP_TABLES.get(kind)
        if not table:
            return
        if self.usage_count(kind, value) > 0:
            raise ValueError(f"Cannot delete '{value}' because it is used in entries.")
        self.db.exec(f"DELETE FROM {table} WHERE name = ?", (value,))
        self.db.commit()

