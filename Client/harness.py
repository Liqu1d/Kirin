# Modulo contenente la classe dell'harness ed una funzione di test

import json
import sys
import os
import time
import logging
import inspect
import jsonschema
from contextlib import AsyncExitStack
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from llm_provider import LLMClient, LLMProvider
from event_log import EventLogger

# Prompt che verrà fornito al modello all'inizializzazione dell'harness

PROMPT_SISTEMA = """Sei Kirin, un assistente specializzato in RBAC (Role-Based Access Control) e governance degli accessi aziendali.
Il tuo compito è supportare gli operatori nella gestione dei permessi dei dipendenti in base ai loro Ruoli aziendali:
- Ricercare i dipendenti (tool `cerca_dipendente`).
- Calcolare il delta tra i permessi attuali di un dipendente e quelli previsti dai suoi ruoli
  attuali o da nuovi ruoli target (tool `calcola_delta_accessi`), individuando permessi mancanti, 
  permessi in eccesso e conflitti di Segregation of Duties (campo `conflitti_sod`).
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
4. Se rilevi conflitti SoD (campo `conflitti_sod` di `calcola_delta_accessi`), segnalali sempre con massima priorità spiegando 
   il motivo dell'incompatibilità prima di procedere con qualsiasi richiesta.

Se ti vengono poste richieste non pertinenti alla tua area di competenza, rispondi che non puoi
essere d'aiuto.
"""

SERVER_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Server", "server.py"))

# limiti default del ciclo
TURNI_MAX_DEFAULT = 15
TOKEN_MAX_DEFAULT = 50000
RIPETIZIONI_MAX_DEFAULT = 3

# salva solo bozze in memoria
TOOL_SENZA_CONFERMA = {"prepara_richieste_accessi"}

logging.basicConfig(level=logging.WARNING, format="%(message)s")
log = logging.getLogger("kirin")
log.setLevel(logging.INFO)

# Oggetto harness della'applicazione. Il ciclo agentico è eseguito nel metodo chiedi()

