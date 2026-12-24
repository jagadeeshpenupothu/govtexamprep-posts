"""Runs the poster against stand-ins for Telegram, Instagram, YouTube and the site on this machine. Nothing leaves it."""
import contextlib, datetime as dt, hashlib, importlib, io, json, os, sys, tempfile, threading, unittest, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); IST = "+05:30"
class Net: pass
N = Net()
def reset():
    N.telegram, N.instagram, N.youtube, N.calls = [], [], [], []; N.mode = {}; N.containers = {}; N.ig_name = "acc"; N.yt = "@acc"
    N.pool = {"quant": [{"id": "q1", "qs": [{"q": "2 + 2?", "o": ["3", "4", "5", "6"], "a": 1, "w": "Two and two."}]}]}; N.refresh = 0
class H(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def out(s, code, body, ct="application/json", **h):
        b = body if isinstance(body, bytes) else json.dumps(body).encode(); s.send_response(code); s.send_header("Content-Type", ct); s.send_header("Content-Length", str(len(b)))
        for k, v in h.items(): s.send_header(k, v)
        s.end_headers(); s.wfile.write(b)
    def do(s):
        u = urllib.parse.urlsplit(s.path); body = s.rfile.read(int(s.headers.get("Content-Length") or 0)); q = dict(urllib.parse.parse_qsl(u.query)); N.calls.append((s.command, u.path)); p = u.path; m = N.mode
        if p.startswith("/tg/"):
            k = p.rsplit("/", 1)[1]
            if k == "getMe": return s.out(200, {"ok": True, "result": {"id": 9, "username": "x_bot"}})
            if k == "getChatMember": return s.out(200, {"ok": True, "result": {"can_post_messages": m.get("tg_admin", True)}})
            if m.get("tg") == "refuse": return s.out(400, {"ok": False, "description": "Bad Request: chat not found"})
            N.telegram.append((k, body))
            if m.get("tg") == "lost": return s.connection.close()
            return s.out(200, {"ok": True, "result": [{"message_id": 5}] if k == "sendMediaGroup" else {"message_id": 5}})
        if p == "/ig/refresh_access_token": N.refresh += 1; return s.out(200, {"access_token": "igNEW", "expires_in": 5184000})
        if p.startswith("/ig/"):
            if not s.headers.get("Authorization", "").startswith("Bearer ig"): return s.out(401, {"error": "auth"})
            k = p.split("/")[3:]
            if k == ["me"]: return s.out(200, {"data": [{"user_id": "77", "username": N.ig_name}]})
            if k[-1] == "content_publishing_limit": return s.out(200, {"data": [{"quota_usage": 1}]})
            if k[-1] == "media_publish":
                c = dict(urllib.parse.parse_qsl(body.decode()))["creation_id"]
                if m.get("ig") == "refuse": return s.out(400, {"error": "no"})
                N.instagram.append(N.containers[c]); return s.out(500, {}) if m.get("ig") == "500" else s.out(200, {"id": "m1"})
            if k[-1] == "media" and s.command == "POST": f = dict(urllib.parse.parse_qsl(body.decode())); i = f"c{len(N.containers)}"; N.containers[i] = f; return s.out(200, {"id": i})
            if k[-1] == "media": return s.out(200, {"data": [{"id": "old", "caption": f.get("caption")} for f in N.instagram]})
            return s.out(200, {"status_code": m.get("ig_status", "FINISHED")})
        if p == "/token": return s.out(200, {"access_token": "ytA", "scope": m.get("yt_scope", "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly")})
        if p == "/yt/youtube/v3/channels": return s.out(200, {"items": [{"id": "UCx", "snippet": {"customUrl": N.yt}, "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]})
        if p == "/yt/youtube/v3/playlistItems": return s.out(200, {"items": [{"snippet": {"title": v["snippet"]["title"], "resourceId": {"videoId": "v0"}}} for v in N.youtube]})
        if p == "/yt/upload/youtube/v3/videos" and s.command == "POST": N.meta = json.loads(body); return s.out(200, {}, Location=BASE + "/yt/session")
        if p == "/yt/session":
            N.youtube.append({**N.meta, "bytes": len(body)}); return s.out(503, {}) if m.get("yt") == "503" else s.out(200, {"id": "v1", "status": {"privacyStatus": "public"}})
        if p.startswith("/pool/"): return s.out(200, N.pool.get(p[6:-5], [])) if not m.get("site_down") else s.out(503, {})
        if p.startswith("/media/"):
            f = os.path.join(ROOT, p[7:]); b = open(f, "rb").read(); return s.out(200, b + (b"x" if m.get("bad_media") else b""), "image/jpeg" if f.endswith("jpg") else "video/mp4")
        s.out(404, {})
    do_GET = do_POST = do_PUT = do
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); BASE = f"http://127.0.0.1:{srv.server_port}"; threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update(TG_API=BASE + "/tg", IG_API=BASE + "/ig", YT_API=BASE + "/yt", GOOGLE_TOKEN=BASE + "/token", SITE=BASE, WAIT_SCALE="0", NO_GIT="1", TELEGRAM_BOT_TOKEN="tgSECRETtoken", INSTAGRAM_TOKEN="igSECRETtoken", YOUTUBE_CLIENT_ID="cid", YOUTUBE_CLIENT_SECRET="ytSECRETa", YOUTUBE_REFRESH_TOKEN="ytSECRETb")
os.environ.pop("GITHUB_ACTIONS", None); os.environ.pop("GITHUB_TOKEN", None)
ROOT = None
def make(at="2027-01-05T08:00:00+05:30"):
    global ROOT
    ROOT = tempfile.mkdtemp(); os.environ["POSTER_ROOT"] = ROOT; os.makedirs(ROOT + "/state"); posts = []
    def add(i, slot, when, imgs, as_, needs):
        d = f"{ROOT}/posts/{i}"; os.makedirs(d); sh = {}
        for f in imgs + ["short.mp4"]: b = f"{i}{f}".encode() * 9; open(f"{d}/{f}", "wb").write(b); sh[f] = hashlib.sha256(b).hexdigest()
        cap = f"caption {i}" + (" Quiz: (B) 4" if slot == "answers" else "")
        posts.append(dict(id=i, day=1, slot=slot, at=when, images=imgs, video="short.mp4", instagram_as=as_, needs=needs, sha256=sh, telegram=cap, instagram=cap, youtube=dict(title="title " + i, description="d"),
            questions=[dict(id="q1", file="quant", q="2 + 2?", o=["3", "4", "5", "6"], a="4", w="Two and two.", shown=["3", "4", "5", "6"], answer="B")]))
    add("a-quiz", "quiz", at, ["1.jpg"], "image", []); add("b-ans", "answers", "2027-01-06T13:00:00+05:30", ["1.jpg", "2.jpg"], "carousel", ["a-quiz"]); add("c-tricky", "tricky", "2027-01-06T20:00:00+05:30", ["1.jpg"], "reel", [])
    w = lambda f, x: json.dump(x, open(f"{ROOT}/{f}", "w"))
    w("posts/posts.json", posts); w("state/posted.json", {}); w("approved.json", {}); w("config.json", dict(live=True, start="2027-01-01T00:00:00+05:30", platforms=["telegram", "instagram", "youtube"], telegram_channel="@acc", instagram_account="acc", youtube_handle="acc", media_base=BASE + "/media"))
class T(unittest.TestCase):
    def setUp(s): reset(); make(); s.run_("approve", "1", "1")
    def run_(s, cmd, *a, now="2027-01-05T08:01:00" + IST, **env):
        os.environ["FAKE_NOW"] = now; import poster; poster = importlib.reload(poster); o = io.StringIO()
        with contextlib.redirect_stdout(o): c = {"run": poster.run, "keys": poster.keys, "check": poster.check, "approve": poster.approve}[cmd](*a)
        s.text = o.getvalue(); s.assertNotIn("SECRET", s.text); return c
    def st(s, i, p): return json.load(open(ROOT + "/state/posted.json")).get(i, {}).get(p, {})
    def n(s): return len(N.telegram), len(N.instagram), len(N.youtube)
    def edit(s, f, fn): x = json.load(open(f"{ROOT}/{f}")); fn(x); json.dump(x, open(f"{ROOT}/{f}", "w"))
    def test_posts_once_on_each(s):
        s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (1, 1, 1)); s.assertEqual(N.youtube[0]["status"]["privacyStatus"], "public")
        for _ in range(3): s.run_("run", now="2027-01-05T09:11:00" + IST)
        s.assertEqual(s.n(), (1, 1, 1))
    def test_switched_off(s): s.edit("config.json", lambda c: c.update(live=False)); s.run_("run"); s.assertEqual(N.calls, [])
    def test_not_approved(s): s.edit("approved.json", lambda a: a.clear()); s.assertEqual(s.run_("run"), 1); s.assertEqual(s.n(), (0, 0, 0))
    def test_changed_after_approval(s): s.edit("posts/posts.json", lambda p: p[0].update(telegram="other words")); s.run_("run"); s.assertEqual(s.n(), (0, 0, 0))
    def test_file_changed(s): open(ROOT + "/posts/a-quiz/1.jpg", "ab").write(b"z"); s.run_("run"); s.assertEqual(s.n(), (0, 0, 0))
    def test_answer_corrected_on_site(s): N.pool["quant"][0]["qs"][0]["a"] = 2; s.assertEqual(s.run_("run"), 1); s.assertEqual(s.n(), (0, 0, 0)); s.assertIn("changed on the site", s.text)
    def test_question_taken_down(s): N.pool["quant"].clear(); s.run_("run"); s.assertEqual(s.n(), (0, 0, 0))
    def test_site_down_then_back(s): N.mode["site_down"] = 1; s.run_("run"); s.assertEqual(s.n(), (0, 0, 0)); N.mode.clear(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_instagram_unclear_but_posted(s): N.mode["ig"] = "500"; s.assertEqual(s.run_("run"), 1); N.mode.clear(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1)); s.assertEqual(s.st("a-quiz", "instagram")["status"], "done")
    def test_instagram_refused_then_ok(s): N.mode["ig"] = "refuse"; s.run_("run"); s.assertEqual(s.n(), (1, 0, 1)); N.mode.clear(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_youtube_unclear_but_posted(s): N.mode["yt"] = "503"; s.run_("run"); N.mode.clear(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_telegram_lost_answer_is_never_resent(s): N.mode["tg"] = "lost"; s.run_("run"); N.mode.clear(); s.run_("run"); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1)); s.assertEqual(s.st("a-quiz", "telegram")["status"], "held")
    def test_telegram_refused_then_ok(s): N.mode["tg"] = "refuse"; s.run_("run"); s.assertEqual(s.n(), (0, 1, 1)); N.mode.clear(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_stops_after_four_refusals(s): 
        N.mode["ig"] = "refuse"
        for _ in range(6): s.run_("run")
        s.assertEqual(s.st("a-quiz", "instagram")["status"], "held")
    def test_wrong_account(s): N.ig_name = "someoneelse"; N.yt = "@other"; s.run_("run"); s.assertEqual(s.n(), (1, 0, 0))
    def test_wrong_picture_at_public_address(s): N.mode["bad_media"] = 1; s.run_("run"); s.assertEqual(s.n(), (1, 0, 1))
    def test_no_answer_without_its_question(s): s.assertEqual(s.run_("run", now="2027-01-06T13:00:30" + IST), 1); s.assertEqual(s.n(), (0, 0, 0))
    def test_whole_two_days(s):
        for t in ("05T07:38:00", "05T08:17:00", "06T12:38:00", "06T13:17:00", "06T19:38:00"): s.run_("run", now="2027-01-" + t + IST)
        s.assertEqual(s.n(), (3, 3, 3)); s.assertEqual([k for k, _ in N.telegram], ["sendPhoto", "sendMediaGroup", "sendPhoto"]); s.assertEqual([c.get("media_type") for c in N.instagram], [None, "CAROUSEL", "REELS"])
    def test_too_late_is_skipped(s): s.assertEqual(s.run_("run", now="2027-01-05T11:30:00" + IST), 1); s.assertEqual(s.n(), (0, 0, 0)); s.assertIn("did not go out", s.text); s.assertEqual(s.run_("run", now="2027-01-05T11:40:00" + IST), 0)
    def test_nothing_before_start(s): s.edit("config.json", lambda c: c.update(start="2027-01-05T12:00:00" + IST)); s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (0, 0, 0))
    @contextlib.contextmanager
    def without(s, *names):
        old = {k: os.environ.pop(k) for k in names}
        try: yield
        finally: os.environ.update(old)
    def test_missing_key_is_left_out_quietly(s):
        with s.without("INSTAGRAM_TOKEN", "YOUTUBE_REFRESH_TOKEN"):
            s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (1, 0, 0)); s.assertEqual(s.st("a-quiz", "instagram"), {"status": "skipped"}); s.assertNotIn("PROBLEMS", s.text)
            s.assertEqual(s.run_("run", now="2027-01-05T11:30:00" + IST), 0); s.assertNotIn("PROBLEMS", s.text)
            s.assertFalse([c for c in N.calls if c[1].startswith(("/ig", "/yt", "/token"))]); s.assertEqual(s.run_("keys"), 0); s.assertIn("NOT YET instagram", s.text)
    def test_new_key_joins_at_the_next_slot(s):
        with s.without("INSTAGRAM_TOKEN", "YOUTUBE_REFRESH_TOKEN"): s.run_("run")
        s.assertEqual(s.run_("run", now="2027-01-05T08:30:00" + IST), 0); s.assertEqual(s.n(), (1, 0, 0))                    # key in half an hour later: the old quiz is not sent
        s.assertEqual(s.run_("run", now="2027-01-06T13:00:30" + IST), 0); s.assertEqual(s.n(), (2, 0, 0)); s.assertEqual(s.st("b-ans", "youtube"), {"status": "skipped"})   # no answer where the question never was
        s.assertEqual(s.run_("run", now="2027-01-06T20:00:30" + IST), 0); s.assertEqual(s.n(), (3, 1, 1)); s.assertNotIn("PROBLEMS", s.text)
    def test_new_key_with_no_run_since_the_slot(s):
        with s.without("INSTAGRAM_TOKEN"): s.run_("run", now="2027-01-04T20:00:00" + IST)
        s.assertEqual(s.run_("run", now="2027-01-05T08:20:00" + IST), 0); s.assertEqual(s.n(), (1, 0, 1)); s.assertEqual(s.st("a-quiz", "instagram"), {"status": "skipped"})
    def test_key_that_disappears_is_reported_once(s):
        s.run_("run")
        with s.without("INSTAGRAM_TOKEN"): s.assertEqual(s.run_("run", now="2027-01-05T09:11:00" + IST), 1); s.assertEqual(s.run_("run", now="2027-01-05T09:30:00" + IST), 0)
    def test_answers_to_a_question_from_before_the_start(s):
        s.edit("config.json", lambda c: c.update(start="2027-01-05T12:00:00" + IST)); s.assertEqual(s.run_("run", now="2027-01-06T13:00:30" + IST), 0); s.assertEqual(s.n(), (0, 0, 0))
    def test_never_send(s):
        s.edit("config.json", lambda c: c.update(never_send=["a-quiz"])); s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (0, 0, 0))
        s.edit("approved.json", lambda a: a.clear()); s.run_("approve", "1", "1"); s.assertNotIn("a-quiz", json.load(open(ROOT + "/approved.json")))
    def test_day_1_quiz_can_never_go_out_again(s):
        """The real config.json and the real record, with the record both present and lost."""
        top = os.path.dirname(HERE); real = json.load(open(top + "/state/posted.json")); s.assertEqual([real["day01-quiz"][k]["status"] for k in ("telegram", "instagram", "youtube")], ["done"] * 3); never = json.load(open(top + "/config.json"))["never_send"]
        for record, nev in ((real, never), ({}, never), (real, [])):
            reset(); make("2026-12-25T08:00:00" + IST); os.rename(ROOT + "/posts/a-quiz", ROOT + "/posts/day01-quiz"); s.edit("posts/posts.json", lambda p: p[0].update(id="day01-quiz")); s.run_("approve", "1", "1")
            s.edit("config.json", lambda c: c.update(start="2026-12-25T00:00:00" + IST, never_send=nev)); s.edit("state/posted.json", lambda x: x.update(record))
            for t in ("25T07:38:00", "25T08:17:00", "25T10:59:00", "25T13:17:00", "26T08:00:00"): s.run_("run", now="2026-12-" + t + IST)
            s.assertEqual(s.n(), (0, 0, 0))
    def test_instagram_key_renews_and_stays_locked(s):
        s.run_("run"); s.assertEqual(N.refresh, 0); s.run_("run", now="2027-01-13T08:01:00" + IST); s.assertEqual(N.refresh, 1); s.run_("run", now="2027-01-13T09:01:00" + IST); s.assertEqual(N.refresh, 1)
        b = open(ROOT + "/state/instagram-token.enc", "rb").read(); s.assertNotIn(b"igNEW", b); import poster; s.assertEqual(poster.ig_token(), "igNEW")
    def test_key_test_posts_nothing(s): s.assertEqual(s.run_("keys"), 0); s.assertEqual(s.n(), (0, 0, 0)); s.assertEqual(s.run_("check"), 0); s.assertEqual(s.n(), (0, 0, 0)); s.assertFalse([c for c in N.calls if c[0] != "GET" and c[1] != "/token"])
    def test_wrong_channel_id(s): s.edit("config.json", lambda c: c.update(youtube_channel_id="UCother")); s.run_("run"); s.assertEqual(s.n(), (1, 1, 0)); s.edit("config.json", lambda c: c.update(youtube_channel_id="UCx")); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_key_that_may_not_upload(s): N.mode["yt_scope"] = "https://www.googleapis.com/auth/youtube.readonly"; s.assertEqual(s.run_("keys"), 1); s.assertIn("may not upload", s.text)
    def test_key_test_finds_a_problem(s): N.mode["tg_admin"] = False; s.assertEqual(s.run_("keys"), 1); s.assertIn("FAIL telegram", s.text)
if __name__ == "__main__": unittest.main(verbosity=1)
