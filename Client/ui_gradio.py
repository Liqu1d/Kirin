import sys
import os
import logging
import shutil
import tempfile
import asyncio
import json
import gradio
import pandas
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import KirinHarness

LOG_DIR = os.path.join(tempfile.gettempdir(), "kirin_logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "kirin_log.txt")

logging.basicConfig(level=logging.WARNING, format="%(message)s")
log = logging.getLogger("kirin")
log.setLevel(logging.INFO)

# handler per log file in formato .txt
_log_file_handler = next((h for h in log.handlers if isinstance(h, logging.FileHandler)), None)
if _log_file_handler is None:
    _log_file_handler = logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8")
    _log_file_handler.setLevel(logging.INFO)
    _log_file_handler.setFormatter(logging.Formatter("%(asctime)s %(message)s", 
                                                     datefmt="%Y-%m-%d %H:%M:%S"))
    log.addHandler(_log_file_handler)

# funzione per scaricare log
def scarica_log():
    _log_file_handler.flush()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    copia = os.path.join(LOG_DIR, f"kirin_log_{ts}.txt")
    shutil.copy2(LOG_FILE, copia)
    return copia

async def _gestisci_sessione_mcp(harness: KirinHarness, pronto: asyncio.Event,
                                 chiudi: asyncio.Event, errore: list[Exception]):
    try:
        await harness.connessione()
    except Exception as ex:
        errore.append(ex)
        pronto.set()
        return
    pronto.set()
    await chiudi.wait()
    await harness.chiudi_connessione()

def _chiudi_sessione(sessione: dict | None):
    if not sessione:
        return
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
    task_mcp = asyncio.create_task(_gestisci_sessione_mcp(harness, pronto, chiudi, errore))
    await pronto.wait()
    if errore:
        msg_err = [{"role": "assistant", 
                    "content": f"Errorer di conessione al server MCP: '{errore[0]}'"}]
        log.info("[UI] Fine avvio_sessione")
        return None, msg_err, "Connessione MCP Fallita", pandas.DataFrame()
    sessione = {"harness": harness, "chiudi": chiudi, "task": task_mcp, "loop": loop}
    benvenuto = [{
        "role": "assistant",
        "content": (f"Ciao! Sono **Kirin**, il tuo assistente per la governance degli accessi RBAC.\n\n"
                f"Come posso aiutarti oggi?")
    }]
    lista_tools = pandas.DataFrame([{"tool": t.name} for t in harness.mcp_tools])
    log.info("[UI] Sessione avviata")
    return sessione, benvenuto, f"Connesso, {len(harness.mcp_tools)} tools MCP disponibili.", lista_tools

# Generatore che chiama il ciclo agentico
async def invia_msg(messaggio: str, storico: list, sessione: dict | None):
    if not messaggio or not messaggio.strip():
        yield "", storico
        return
    storico = list(storico or [])
    if not sessione:
        storico.append({"role": "assistant", "content": "Sessione MCP non attiva. Ricarica la pagina"})
        yield "", storico
        return
    storico.append({"role": "user", "content": messaggio}) 
    storico.append(gradio.ChatMessage(
        role = "assistant",
        content = "",
        metadata = {"title": "Il modello sta elaborando la richiesta...", "status": "pending"}
    ))
    yield "", storico
    harness: KirinHarness = sessione["harness"]
    coda: asyncio.Queue = asyncio.Queue()
    async def registra_tool(nome_tool: str, tool_args: dict, tool_res: str):
        log.info(f"[UI] Tool: {nome_tool}")
        await coda.put(("tool", nome_tool, tool_args, tool_res))
    async def esegui_richiesta(): 
        try:
            risposta = await harness.chiedi(messaggio, callback=registra_tool)
            await coda.put(("risposta", risposta))
        except Exception as ex:
            log.error(f"[UI] Errore durante la richiesta: {ex}")
            await coda.put(("errore", ex))
    task = asyncio.create_task(esegui_richiesta())
    try:
        while True:
            evento  = await coda.get()
            tipo = evento[0]
            if tipo == "tool":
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
                yield "", storico
            elif tipo == "risposta":
                storico.pop()
                storico.append({"role": "assistant", "content": evento[1]})
                yield "", storico
                break
            elif tipo == "errore":
                storico.pop()
                storico.append({"role": "assistant", "content": f"Si è verificato un errore: '{evento[1]}'"})
                yield "", storico
                break
    finally:
        if not task.done():
            task.cancel()

def applica_impostazioni(max_turni: int, sessione: dict | None):
    if not sessione:
        return "Sessione MCP non attiva."
    sessione["harness"].turni_max = max_turni
    log.info(f"[UI] Turni massimi aggiornati a {max_turni}")
    return f"Impostazioni aggionrate: Turni max: '{max_turni}'"

def nuova_chat(sessione: dict | None):
    if sessione:
        sessione["harness"].resetta_chat()
    log.info("[UI] Chat azzerata")
    return [], "Conversazione azzerata (Server MCP ancora connesso)."

# costruzione della finestra
with gradio.Blocks(title = "Kirin - Governance Accessi RBAC", fill_height = True, fill_width = True) as finestra:
    stato_sessione = gradio.State(value = None, delete_callback = _chiudi_sessione)
    gradio.Markdown("# Kirin - Assistente RBAC e Governance Accssi")
    stato_info = gradio.Markdown("connessione al server MCP in corso...")
    with gradio.Sidebar(label = "Lista Tool", open = False, width = 420):
        nomi_tools= gradio.DataFrame(label = "Lista tool", interactive = False, wrap = True,
                                     buttons = [], show_search = "none")
    with gradio.Tabs():
        with gradio.Tab("Chat con Kirin"):
            with gradio.Column(scale = 1):
                chatbot = gradio.Chatbot(label = "Chat con Kirin", buttons = ["copy"], 
                                         layout = "bubble", elem_id = "kirin-chat")
                with gradio.Row():
                    casella_msg = gradio.Textbox(placeholder = "Scrivi una richiesta.", 
                                                 show_label = False, scale = 5)
                    btn_invia = gradio.Button("Invia", variant = "primary", scale = 1)
                    btn_reset = gradio.Button("Nuova chat", variant = "secondary")
        with gradio.Tab("Impostazioni"):
            with gradio.Row():
                with gradio.Column(scale = 1, min_width = 320):
                    with gradio.Group():
                        campo_turni_max = gradio.Number(maximum = 1000, minimum = 1, label = "Turni massimi")
                        btn_applica = gradio.Button("Applica", variant = "primary")
                with gradio.Column(scale = 1, min_width = 320):
                    with gradio.Group():
                        btn_scarica_log = gradio.Button("Scarica log (.txt)", variant = "secondary")
                        btn_download_log_hidden = gradio.DownloadButton(visible = "hidden", elem_id = "btn-scarica-log-hidden")
                with gradio.Column(scale = 1):
                    pass
    # eventi
    finestra.load(avvio_sessione, outputs=[stato_sessione, chatbot, stato_info, nomi_tools])
    casella_msg.submit(invia_msg, inputs = [casella_msg, chatbot, stato_sessione],
                       outputs = [casella_msg, chatbot], show_progress = "hidden")
    btn_invia.click(invia_msg, inputs = [casella_msg, chatbot, stato_sessione],
                    outputs = [casella_msg, chatbot], show_progress = "hidden")
    btn_reset.click(nuova_chat, inputs = [stato_sessione], outputs = [chatbot, stato_info])
    btn_applica.click(applica_impostazioni, inputs = [campo_turni_max, stato_sessione], outputs = [stato_info])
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
#kirin-chat button[aria-label="Clear"],
#kirin-chat button[title="Azzera"] {
    display: none !important;
}
"""

if __name__ == "__main__":
    finestra.launch(theme = gradio.themes.Ocean(), css = CSS, inbrowser = True)
