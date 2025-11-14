import time
import psutil
import requests
import json
import argparse
import sys
from typing import List, Optional


def _mem_mb_for_pid(pid: Optional[int]) -> float:
    if not pid:
        return 0.0
    try:
        p = psutil.Process(pid)
        return p.memory_info().rss / (1024 * 1024)
    except Exception:
        return 0.0


def measure(name: str, method: str, url: str, payload=None, pid: Optional[int] = None, session: Optional[requests.Session] = None):
    """Measure a single request and return latency (ms), exec (ms) and memory delta (MB).

    For single ops we return memory_delta (mem_after - mem_before) as `memory_mb`.
    """
    proc = psutil.Process(pid) if pid else None
    mem_before = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    start_lat = time.time()
    start_exec = time.perf_counter()

    try:
        if session is None:
            resp = requests.request(method, url, data=payload, timeout=30)
        else:
            resp = session.request(method, url, data=payload, timeout=30)
    except Exception as e:
        return {"error": str(e), "status": None}

    end_exec = time.perf_counter()
    end_lat = time.time()

    mem_after = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    return {
        "latency_ms": (end_lat - start_lat) * 1000.0,
        "exec_ms": (end_exec - start_exec) * 1000.0,
        # user preference: only show how much was used (delta)
        "memory_mb": mem_after,
        "status": getattr(resp, 'status_code', None),
    }


def parse_task_ids_from_index(html: str) -> List[int]:
    import re
    ids = set()
    RE_EDIT = re.compile(r"/edit/(\d+)")
    for m in RE_EDIT.finditer(html):
        try:
            ids.add(int(m.group(1)))
        except Exception:
            pass
    RE_TD = re.compile(r"<td>\s*(\d+)\s*</td>", re.IGNORECASE)
    for m in RE_TD.finditer(html):
        try:
            ids.add(int(m.group(1)))
        except Exception:
            pass
    return sorted(ids)


def seed_tasks_and_get_ids(base_url: str, count: int = 1, session: Optional[requests.Session] = None) -> List[int]:
    s = session or requests.Session()
    # create tasks
    for i in range(count):
        try:
            s.post(f"{base_url}/add", data={"title": f"Seed {int(time.time())}-{i}"}, timeout=10)
        except Exception:
            pass

    # retry fetching index a few times to allow server side to update
    attempts = 8
    delay = 0.15
    for _ in range(attempts):
        try:
            r = s.get(f"{base_url}/", timeout=10)
            ids = parse_task_ids_from_index(r.text)
            if ids:
                return ids
        except Exception:
            pass
        time.sleep(delay)
        delay *= 1.3

    # final attempt
    try:
        r = s.get(f"{base_url}/", timeout=10)
        return parse_task_ids_from_index(r.text)
    except Exception:
        return []


def bulk_create(base_url: str, pid: Optional[int], count: int = 100, session: Optional[requests.Session] = None, verbose: bool = False):
    s = session or requests.Session()
    proc = psutil.Process(pid) if pid else None
    mem_before = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    start_lat = time.time()
    start_exec = time.perf_counter()

    prefix = f"bulk-{int(time.time())}"
    for i in range(count):
        try:
            s.post(f"{base_url}/add", data={"title": f"{prefix}-{i}"}, timeout=20)
        except Exception:
            pass

    end_exec = time.perf_counter()
    end_lat = time.time()

    mem_after = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    # try to collect ids created (best-effort)
    created_ids = []
    try:
        r = s.get(f"{base_url}/", timeout=10)
        all_ids = parse_task_ids_from_index(r.text)
        # assume the last `count` ids belong to our bulk run (best-effort)
        if len(all_ids) >= count:
            created_ids = all_ids[-count:]
        else:
            created_ids = all_ids
    except Exception:
        created_ids = []

    res = {
        "latency_ms": (end_lat - start_lat) * 1000.0,
        "exec_ms": (end_exec - start_exec) * 1000.0,
        "memory_delta_mb": mem_after,
        "created_count": len(created_ids) if created_ids else count,
    }
    return res


