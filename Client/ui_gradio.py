import sys
import os
import logging
import shutil
import tempfile
import asyncio
import json
import gradio
import pandas
import threading
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import (
    KirinHarness,
    TURNI_MAX_DEFAULT,
    TOKEN_MAX_DEFAULT,
    RIPETIZIONI_MAX_DEFAULT,
)
from event_log import LOG_DIR, log_file_giorno

os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(level=logging.WARNING, format="%(message)s")
log = logging.getLogger("kirin")
log.setLevel(logging.INFO)

_flg_chiusura = False
_sessione_in_corso = None

ALTEZZA_TABELLE = "calc(100vh - 330px)"

# funzione per scaricare il log strutturato (.txt) scritto da EventLogger
def scarica_log():
    sorgente = log_file_giorno()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    copia = os.path.join(tempfile.gettempdir(), f"kirin_log_{ts}.txt")
    if os.path.exists(sorgente):
        shutil.copy2(sorgente, copia)
    else:
        with open(copia, "w", encoding="utf-8") as f:
            f.write("Nessun evento registrato.\n")
    return copia

async def _gestisci_sessione_mcp(harness: KirinHarness, pronto: asyncio.Event,
                                 chiudi: asyncio.Event, finito: threading.Event,
                                 errore: list[Exception]):
    try:
        await harness.connessione()
    except Exception as ex:
        errore.append(ex)
        pronto.set()
        finito.set()
        return
    pronto.set()
    try:
        await chiudi.wait()
        await harness.chiudi_connessione()
    finally:
        finito.set()
    if _flg_chiusura:
        finestra.close()
        os._exit(0)

def _sblocca_attesa(sessione, valore):
    if sessione == None:
        return
    futuro = sessione.get("attesa_hitl")
    if futuro != None and not futuro.done():
        loop = futuro.get_loop()
        if not loop.is_closed():
            loop.call_soon_threadsafe(futuro.set_result, valore)
    sessione["attesa_hitl"] = None

def _chiudi_sessione(sessione: dict | None):
    global _sessione_in_corso
    if not sessione or sessione.get("chiusa"):
        return
    sessione["chiusa"] = True
    if _sessione_in_corso is sessione:
        _sessione_in_corso = None
    _sblocca_attesa(sessione, False)
    loop: asyncio.AbstractEventLoop = sessione["loop"]
    chiudi: asyncio.Event = sessione["chiudi"]
    if not loop.is_closed():
        loop.call_soon_threadsafe(chiudi.set)
    log.info("[UI] Sessione chiusa")

async def avvio_sessione():
    harness = KirinHarness()
    pronto = asyncio.Event()
    chiudi = asyncio.Event()
    errore = []
    loop = asyncio.get_running_loop()
    global _sessione_in_corso
    finito = threading.Event()
    task_mcp = asyncio.create_task(_gestisci_sessione_mcp(harness, pronto, chiudi, finito, errore))
    await pronto.wait()
    if errore:
        msg_err = [{"role": "assistant", 
                    "content": f"Errore di connessione al server MCP: '{errore[0]}'"}]
        log.info("[UI] Fine avvio_sessione")
        return None, msg_err, "Connessione MCP Fallita", pandas.DataFrame()
    sessione = {"harness": harness, "chiudi": chiudi, "finito": finito, "task": task_mcp, "loop": loop, "attesa_hitl": None}
    _sessione_in_corso = sessione
    benvenuto = [{
        "role": "assistant",
        "content": (f"Ciao! Sono **Kirin**, il tuo assistente per la governance degli accessi RBAC.\n\n"
                f"Come posso aiutarti oggi?")
    }]
    lista_tools = pandas.DataFrame([{"tool": t.name} for t in harness.mcp_tools])
    log.info("[UI] Sessione avviata")
    return sessione, benvenuto, f"Connesso, {len(harness.mcp_tools)} tools MCP disponibili.", lista_tools

