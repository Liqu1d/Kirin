import json
import os
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Logs")
LARGHEZZA = 100
RIENTRO = 6

def log_file_giorno(data = None):
    giorno = (data or datetime.now()).strftime("%Y-%m-%d")
    return os.path.join(LOG_DIR, f"kirin_log_{giorno}.txt")

class EventLogger:
    # Scrive gli eventi in un file di testo giornaliero (in append) dentro Client/Logs
    def __init__(self):
        self._seq = 0
        self._intestazione_scritta_su = None

    def log(self, evento, **campi):
        self._seq += 1
        adesso = datetime.now()
        record = {
            "timestamp": adesso.strftime("%H:%M:%S.%f")[:-3],
            "seq": self._seq,
            "evento": evento,
            **campi
        }
        percorso = log_file_giorno(adesso)
        os.makedirs(LOG_DIR, exist_ok = True)
        testo = ""
        if self._intestazione_scritta_su != percorso:
            data_str = adesso.strftime("%Y-%m-%d %H:%M:%S")
            titolo = f" NUOVA SESSIONE - {data_str} ".center(LARGHEZZA)
            testo += "=" * LARGHEZZA + "\n" + titolo + "\n" + "=" * LARGHEZZA + "\n\n"
            self._intestazione_scritta_su = percorso
        if evento == "messaggio_utente":
            testo += "-" * LARGHEZZA + "\n\n"
        testo += _formatta_evento(record) + "\n\n"
        with open(percorso, "a", encoding = "utf-8") as f:
            f.write(testo)
        return record

def _rientra(testo, rientro = RIENTRO):
    righe = str(testo).splitlines()
    if not righe:
        return " " * rientro
    return "\n".join(" " * rientro + r for r in righe)

def _json_leggibile(valore):
    # se il valore è una stringa JSON la formatta altrimenti la lascia com'è
    if isinstance(valore, str):
        try:
            valore = json.loads(valore)
        except ValueError:
            return valore
    return json.dumps(valore, ensure_ascii = False, indent = 2, default = str)

def _ultimo_messaggio(messaggi):
    if not messaggi:
        return "(nessuno)"
    m = messaggi[-1]
    ruolo = m.get("role", "?")
    contenuto = m.get("content", "")
    if ruolo == "tool":
        return f"[tool {m.get('name', '')}]\n{_rientra(_json_leggibile(contenuto), RIENTRO + 2)}"
    return f"[{ruolo}]\n{_rientra(contenuto, RIENTRO + 2)}"

def _formatta_evento(evento):
    tipo = evento.get("evento")
    testa = f"[{evento.get('timestamp', '')}] #{evento.get('seq', '?')}"
    if "turno" in evento:
        testa += f" T{evento['turno']}"
    if tipo == "sessione_avviata":
        tools = ", ".join(evento.get("tool_disponibili", []))
        return (f"{testa} Sessione Avviata\n"
                f"      Modello : {evento.get('modello')}\n"
                f"      Tool    : {tools}")
    elif tipo == "messaggio_utente":
        return f"{testa} Utente\n{_rientra(evento.get('contenuto', ''))}"
    elif tipo == "llm_richiesta":
        messaggi = evento.get("messaggi", [])
        return (f"{testa} Richiesta al Modello ({evento.get('modello')})\n"
                f"      Messaggi nel contesto: {len(messaggi)}; tool offerti: {len(evento.get('tools', []))}\n"
                f"      Ultimo messaggio inviato: {_ultimo_messaggio(messaggi)}")
    elif tipo == "llm_risposta":
        token = evento.get("token")
        if token:
            tok = f"token: prompt {token['prompt']}, completion {token['completion']}, totale {token['totale']}"
        else:
            tok = "token: n/d"
        righe = [f"{testa} Risposta del Modello ({evento.get('durata_ms')} ms; {tok})"]
        if evento.get("contenuto"):
            righe.append(_rientra(evento["contenuto"]))
        for tc in evento.get("tool_calls") or []:
            f = tc.get("function", {})
            righe.append(f"      -> richiede il tool '{f.get('name')}'")
        return "\n".join(righe)
    elif tipo == "tool_invocato":
        parametri = _rientra(_json_leggibile(evento.get("parametri")), RIENTRO + 2)
        return (f"{testa} Tool Invocato: {evento.get('tool')}\n"
                f"      Parametri:\n{parametri}")
    elif tipo == "conferma_hitl":
        esito = "Approvata" if evento.get("approvato") else "Rifiutata"
        parametri = _rientra(_json_leggibile(evento.get("parametri")), RIENTRO + 2)
        return (f"{testa} Conferma HITL: {evento.get('tool')} -> {esito}\n"
                f"      Parametri:\n{parametri}")
    elif tipo == "tool_risultato":
        esito = str(evento.get("esito", "")).upper()
        risultato = _rientra(_json_leggibile(evento.get("risultato")), RIENTRO + 2)
        return (f"{testa} Tool risultato: {evento.get('tool')} -> {esito} ({evento.get('durata_ms')} ms)\n"
                f"{risultato}")
    elif tipo == "ciclo_terminato":
        motivi = {
            "risposta_finale": "risposta finale del modello",
            "turni_esauriti": "Numero massimo di turni raggiunto",
            "budget_token_superato": "Budget massimo di token superato",
            "loop_rilevato": "Ciclo ripetitivo di chiamate a tool rilevato"
        }
        motivo = motivi.get(evento.get("motivo"), evento.get("motivo"))
        dettagli = f"Turni: {evento.get('turni')}; token totali: {evento.get('token_totali')}"
        if evento.get("token_max"):
            dettagli += f" / {evento.get('token_max')}"
        if evento.get("durata_ms") is not None:
            dettagli += f"; durata totale: {evento.get('durata_ms')} ms"
        if evento.get("tool"):
            dettagli += f"; tool ripetuto: {evento.get('tool')} ({evento.get('ripetizioni')}x)"
        return f"{testa} Ciclo Terminato: {motivo}\n      {dettagli}"
    elif tipo == "errore":
        riga = f"{testa} Errore in '{evento.get('fase')}': {evento.get('tipo')}"
        if evento.get("tool"):
            riga += f" (tool {evento.get('tool')})"
        return f"{riga}\n{_rientra(evento.get('messaggio', ''))}"
    elif tipo == "chat_resettata":
        return f"{testa} Chat resettata"
    elif tipo == "sessione_chiusa":
        token = evento.get("token") or {}
        return (f"{testa} Sessione Chiusa\n"
                f"      Token totali sessione: prompt {token.get('prompt', 0)}, "
                f"completion {token.get('completion', 0)}, totale {token.get('totale', 0)}")
    return f"{testa} {tipo}\n{_rientra(_json_leggibile(evento), RIENTRO + 2)}"
