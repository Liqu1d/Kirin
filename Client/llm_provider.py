# Classe che serve per la gestione del modello LLM in uso.

# La chiamata a modello è eseguita da litellm che si occupa di tradurre la chiamata in un formato 
# comprensibile a diversi modelli. Si rimadna alla documentazione di litellm per maggiori informazioni.

from litellm import acompletion
from dotenv import load_dotenv
import os

# carica le variabili dal file .env
# il .env deve essere nella stessa cartella di questo file
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

class LLMProvider:
    # model, apikey e api_base vengono presi da un file .env oppure dalle variabili d'ambiente
    def __init__(self, model = None, apikey = None, apibase = None):
        # model: nome modello
        self.model =  model or os.getenv("LLM_MODEL", "gemini/gemini-3.5-flash-lite")
        # apikey: chiave dell'api
        self.apikey = apikey or os.getenv("LLM_API_KEY") or None
        # api_base: endpoint del modello (nel caso serva)
        self.apibase = apibase or os.getenv("LLM_API_BASE") or None
        self.ultimo_uso = None

    async def genera(self, messages, tools):
        # chiamaata a litellm
        response = await acompletion(model = self.model, messages = messages, 
                                     tools = tools if tools else None,
                                     tool_choice = "auto" if tools else None, 
                                     api_key = self.apikey, api_base = self.apibase)
        msg = response.choices[0].message
        # token usati
        self.ultimo_uso = getattr(response, "usage", None)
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