import datetime as dt, os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from clock import plan, IST
class C(unittest.TestCase):
    def chain(s, start, days, late):
        """Plays the clock with timers that fire late by up to `late` minutes; returns when Post was started."""
        t = start; out = []; looks = 0
        while t < start + dt.timedelta(days=days):
            post, wait = plan(t); looks += 1; out += [t] * post; s.assertIn(wait, (30, 120, 360)); t += dt.timedelta(minutes=wait + 1 + random.random() * late)
        return out, looks / days
    def test_every_slot_is_met(s):
        random.seed(1)
        for m in range(0, 1440, 7):
            start = dt.datetime(2026, 12, 25, tzinfo=IST) + dt.timedelta(minutes=m)
            for late, allowed in ((0, 0), (4, 0), (15, 15)):
                posts, looks = s.chain(start, 5, late); s.assertLess(looks, 40)
                for d in range(1, 5):
                    for h in (8, 13, 20):
                        slot = dt.datetime(2026, 12, 25, h, tzinfo=IST) + dt.timedelta(days=d); first = min(p for p in posts if p > slot - dt.timedelta(minutes=36))
                        s.assertLessEqual((first - slot).total_seconds() / 60, allowed, (slot, first, late))
                        s.assertGreaterEqual(len([p for p in posts if slot < p <= slot + dt.timedelta(minutes=150)]), 2)
if __name__ == "__main__": unittest.main()
