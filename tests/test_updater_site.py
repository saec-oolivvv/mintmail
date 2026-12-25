"""API de GitHub saturée (60 demandes par heure et par connexion) : la mise à jour est trouvée par la page publique."""
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import testenv  # noqa: F401
from mintmail import updater as U


class Site(BaseHTTPRequestHandler):
    tag, files, api_status, seen = "v1.99.0", {}, 403, []

    def do_GET(self):
        Site.seen.append(self.path)
        self.send_response(Site.api_status)
        self.end_headers()

    def do_HEAD(self):
        Site.seen.append(self.path)
        name = self.path.rsplit("/", 1)[-1]
        if self.path.endswith("/releases/latest") and Site.tag:
            self.send_response(302)
            self.send_header("Location", "/o/r/releases/tag/" + Site.tag)
        elif "/releases/tag/" in self.path or name in Site.files:
            self.send_response(200)
            self.send_header("Content-Length", str(Site.files.get(name, 0)))
        else:
            self.send_response(404)
        self.end_headers()

    def log_message(self, *a):
        pass


def test_saturated_api_falls_back_to_the_public_page():
    srv = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % srv.server_port
    look = lambda cur="1.62.0", **k: U.check("o/r", cur, api=base, allow_loopback=True, **dict({"site": base, "etag": "E"}, **k))
    dmg = U.mac_dmg_name("1.99.0")
    Site.files = {"mintmail_1.99.0_all.deb": 1234, "mintmail_1.99.0_all.deb.sig": 64, "SHA256SUMS": 90}
    r = look()
    up = r.update
    assert r.state == "available" and r.etag == "E" and up.version == "1.99.0" and up.deb_size == 1234 and up.sig_url.endswith(".deb.sig") and up.sums_url.endswith("/SHA256SUMS")
    assert up.deb_url == base + "/o/r/releases/download/v1.99.0/mintmail_1.99.0_all.deb" and up.dmg_url == ""          # Mac pas encore fabriqué : pas de lien mort
    assert U.update_from_dict(U.update_to_dict(up), "1.62.0", True) == up
    Site.files.update({dmg: 5000, dmg + ".sha256": 80})
    assert look().update.dmg_url.endswith(dmg) and look().update.dmg_size == 5000
    assert look("1.99.0").state == "uptodate" and look("2.0.0").state == "uptodate"                                     # jamais de retour en arrière
    Site.files = {}
    assert look().code == "noasset"
    Site.tag = "nimporte"
    assert look().code == "badversion"
    Site.tag = ""
    assert look().code == "norelease"
    assert look(site="").code == "ratelimit" and U.check_site("o/r", "1.0.0", site="https://pirate.example").code == "badurl"
    srv.shutdown()
