#!/usr/bin/env python3
"""Decides when the next look is due, so posts start on time even when GitHub's own timer is late.

GitHub starts timed runs hours late or not at all. A run of clock.yml waits in an environment whose wait timer GitHub keeps
(nothing runs meanwhile), then starts the next clock run. Near a slot it also starts Post, which never sends anything twice.
"""
import datetime as dt, os, sys
IST = dt.timezone(dt.timedelta(hours=5, minutes=30)); SLOTS = (8, 13, 20)
TIMERS = (360, 120, 30)      # the environments wait-360, wait-120 and wait-30
EARLY, AFTER = 35, 100       # start Post this many minutes before a slot, and again until this long after it
def plan(t):
    """(start Post now?, minutes to wait before the next look)"""
    t = t.astimezone(IST); day = t.replace(hour=0, minute=0, second=0, microsecond=0)
    at = [day + dt.timedelta(days=d, hours=h) for d in (-1, 0, 1) for h in SLOTS]
    left = min((a - t).total_seconds() / 60 for a in at if a > t); since = min((t - a).total_seconds() / 60 for a in at if a <= t)
    wait = 30 if left <= EARLY or since <= AFTER else next(m for m in TIMERS if m <= left - 5)
    return left <= EARLY or since <= AFTER, wait
if __name__ == "__main__":
    now = dt.datetime.now(dt.timezone.utc)
    if sys.argv[1] == "plan":
        cfg_end = dt.datetime(2027, 3, 1, 0, 0, tzinfo=IST); post, wait = plan(now); go = now < cfg_end
        out = f"post={str(post and go).lower()}\nwait={wait if go else 0}\nat={int(now.timestamp())}\n"; print(out)
        open(os.environ["GITHUB_OUTPUT"], "a").write(out)
    else:      # waited AT MINUTES: did the timer really hold this run? If not, stop rather than start runs without end
        took = (now.timestamp() - int(sys.argv[2])) / 60; print(f"waited {took:.0f} of {sys.argv[3]} min")
        if took < int(sys.argv[3]) - 2: sys.exit("::error::The wait timer is not set on this environment, so the clock stops here. Set it in Settings > Environments.")