def _testo_conferma(nome_tool, tool_args, anteprima):
    righe = [
        f"### Conferma richiesta prima di scrivere dati",
        f"Il modello vuole eseguire **`{nome_tool}`** con parametri:",
        f"```json\n{json.dumps(tool_args, indent = 2, ensure_ascii = False)}\n```"
    ]
    if anteprima:
        righe.append("**Operazioni che verranno salvate nel database:**")
        for b in anteprima:
            righe.append(
                f"- **{b.get('Azione')}** `{b.get('Nome_sistema')}` "
                f"({b.get('Ambito_risorsa')}) — criticità: {b.get('Criticità')}, "
                f"approvatore: `{b.get('Gruppo_approvatore')}`"
            )
    return "\n".join(righe)

def approva_operazione(sessione):
    _sblocca_attesa(sessione, True)
    return gradio.update(visible = False), ""

def rifiuta_operazione(sessione):
    _sblocca_attesa(sessione, False)
    return gradio.update(visible = False), ""

# Generatore che chiama il ciclo agentico
async def invia_msg(messaggio: str, storico: list, sessione: dict | None):
    nascosto = gradio.update(visible = False)
    if not messaggio or not messaggio.strip():
        yield "", storico, nascosto, ""
        return
    storico = list(storico or [])
    if not sessione:
        storico.append({"role": "assistant", "content": "Sessione MCP non attiva. Ricarica la pagina"})
        yield "", storico, nascosto, ""
        return
    storico.append({"role": "user", "content": messaggio}) 
    storico.append(gradio.ChatMessage(
        role = "assistant",
        content = "",
        metadata = {"title": "Il modello sta elaborando la richiesta...", "status": "pending"}
    ))
    yield "", storico, nascosto, ""
    harness: KirinHarness = sessione["harness"]
    coda: asyncio.Queue = asyncio.Queue()
    async def registra_tool(nome_tool: str, tool_args: dict, tool_res: str):
        log.info(f"[UI] Tool: {nome_tool}")
        await coda.put(("tool", nome_tool, tool_args, tool_res))
    # mette in pausa l'harness finche' l'utente non clicca Approva o Rifiuta
    async def chiedi_conferma(nome_tool, tool_args, anteprima):
        futuro = asyncio.get_running_loop().create_future()
        sessione["attesa_hitl"] = futuro
        await coda.put(("conferma", nome_tool, tool_args, anteprima))
        try:
            ris = await futuro
        finally:
            if sessione.get("attesa_hitl") is futuro:
                sessione["attesa_hitl"] = None
        return bool(ris)
    async def esegui_richiesta(): 
        try:
            risposta = await harness.chiedi(messaggio, callback = registra_tool, conferma_cb = chiedi_conferma)
            await coda.put(("risposta", risposta))
        except Exception as ex:
            log.error(f"[UI] Errore durante la richiesta: {ex}")
            await coda.put(("errore", ex))
    task = asyncio.create_task(esegui_richiesta())
    try:
        while True:
            evento  = await coda.get()
            tipo = evento[0]
            if tipo == "conferma":
                _, nome_tool, tool_args, anteprima = evento
                storico[-1] = gradio.ChatMessage(
                    role = "assistant",
                    content = "",
                    metadata = {"title": f"In attesa di conferma utente per '{nome_tool}'...", "status": "pending"}
                )
                yield "", storico, gradio.update(visible = True), _testo_conferma(nome_tool, tool_args, anteprima)
            elif tipo == "tool":
                _, nome_tool, tool_args, tool_res = evento
                dettaglio = (
                    f"Argomenti:\n{json.dumps(tool_args, indent=2, ensure_ascii=False)}\n"
                    f"Risultato:\n{json.dumps(tool_res, indent=2, ensure_ascii=False)}\n"
                )
                storico.insert(-1, gradio.ChatMessage(role = "assistant", content = dettaglio,
                                                      metadata = {"title": f"Tool {nome_tool}",
                                                                  "status": "done"}))
                storico[-1] = gradio.ChatMessage(role = "assistant", content = "",
                                                 metadata = {"title": f"Tool '{nome_tool}' completato. Il modello sta continuando...",
                                                            "status": "pending"})
                yield "", storico, nascosto, ""
            elif tipo == "risposta":
                storico.pop()
                storico.append({"role": "assistant", "content": evento[1]})
                yield "", storico, nascosto, ""
                break
            elif tipo == "errore":
                storico.pop()
                storico.append({"role": "assistant", "content": f"Si è verificato un errore: '{evento[1]}'"})
                yield "", storico, nascosto, ""
                break
    finally:
        _sblocca_attesa(sessione, False)
        if not task.done():
            task.cancel()

