import sqlite3
import json
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

DB_DEFAULT = "soil.db"

def now_ms() -> int:
    return int(time.time() * 1000)

def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"

class SoilStore:
    """
    Unified Soil = durable truth, constraints, tasks state machine + append-only event log.
    Includes registry, trust, derived load, budgets, and streaks.
    """

    def __init__(self, db_path: str = DB_DEFAULT) -> None:
        self.db_path = db_path
        # Allow FastAPI multiple threads to use the same connection object
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        # Enable foreign keys just in case, though sqlite defaults to off.
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self.init_schema()

    def close(self) -> None:
        self.conn.close()

    def init_schema(self) -> None:
        cur = self.conn.cursor()

        # Policies table: key/value JSON
        cur.execute("""
        CREATE TABLE IF NOT EXISTS policies (
            policy_key TEXT PRIMARY KEY,
            policy_json TEXT NOT NULL
        )
        """)

        # Budgets table
        cur.execute("""
        CREATE TABLE IF NOT EXISTS budgets (
            actor TEXT PRIMARY KEY,
            credits INTEGER NOT NULL
        )
        """)

        # Agent registry: capabilities + role + enabled
        cur.execute("""
        CREATE TABLE IF NOT EXISTS agent_registry (
            agent_id TEXT PRIMARY KEY,
            role TEXT NOT NULL,
            capabilities_json TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1
        )
        """)

        # Trust scores
        cur.execute("""
        CREATE TABLE IF NOT EXISTS trust_scores (
            from_id TEXT NOT NULL,
            to_id TEXT NOT NULL,
            trust REAL NOT NULL,
            PRIMARY KEY (from_id, to_id)
        )
        """)

        # Streaks: used by Trust Scorer
        cur.execute("""
        CREATE TABLE IF NOT EXISTS streaks (
            agent_id TEXT PRIMARY KEY,
            success INTEGER NOT NULL DEFAULT 0,
            failure INTEGER NOT NULL DEFAULT 0
        )
        """)

        # Tasks state machine
        cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            trace_id TEXT NOT NULL,
            type TEXT NOT NULL,
            status TEXT NOT NULL, -- queued, claimed, running, blocked, done, failed
            assigned_role TEXT,
            assigned_agent_id TEXT,
            ttl_remaining INTEGER NOT NULL,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            artifact_refs_json TEXT NOT NULL DEFAULT '[]',
            created_at_ms INTEGER NOT NULL,
            updated_at_ms INTEGER NOT NULL
        )
        """)

        # Event log: append-only with signature for loop detector
        cur.execute("""
        CREATE TABLE IF NOT EXISTS event_log (
            id TEXT PRIMARY KEY,
            ts_ms INTEGER NOT NULL,
            trace_id TEXT,
            task_id TEXT,
            actor TEXT,
            event_type TEXT NOT NULL,
            payload_signature TEXT,
            payload_json TEXT NOT NULL
        )
        """)
        
        # Indexes for Loop Detector O(1) scanning
        cur.execute("CREATE INDEX IF NOT EXISTS idx_event_log_trace_task ON event_log(trace_id, task_id)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_event_log_signature ON event_log(payload_signature)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_event_log_ts ON event_log(ts_ms DESC)")

        # Gatekeeper Decisions table
        cur.execute("""
        CREATE TABLE IF NOT EXISTS gate_decisions (
            decision_id TEXT PRIMARY KEY,
            ts_ms INTEGER NOT NULL,
            trace_id TEXT NOT NULL,
            task_id TEXT NOT NULL,
            actor TEXT NOT NULL,
            proposal_json TEXT NOT NULL,
            approved INTEGER NOT NULL, -- 1=yes, 0=no
            reasons_json TEXT NOT NULL
        )
        """)

        self.conn.commit()

    # ---- policies ----
    def set_policy(self, key: str, policy_obj: Dict[str, Any]) -> None:
        self.conn.execute(
            "INSERT INTO policies(policy_key, policy_json) VALUES(?, ?) "
            "ON CONFLICT(policy_key) DO UPDATE SET policy_json=excluded.policy_json",
            (key, json.dumps(policy_obj)),
        )
        self.conn.commit()

    def get_policy(self, key: str) -> Optional[Dict[str, Any]]:
        row = self.conn.execute(
            "SELECT policy_json FROM policies WHERE policy_key=?",
            (key,),
        ).fetchone()
        return json.loads(row[0]) if row else None

    # ---- budgets ----
    def set_budget(self, actor: str, credits: int) -> None:
        self.conn.execute(
            "INSERT INTO budgets(actor, credits) VALUES(?, ?) "
            "ON CONFLICT(actor) DO UPDATE SET credits=excluded.credits",
            (actor, credits),
        )
        self.conn.commit()

    def get_budget(self, actor: str) -> Optional[int]:
        row = self.conn.execute(
            "SELECT credits FROM budgets WHERE actor=?",
            (actor,),
        ).fetchone()
        return int(row[0]) if row else None

    def deduct_budget(self, actor: str, amount: int) -> bool:
        credits = self.get_budget(actor)
        if credits is None or credits < amount:
            return False
        self.conn.execute(
            "UPDATE budgets SET credits = credits - ? WHERE actor=?",
            (amount, actor)
        )
        self.conn.commit()
        return True

    # ---- registry ----
    def upsert_agent(self, agent_id: str, role: str, capabilities: List[str], enabled: bool = True) -> None:
        self.conn.execute(
            "INSERT INTO agent_registry(agent_id, role, capabilities_json, enabled) VALUES(?, ?, ?, ?) "
            "ON CONFLICT(agent_id) DO UPDATE SET role=excluded.role, capabilities_json=excluded.capabilities_json, enabled=excluded.enabled",
            (agent_id, role, json.dumps(capabilities), 1 if enabled else 0),
        )
        self.conn.commit()

    def list_agents(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT agent_id, role, capabilities_json, enabled FROM agent_registry"
        ).fetchall()
        return [
            {
                "agent_id": row[0],
                "role": row[1],
                "capabilities": json.loads(row[2]),
                "enabled": bool(row[3]),
            }
            for row in rows
        ]

    # ---- trust & streaks ----
    def set_trust(self, from_id: str, to_id: str, trust: float) -> None:
        self.conn.execute(
            "INSERT INTO trust_scores(from_id, to_id, trust) VALUES(?, ?, ?) "
            "ON CONFLICT(from_id, to_id) DO UPDATE SET trust=excluded.trust",
            (from_id, to_id, float(trust)),
        )
        self.conn.commit()

    def get_trust(self, from_id: str, to_id: str) -> Optional[float]:
        row = self.conn.execute(
            "SELECT trust FROM trust_scores WHERE from_id=? AND to_id=?",
            (from_id, to_id),
        ).fetchone()
        return float(row[0]) if row else None

    def get_streaks(self, agent_id: str) -> Dict[str, int]:
        row = self.conn.execute("SELECT success, failure FROM streaks WHERE agent_id=?", (agent_id,)).fetchone()
        if not row:
            return {"success": 0, "failure": 0}
        return {"success": row[0], "failure": row[1]}

    def set_streaks(self, agent_id: str, success: int, failure: int) -> None:
        self.conn.execute(
            "INSERT INTO streaks(agent_id, success, failure) VALUES(?, ?, ?) "
            "ON CONFLICT(agent_id) DO UPDATE SET success=excluded.success, failure=excluded.failure",
            (agent_id, success, failure),
        )
        self.conn.commit()

    # ---- tasks & derived load ----
    def create_task(self, task_id: str, trace_id: str, task_type: str, ttl: int = 10, role_hint: Optional[str] = None) -> None:
        now = now_ms()
        self.conn.execute(
            "INSERT INTO tasks(task_id, trace_id, type, status, assigned_role, ttl_remaining, attempt_count, created_at_ms, updated_at_ms) "
            "VALUES(?, ?, ?, 'queued', ?, ?, 0, ?, ?)",
            (task_id, trace_id, task_type, role_hint, ttl, now, now)
        )
        self.conn.commit()

    def update_task_status(self, task_id: str, status: str, agent_id: Optional[str] = None, role: Optional[str] = None, artifacts: Optional[List[str]] = None) -> None:
        now = now_ms()
        # Fetch existing if we need to merge or conditionally update, but for now just overwrite fields if provided
        updates = ["status=?", "updated_at_ms=?"]
        params = [status, now]

        if agent_id is not None:
            updates.append("assigned_agent_id=?")
            params.append(agent_id)
        if role is not None:
            updates.append("assigned_role=?")
            params.append(role)
        if artifacts is not None:
            updates.append("artifact_refs_json=?")
            params.append(json.dumps(artifacts))

        params.append(task_id)

        self.conn.execute(
            f"UPDATE tasks SET {', '.join(updates)} WHERE task_id=?",
            tuple(params)
        )
        # Maybe increment attempt count if claimed/running
        if status in ("claimed", "running"):
            self.conn.execute("UPDATE tasks SET attempt_count = attempt_count + 1 WHERE task_id=?", (task_id,))
        self.conn.commit()

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,))
        row = cur.fetchone()
        if not row:
            return None
        col_names = [d[0] for d in cur.description]
        task = dict(zip(col_names, row))
        task['artifact_refs'] = json.loads(task.pop('artifact_refs_json'))
        return task

    def get_derived_load(self, agent_id: str) -> int:
        """
        Dynamically calculates load based on in-flight tasks (claimed or running).
        """
        row = self.conn.execute(
            "SELECT COUNT(*) FROM tasks WHERE assigned_agent_id=? AND status IN ('claimed', 'running')",
            (agent_id,)
        ).fetchone()
        return row[0] if row else 0

    # ---- event log & gate keeper ----
    def log_event(self, event_type: str, trace_id: str, task_id: str, actor: str, payload: Dict[str, Any], signature: Optional[str] = None) -> None:
        self.conn.execute(
            "INSERT INTO event_log(id, ts_ms, trace_id, task_id, actor, event_type, payload_signature, payload_json) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
            (new_id("E"), now_ms(), trace_id, task_id, actor, event_type, signature, json.dumps(payload)),
        )
        self.conn.commit()
    
    def log_gate_decision(self, trace_id: str, task_id: str, actor: str, proposal: Dict[str, Any], approved: bool, reasons: List[str]) -> None:
        self.conn.execute(
            "INSERT INTO gate_decisions(decision_id, ts_ms, trace_id, task_id, actor, proposal_json, approved, reasons_json) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
            (new_id("DEC"), now_ms(), trace_id, task_id, actor, json.dumps(proposal), 1 if approved else 0, json.dumps(reasons))
        )
        self.conn.commit()

    def query_events(self, task_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Fetch chronologically, limit N for loop detector sliding window."""
        cur = self.conn.cursor()
        cur.execute("""
            SELECT ts_ms, trace_id, task_id, actor, event_type, payload_signature, payload_json 
            FROM event_log 
            WHERE task_id=? 
            ORDER BY ts_ms ASC LIMIT ?
        """, (task_id, limit))
        rows = cur.fetchall()
        
        events = []
        for row in rows:
            events.append({
                "ts_ms": row[0],
                "trace_id": row[1],
                "task_id": row[2],
                "actor": row[3],
                "event_type": row[4],
                "payload_signature": row[5],
                "payload": json.loads(row[6])
            })
        return events
