import base64
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request

import websocket

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORTA = 9333
PASTA_ATUAL = os.path.dirname(__file__)
HTML_PATH = os.path.join(PASTA_ATUAL, "relatorio.html")
PDF_PATH = os.path.join(PASTA_ATUAL, "..", "TCC_Parte2_Relatorio_Parcial.pdf")

url_arquivo = "file:///" + urllib.parse.quote(HTML_PATH.replace("\\", "/"))


def cdp_get(path, method="GET"):
    req = urllib.request.Request(f"http://127.0.0.1:{PORTA}{path}", method=method)
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


def main():
    proc = subprocess.Popen([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        f"--remote-debugging-port={PORTA}", "--remote-allow-origins=*",
        "--no-first-run", "--no-default-browser-check",
        "about:blank",
    ])
    try:
        for _ in range(50):
            try:
                cdp_get("/json/version")
                break
            except Exception:
                time.sleep(0.2)
        else:
            raise RuntimeError("Chrome nao respondeu na porta de debug")

        aba = cdp_get(f"/json/new?{url_arquivo}", method="PUT")
        ws_url = aba["webSocketDebuggerUrl"]
        ws = websocket.create_connection(ws_url, timeout=30)

        def enviar(method, params=None, msg_id=1):
            ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
            while True:
                resp = json.loads(ws.recv())
                if resp.get("id") == msg_id:
                    return resp

        enviar("Page.enable", msg_id=1)
        enviar("Page.navigate", {"url": url_arquivo}, msg_id=2)

        carregado = False
        ws.settimeout(30)
        t0 = time.time()
        while time.time() - t0 < 25:
            resp = json.loads(ws.recv())
            if resp.get("method") == "Page.loadEventFired":
                carregado = True
                break
        if not carregado:
            print("Aviso: loadEventFired nao detectado, seguindo mesmo assim apos espera fixa.")
        time.sleep(1.5)  # tempo extra para fontes/imagens assentarem

        resp = enviar("Page.printToPDF", {
            "printBackground": True,
            "preferCSSPageSize": True,
            "displayHeaderFooter": False,
            "marginTop": 0, "marginBottom": 0, "marginLeft": 0, "marginRight": 0,
        }, msg_id=3)

        dados_pdf = base64.b64decode(resp["result"]["data"])
        caminho_final = os.path.abspath(PDF_PATH)
        with open(caminho_final, "wb") as f:
            f.write(dados_pdf)
        print(f"PDF salvo em: {caminho_final} ({len(dados_pdf)/1024:.0f} KB)")
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
