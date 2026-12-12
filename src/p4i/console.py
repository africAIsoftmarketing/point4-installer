"""Console opérateur FastAPI. Aucune ressource externe (DEC-004).

Écoute par défaut sur 127.0.0.1. 0.0.0.0 est refusé. L'adresse de wg-p4i
peut être ajoutée explicitement, jamais une IP arbitraire.
"""

from __future__ import annotations

import hmac
import secrets
import time
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from p4i.auth import PairingStore

IDLE = 15 * 60
CSP = "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"


def assert_bind_host(host: str, wg_ip: str | None = None) -> None:
    autorises = {"127.0.0.1", "::1"}
    if wg_ip:
        autorises.add(wg_ip)
    if host not in autorises:
        raise PermissionError(f"refus d'écouter sur {host}")


def _headers() -> dict[str, str]:
    return {
        "Content-Security-Policy": CSP,
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
    }


def create_app(home: Path, code_attendu: str | None = None) -> FastAPI:
    app = FastAPI(title="Point4 Installer", docs_url=None, redoc_url=None, openapi_url=None)
    store = PairingStore()
    code = code_attendu or store.emettre()
    sel = secrets.token_bytes(32)
    sessions: dict[str, dict] = {}
    app.state.sessions = sessions
    app.state.code = code
    app.state.store = store
    if code_attendu:
        store._codes.clear()
        import hashlib

        store._codes[hashlib.sha256(code_attendu.encode()).hexdigest()] = {"exp": time.time() + 600, "used": False}

    def session_of(request: Request) -> dict | None:
        sid = request.cookies.get("p4i")
        if not sid or sid not in sessions:
            return None
        row = sessions[sid]
        if time.time() - row["vu"] > IDLE:
            sessions.pop(sid, None)
            return None
        row["vu"] = time.time()
        return row

    def page(body: str, status: int = 200) -> HTMLResponse:
        html = (
            "<!DOCTYPE html><html lang=\"fr\"><head><meta charset=\"utf-8\">"
            "<title>Point4 — console</title><style>"
            "body{margin:0;background:#f4f0e6;color:#1c2430;font-family:Georgia,serif}"
            "header{background:#1c2430;color:#f4f0e6;padding:1rem 1.4rem;display:flex;justify-content:space-between}"
            "main{max-width:920px;margin:1.5rem auto;padding:0 1rem}"
            "button,input,select{font:inherit;padding:.45rem .7rem} button{background:#1c2430;color:#f4f0e6;border:0;cursor:pointer}"
            ".or{color:#8a5a12} .err{color:#8c2f2f} section{background:#fffdf8;border:1px solid #e4dcc8;padding:1rem;margin:.8rem 0}"
            "</style></head><body><header><strong>Point4 Installer</strong>"
            "<nav>ordonnance · plan · questions · journal · rapport</nav></header><main>"
            + body
            + "</main></body></html>"
        )
        return HTMLResponse(html, status_code=status, headers=_headers())

    @app.middleware("http")
    async def securite(request: Request, call_next):
        if request.url.path != "/sante" and request.method == "POST":
            row = session_of(request)
            jeton = request.headers.get("x-csrf") or ""
            # Le formulaire envoie le jeton en champ ; la vérif fine est dans la route.
            if row and jeton and not hmac.compare_digest(jeton, row["csrf"]):
                return JSONResponse({"detail": "csrf"}, status_code=403, headers=_headers())
        response = await call_next(request)
        for k, v in _headers().items():
            response.headers.setdefault(k, v)
        return response

    @app.get("/sante")
    def sante():
        return JSONResponse({"ok": True}, headers=_headers())

    @app.get("/", response_class=HTMLResponse)
    def accueil(request: Request):
        row = session_of(request)
        if not row:
            return page(
                "<section><h1>Appairage</h1><p>Code à usage unique remis par l'opérateur local.</p>"
                "<form method=\"post\" action=\"/pair\"><input name=\"code\" autocomplete=\"off\" required>"
                "<button type=\"submit\">Entrer</button></form></section>"
            )
        return page(
            f"<section><h1>Intervention</h1><p>Session active.</p>"
            f"<form method=\"post\" action=\"/plan\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{row['csrf']}\">"
            f"<button type=\"submit\">Approuver le plan</button></form>"
            f"<section><h2>Questions groupées</h2><p>Aucune acceptation par défaut.</p></section>"
            f"<section><h2>Journal</h2><pre id=\"journal\">en attente</pre></section>"
            f"<section><h2>Approbation renforcée</h2>"
            f"<form method=\"post\" action=\"/renforcee\">"
            f"<input type=\"hidden\" name=\"csrf\" value=\"{row['csrf']}\">"
            f"<input name=\"etape\" placeholder=\"identifiant de l'étape\"></form></section></section>"
        )

    @app.post("/pair")
    def pair(request: Request, code: str = Form(...)):
        jeton = store.echanger(code, sel)
        if not jeton:
            return page("<p class=\"err\">Code refusé.</p>", status=401)
        sid = secrets.token_hex(16)
        sessions[sid] = {"vu": time.time(), "csrf": secrets.token_hex(16), "jeton": jeton}
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie("p4i", sid, httponly=True, samesite="strict", path="/")
        for k, v in _headers().items():
            resp.headers[k] = v
        return resp

    @app.post("/plan")
    async def plan(request: Request):
        row = session_of(request)
        if not row:
            return JSONResponse({"detail": "auth"}, status_code=401, headers=_headers())
        form = await request.form()
        if not hmac.compare_digest(str(form.get("csrf") or ""), row["csrf"]):
            return JSONResponse({"detail": "csrf"}, status_code=403, headers=_headers())
        return page("<p>Plan approuvé explicitement. Les questions ouvertes restent en pause.</p>")

    @app.post("/commande-hors-recette")
    async def hors_recette(request: Request):
        row = session_of(request)
        if not row:
            return JSONResponse({"detail": "auth"}, status_code=401, headers=_headers())
        form = await request.form()
        if not hmac.compare_digest(str(form.get("csrf") or ""), row["csrf"]):
            return JSONResponse({"detail": "csrf"}, status_code=403, headers=_headers())
        script = str(form.get("script") or "")
        oui = str(form.get("oui") or "")
        from p4i.blacklist import check_command
        from p4i.redactor import Redactor

        montre = Redactor().masquer(script)
        verdict = check_command(script)
        if oui != "oui":
            return page(f"<pre>{montre}</pre><p>En attente d'un oui explicite. Pas de valeur par défaut.</p>")
        if not verdict.ok:
            return page(f"<p class=\"err\">Refusé par la liste noire : {verdict.raison}</p>", status=400)
        return page("<p>Commande enregistrée pour exécution.</p>")

    return app


def servir(host: str = "127.0.0.1", port: int = 8765, wg_ip: str | None = None, home: str = "var") -> None:
    assert_bind_host(host, wg_ip)
    import uvicorn

    uvicorn.run(create_app(Path(home)), host=host, port=port)


if __name__ == "__main__":
    servir()

