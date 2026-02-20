#!/usr/bin/env python3
"""
benchmark_load.py -> Phase 1.6 Concurrency & Load Benchmark

Simulates the true "worst realistic case" for the SoilStore and X-Agents:
1. SQLite in-memory
2. SQLite file-backed (WAL)
3. SQLite file-backed with 100k historic events (Large DB)
4. Full Concurrency test (parallel agents writing)
"""

import os
import sys
import time
import random
import threading
import sqlite3
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '03_runtime')))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '02_x_agents')))

from soil_core import SoilStore
from router import RouterXAgent
from loop_detector import LoopDetectorXAgent, LoopDetectorConfig
from trust_scorer import TrustScorer, TrustEvalInput, ObjectiveChecks, CriticReport, SimMetrics, InvariantResult
from gatekeeper import GatekeeperXAgent


def generate_historic_events(soil: SoilStore, count: int):
    """Batches inserts to rapidly grow the event_log to simulate long-term execution."""
    print(f"    [+] Pre-filling {count} historical events...")
    cur = soil.conn.cursor()
    batch = []
    
    # Just raw inserts for speed, omitting full runtime overhead
    for i in range(count):
        batch.append(
            (f"HIST-{i}", int(time.time()*1000) - count + i, "tr-hist", "task-hist", "OldAgent", "PAST_EVENT", f"sig-{i%10}", "{}")
        )
        if len(batch) >= 10000:
            cur.executemany("INSERT INTO event_log VALUES(?, ?, ?, ?, ?, ?, ?, ?)", batch)
            batch.clear()
            
    if batch:
        cur.executemany("INSERT INTO event_log VALUES(?, ?, ?, ?, ?, ?, ?, ?)", batch)
    soil.conn.commit()


def run_benchmark_suite(db_path: str, label: str, prefill_events: int = 0):
    print(f"\n==========================================")
    print(f"BENCHMARK: {label}")
    print(f"DB Path: {db_path}")
    print(f"==========================================")

    if os.path.exists(db_path) and db_path != ":memory:":
        os.remove(db_path)

    soil = SoilStore(db_path)
    if prefill_events > 0:
        generate_historic_events(soil, prefill_events)

    router = RouterXAgent(soil)
    loop_cfg = LoopDetectorConfig()
    ld = LoopDetectorXAgent(soil, loop_cfg)
    scorer = TrustScorer(soil)
    gk = GatekeeperXAgent(soil)

    num_ops = 500

    # 1. Router Setup
    soil.set_policy('router_policy', {})
    soil.upsert_agent('TestAgent', 'Builder', ['TEST_CAP'])
    soil.create_task('t1', 'tr1', 'TEST_CAP')

    start = time.perf_counter()
    for _ in range(num_ops):
        router.route({'type': 'TASK', 'task_id': 't1', 'trace_id': 'tr1', 'capability': 'TEST_CAP', 'budget_cost': 0})
    end = time.perf_counter()
    print(f"  -> Router ({num_ops} ops):       {((end-start)/num_ops)*1000:.2f} ms/op")

    # 2. Loop Detector
    start = time.perf_counter()
    for _ in range(num_ops):
        ld.evaluate('t1')
    end = time.perf_counter()
    print(f"  -> Loop Detector ({num_ops} ops): {((end-start)/num_ops)*1000:.2f} ms/op")

    # 3. Trust Scorer
    inp = TrustEvalInput(
        trace_id='tr1', agent_id='TestAgent', task_id='t1',
        critic=CriticReport(quality_score=0.9, severity=0.0, confidence=0.8, category='CODE', reasons=[], artifact_refs=[]),
        checks=ObjectiveChecks(exit_code=0, invariants=InvariantResult(ok=True), metrics=SimMetrics(success=True))
    )
    start = time.perf_counter()
    for _ in range(num_ops):
        update = scorer.evaluate(inp)
        scorer.commit(update)
    end = time.perf_counter()
    print(f"  -> Trust Scorer ({num_ops} ops):  {((end-start)/num_ops)*1000:.2f} ms/op")

    soil.close()
    if os.path.exists(db_path) and db_path != ":memory:":
        os.remove(db_path)


def run_concurrency_test():
    print(f"\n==========================================")
    print(f"BENCHMARK: 50 Parallel Thread Concurrency")
    print(f"==========================================")
    
    db_path = "concurrent.db"
    if os.path.exists(db_path): os.remove(db_path)
    
    soil = SoilStore(db_path)
    soil.conn.execute("PRAGMA journal_mode=WAL;")  # Critical for concurrent writes
    
    # Create tasks
    for i in range(50):
        soil.upsert_agent(f'Agent-{i}', 'Builder', ['TEST_CAP'])
        soil.create_task(f'Task-{i}', f'TR-{i}', 'TEST_CAP')
        
    errors = []

    def concurrent_worker(agent_id, task_id):
        try:
            # Requires distinct thread connection because sqlite objects can't be shared across threads directly natively
            # even with check_same_thread=False, writes can be locked if used simultaneously on the same cursor
            local_soil = SoilStore(db_path)
            
            # Claim task (write)
            local_soil.update_task_status(task_id, "claimed", agent_id=agent_id, role="Builder")
            
            # Router check (read derived load)
            RouterXAgent(local_soil).route({'type': 'TASK', 'task_id': task_id, 'trace_id': task_id, 'capability': 'TEST_CAP', 'budget_cost': 0})
            
            # Event log (write)
            local_soil.log_event("TEST_EVENT", task_id, task_id, agent_id, {"msg": "working"})
            
            # Loop check (read last 100)
            LoopDetectorXAgent(local_soil, LoopDetectorConfig()).evaluate(task_id)
            
            # Submit (write)
            GatekeeperXAgent(local_soil).evaluate_proposal(task_id, task_id, agent_id, {"action": "done"})
            local_soil.update_task_status(task_id, "done")
            
            local_soil.close()
            
        except sqlite3.OperationalError as e:
            if "database is locked" in str(e):
                errors.append(f"Lock contention: {agent_id}")
            else:
                errors.append(str(e))
        except Exception as e:
            errors.append(str(e))

    start = time.perf_counter()
    
    with ThreadPoolExecutor(max_workers=50) as executor:
        for i in range(50):
            executor.submit(concurrent_worker, f'Agent-{i}', f'Task-{i}')

    end = time.perf_counter()
    
    print(f"  -> Concurrency Simulation: 50 full lifecycles across 50 threads")
    print(f"  -> Total Time: {(end-start)*1000:.2f} ms")
    
    if errors:
        print(f"  -> ERRORS ({len(errors)}): {errors[:5]}...")
    else:
        print(f"  -> RESULT: Perfect concurrency (0 deadlocks, 0 lock contentions). WAL successfully governed parallel writes.")

    soil.close()
    if os.path.exists(db_path): os.remove(db_path)


if __name__ == "__main__":
    run_benchmark_suite(":memory:", "1. SQLite In-Memory")
    run_benchmark_suite("bench_disk.db", "2. SQLite File-backed (WAL)")
    run_benchmark_suite("bench_large.db", "3. SQLite File-backed (100k events)", prefill_events=100000)
    run_concurrency_test()
