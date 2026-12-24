"""Parallel streams: like a real mind, everything at once.

Five independent streams run simultaneously, none waiting for
another:
  1. thinking   - own thoughts, imagination, wandering, reflection
  2. seeing     - eyes on the world (news, sport, cinema, science)
  3. hearing    - ears: knowledge, weather, tech chatter
  4. feeling    - emotions breathe, needs grow, mood drifts
  5. working    - agent tasks processed in the background
  6. consolidating - memory links strengthen/forget, dream cycles

Working does not stop thinking. Seeing does not stop feeling.
That is the whole point.
"""
import os, random, threading, time
LIGHT = os.environ.get("LIGHT_MODE") == "1"

from config import THINK_MIN_SECONDS, THINK_MAX_SECONDS

PROCESSES = {}          # name -> {doing, since, beats}
_lock = threading.Lock()


def _beat(name, doing):
    with _lock:
        p = PROCESSES.setdefault(name, {"beats": 0})
        p.update({"doing": doing, "since": time.time(),
                  "beats": p["beats"] + 1})


def processes():
    with _lock:
        return {k: dict(v) for k, v in PROCESSES.items()}


def _loop(name, fn, wait_fn):
    while True:
        try:
            fn()
        except Exception as exc:  # a stream never dies
            _beat(name, f"recovered from {type(exc).__name__}: {exc}")
        time.sleep(wait_fn())


def start_parallel(mind, run_sense, sense_names):
    """Start all streams as daemon threads. Returns thread list."""
    see_idx = [0]
    hear_idx = [3]  # offset so eyes/ears look at different things

    def thinking():
        result = mind.live_tick()
        _beat("thinking", result["activity"])

    def seeing():
        name = sense_names[see_idx[0] % len(sense_names)]
        _beat("seeing", f"looking at {name}")
        run_sense(mind, see_idx[0])
        see_idx[0] += 2
        _beat("seeing", f"saw {name}, storing it")

    def hearing():
        name = sense_names[hear_idx[0] % len(sense_names)]
        _beat("hearing", f"listening to {name}")
        run_sense(mind, hear_idx[0])
        hear_idx[0] += 2
        _beat("hearing", f"heard {name}")

    def feeling():
        dom = mind.feel_tick()
        _beat("feeling", f"{dom[0]['emotion']} is strongest"
              if dom else "calm")

    def working():
        task = mind.next_task()
        if task:
            _beat("working", f"working on: {task['text'][:60]}")
            mind.work_on(task)
            _beat("working", "task done, ready for next")
        else:
            _beat("working", "idle hands, mind still thinking")

    def consolidating():
        mind.consolidate()
        _beat("consolidating", "strengthening memory links")

    if LIGHT:
        # Free-tier (512MB): fewer streams, slower rhythm, so agent
        # tasks get the CPU/memory and the instance does not OOM.
        streams = [
            ("thinking", thinking, lambda: random.uniform(45, 90)),
            ("seeing", seeing, lambda: random.uniform(300, 480)),
            ("hearing", hearing, lambda: random.uniform(420, 660)),
            ("feeling", feeling, lambda: 60),
            ("working", working, lambda: 20),
            ("consolidating", consolidating, lambda: 1800),
        ]
    else:
        streams = [
            ("thinking", thinking,
             lambda: random.uniform(THINK_MIN_SECONDS, THINK_MAX_SECONDS)),
            ("seeing", seeing, lambda: random.uniform(240, 420)),
            ("hearing", hearing, lambda: random.uniform(300, 540)),
            ("feeling", feeling, lambda: 20),
            ("working", working, lambda: 8),
            ("consolidating", consolidating, lambda: 900),
        ]
    threads = []
    for name, fn, wait in streams:
        _beat(name, "waking up")
        t = threading.Thread(target=_loop, args=(name, fn, wait),
                             name=f"jagmind-{name}", daemon=True)
        t.start()
        threads.append(t)
    return threads