def bulk_update(base_url: str, pid: Optional[int], ids: Optional[List[int]] = None, count: int = 100, session: Optional[requests.Session] = None, verbose: bool = False):
    s = session or requests.Session()
    proc = psutil.Process(pid) if pid else None
    mem_before = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    start_lat = time.time()
    start_exec = time.perf_counter()

    targets = ids if ids else list(range(1, count + 1))
    updated = 0
    for i in targets:
        try:
            r = s.post(f"{base_url}/edit/{i}", data={"title": f"Updated {i}", "completed": 'on'}, timeout=5)
            if getattr(r, 'status_code', 0) in (200, 302, 201):
                updated += 1
        except Exception:
            pass

    end_exec = time.perf_counter()
    end_lat = time.time()
    mem_after = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    res = {
        "latency_ms": (end_lat - start_lat) * 1000.0,
        "exec_ms": (end_exec - start_exec) * 1000.0,
        "memory_delta_mb": mem_after,
        "updated_count": updated,
    }

    return res


def bulk_delete(base_url: str, pid: Optional[int], ids: Optional[List[int]] = None, count: int = 100, session: Optional[requests.Session] = None, verbose: bool = False):
    s = session or requests.Session()
    proc = psutil.Process(pid) if pid else None
    mem_before = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    start_lat = time.time()
    start_exec = time.perf_counter()

    targets = ids if ids else list(range(1, count + 1))
    deleted = 0
    for i in targets:
        try:
            r = s.post(f"{base_url}/delete/{i}", timeout=5)
            if getattr(r, 'status_code', 0) in (200, 302, 204):
                deleted += 1
        except Exception:
            pass

    end_exec = time.perf_counter()
    end_lat = time.time()
    mem_after = proc.memory_info().rss / (1024 * 1024) if proc else 0.0

    res = {
        "latency_ms": (end_lat - start_lat) * 1000.0,
        "exec_ms": (end_exec - start_exec) * 1000.0,
        "memory_delta_mb": mem_after,
        "deleted_count": deleted,
    }
    return res


