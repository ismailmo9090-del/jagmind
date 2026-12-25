"""Parallel streams feeding the one cognitive loop.

Streams yield to live requests: a thinking/consolidating tick
that starts while an agent request is in flight waits for a
quiet moment (bounded, so the mind never starves), instead of
competing for the GIL and the store lock mid-request. Streams
also start staggered so their first ticks do not align."""
import os, random, threading, time
LIGHT=os.environ.get("LIGHT_MODE")=="1"
PROCESSES={}; _lock=threading.Lock()
def _beat(name,doing):
    with _lock:
        p=PROCESSES.setdefault(name,{"beats":0})
        p.update({"doing":doing,"since":time.time(),"beats":p["beats"]+1})
def processes():
    with _lock: return dict(PROCESSES)
def _yield_to_requests(mind, cap=15.0):
    """Wait (bounded) until no request is in flight."""
    waited=0.0
    while mind.requests_inflight()>0 and waited<cap:
        time.sleep(0.2); waited+=0.2
    return waited
def start_parallel(mind):
    def loop(name,fn,delay,heavy=False,stagger=0.0):
        if stagger: time.sleep(stagger)
        while True:
            try:
                if heavy: _yield_to_requests(mind)
                _beat(name,fn())
            except Exception as e:
                _beat(name,f"error: {str(e)[:80]}")
            time.sleep(delay() if callable(delay) else delay)
    streams=[
      ("thinking",lambda: mind.tick()["activity"],
       lambda: random.uniform(45,90) if LIGHT else random.uniform(14,38),
       True, 2.0),
      ("seeing",lambda: str(mind.sense_once().get("sense")),
       lambda: random.uniform(300,480), True, 20.0),
      ("feeling",lambda: mind.feelings.express(),60 if LIGHT else 20,
       False, 5.0),
      ("consolidating",lambda: f"dream replay {mind.dream()['replayed_links']}",
       1800 if LIGHT else 900, True, 60.0),
    ]
    for name,fn,delay,heavy,stagger in streams:
        threading.Thread(target=loop,args=(name,fn,delay,heavy,stagger),
                         daemon=True).start()