class KirinHarness:
    def __init__(self, provider_llm: LLMClient | None = None, server_path = SERVER_PATH,
                 eventi = None, turni_max = TURNI_MAX_DEFAULT,
                 token_max = TOKEN_MAX_DEFAULT, ripetizioni_max = RIPETIZIONI_MAX_DEFAULT):
        self.server_path = server_path
        self.llm = provider_llm or LLMProvider()
        # log di ogni passo della sessione
        self.eventi = eventi or EventLogger()
        self.stack = AsyncExitStack()
        self.session = None
        self.mcp_tools = []
        self.tools_per_nome = {}
        self.schema_tools = []
        self.messaggi = [{"role": "system", "content": PROMPT_SISTEMA}]
        self.turni_max = turni_max
        self.token_max = token_max
        self.ripetizioni_max = ripetizioni_max
        self.ultimo_motivo_arresto = None
        self.ultime_bozze = {}
        self._token_richiesta = 0
        self._token_sessione_prompt = 0
        self._token_sessione_completion = 0
        self._token_sessione_totale = 0
        log.info(f"[HARNESS] Fine inizializzazione KirinHarness. Modello: '{self.llm.model}'")

    # Viene fornito al modello il prompt di istruzioni
    def resetta_chat(self):
        self.messaggi = [{"role": "system", "content": PROMPT_SISTEMA}]
        self.ultime_bozze = {}
        self.eventi.log("chat_resettata")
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
        self.tools_per_nome = {}
        self.schema_tools = []
        nomi = []
        for tool in self.mcp_tools:
            nomi.append(tool.name)
            self.tools_per_nome[tool.name] = tool
            self.schema_tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.input_schema
                }
            })
        self.eventi.log("sessione_avviata", modello = self.llm.model, tool_disponibili = nomi)
        log.info("[HARNESS] Connessione riuscita")
        
    async def chiudi_connessione(self):
        self.eventi.log(
            "sessione_chiusa",
            token = {
                "prompt": self._token_sessione_prompt,
                "completion": self._token_sessione_completion,
                "totale": self._token_sessione_totale
            }
        )
        log.info(
            f"[HARNESS] Totale token sessione: prompt = {self._token_sessione_prompt}, "
            f"completion = {self._token_sessione_completion}, totale = {self._token_sessione_totale}"
        )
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

    def _valida_parametri(self, nome_tool, tool_args):
        tool = self.tools_per_nome.get(nome_tool)
        if tool == None or not tool.input_schema:
            return None
        schema = tool.input_schema
        # controllo parametri inventati dal modello
        proprieta = schema.get("properties")
        if proprieta != None:
            sconosciuti = []
            for k in tool_args:
                if k not in proprieta:
                    sconosciuti.append(k)
            if sconosciuti:
                return "parametri non riconosciuti: " + ", ".join(sconosciuti)
        try:
            jsonschema.validate(instance = tool_args, schema = schema)
        except jsonschema.ValidationError as ex:
            if ex.path:
                campo = ".".join(str(p) for p in ex.path)
                return ex.message + " (campo '" + campo + "')"
            return ex.message
        return None

    def _richiede_conferma(self, nome_tool):
        if nome_tool in TOOL_SENZA_CONFERMA:
            return False
        tool = self.tools_per_nome.get(nome_tool)
        if tool == None:
            return False
        ann = getattr(tool, "annotations", None)
        if ann != None and getattr(ann, "read_only_hint", None) == False:
            return True
        return False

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
        fallito = bool(getattr(res, "is_error", False))
        log.info(f"[HARNESS] Tool lanciato {nome_tool}\nCon risultato:\n{risultato})")
        return risultato, fallito

    # Ciclo agentico
    async def chiedi(self, msg_utente, callback = None, conferma_cb = None):
        if self.session == None:
            raise RuntimeError("Harness non connesso. Chiama 'await harness.connessione()' prima.")
        turni_max = int(self.turni_max)
        if turni_max < 1:
            turni_max = 1
        self.messaggi.append({"role": "user", "content": msg_utente})
        self.eventi.log("messaggio_utente", contenuto = msg_utente)
        t_inizio = time.time()
        attesa_hitl = 0.0
        self._token_richiesta = 0
        self.ultimo_motivo_arresto = None
        chiamate_fatte = {}
        bozze_create = False
        i = 1
        while i <= turni_max:
            log.info(f"[HARNESS] Turno: {i}/{turni_max}")
            msg_assistente = await self._chiama_llm(self.messaggi, self.schema_tools, i)
            tool_calls = msg_assistente.get("tool_calls")
            if not tool_calls:
                self.messaggi.append(msg_assistente)
                risposta = msg_assistente.get("content") or ""
                self.ultimo_motivo_arresto = "risposta_finale"
                durata_totale_ms = max(0, int((time.time() - t_inizio - attesa_hitl) * 1000))
                self.eventi.log("ciclo_terminato", motivo = "risposta_finale", turni = i,
                                token_totali = self._token_richiesta, durata_ms = durata_totale_ms)
                return risposta
            # controllo se ho superato i token massimi
            if self.token_max != None and self.token_max > 0:
                if self._token_richiesta >= self.token_max:
                    msg_stop = "Esecuzione interrotta: superato il limite massimo di token (" + str(self._token_richiesta) + "/" + str(self.token_max) + "). Prova a riformulare la richiesta o alza il limite nelle Impostazioni."
                    self.messaggi.append({"role": "assistant", "content": msg_stop})
                    self.ultimo_motivo_arresto = "budget_token_superato"
                    durata_totale_ms = max(0, int((time.time() - t_inizio - attesa_hitl) * 1000))
                    self.eventi.log("ciclo_terminato", motivo = "budget_token_superato", turni = i,
                                    token_totali = self._token_richiesta, token_max = self.token_max,
                                    durata_ms = durata_totale_ms)
                    log.warning("[HARNESS] Stop per budget token: " + str(self._token_richiesta) + "/" + str(self.token_max))
                    return msg_stop
            # controllo se sta chiamando sempre lo stesso tool con gli stessi parametri
            if self.ripetizioni_max != None and self.ripetizioni_max >= 2:
                for tc in tool_calls:
                    nome = tc["function"]["name"]
                    arg_raw = tc["function"]["arguments"]
                    try:
                        if isinstance(arg_raw, str):
                            temp = json.loads(arg_raw)
                        else:
                            temp = arg_raw
                        arg_str = json.dumps(temp, sort_keys = True, ensure_ascii = False, default = str)
                    except Exception:
                        arg_str = str(arg_raw).strip()
                    k = nome + "|" + arg_str
                    if k in chiamate_fatte:
                        chiamate_fatte[k] = chiamate_fatte[k] + 1
                    else:
                        chiamate_fatte[k] = 1
                    if chiamate_fatte[k] >= self.ripetizioni_max:
                        msg_stop = "Esecuzione interrotta: il modello sembra in loop (ha chiamato '" + nome + "' " + str(chiamate_fatte[k]) + " volte con gli stessi parametri)."
                        self.messaggi.append({"role": "assistant", "content": msg_stop})
                        self.ultimo_motivo_arresto = "loop_rilevato"
                        durata_totale_ms = max(0, int((time.time() - t_inizio - attesa_hitl) * 1000))
                        self.eventi.log("ciclo_terminato", motivo = "loop_rilevato", turni = i,
                                        token_totali = self._token_richiesta, tool = nome,
                                        ripetizioni = chiamate_fatte[k], durata_ms = durata_totale_ms)
                        log.warning("[HARNESS] Stop per loop su " + nome)
                        return msg_stop
            self.messaggi.append(msg_assistente)
            for tc in tool_calls:
                tool_id = tc["id"]
                nome_tool = tc["function"]["name"]
                args_grezzi = tc["function"]["arguments"]
                tempo_tool = time.time()
                esito = "ok"
                tool_args = args_grezzi
                tool_res = None
                # controllo se il tool esiste davvero sul server
                if nome_tool not in self.tools_per_nome:
                    disponibili = ", ".join(self.tools_per_nome.keys())
                    tool_res = json.dumps({
                        "error": "Tool '" + nome_tool + "' non disponibile. Tool disponibili: " + disponibili
                    }, ensure_ascii = False)
                    esito = "non_disponibile"
                    log.warning("[HARNESS] Tool non disponibile: " + nome_tool)
                else:
                    # parse e validazione dei parametri
                    err_params = None
                    if args_grezzi == None or args_grezzi == "":
                        tool_args = {}
                    elif isinstance(args_grezzi, str):
                        try:
                            tool_args = json.loads(args_grezzi)
                        except ValueError as ex:
                            err_params = "JSON non valido: " + str(ex)
                    else:
                        tool_args = args_grezzi
                    if err_params == None and not isinstance(tool_args, dict):
                        err_params = "i parametri devono essere un oggetto JSON"
                    if err_params == None:
                        err_params = self._valida_parametri(nome_tool, tool_args)
                    if err_params != None:
                        tool_res = json.dumps({
                            "error": "Parametri non validi per '" + nome_tool + "': " + err_params
                        }, ensure_ascii = False)
                        esito = "parametri_non_validi"
                        log.warning("[HARNESS] Parametri non validi per " + nome_tool + ": " + err_params)
                self.eventi.log("tool_invocato", turno = i,
                                tool = nome_tool, parametri = tool_args)
                if tool_res == None:
                    if nome_tool == "conferma_richieste_accessi" and bozze_create:
                        tool_res = json.dumps({
                            "error": (
                                "Blocco di sicurezza Harness: Non puoi chiamare 'conferma_richieste_accessi' "
                                "nello stesso turno in cui hai chiamato 'prepara_richieste_accessi'. "
                                "Fermati, mostra le bozze all'utente e attendi la sua risposta di conferma."
                            )
                        }, ensure_ascii = False)
                        esito = "bloccato"
                    elif self._richiede_conferma(nome_tool):
                        # conferma esplicita dell'utente prima di scrivere dati (HITL)
                        if conferma_cb == None:
                            esito = "bloccato"
                            tool_res = json.dumps({
                                "error": "Operazione bloccata: manca la conferma utente per eseguire '" + nome_tool + "'."
                            }, ensure_ascii = False)
                            log.warning("[HARNESS] Conferma HITL mancante per " + nome_tool)
                        else:
                            anteprima = None
                            if nome_tool == "conferma_richieste_accessi":
                                anteprima = self.ultime_bozze.get(tool_args.get("dipendente_id"))
                            tempo_hitl = time.time()
                            try:
                                ris_conf = conferma_cb(nome_tool, tool_args, anteprima)
                                if inspect.isawaitable(ris_conf):
                                    ris_conf = await ris_conf
                                approvato = bool(ris_conf)
                            except Exception as ex:
                                approvato = False
                                log.error("[HARNESS] Errore nella conferma HITL: " + str(ex))
                            attesa_hitl += time.time() - tempo_hitl
                            self.eventi.log("conferma_hitl", turno = i,
                                            tool = nome_tool, parametri = tool_args, approvato = approvato)
                            if not approvato:
                                esito = "rifiutato"
                                tool_res = json.dumps({
                                    "error": "Operazione annullata: l'utente ha rifiutato l'esecuzione di '" + nome_tool + "'."
                                }, ensure_ascii = False)
                                log.info("[HARNESS] Utente ha rifiutato " + nome_tool)
                            else:
                                tempo_tool = time.time()
                    if tool_res == None:
                        try:
                            tool_res, fallito = await self._lancia_tool(nome_tool, tool_args)
                            if fallito:
                                esito = "errore"
                                tool_res = json.dumps({
                                    "error": "Il tool '" + nome_tool + "' ha restituito un errore: " + tool_res
                                }, ensure_ascii = False)
                                log.error("[HARNESS] Tool " + nome_tool + " fallito lato server")
                            elif nome_tool == "prepara_richieste_accessi":
                                bozze_create = True
                                try:
                                    dati = json.loads(tool_res)
                                    if isinstance(dati, dict) and "bozze_richieste" in dati:
                                        self.ultime_bozze[tool_args.get("dipendente_id")] = dati["bozze_richieste"]
                                except ValueError:
                                    pass
                            elif nome_tool == "conferma_richieste_accessi":
                                self.ultime_bozze.pop(tool_args.get("dipendente_id"), None)
                        except Exception as ex:
                            esito = "errore"
                            tool_res = json.dumps({
                                "error": "Chiamata al tool '" + nome_tool + "' fallita (" + type(ex).__name__ + "): " + str(ex)
                            }, ensure_ascii = False)
                            log.error("[HARNESS] Eccezione eseguendo " + nome_tool + ": " + str(ex))
                ms = int((time.time() - tempo_tool) * 1000)
                self.eventi.log("tool_risultato", turno = i, tool = nome_tool,
                                esito = esito, risultato = tool_res, durata_ms = ms)
                if callback != None:
                    await callback(nome_tool, tool_args, tool_res)
                self.messaggi.append({
                    "role": "tool",
                    "tool_call_id": tool_id,
                    "name": nome_tool,
                    "content": tool_res
                })
            i = i + 1
        msg_stop = "Esecuzione interrotta: raggiunto il numero massimo di turni (" + str(turni_max) + ") senza una risposta finale. Prova a riformulare la richiesta o aumenta i turni nelle Impostazioni."
        self.messaggi.append({"role": "assistant", "content": msg_stop})
        self.ultimo_motivo_arresto = "turni_esauriti"
        durata_totale_ms = max(0, int((time.time() - t_inizio - attesa_hitl) * 1000))
        self.eventi.log("ciclo_terminato", motivo = "turni_esauriti", turni = turni_max,
                        token_totali = self._token_richiesta, durata_ms = durata_totale_ms)
        log.warning("[HARNESS] Stop per turni massimi: " + str(turni_max))
        return msg_stop

    async def _chiama_llm(self, messaggi, tools, turno = 0):
        nomi_tools = []
        for t in tools:
            nomi_tools.append(t["function"]["name"])
        self.eventi.log("llm_richiesta", turno = turno, modello = self.llm.model, messaggi = messaggi, tools = nomi_tools)
        t_inizio = time.time()
        self.llm.ultimo_uso = None
        try:
            risposta = await self.llm.genera(messaggi, tools)
        except Exception as ex:
            ms = int((time.time() - t_inizio) * 1000)
            self.eventi.log("errore", turno = turno, fase = "chiamata_llm", tipo = type(ex).__name__,
                            messaggio = str(ex), durata_ms = ms)
            raise
        uso = self.llm.ultimo_uso
        token = None
        if uso != None:
            token = {"prompt": uso.prompt_tokens, "completion": uso.completion_tokens, "totale": uso.total_tokens}
            self._token_richiesta = self._token_richiesta + uso.total_tokens
            self._token_sessione_prompt += uso.prompt_tokens
            self._token_sessione_completion += uso.completion_tokens
            self._token_sessione_totale += uso.total_tokens
            log.info(f"[HARNESS] Token usati: prompt = {uso.prompt_tokens}, completion = {uso.completion_tokens}, totale = {uso.total_tokens}")
        ms = int((time.time() - t_inizio) * 1000)
        self.eventi.log("llm_risposta", turno = turno, modello = self.llm.model, durata_ms = ms,
                        contenuto = risposta.get("content", ""), tool_calls = risposta.get("tool_calls"), token = token)
        log.info("[HARNESS] LLM Chiamata")
        return risposta

