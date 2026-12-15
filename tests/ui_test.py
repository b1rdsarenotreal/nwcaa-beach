"""Browser test: python3 tests/ui_test.py [screenshot-dir]

Visits every page, enters a score by hand, plays a whole season through
selection (confirm, announce) and the Final Four, opens the offseason, and
checks that nothing errors and the phone layout doesn't scroll sideways.
"""
import http.server, socketserver, threading, sys, functools, pathlib
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
if OUT: OUT.mkdir(parents=True, exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

srv = socketserver.TCPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
errors = []

def shot(pg, name):
    if OUT: pg.screenshot(path=str(OUT / f"{name}.png"), full_page=True)

def visit(pg, h, name=None):
    pg.goto(U + h); pg.wait_for_timeout(250)
    t = pg.locator("#app").inner_text()
    assert "Something went wrong" not in t, f"{h}: {t[:300]}"
    if name: shot(pg, name)
    return t

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1360, "height": 900})
    pg.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    pg.on("console", lambda m: m.type == "error" and "ERR_" not in m.text and "fonts.g" not in m.text and errors.append(f"console: {m.text}"))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(U); pg.wait_for_selector(".kpis")
    # Back from NWCAA Dynasty with a school added to the founding list: the
    # unstarted dynasty takes it without a reload (and lets it go again).
    def put_dir(d):
        pg.evaluate("""d => new Promise(res => { const r = indexedDB.open('nwcaa-realignment', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv'); r.onsuccess = () => { const t = r.result.transaction('kv', 'readwrite'); t.objectStore('kv').put(d, 'directory'); t.oncomplete = () => { r.result.close(); res(); }; }; })""", d)
        pg.evaluate("Object.defineProperty(document, 'visibilityState', { value: 'visible', configurable: true }); document.dispatchEvent(new Event('visibilitychange'))")
        pg.wait_for_timeout(1500)
    put_dir({"schools": {"Gonzaga Tech": {"abbr": "GT", "mascot": "Owls", "city": "Spokane, Wash.", "color": "#123456", "altColor": "#ffffff", "conference": "Big East", "sports": ["beach-volleyball"]}}, "conferences": {}})
    t = visit(pg, "#/teams")
    assert "Gonzaga Tech" in t, "the founding list's new school joins the unstarted dynasty"
    put_dir({"schools": {}, "conferences": {}})
    t = visit(pg, "#/teams")
    assert "Gonzaga Tech" not in t, "and leaves it again"
    for h in ["#/home", "#/schedule", "#/standings", "#/rankings", "#/postseason", "#/teams", "#/coaches", "#/conferences", "#/history", "#/records", "#/settings", "#/team/Texas", "#/conference/Pac-10"]:
        visit(pg, h, "a-" + h.strip("#/").replace("/", "-").replace("%20", "_"))
    t = visit(pg, "#/teams")
    assert "ATK" in t and "SRV" in t and "OFF" not in t

    # Enter a dual by hand: the sets each pair won, flights worked out, a bad
    # flight refused.
    visit(pg, "#/schedule")
    pg.locator(".game[data-game]").first.click(); pg.wait_for_timeout(200)
    assert pg.locator('input[data-side="away"][data-inn]').count() == 5, "all five pairs are there to fill in"
    for side, vals in (("away", ["0", "2", "1", "0", "2"]), ("home", ["2", "1", "2", "2", "0"])):
        for i, v in enumerate(vals): pg.fill(f'input[data-side="{side}"][data-inn="{i}"]', v)
    pg.dispatch_event('input[data-side="home"][data-inn="4"]', "input")
    assert pg.locator("#m-home-R").inner_text() == "3" and pg.locator("#m-away-R").inner_text() == "2"
    shot(pg, "b-editor")
    pg.fill('input[data-side="home"][data-inn="3"]', "1"); pg.click("#m-save"); pg.wait_for_timeout(150)
    assert "best of three" in pg.locator("#toast").inner_text(), pg.locator("#toast").inner_text()
    pg.fill('input[data-side="home"][data-inn="3"]', "2")
    pg.click("#m-save"); pg.wait_for_timeout(200)
    assert "saved" in pg.locator("#toast").inner_text()
    pg.locator(".game.final[data-game]").first.click(); pg.wait_for_timeout(200)
    t = pg.locator("dialog").inner_text()
    assert "P5" in t and "Flt" in t, t
    shot(pg, "b-box"); pg.keyboard.press("Escape")

    # Scorelines typed in (away first): each fills its column, a bad one is
    # refused, and the box score prints them from the winner's side.
    pg.locator(".game:not(.final)[data-game]").first.click(); pg.wait_for_timeout(200)
    lines = ['21-17, 21-15', '17-21, 21-19, 15-12', '19-21, 18-21', '21-12, 21-19', '22-24, 21-18, 13-15']
    assert pg.locator("#m-lines input").count() == len(lines)
    for i, v in enumerate(lines): pg.fill(f'#m-lines input[data-slot="{i}"]', v)
    pg.fill('#m-lines input[data-slot="0"]', '21-20, 21-10')
    assert pg.locator('#m-lines input.bad').count() == 1, "a bad set is marked"
    pg.click("#m-save"); pg.wait_for_timeout(150)
    assert "finished set" in pg.locator("#toast").inner_text(), pg.locator("#toast").inner_text()
    pg.fill('#m-lines input[data-slot="0"]', lines[0])
    shot(pg, "b-lines")
    pg.click("#m-save"); pg.wait_for_timeout(200)
    assert "saved" in pg.locator("#toast").inner_text(), pg.locator("#toast").inner_text()
    g = pg.evaluate("""async () => { const S = await import('./js/store.js'); const l = await S.loadLeague(); const s = l.seasons[l.currentYear]; return s.games.filter(g => g.score && g.source === 'manual').map(g => ({ hl: g.homeLine, al: g.awayLine, id: g.id }))[0]; }""")
    assert g, "the scorelines are kept on the match"
    assert g["al"] == [2, 2, 0, 2, 1] and g["hl"] == [0, 1, 2, 0, 2], g
    pg.evaluate(f"document.querySelector('dialog')?.close()")
    pg.locator(f'.game.final[data-game="{g["id"]}"]').first.click(); pg.wait_for_timeout(200)
    t = pg.locator("dialog").inner_text()
    assert "SCORES" in t.upper() and " d. " in t, t
    shot(pg, "b-box-lines"); pg.keyboard.press("Escape")

    # A bracket from NWCAA Dynasty's bracket editor (its library database):
    # listed as a tournament format for a conference it fits.
    pg.evaluate("""async () => { const C = await import('./js/custom-bracket.js'); const br = C.finish({ ...C.poolPlayTemplate({ teams: 6, pools: 2, advance: 'final' }), id: 'b-ui' }, 'UI pools');
      await new Promise((res, rej) => { const r = indexedDB.open('nwcaa-brackets', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv');
        r.onsuccess = () => { const t = r.result.transaction('kv', 'readwrite'); t.objectStore('kv').put([br], 'library'); t.oncomplete = () => { r.result.close(); res(); }; }; r.onerror = rej; }); }""")
    pg.reload(); pg.wait_for_timeout(400); visit(pg, "#/standings")
    custom_conf = None
    for c in pg.evaluate("[...document.querySelectorAll('.st-link[data-stc]')].map(b => b.dataset.stc).filter(c => c !== 'all')"):
        pg.click(f'.st-link[data-stc="{c}"]'); pg.wait_for_timeout(150)
        sel = f'select[data-format="{c}"]'
        if pg.locator(f"{sel} option[value='custom:b-ui']").count():
            pg.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
            pg.select_option(sel, "custom:b-ui"); pg.wait_for_timeout(200)
            assert pg.locator(f'select[data-size="{c}"]').is_disabled(), "a custom bracket sets the tournament size"
            custom_conf = c; break
    assert custom_conf, "the bracket library's bracket is offered"

    # Play the season; announce the field by hand.
    for _ in range(40):
        pg.goto(U + "#/home"); pg.wait_for_timeout(150)
        if pg.locator("#h-week").count():
            pg.click("#h-week"); pg.wait_for_timeout(500); continue
        pg.goto(U + "#/postseason"); pg.wait_for_timeout(200)
        if not pg.locator("#ps-all").count(): break
        if pg.locator('[data-pt="field"]').count(): pg.click('[data-pt="field"]'); pg.wait_for_timeout(200)
        if pg.locator("#f-confirm").count():
            shot(pg, "c-selection"); pg.click("#f-confirm"); pg.wait_for_timeout(300)
        if pg.locator("#f-lock").count():
            shot(pg, "c-seeding"); pg.click("#f-lock"); pg.wait_for_timeout(300)
        else:
            pg.click("#ps-all"); pg.wait_for_timeout(1500)
    t = visit(pg, "#/postseason")
    assert "National Champion" in t

    pg.goto(U + "#/postseason"); pg.wait_for_timeout(200); pg.click('[data-pt="conf"]'); pg.wait_for_timeout(300)
    card = pg.locator(".card", has_text=f"{custom_conf} Tournament").first
    assert card.locator(".cb-pool").count() == 2 and "Champion:" in card.inner_text(), "a custom bracket: pools, then its champion"
    if OUT: card.screenshot(path=str(OUT / "c-custom-bracket.png"))
    assert pg.locator('[data-pt="supers"]').count() == 0, "no super regionals"
    for tab in ["participants", "mcws"]:
        pg.click(f'[data-pt="{tab}"]'); pg.wait_for_timeout(250)
        assert "Something went wrong" not in pg.locator("#app").inner_text()
        shot(pg, f"d-{tab}")
    for h in ["#/home", "#/standings", "#/rankings", "#/team/Texas", "#/records", "#/history", "#/coaches", "#/offseason"]:
        visit(pg, h, "e-" + h.strip("#/").replace("/", "-"))
    t = visit(pg, "#/offseason")
    assert "Class rankings" in t and "Transfer portal" in t, "recruiting on the offseason page"
    pg.click('[data-hire]'); pg.wait_for_selector("dialog[open] .short-list .cand")
    assert pg.locator("dialog[open] .short-list .cand").count() >= 3, "the search committee's shortlist"
    shot(pg, "e-shortlist"); pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
    visit(pg, "#/rankings"); pg.click('[data-tab="kpi"]'); pg.wait_for_timeout(250)
    assert "Kevin Pauga" in pg.locator("#app").inner_text(), "the KPI tab"
    shot(pg, "e-kpi")
    visit(pg, "#/history"); pg.click('[data-htab="recruiting"]'); pg.wait_for_timeout(250)
    t = pg.locator("#app").inner_text()
    assert "Class rankings" in t and "Top classes by season" in t, "recruiting history"
    shot(pg, "e-recruiting-history"); pg.click('[data-htab="champions"]'); pg.wait_for_timeout(200)
    t = visit(pg, "#/records")
    assert "Most sets won in a dual" in t and "Runs" not in t

    # One NWCAA league: no women's/men's switch; the save is where NWCAA
    # Dynasty reads it, tagged with its sport.
    visit(pg, "#/home")
    assert not pg.locator("#side-switch").is_visible(), "no side switch"
    assert pg.evaluate("document.getElementById('league-name').textContent") == "Beach Volleyball"
    saved = pg.evaluate("""() => new Promise(res => { const r = indexedDB.open('nwcaa-beach'); r.onsuccess = () => { const g = r.result.transaction('kv').objectStore('kv').get('nwcaa-beach-league'); g.onsuccess = () => res(g.result ? { sport: g.result.sport, n: Object.keys(g.result.seasons[g.result.currentYear].teams).length } : null); }; })""")
    assert saved and saved["sport"] == "beach-volleyball" and saved["n"] == 21, saved

    pg.set_viewport_size({"width": 390, "height": 800})
    for h in ["#/home", "#/schedule", "#/standings"]:
        visit(pg, h)
        assert not pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"), f"{h} scrolls sideways on a phone"
    shot(pg, "f-mobile")
    b.close()

srv.shutdown()
if errors:
    print("\n".join(errors)); sys.exit(1)
print("ui test passed")
