"""
jobs.py: long tasks (like converting a video) run in the background, one at a time, so Scarlett can keep chatting.

    job = jobs.submit("Convert Holiday.mkv to mp4", work)      work(job) does the task; it can set job.percent / job.proc
    jobs.wait(job, 20)          wait up to 20 s (handy for quick ones: answer straight away if it's already done)
    jobs.recent()               the last jobs, newest first
    jobs.cancel(id)             stop one (its half-made file is removed by the work function)
    jobs.listeners.append(fn)   fn(job) is called when a job finishes (the PC window and the phone show a message)
"""
import itertools, queue, threading, time, traceback
import logs

log = logs.get(__name__)
_ids = itertools.count(1)
_q = queue.Queue()
_all = []
_lock = threading.Lock()
listeners = []

class Cancelled(Exception): pass

class Job:
    def __init__(self, title, work, kind="convert"):
        self.id, self.title, self.work, self.kind = next(_ids), title, work, kind
        self.status, self.percent, self.message, self.result = "waiting", 0.0, "", None
        self.added, self.started, self.ended = time.time(), None, None
        self.proc, self.cancelled, self.done = None, False, threading.Event()

    def check(self):
        if self.cancelled: raise Cancelled()

    def describe(self):
        if self.status == "running": return f"#{self.id} {self.title}: {self.percent:.0f}%"
        if self.status == "done": return f"#{self.id} {self.title}: done. {self.message}"
        if self.status == "failed": return f"#{self.id} {self.title}: didn't work. {self.message}"
        return f"#{self.id} {self.title}: {self.status}"

def _worker():
    while True:
        job = _q.get()
        if job.cancelled: job.status = "cancelled"; job.done.set(); continue
        job.status, job.started = "running", time.time()
        log.info("job %d started: %s", job.id, job.title)
        try:
            job.result = job.work(job); job.status = "done"
        except Cancelled:
            job.status, job.message = "cancelled", "Stopped."
        except Exception as e:
            job.status, job.message = "failed", str(e)[:600]
            log.error("job %d failed:\n%s", job.id, traceback.format_exc())
        job.ended, job.proc = time.time(), None
        log.info("job %d %s in %.1fs: %s", job.id, job.status, job.ended - job.started, job.message[:200])
        job.done.set()
        for fn in list(listeners):
            try: fn(job)
            except Exception: log.exception("job listener failed")

threading.Thread(target=_worker, name="jobs", daemon=True).start()

def submit(title, work, kind="convert"):
    job = Job(title, work, kind)
    with _lock: _all.append(job); del _all[:-50]
    _q.put(job); return job

def wait(job, seconds): job.done.wait(seconds); return job.done.is_set()

def recent(n=10):
    with _lock: return list(reversed(_all))[:n]

def get(job_id):
    with _lock: return next((j for j in _all if j.id == int(job_id)), None)

def cancel(job_id):
    j = get(job_id)
    if not j or j.status in ("done", "failed", "cancelled"): return None
    j.cancelled = True
    if j.proc:
        try: j.proc.kill()
        except Exception: pass
    return j

def busy(): return any(j.status in ("waiting", "running") for j in recent(50))
