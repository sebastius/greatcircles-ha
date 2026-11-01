"""Fake leddriver3d lamp built on the real firmware configform.py."""
import base64, hashlib, os, sys, urllib.request

# configform.py is downloaded from the firmware repo (pinned) rather than copied here.
FW_COMMIT = "cbe4809fb7724882450fba41731883bb3403b774"
FW_URL = f"https://raw.githubusercontent.com/brainsmoke/leddriver3d/{FW_COMMIT}/firmware/esp32/fs/configform.py"
HERE = os.path.dirname(__file__)
CACHE = os.path.join(HERE, ".fw_cache", FW_COMMIT)
if not os.path.exists(os.path.join(CACHE, "configform.py")):
    os.makedirs(CACHE, exist_ok=True)
    urllib.request.urlretrieve(FW_URL, os.path.join(CACHE, "configform.py"))
sys.path[:0] = [os.path.join(HERE, "fw"), CACHE]
import configform
from aiohttp import web


class Player:  # same selection semantics as firmware player.py
    def __init__(self):
        self.ani, self.cur, self.off_ = [], 0, True
        self.brightness, self.gamma = 1.0, 2.5
    def add(self, name): self.ani.append(name)
    def get_selected(self): return 'Off' if self.off_ else self.ani[self.cur]
    def is_on(self): return not self.off_
    def is_off(self): return self.off_
    def on(self): self.off_ = False
    def off(self): self.off_ = True
    def next(self):
        if self.is_on(): self.cur = (self.cur + 1) % len(self.ani)
    def previous(self):
        if self.is_on(): self.cur = (self.cur - 1) % len(self.ani)


class Store:
    def __init__(self): self.v = {}
    def g(self, k, d): return lambda: self.v.setdefault(k, d)
    def s(self, k): return lambda x: self.v.__setitem__(k, x)


def build(api_key="test-key"):
    st, player = Store(), Player()
    form = configform.ConfigRoot("/")
    form.add_action('previous', player.previous, player.is_on, caption="&lt;&lt;")
    form.add_action('off', player.off, player.is_on, caption="Off")
    form.add_action('on', player.on, player.is_off, caption="On")
    form.add_action('next', player.next, player.is_on, caption="&gt;&gt;")
    cur = form.add_select_group('ani', player.get_selected)
    form.add_slider('brightness', 0.01, 1, .01, lambda: player.brightness, lambda v: setattr(player, 'brightness', v), caption="brightness")
    form.add_slider('gamma', 1, 4, .1, lambda: player.gamma, lambda v: setattr(player, 'gamma', v), caption="gamma")

    def ani(caption, setup=None):
        name = caption.lower()
        g = cur.add_group(name, caption=caption)
        if setup: setup(g, name)
        player.add(name)
    def colors(n, prefix='color_', cap='Color '):
        def f(g, name):
            for i in range(n):
                k = prefix + chr(97 + i)
                g.add_color(k, st.g(name + k, (255, 0, 0)), st.s(name + k), caption=cap + chr(65 + i))
        return f
    def lorenz(g, n): colors(6)(g, n); g.add_slider('speed', 0, 20, .01, st.g(n+'speed', 10), st.s(n+'speed'), caption="speed")
    def fire(g, n):
        g.add_slider('speed', 0, 50, 1, st.g(n+'speed', 20), st.s(n+'speed'), caption="speed")
        g.add_slider('exponent', 1., 1.5, .005, st.g(n+'exp', 1.2), st.s(n+'exp'), caption="exponent")
    def gradient(g, n):
        g.add_slider('speed', 0, 20, 1, st.g(n+'speed', 5), st.s(n+'speed'), caption="speed")
        g.add_multiple_choice('mask', ['inside', 'outside', 'all'], st.g(n+'mask', 2), st.s(n+'mask'), caption="illuminate")
    def spots(g, n):
        g.add_color('color_a', st.g(n+'a', (255, 0, 0)), st.s(n+'a'), caption="spot 1")
        g.add_slider('x_axis_rotation_a', -1.5707963, 1.5707963, .01, st.g(n+'x', 0), st.s(n+'x'), caption='x-axis rotation')
    ani("Lorenz", lorenz); ani("Rutherford"); ani("Fire", fire); ani("Gradient", gradient)
    ani("Orbit", colors(3)); ani("Snake"); ani("ShadowWalk"); ani("Wobble", gradient)
    ani("Checkers", colors(2)); ani("AlienPlanet"); ani("Spots", spots); ani("Chroma")
    player.on()

    host_random = os.urandom(16)
    def token(req, cookie):
        h = hashlib.sha256(cookie); h.update(req.remote.encode()); h.update(host_random)
        return base64.b64encode(h.digest())[:24].decode()

    async def index(req):
        cookie = req.cookies.get('csrf')
        resp = web.StreamResponse(); resp.content_type = 'text/html'
        if cookie is None:
            raw = os.urandom(16); cookie = raw.hex()
            resp.set_cookie('csrf', cookie, httponly=True, samesite='Lax')
        out = []
        class W:
            def write(self, s): out.append(s if isinstance(s, str) else s.decode())
        tag = '<input type="hidden" name="csrf" value="' + token(req, bytes.fromhex(cookie)) + '" />'
        form.html(W(), csrf_tag=tag)
        body = '<!DOCTYPE html><html><head><body>' + ''.join(out)
        await resp.prepare(req); await resp.write(body.encode()); return resp

    async def post(req):
        data = dict(await req.post())
        tok = data['csrf']  # firmware raises KeyError too
        cookie = req.cookies.get('csrf')
        ok_csrf = cookie is not None and tok == token(req, bytes.fromhex(cookie))
        ok_key = api_key is not None and req.headers.get('X-API-Key') == api_key
        app['posts'].append((req.path, data, ok_csrf, ok_key))
        if ok_csrf or ok_key:
            form.set(req.path, data)
        raise web.HTTPSeeOther('/')

    app = web.Application()
    app['player'], app['store'], app['posts'] = player, st, []
    app.router.add_get('/', index)
    app.router.add_post('/{tail:.*}', post)
    return app
