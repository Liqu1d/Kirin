# Classe che serve per la gestione del modello LLM in uso.

# La chiamata a modello è eseguita da litellm che si occupa di tradurre la chiamata in un formato 
# comprensibile a diversi modelli. Si rimadna alla documentazione di litellm per maggiori informazioni.

from dataclasses import dataclass
from typing import Protocol, runtime_checkable
from litellm import acompletion
from dotenv import load_dotenv
import os

# carica le variabili dal file .env
# il .env deve essere nella stessa cartella di questo file
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# Conteggio dei token di una singola chiamata, indipendente dalla libreria sottostante
@dataclass(frozen = True)
class UsoToken:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

# Interfaccia che l'harness richiede ad un provider LLM. Qualsiasi classe che la rispetta
# può sostituire LLMProvider senza modificare l'harness.
@runtime_checkable
class LLMClient(Protocol):
    model: str
    ultimo_uso: UsoToken | None

    async def genera(self, messages: list[dict], tools: list[dict] | None) -> dict: ...

class LLMProvider:
    # model, apikey e api_base vengono presi da un file .env oppure dalle variabili d'ambiente
    def __init__(self, model = None, apikey = None, apibase = None):
        # model: nome modello
        self.model =  model or os.getenv("LLM_MODEL", "gemini/gemini-3.5-flash-lite")
        # apikey: chiave dell'api
        self.apikey = apikey or os.getenv("LLM_API_KEY") or None
        # api_base: endpoint del modello (nel caso serva)
        self.apibase = apibase or os.getenv("LLM_API_BASE") or None
        self.ultimo_uso: UsoToken | None = None

    async def genera(self, messages, tools):
        # chiamaata a litellm
        response = await acompletion(model = self.model, messages = messages, 
                                     tools = tools if tools else None,
                                     tool_choice = "auto" if tools else None, 
                                     api_key = self.apikey, api_base = self.apibase)
        msg = response.choices[0].message
        # token usati
        uso = getattr(response, "usage", None)
        self.ultimo_uso = UsoToken(
            prompt_tokens = getattr(uso, "prompt_tokens", 0) or 0,
            completion_tokens = getattr(uso, "completion_tokens", 0) or 0,
            total_tokens = getattr(uso, "total_tokens", 0) or 0
        ) if uso else None
        # risposta generata
        res = {
            "role": "assistant",
            "content": msg.content or ""
        }
        # eventuali chiamate a tool
        if getattr(msg, "tool_calls", None):
            res["tool_calls"] = [{
                "id": tc.id,
                "type": "function",
                "function": {
                    "name": tc.function.name,
                    "arguments": tc.function.arguments
                }
            } for tc in msg.tool_calls]
        return res