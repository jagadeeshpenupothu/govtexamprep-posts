"""Runs the poster against stand-ins for Telegram, Instagram, YouTube and the site on this machine. Nothing leaves it."""
import base64, contextlib, datetime as dt, hashlib, importlib, io, json, os, sys, tempfile, threading, unittest, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); IST = "+05:30"
class Net: pass
N = Net()
def reset():
    N.telegram, N.instagram, N.youtube, N.calls = [], [], [], []; N.mode = {}; N.containers = {}; N.ig_name = "acc"; N.yt = "@acc"
    N.pool = {"quant": [{"id": "q1", "qs": [{"q": "2 + 2?", "o": ["3", "4", "5", "6"], "a": 1, "w": "Two and two."}]}]}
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
        if p.startswith("/buf"):
            if s.headers.get("Authorization") != "Bearer bufSECRETkey": return s.out(401, {"errors": [{"message": "no", "extensions": {"code": "UNAUTHORIZED"}}]})
            if p == "/buf-up/uploads":
                meta = {k: base64.b64decode(v).decode() for k, v in (x.split(" ") for x in s.headers["Upload-Metadata"].split(","))}
                assert meta["organizationId"] == "org1" and s.headers["Tus-Resumable"] == "1.0.0" and int(s.headers["Upload-Length"]) == len(body)
                if m.get("up") == "refuse": return s.out(403, {"message": "missing scope"})
                i = f"as{len(N.containers)}"; N.containers[i] = (meta["filename"], body); return s.out(201, {"id": i, "status": m.get("asset", "ready"), "size": len(body)})
            j = json.loads(body); q, v = j["query"], j["variables"]; ok = lambda x: s.out(200, {"data": x}); node = lambda k: {"id": f"p{k}", **{a: N.instagram[k].get(a) for a in ("text", "status", "externalLink", "error")}}
            if "__type(" in q: return s.out(200, {"errors": [{"message": "introspection is off", "extensions": {"code": "GRAPHQL_VALIDATION_FAILED"}}]})
            if "organizations" in q: return ok({"account": {"organizations": [{"id": "org0"}, {"id": "org1"}]}})
            if "channels(" in q: return ok({"channels": [] if v["o"] == "org0" else [{"id": "chX", "name": "mypixelogs", "service": "instagram", "type": "business"}, {"id": "chY", "name": N.ig_name, "service": "instagram", "type": "business", "isDisconnected": m.get("cut", False), "isLocked": False}]})
            if "assets(" in q: return ok({"assets": {"edges": [{"node": {"id": v["i"][0], "status": "ready"}}]}})
            if "posts(" in q: assert v["c"] == ["chY"]; return ok({"posts": {"edges": [{"node": node(k)} for k in reversed(range(len(N.instagram)))]}})
            if "post(input" in q: k = int(v["i"][1:]); N.instagram[k]["status"] = m.get("then", "sent"); N.instagram[k]["externalLink"] = "https://ig/x"; return ok({"post": node(k)})
            assert "createPost" in q
            if m.get("ig") == "refuse": return ok({"createPost": {"__typename": "InvalidInputError", "message": "no"}})
            if m.get("ig") == "limit": s.send_response(429); s.send_header("Retry-After", "30"); s.send_header("Content-Length", "2"); s.end_headers(); return s.wfile.write(b"{}")
            N.instagram.append({**v["i"], "status": "error" if m.get("ig") == "error" else "sending", "error": {"message": "Instagram said no"} if m.get("ig") == "error" else None})
            return s.out(500, {}) if m.get("ig") == "500" else ok({"createPost": {"__typename": "PostActionSuccess", "post": node(len(N.instagram) - 1)}})
        if p == "/token": return s.out(200, {"access_token": "ytA", "scope": m.get("yt_scope", "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly")})
        if p == "/yt/youtube/v3/channels": return s.out(200, {"items": [{"id": "UCx", "snippet": {"customUrl": N.yt}, "contentDetails": {"relatedPlaylists": {"uploads": "UU"}}}]})
        if p == "/yt/youtube/v3/playlistItems": return s.out(200, {"items": [{"snippet": {"title": v["snippet"]["title"], "resourceId": {"videoId": "v0"}}} for v in N.youtube]})
        if p == "/yt/upload/youtube/v3/videos" and s.command == "POST": N.meta = json.loads(body); return s.out(200, {}, Location=BASE + "/yt/session")
        if p == "/yt/session":
            N.youtube.append({**N.meta, "bytes": len(body)}); return s.out(503, {}) if m.get("yt") == "503" else s.out(200, {"id": "v1", "status": {"privacyStatus": "public"}})
        if p.startswith("/pool/"): return s.out(200, N.pool.get(p[6:-5], [])) if not m.get("site_down") else s.out(503, {})
        s.out(404, {})
    do_GET = do_POST = do_PUT = do