def run_all(name: str, base_url: str, pid: Optional[int], bulk_count: int = 100, verbose: bool = False):
    """Run create/read/update/delete and bulk flows and return a structured result."""
    s = requests.Session()

    create_res = measure("CREATE", "POST", f"{base_url}/add", payload={"title": "Test"}, pid=pid, session=s)
    read_res = measure("READ", "GET", f"{base_url}/", pid=pid, session=s)

    # seed a task for update/delete
    ids = seed_tasks_and_get_ids(base_url, 1, session=s)
    if ids:
        tid = ids[-1]
        update_res = measure("UPDATE", "POST", f"{base_url}/edit/{tid}", payload={"title": "Updated", "completed": 'on'}, pid=pid, session=s)
        delete_res = measure("DELETE", "POST", f"{base_url}/delete/{tid}", pid=pid, session=s)
    else:
        update_res = {"error": "no id found for update"}
        delete_res = {"error": "no id found for delete"}

    # Bulk ops: create then update/delete the created ids
    bulk_create_res = bulk_create(base_url, pid, count=bulk_count, session=s, verbose=verbose)
    bulk_ids = bulk_create_res.get('created_ids') if verbose else None
    bulk_read_res = measure("BULK_READ", "GET", f"{base_url}/", pid=pid, session=s)
    bulk_update_res = bulk_update(base_url, pid, ids=bulk_ids, count=bulk_count, session=s, verbose=verbose)
    bulk_delete_res = bulk_delete(base_url, pid, ids=bulk_ids, count=bulk_count, session=s, verbose=verbose)

    return {
        "CREATE": create_res,
        "READ": read_res,
        "UPDATE": update_res,
        "DELETE": delete_res,
        "BULK_CREATE": bulk_create_res,
        "BULK_READ": bulk_read_res,
        "BULK_UPDATE": bulk_update_res,
        "BULK_DELETE": bulk_delete_res,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description='Simple benchmarks for Flask CRUD endpoints')
    p.add_argument('--flask-port', type=int, default=5000, help='Port where Flask app is listening')
    p.add_argument('--rust-port', type=int, default=8080, help='Port where Rust app is listening')
    p.add_argument('--auto', action='store_true', help='Auto-detect PIDs by listening port')
    p.add_argument('--out', type=str, default=None, help='Write results JSON to this file')
    p.add_argument('--verbose', action='store_true', help='Include verbose fields (IDs, memory before/after)')
    p.add_argument('--bulk-count', type=int, default=100, help='Number of tasks for bulk create/update/delete')
    args = p.parse_args()

    def find_pid_by_port(port: int) -> Optional[int]:
        try:
            conns = psutil.net_connections(kind='inet')
            for c in conns:
                try:
                    if c.laddr and getattr(c.laddr, 'port', None) == int(port) and (not hasattr(c, 'status') or c.status == 'LISTEN'):
                        if c.pid:
                            return c.pid
                except Exception:
                    continue
        except Exception:
            pass
        return None

    def find_pid_by_hint(hint_keywords=None) -> Optional[int]:
        hints = [h.lower() for h in (hint_keywords or [])]
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                name = (proc.info.get('name') or '').lower()
                cmd = ' '.join(proc.info.get('cmdline') or []).lower()
                if 'python' in name:
                    if any(h in cmd for h in hints):
                        return proc.info.get('pid')
            except Exception:
                continue
        return None

    flask_pid = None
    rust_pid = None

    if args.auto:
        flask_pid = find_pid_by_port(args.flask_port)
        rust_pid = find_pid_by_port(args.rust_port)

    if not flask_pid:
        print('Could not auto-detect Flask PID. Candidate python.exe processes:')
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                if 'python' in (proc.info.get('name') or '').lower():
                    print(proc.info.get('pid'), ' ', ' '.join(proc.info.get('cmdline') or []))
            except Exception:
                pass
        try:
            flask_pid = int(input('Enter Flask PID: '))
        except Exception:
            print('No Flask PID provided. Exiting.')
            sys.exit(1)

    if not rust_pid:
        rust_pid = find_pid_by_hint([str(args.rust_port), 'rust'])

    out = {}

    # Try Rust only if we have a PID
    if rust_pid:
        try:
            rust_result = run_all('RUST', f'http://127.0.0.1:{args.rust_port}', rust_pid, bulk_count=args.bulk_count, verbose=args.verbose)
        except Exception as e:
            rust_result = {'error': str(e)}
        out['RUST'] = rust_result

    try:
        flask_result = run_all('FLASK', f'http://127.0.0.1:{args.flask_port}', flask_pid, bulk_count=args.bulk_count, verbose=args.verbose)
    except Exception as e:
        flask_result = {'error': str(e)}
    out['FLASK'] = flask_result

    # print concise JSON to stdout
    print(json.dumps(out, indent=2))

    # write to file if requested
    if args.out:
        try:
            with open(args.out, 'w', encoding='utf-8') as fh:
                json.dump(out, fh, indent=2)
            print(f"Wrote results to {args.out}")
        except Exception as e:
            print('Failed to write output file:', e)

    def find_pid_by_hint(hint_keywords=None):
        # scan python processes and try to match cmdline hints
        hints = [h.lower() for h in (hint_keywords or [])]
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                name = (proc.info.get('name') or '').lower()
                cmd = ' '.join(proc.info.get('cmdline') or []).lower()
                if 'python' in name:
                    if any(h in cmd for h in hints):
                        return proc.info.get('pid')
            except Exception:
                continue
        return None

    flask_pid = None
    rust_pid = None

    if args.auto:
        flask_pid = find_pid_by_port(args.flask_port)
        rust_pid = find_pid_by_port(args.rust_port)

    # fallback to interactive prompts if detection failed
    if not flask_pid:
        print('Could not auto-detect Flask PID. Candidate python.exe processes:')
        for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
            try:
                if 'python' in (proc.info.get('name') or '').lower():
                    print(proc.info.get('pid'), ' ', ' '.join(proc.info.get('cmdline') or []))
            except Exception:
                pass
        try:
            flask_pid = int(input('Enter Flask PID: '))
        except Exception:
            print('No Flask PID provided. Exiting.')
            sys.exit(1)

    # rust is optional; only run if detected or provided
    if not rust_pid:
        rust_pid = find_pid_by_hint([str(args.rust_port), 'rust'])

    # run benchmarks
    if rust_pid:
        try:
            rust_result = run_all('RUST', f'http://127.0.0.1:{args.rust_port}', rust_pid)
        except Exception as e:
            rust_result = {'error': str(e)}
    else:
        rust_result = None

    try:
        flask_result = run_all('FLASK', f'http://127.0.0.1:{args.flask_port}', flask_pid)
    except Exception as e:
        flask_result = {'error': str(e)}

    out = { 'FLASK': flask_result }
    if rust_result is not None:
        out['RUST'] = rust_result

    print(json.dumps(out, indent=4))