def applica_impostazioni(max_turni, max_token, max_ripetizioni, sessione: dict | None):
    if not sessione:
        return "Sessione MCP non attiva."
    if max_turni is None or int(max_turni) < 1:
        return "Valore non valido: i turni massimi devono essere almeno 1."
    if max_token is None or int(max_token) < 0:
        return "Valore non valido: il budget token deve essere >= 0 (0 = illimitato)."
    if max_ripetizioni is None or int(max_ripetizioni) < 2:
        return "Valore non valido: le ripetizioni massime devono essere almeno 2."
    harness: KirinHarness = sessione["harness"]
    harness.turni_max = int(max_turni)
    harness.token_max = int(max_token) if int(max_token) > 0 else None
    harness.ripetizioni_max = int(max_ripetizioni)
    log.info(f"[UI] Impostazioni aggiornate: turni_max={harness.turni_max}, "
             f"token_max={harness.token_max}, ripetizioni_max={harness.ripetizioni_max}")
    budget_txt = str(harness.token_max) if harness.token_max else "illimitato"
    return (f"Impostazioni aggiornate: Turni max = {harness.turni_max}, "
            f"Budget token = {budget_txt}, Max ripetizioni = {harness.ripetizioni_max}")

async def _leggi_json(harness: KirinHarness, uri: str):
    return json.loads(await harness.leggi_risorsa(uri))

async def carica_catalogo(sessione: dict | None):
    if not sessione:
        return pandas.DataFrame(), pandas.DataFrame(), pandas.DataFrame(), "Sessione MCP non attiva."
    harness: KirinHarness = sessione["harness"]
    try:
        ruoli = await _leggi_json(harness, "kirin://ruoli")
        permessi = await _leggi_json(harness, "kirin://permessi")
        conflitti = await _leggi_json(harness, "kirin://policy/conflitti")
        nomi = {p["Permesso_id"]: p["Nome_sistema"] for p in permessi}
        conflitti_tab = [{
            "Permesso A": f"{c['Permesso_a_id']} - {nomi.get(c['Permesso_a_id'], '?')}",
            "Permesso B": f"{c['Permesso_b_id']} - {nomi.get(c['Permesso_b_id'], '?')}",
            "Motivo": c.get("Motivo")
        } for c in conflitti]
        log.info("[UI] Catalogo caricato")
        return (pandas.DataFrame(ruoli), pandas.DataFrame(permessi), pandas.DataFrame(conflitti_tab),
                f"Caricati {len(ruoli)} ruoli, {len(permessi)} permessi e {len(conflitti)} regole SoD.")
    except Exception as ex:
        log.error(f"[UI] Errore lettura risorse MCP: {ex}")
        return pandas.DataFrame(), pandas.DataFrame(), pandas.DataFrame(), f"Errore caricamento catalogo: {ex}"

def nuova_chat(sessione: dict | None):
    if sessione:
        _sblocca_attesa(sessione, False)
        sessione["harness"].resetta_chat()
    log.info("[UI] Chat azzerata")
    return [], "Conversazione azzerata (Server MCP ancora connesso).", gradio.update(visible = False), ""