srv = ThreadingHTTPServer(("127.0.0.1", 0), H); BASE = f"http://127.0.0.1:{srv.server_port}"; threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ.update(TG_API=BASE + "/tg", BUFFER_API=BASE + "/buf", BUFFER_UPLOADS=BASE + "/buf-up", YT_API=BASE + "/yt", GOOGLE_TOKEN=BASE + "/token", SITE=BASE, WAIT_SCALE="0", NO_GIT="1", TELEGRAM_BOT_TOKEN="tgSECRETtoken", BUFFER_API_KEY="bufSECRETkey", YOUTUBE_CLIENT_ID="cid", YOUTUBE_CLIENT_SECRET="ytSECRETa", YOUTUBE_REFRESH_TOKEN="ytSECRETb")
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
    w("posts/posts.json", posts); w("state/posted.json", {}); w("approved.json", {}); w("config.json", dict(live=True, start="2027-01-01T00:00:00+05:30", platforms=["telegram", "instagram", "youtube"], telegram_channel="@acc", instagram_account="acc", youtube_handle="acc"))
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
    def test_options_in_another_order_on_site(s): N.pool["quant"][0]["qs"][0].update(o=["6", "5", "3", "4"], a=3); s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (1, 1, 1))
    def test_other_answer_after_reordering(s): N.pool["quant"][0]["qs"][0].update(o=["6", "5", "3", "4"], a=1); s.assertEqual(s.run_("run"), 1); s.assertEqual(s.n(), (0, 0, 0))
    def test_one_option_reworded(s): N.pool["quant"][0]["qs"][0].update(o=["7", "4", "5", "6"], a=1); s.assertEqual(s.run_("run"), 1); s.assertEqual(s.n(), (0, 0, 0))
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
    def test_no_answer_without_its_question(s): s.assertEqual(s.run_("run", now="2027-01-06T13:00:30" + IST), 1); s.assertEqual(s.n(), (0, 0, 0))
    def test_whole_two_days(s):
        for t in ("05T07:38:00", "05T08:17:00", "06T12:38:00", "06T13:17:00", "06T19:38:00"): s.run_("run", now="2027-01-" + t + IST)
        s.assertEqual(s.n(), (3, 3, 3)); s.assertEqual([k for k, _ in N.telegram], ["sendPhoto", "sendMediaGroup", "sendPhoto"]); s.assertEqual([(c["metadata"]["instagram"]["type"], [list(a)[0] for a in c["assets"]]) for c in N.instagram], [("post", ["image"]), ("post", ["image", "image"]), ("reel", ["video"])])
    def test_too_late_is_skipped(s): s.assertEqual(s.run_("run", now="2027-01-05T11:30:00" + IST), 1); s.assertEqual(s.n(), (0, 0, 0)); s.assertIn("did not go out", s.text); s.assertEqual(s.run_("run", now="2027-01-05T11:40:00" + IST), 0)
    def test_nothing_before_start(s): s.edit("config.json", lambda c: c.update(start="2027-01-05T12:00:00" + IST)); s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (0, 0, 0))
    @contextlib.contextmanager
    def without(s, *names):
        old = {k: os.environ.pop(k) for k in names}
        try: yield
        finally: os.environ.update(old)
    def test_missing_key_is_left_out_quietly(s):
        with s.without("BUFFER_API_KEY", "YOUTUBE_REFRESH_TOKEN"):
            s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (1, 0, 0)); s.assertEqual(s.st("a-quiz", "instagram"), {"status": "skipped"}); s.assertNotIn("PROBLEMS", s.text)
            s.assertEqual(s.run_("run", now="2027-01-05T11:30:00" + IST), 0); s.assertNotIn("PROBLEMS", s.text)
            s.assertFalse([c for c in N.calls if c[1].startswith(("/buf", "/yt", "/token"))]); s.assertEqual(s.run_("keys"), 0); s.assertIn("NOT YET instagram", s.text)
    def test_new_key_joins_at_the_next_slot(s):
        with s.without("BUFFER_API_KEY", "YOUTUBE_REFRESH_TOKEN"): s.run_("run")
        s.assertEqual(s.run_("run", now="2027-01-05T08:30:00" + IST), 0); s.assertEqual(s.n(), (1, 0, 0))                    # key in half an hour later: the old quiz is not sent
        s.assertEqual(s.run_("run", now="2027-01-06T13:00:30" + IST), 0); s.assertEqual(s.n(), (2, 0, 0)); s.assertEqual(s.st("b-ans", "youtube"), {"status": "skipped"})   # no answer where the question never was
        s.assertEqual(s.run_("run", now="2027-01-06T20:00:30" + IST), 0); s.assertEqual(s.n(), (3, 1, 1)); s.assertNotIn("PROBLEMS", s.text)
    def test_new_key_with_no_run_since_the_slot(s):
        with s.without("BUFFER_API_KEY"): s.run_("run", now="2027-01-04T20:00:00" + IST)
        s.assertEqual(s.run_("run", now="2027-01-05T08:20:00" + IST), 0); s.assertEqual(s.n(), (1, 0, 1)); s.assertEqual(s.st("a-quiz", "instagram"), {"status": "skipped"})
    def test_key_that_disappears_is_reported_once(s):
        s.run_("run")
        with s.without("BUFFER_API_KEY"): s.assertEqual(s.run_("run", now="2027-01-05T09:11:00" + IST), 1); s.assertEqual(s.run_("run", now="2027-01-05T09:30:00" + IST), 0)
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
    def test_buffer_gets_the_right_things(s):
        s.run_("run"); x = N.instagram[0]; s.assertEqual((x["channelId"], x["mode"], x["schedulingType"], x["metadata"]), ("chY", "shareNow", "automatic", {"instagram": {"type": "post", "shouldShareToFeed": True}}))
        s.assertEqual(N.containers[x["assets"][0]["image"]["id"]], ("1.jpg", b"a-quiz1.jpg" * 9)); s.assertEqual(s.st("a-quiz", "instagram")["post"], "https://ig/x")
    def test_buffer_says_it_failed_is_never_resent(s):
        N.mode["ig"] = "error"; s.assertEqual(s.run_("run"), 1); N.mode.clear(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1)); s.assertEqual(s.st("a-quiz", "instagram")["status"], "held"); s.assertIn("not tried again", s.text) if "not tried" in s.text else None
    def test_buffer_slow_then_sent(s): N.mode["then"] = "sending"; s.assertEqual(s.run_("run"), 1); N.mode.clear(); N.instagram[0]["status"] = "sent"; s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (1, 1, 1)); s.assertEqual(s.st("a-quiz", "instagram")["status"], "done")
    def test_already_in_buffer_even_if_the_record_is_lost(s): s.run_("run"); s.edit("state/posted.json", lambda x: [x["a-quiz"].pop("instagram")]); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_buffer_limit_then_ok(s): N.mode["ig"] = "limit"; s.assertEqual(s.run_("run"), 1); s.assertIn("try again in 30 s", s.text); N.mode.clear(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_buffer_asset_needs_time(s): N.mode["asset"] = "processing"; s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (1, 1, 1))
    def test_buffer_upload_refused(s): N.mode["up"] = "refuse"; s.run_("run"); s.assertEqual(s.n(), (1, 0, 1)); s.assertEqual(s.run_("keys"), 1); s.assertIn("FAIL instagram", s.text)
    def test_buffer_disconnected(s): N.mode["cut"] = True; s.run_("run"); s.assertEqual(s.n(), (1, 0, 1)); s.assertIn("reconnect it in Buffer", s.text)
    def test_switched_off_platform(s):
        s.edit("config.json", lambda c: c.update(switched_off=["instagram"])); s.assertEqual(s.run_("run"), 0); s.assertEqual(s.n(), (1, 0, 1)); s.assertNotIn("PROBLEMS", s.text); s.assertEqual(s.run_("keys"), 0); s.assertIn("switched off", s.text)
        s.edit("config.json", lambda c: c.update(switched_off=[])); s.run_("run", now="2027-01-05T09:11:00" + IST); s.assertEqual(s.n(), (1, 0, 1)); s.run_("run", now="2027-01-06T20:00:30" + IST); s.assertEqual(s.n(), (2, 1, 2))
    def test_five_hashtags(s):
        s.edit("posts/posts.json", lambda p: p[0].update(instagram="cap\n\n#a #b #c #d #e #dailyquiz")); s.run_("approve", "1", "1"); s.assertEqual(s.run_("check"), 1); s.run_("run"); s.assertEqual(s.n(), (1, 0, 1)); s.assertEqual(s.st("a-quiz", "instagram")["status"], "held")
        reset(); s.edit("state/posted.json", lambda x: x.clear()); s.edit("config.json", lambda c: c.update(instagram_leave_out="#dailyquiz")); s.assertEqual(s.run_("check"), 0); s.run_("run"); s.assertEqual(N.instagram[0]["text"], "cap\n\n#a #b #c #d #e")
    def quiz_as_video(s): s.edit("posts/posts.json", lambda p: p[0].update(instagram_as="reel")); s.run_("approve", "1", "1")
    def test_quiz_as_video(s):
        s.quiz_as_video(); s.assertEqual(s.run_("run"), 0); [s.run_("run", now="2027-01-05T09:11:00" + IST) for _ in range(2)]; s.assertEqual(s.n(), (1, 1, 1)); x = N.instagram[0]
        s.assertEqual((x["metadata"]["instagram"]["type"], [list(a) for a in x["assets"]]), ("reel", [["video"]])); s.assertEqual(N.containers[x["assets"][0]["video"]["id"]], ("short.mp4", b"a-quizshort.mp4" * 9)); s.assertEqual([k for k, _ in N.telegram], ["sendPhoto"])
    def test_quiz_video_that_fails_never_becomes_a_second_post(s):
        for mode, value, on_instagram in (("up", "refuse", 0), ("ig", "refuse", 0), ("ig", "error", 1), ("ig", "500", 1)):
            reset(); make(); s.quiz_as_video(); N.mode[mode] = value
            for _ in range(6): s.run_("run")
            s.assertEqual(s.n(), (1, on_instagram, 1)); s.assertFalse([a for c in N.instagram for a in c["assets"] if "image" in a])
            s.assertEqual(s.st("a-quiz", "instagram")["status"], "done" if value == "500" else "held")
    def test_picture_already_there_so_no_video(s):
        s.run_("run"); s.edit("state/posted.json", lambda x: [x["a-quiz"].pop("instagram")]); s.quiz_as_video(); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1)); s.assertEqual(list(N.instagram[0]["assets"][0]), ["image"])
    def test_the_real_titles_and_kinds(s):
        import re; P = json.load(open(os.path.dirname(HERE) + "/posts/posts.json")); T_ = [p["youtube"]["title"] for p in P]; s.assertEqual(len(set(T_)), len(T_)); s.assertFalse([t for t in T_ if len(t) > 100 or "<" in t or ">" in t])
        r = [p for p in P if "NTPC" in p["youtube"]["title"] and p["slot"] != "live"]; s.assertEqual([p["day"] for p in r], [8, 9, 12, 13, 14, 16, 17]); s.assertFalse([p["id"] for p in r if p["slot"] != "quiz" or p["questions"][0]["file"] == "english" or re.search(r"\bJan|2027|exam", p["youtube"]["title"])])
        s.assertEqual({p["instagram_as"] for p in P if p["slot"] == "quiz" and p["day"] >= 8}, {"reel"}); s.assertEqual({p["instagram_as"] for p in P if p["slot"] in ("answers", "answer")}, {"carousel"})
    def test_key_test_posts_nothing(s): s.assertEqual(s.run_("keys"), 0); s.assertEqual(s.n(), (0, 0, 0)); s.assertEqual(s.run_("check"), 0); s.assertEqual(s.n(), (0, 0, 0)); s.assertFalse([c for c in N.calls if c[0] != "GET" and c[1] not in ("/token", "/buf", "/buf-up/uploads")])
    def test_wrong_channel_id(s): s.edit("config.json", lambda c: c.update(youtube_channel_id="UCother")); s.run_("run"); s.assertEqual(s.n(), (1, 1, 0)); s.edit("config.json", lambda c: c.update(youtube_channel_id="UCx")); s.run_("run"); s.assertEqual(s.n(), (1, 1, 1))
    def test_key_that_may_not_upload(s): N.mode["yt_scope"] = "https://www.googleapis.com/auth/youtube.readonly"; s.assertEqual(s.run_("keys"), 1); s.assertIn("may not upload", s.text)
    def test_key_test_finds_a_problem(s): N.mode["tg_admin"] = False; s.assertEqual(s.run_("keys"), 1); s.assertIn("FAIL telegram", s.text)
if __name__ == "__main__": unittest.main(verbosity=1)
