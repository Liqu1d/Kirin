# Modulo contenente la classe dell'harness ed una funzione di test

import json
import sys
import os
import logging
from contextlib import AsyncExitStack
from collections.abc import Callable
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from llm_provider import LLMProvider

# Prompt che verrà fornito al modello all'inizializzazione dell'harness

PROMPT_SISTEMA = """Sei Kirin, un assistente specializzato in RBAC (Role-Based Access Control) e governance degli accessi aziendali.
Il tuo compito è supportare gli operatori nella gestione dei permessi dei dipendenti in base ai loro Ruoli aziendali:
- Ricercare i dipendenti (tool `cerca_dipendente`).
- Calcolare il delta tra i permessi attuali di un dipendente e quelli previsti dai suoi ruoli
  attuali o da nuovi ruoli target (tool `calcola_delta_accessi`), individuando permessi mancanti, 
  permessi in eccesso e conflitti di Segregation of Duties (tool `conflitti_sod`).
- Verificare i permessi attivi da revocare in caso di offboarding ordinati per criticità 
  (`verifica_offboarding`).
- Visualizzare le richieste di accesso già aperte (in stato `BOZZA` o `ATTESA_APPROVAZIONE`) 
  per un dipendente (tool `visualizza_richieste_dipendente`).
- Preparare e confermare le richieste di concessione o revoca dei permessi secondo il flusso 
  in due fasi.

Regole fondamentali per rispettare i principi Human-In-The-Loop e segregazione dei compiti (SoD):
1. Quando devi richiedere o revocare dei permessi, usa sempre prima `prepara_richieste_accessi` 
   (Fase 1).
2. Mostra chiaramente all'utente l'anteprima delle bozze raggruppate per `Gruppo_approvatore` 
   (indicando anche sistema, ambito e criticità) e chiedi conferma esplicita.
3. NON chiamare mai `conferma_richieste_accessi` (Fase 2) finché l'utente non ha confermato 
   esplicitamente l'anteprima.
4. Se rilevi conflitti SoD (`conflitti_sod`), segnalali sempre con massima priorità spiegando 
   il motivo dell'incompatibilità prima di procedere con qualsiasi richiesta.
"""

SERVER_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Server", "server.py"))

logging.basicConfig(level=logging.WARNING, format="%(message)s")
log = logging.getLogger("kirin")
log.setLevel(logging.INFO)

# Oggetto harness della'applicazione. Il ciclo agentico è eseguito nel metodo chiedi()

class KirinHarness:
    def __init__(self, provider_llm: LLMProvider | None = None, server_path: str = SERVER_PATH):
        self.server_path = server_path
        self.llm = provider_llm or LLMProvider()
        self.stack = AsyncExitStack()
        self.session = None
        self.mcp_tools = []
        self.schema_tools = []
        self.messaggi = [{"role": "system", "content": PROMPT_SISTEMA}]
        self.turni_max = 100
        log.info(f"[HARNESS] Fine inizializzazione KirinHarness. Modello: '{self.llm.model}'")

    # Viene fornito al modello il prompt di istruzioni
    def resetta_chat(self):
        self.messaggi = [{"role": "system", "content": PROMPT_SISTEMA}]
        log.info("[HARNESS] Chat resettata")

    async def connessione(self):
        server_params = StdioServerParameters(
            command = sys.executable, 
            args = [self.server_path], 
            env = os.environ.copy()
        )
        stdio = await self.stack.enter_async_context(stdio_client(server_params))
        read, write = stdio
        self.session = await self.stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        tools_response = await self.session.list_tools()
        self.mcp_tools = tools_response.tools
        self.schema_tools = [{
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema
            }
        } for tool in self.mcp_tools]
        log.info("[HARNESS] Connessione riuscita")
        
    async def chiudi_connessione(self):
        await self.stack.aclose()
        self.session = None
        log.info("[HARNESS] Connessione chiusa")

    async def leggi_risorsa(self, uri):
        if not self.session:
            raise RuntimeError("Harness non connesso. Chiama 'await harness.connessione()' prima.")
        res = await self.session.read_resource(uri)
        t = [content.text for content in res.contents if hasattr(content, "text")]
        risultato = "\n".join(t)
        log.info(f"[HARNESS] Risorsa letta (uri={uri}\nCon risultato:\n{risultato})")
        return risultato

    async def _lancia_tool(self, nome_tool: str, arg_tool: dict):
        if not self.session:
            raise RuntimeError("Harness non connesso. Chiama 'await harness.connessione()' prima.")
        res = await self.session.call_tool(nome_tool, arguments = arg_tool)
        output = []
        for content in res.content:
            if hasattr(content, "text"):
                output.append(content.text)
            else:
                output.append(str(content))
        risultato = "\n".join(output)
        log.info(f"[HARNESS] Tool lanciato {nome_tool}\nCon risultato:\n{risultato})")
        return risultato

    # Ciclo agentico. Il numero massimo di turni è regolabile sia da UI sia modificando
    # il valore di default
    async def chiedi(self, msg_utente: str, callback: Callable | None = None):
        if not self.session:
            raise RuntimeError("Harness non connesso. Chiama 'await harness.connessione()' prima.")
        self.messaggi.append({"role": "user", "content": msg_utente})
        bozze_create = False
        i = 1
        while i <= self.turni_max:
            log.info(f"[HARNESS] Turno: {i}")
            msg_assistente = await self._chiama_llm(self.messaggi, self.schema_tools)
            self.messaggi.append(msg_assistente)
            tool_calls = msg_assistente.get("tool_calls")
            if not tool_calls:
                risposta = msg_assistente.get("content", "")
                return risposta
            for tc in tool_calls:
                tool_id = tc["id"]
                nome_tool = tc["function"]["name"]
                args = tc["function"]["arguments"]
                tool_args = json.loads(args) if isinstance(args, str) else args
                if nome_tool == "prepara_richieste_accessi":
                    bozze_create = True
                if nome_tool == "conferma_richieste_accessi" and bozze_create:
                    tool_res = json.dumps({
                        "error": (
                            "Blocco di sicurezza Harness: Non puoi chiamare 'conferma_richieste_accesso' "
                            "nello stesso turno in cui hai chiamato 'prepara_richieste_accessi'. "
                            "Fermati, mostra le bozze all'utente e attendi la sua risposta di conferma."
                        )
                    })
                else:
                    tool_res = await self._lancia_tool(nome_tool, tool_args)
                if callback:
                    await callback(nome_tool, tool_args, tool_res)
                self.messaggi.append({
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "name": nome_tool,
                    "content": tool_res
                })
            i += 1
                
    async def _chiama_llm(self, messaggi: list, tools: list) -> dict:
        risposta = await self.llm.genera(messaggi, tools)
        uso = self.llm.ultimo_uso
        if uso:
            log.info(f"[HARNESS] Token usati: prompt = {uso.prompt_tokens}, "
                     f"completion = {uso.completion_tokens}, totale = {uso.total_tokens}")
        log.info("[HARNESS] LLM Chiamata")
        return risposta