# costruzione della finestra
with gradio.Blocks(title = "Kirin - Governance Accessi RBAC", fill_height = True, fill_width = True) as finestra:
    stato_sessione = gradio.State(value = None, delete_callback = _chiudi_sessione)
    gradio.Markdown("# Kirin - Assistente RBAC e Governance Accessi")
    stato_info = gradio.Markdown("connessione al server MCP in corso...")
    with gradio.Sidebar(label = "Lista Tool", open = False, width = 420):
        nomi_tools= gradio.DataFrame(label = "Lista tool", interactive = False, wrap = True,
                                     buttons = [], show_search = "none")
    with gradio.Tabs():
        with gradio.Tab("Chat con Kirin"):
            with gradio.Column(scale = 1):
                chatbot = gradio.Chatbot(label = "Chat con Kirin", buttons = ["copy"], 
                                         layout = "bubble", elem_id = "kirin-chat",
                                         min_height = 300, height = "calc(100vh - 300px)")
                with gradio.Row():
                    casella_msg = gradio.Textbox(placeholder = "Scrivi una richiesta.", 
                                                 show_label = False, scale = 5)
                    btn_invia = gradio.Button("Invia", variant = "primary", scale = 1)
                    btn_reset = gradio.Button("Nuova chat", variant = "secondary")
        with gradio.Tab("Catalogo & Policy", elem_id = "kirin-catalogo") as tab_catalogo:
            stato_catalogo = gradio.Markdown("")
            with gradio.Tabs():
                with gradio.Tab("Ruoli"):
                    gradio.Markdown("### Ruoli (`kirin://ruoli`)")
                    tabella_ruoli = gradio.DataFrame(interactive = False, wrap = True, max_height = ALTEZZA_TABELLE, buttons = ["copy"])
                with gradio.Tab("Permessi"):
                    gradio.Markdown("### Permessi (`kirin://permessi`)")
                    tabella_permessi = gradio.DataFrame(interactive = False, wrap = True, max_height = ALTEZZA_TABELLE, buttons = ["copy"])
                with gradio.Tab("Conflitti SoD"):
                    gradio.Markdown("### Policy conflitti SoD (`kirin://policy/conflitti`)")
                    tabella_conflitti = gradio.DataFrame(interactive = False, wrap = True, max_height = ALTEZZA_TABELLE, buttons = ["copy"])
        with gradio.Tab("Impostazioni"):
            with gradio.Row():
                with gradio.Column(scale = 1, min_width = 320):
                    with gradio.Group():
                        campo_turni_max = gradio.Number(
                            value = TURNI_MAX_DEFAULT, maximum = 100, minimum = 1, precision = 0,
                            label = "Turni massimi per richiesta"
                        )
                        campo_token_max = gradio.Number(
                            value = TOKEN_MAX_DEFAULT, maximum = 500000, minimum = 0, precision = 0,
                            label = "Budget massimo token per richiesta (0 = illimitato)"
                        )
                        campo_ripetizioni_max = gradio.Number(
                            value = RIPETIZIONI_MAX_DEFAULT, maximum = 20, minimum = 2, precision = 0,
                            label = "Max chiamate identiche prima di fermarsi"
                        )
                        btn_applica = gradio.Button("Applica", variant = "primary")
                with gradio.Column(scale = 1, min_width = 320):
                    with gradio.Group():
                        btn_scarica_log = gradio.Button("Scarica log (.txt)", variant = "secondary")
                        btn_download_log_hidden = gradio.DownloadButton(visible = "hidden", elem_id = "btn-scarica-log-hidden")
                with gradio.Column(scale = 1):
                    pass
    with gradio.Column(visible = False, scale = 0, elem_id = "kirin-conferma") as box_conferma:
        testo_conferma = gradio.Markdown("", elem_id = "kirin-conferma-testo")
        with gradio.Row():
            btn_approva = gradio.Button("Approva operazione", variant = "primary")
            btn_rifiuta = gradio.Button("Rifiuta", variant = "stop")
    # eventi
    finestra.load(avvio_sessione, outputs=[stato_sessione, chatbot, stato_info, nomi_tools])
    casella_msg.submit(invia_msg, inputs = [casella_msg, chatbot, stato_sessione],
                       outputs = [casella_msg, chatbot, box_conferma, testo_conferma], show_progress = "hidden")
    btn_invia.click(invia_msg, inputs = [casella_msg, chatbot, stato_sessione],
                    outputs = [casella_msg, chatbot, box_conferma, testo_conferma], show_progress = "hidden")
    btn_approva.click(approva_operazione, inputs = [stato_sessione],
                      outputs = [box_conferma, testo_conferma], queue = False)
    btn_rifiuta.click(rifiuta_operazione, inputs = [stato_sessione],
                      outputs = [box_conferma, testo_conferma], queue = False)
    btn_reset.click(nuova_chat, inputs = [stato_sessione],
                    outputs = [chatbot, stato_info, box_conferma, testo_conferma])
    out_catalogo = [tabella_ruoli, tabella_permessi, tabella_conflitti, stato_catalogo]
    tab_catalogo.select(carica_catalogo, inputs = [stato_sessione], outputs = out_catalogo)
    btn_applica.click(
        applica_impostazioni,
        inputs = [campo_turni_max, campo_token_max, campo_ripetizioni_max, stato_sessione],
        outputs = [stato_info]
    )
    btn_scarica_log.click(
        scarica_log,
        outputs = [btn_download_log_hidden]
    ).then( 
        fn = None, js = "() => { const el = document.querySelector('#btn-scarica-log-hidden'); if (el) el.click(); }",
    )

