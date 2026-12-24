"""Parallel streams feeding the one cognitive loop."""
import os, random, threading, time
LIGHT=os.environ.get("LIGHT_MODE")=="1"
PROCESSES={}; _lock=threading.Lock()
def _beat(name,doing):
    with _lock:
        p=PROCESSES.setdefault(name,{"beats":0})
        p.update({"doing":doing,"since":time.time(),"beats":p["beats"]+1})
def processes():
    with _lock: return dict(PROCESSES)
def start_parallel(mind):
    def loop(name,fn,delay):
        while True:
            try:
                _beat(name,fn())
            except Exception as e:
                _beat(name,f"error: {str(e)[:80]}")
            time.sleep(delay() if callable(delay) else delay)
    streams=[
      ("thinking",lambda: mind.tick()["activity"],
       lambda: random.uniform(45,90) if LIGHT else random.uniform(14,38)),
      ("seeing",lambda: str(mind.sense_once().get("sense")),
       lambda: random.uniform(300,480)),
      ("feeling",lambda: mind.feelings.express(),60 if LIGHT else 20),
      ("consolidating",lambda: f"dream replay {mind.dream()['replayed_links']}",
       1800 if LIGHT else 900),
    ]
    for name,fn,delay in streams:
        threading.Thread(target=loop,args=(name,fn,delay),daemon=True).start()
