import time
import psutil
import requests
import json

# -----------------------------
# Measure single HTTP request
# -----------------------------
def measure(name, method, url, payload=None, pid=None):
    process = psutil.Process(pid) if pid else None
    mem_before = process.memory_info().rss / (1024*1024) if process else 0

    start_lat = time.time()
    start_exec = time.perf_counter()

    response = requests.request(method, url, json=payload)

    end_exec = time.perf_counter()
    end_lat = time.time()
    mem_after = process.memory_info().rss / (1024*1024) if process else 0

    return {
        "latency_ms": (end_lat - start_lat) * 1000,
        "exec_ms": (end_exec - start_exec) * 1000,
        "memory_mb": mem_after,   # total memory of Flask process
        "status": response.status_code
    }

# -----------------------------
# Bulk operations
# -----------------------------
def bulk_create(base_url, pid, count=100):
    tasks = [{"title": f"Task {i}"} for i in range(1, count+1)]
    return measure("BULK_CREATE", "POST", f"{base_url}/bulk/create", payload=tasks, pid=pid)

def bulk_read(base_url, pid, count=100):
    ids = list(range(1, count+1))
    return measure("BULK_READ", "POST", f"{base_url}/bulk/read", payload=ids, pid=pid)

def bulk_update(base_url, pid, count=100):
    updates = [{"id": i, "title": f"Updated {i}", "completed": True} for i in range(1, count+1)]
    return measure("BULK_UPDATE", "PUT", f"{base_url}/bulk/update", payload=updates, pid=pid)

def bulk_delete(base_url, pid, count=100):
    ids = list(range(1, count+1))
    return measure("BULK_DELETE", "DELETE", f"{base_url}/bulk/delete", payload=ids, pid=pid)

# -----------------------------
# Run all benchmarks
# -----------------------------
def run_all(name, base_url, pid):
    print(f"====== Testing {name} (PID {pid}) ======")
    return {
        # Single CRUD
        "CREATE": measure("CREATE", "POST", f"{base_url}/create", payload={"title": "Test"}, pid=pid),
        "READ": measure("READ", "GET", f"{base_url}/", pid=pid),
        "UPDATE": measure("UPDATE", "PUT", f"{base_url}/1", payload={"title": "Updated", "completed": True}, pid=pid),
        "DELETE": measure("DELETE", "DELETE", f"{base_url}/1", pid=pid),

        # Bulk CRUD
        "BULK_CREATE": bulk_create(base_url, pid),
        "BULK_READ": bulk_read(base_url, pid),
        "BULK_UPDATE": bulk_update(base_url, pid),
        "BULK_DELETE": bulk_delete(base_url, pid)
    }

# -----------------------------
# Main
# -----------------------------
if __name__ == "__main__":
    # Flask PID from task manager or use psutil to find by port
    flask_pid = int(input("Enter Flask PID: "))
    flask_result = run_all("FLASK", "http://127.0.0.1:5000", flask_pid)
    print(json.dumps({"FLASK": flask_result}, indent=4))