# foglio di stile
CSS = """
html, body {
    margin: 0;
    padding: 0;
    height: 100vh;
    width: 100vw;
    overflow: hidden;
}
.gradio-container {
    height: 100vh !important;
    max-height: 100vh !important;
    max-width: 100vw !important;
    overflow: hidden !important;
    box-sizing: border-box;
}
.tabs, .tabitem {
    flex: 1 1 auto;
    min-height: 0;
    overflow: auto;
}
#kirin-catalogo {
    height: calc(100vh - 170px) !important;
    max-height: calc(100vh - 170px) !important;
    overflow-y: auto !important;
}
#kirin-chat button[aria-label="Clear"],
#kirin-chat button[title="Azzera"] {
    display: none !important;
}
#kirin-conferma {
    position: fixed !important;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    z-index: 1000;
    width: min(680px, 92vw) !important;
    height: auto !important;
    max-height: 85vh;
    padding: 20px;
    border-radius: 12px;
    border: 2px solid var(--color-accent);
    background: var(--background-fill-primary);
    box-shadow: 0 12px 40px rgba(0, 0, 0, 0.35);
}
#kirin-conferma-testo {
    max-height: 55vh;
    overflow-y: auto;
    padding-right: 4px;
}
"""

try:
    import webview
except ImportError:
    webview = None

if __name__ == "__main__":
    if webview is None:
        _flg_chiusura = True
        finestra.launch(theme = gradio.themes.Ocean().set(button_transform_hover = "none"), css = CSS, inbrowser = True)
    else:
        flg_webview = False
        try:
            _, local_url, _ = finestra.launch(theme = gradio.themes.Ocean().set(button_transform_hover = "none"), css = CSS, 
                                              inbrowser = False, prevent_thread_lock = True)
            webview.settings["ALLOW_DOWNLOADS"] = True
            webview.create_window("Kirin - Governance Accessi RBAC", local_url, width=1280, height=820)
            webview.start()
            flg_webview = True
            sess = _sessione_in_corso
            if sess is not None:
                _chiudi_sessione(sess)
                sess["finito"].wait(timeout = 3.0)
            finestra.close()
        except Exception as ex:
            log.warning(f"[UI] pywebview non disponibile ({ex}), apertura nel browser...")
            if not flg_webview:
                finestra.close()
                _flg_chiusura = True
                finestra.launch(theme = gradio.themes.Ocean().set(button_transform_hover = "none"), css = CSS, inbrowser = True)
