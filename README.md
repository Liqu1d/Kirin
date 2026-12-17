# Kirin
Questo progetto consiste in un assistente AI per RBAC e governance degli accessi.

Link alla release più recente: https://github.com/Liqu1d/Kirin/releases/tag/v1.1.0.
---

## Indice
- [Struttura del progetto](#struttura-del-progetto)
- [Documentazione](#documentazione)
  - [Log di Test](#log-di-test)
- [Prerequisiti](#prerequisiti)
- [Installazione e configurazione](#installazione-e-configurazione)
  - [Creazione ambiente virtuale](#creazione-ambiente-virtuale)
  - [Installazione dipendenze](#installazione-dipendenze)
  - [Configurazione LLM](#configurazione-llm)
  - [Database SQLite (Opzionale)](#database-sqlite-opzionale)
- [Avvio dell'applicazione](#avvio-dellapplicazione)
- [Utilizzo e funzionalità](#utilizzo-e-funzionalità)
- [Informazioni LiteLLM](#informazioni-litellm)
- [Troubleshooting](#troubleshooting)

---

## Struttura del progetto
```text
Kirin/
├── Client/
│   ├── Logs/                 # Contiene i log giornalieri, creata a runtime
│   ├── .env.example          
│   ├── event_log.py          # Log strutturato dell'harness in file .txt leggibile
│   ├── harness.py            # Client MCP (stdio), loop agentico e guardrail HITL
│   ├── llm_provider.py       # Wrapper asincrono LiteLLM
│   └── ui_gradio.py          # Interfaccia utente
├── Database/                 # Contiene DB e relativi script
│   ├── KirinDB.db          
│   ├── Script DDL.sql        
│   └── Script DML.sql        # Dati di esempio per test e sviluppo
├── Docs/                     # Diagrammi vari
│   └── TestLogs/             # Log strutturati degli scenari di test
├── Server/
│   └── server.py             # Server MCP
├── CHANGELOG.md              # Registro delle modifiche
└── requirements.txt          # Dipendenze Python con vincoli di versione
```

---

## Documentazione
Nella cartella Docs/ è possibile trovare i seguenti grafici per approfondire l'architettura e i flussi
applicativi. La documentazione include:

- **Diagramma dei casi d'uso**
- **Diagramma ER** del database SQLite
- **Diagramma delle classi** del server MCP, dell'harness e dell'UI
- **Diagramma di sequenza** dell'invocazione del tool calcola_delta_accessi

I grafici sono forniti sia in formato .png sia in formato .drawio.

### Log di test
La cartella Docs/TestLogs/ contiene i log strutturati dei seguenti scenari di test:
- **Scenario 1:** controllo allineamento profilo;
- **Scenario 2:** Flusso completo human-in-the-loop con conferma approvata;
- **Scenario 3 (anomalo):** flusso HITL con conferma negata dall'utente;
- **Scenario 4 (anomalo):** tentativo di bypass del flusso human-in-the-loop;
- **Scenario 5:** rilevazione conflitto segregation of duties su simulazione cambio ruolo;
- **Scenario 6:** verifica offboarding multi-criticità;
- **Scenario 7:** consultazione richieste aperte;
- **Scenario 8 (anomalo):** richiesta ambigua per omonimia del dipendente;
- **Scenario 9 (anomalo):** richiesta ambigua e incompleta;
- **Scenario 10 (anomalo):** richiesta fuori ambito;
- **Scenario 11 (anomalo):** errore di un tool: dipendente inesistente;
- **Scenario 12 (anomalo):** interruzione di sicurezza per superamento budget token;

---

## Prerequisiti
Per poter utilizzare Kirin c'è bisogno dell'accesso ad un LLM con la relativa API Key oppure un endpoint locale compatibile con LiteLLM.
Inoltre sono richieste la versione di Python **3.12** e le seguenti dipendenze (definite con le versioni corrette anche nel file requirements.txt):
- mcp
- litellm
- python-dotenv
- gradio
- pandas
- pywebview
- jsonschema
Se non già installate sulla macchina, seguire le istruzioni nel prossimo paragrafo.
Opzionalmente è possibile utilizzare un client SQLite se si desidera ispezionare manualmente il database.

---

## Installazione e configurazione 
Prima di procedere, assicurarsi che Python 3.12 sia installato sul sistema eseguendo da terminale:
- su Windows (PowerShell):
  ```powershell
  py --list
  py -3.12 --version
  ```
- su MacOS / Linux:
  ```bash
  python3.12 --version
  ```

Se dai comandi la versione 3.12 di Python risulta non presente, è possibile scaricarla direttamente da [python.org](https://www.python.org/downloads/) oppure installarla con i seguenti comandi:
- su Windows (PowerShell):
    ```powershell
    winget install Python.Python.3.12
    ```
- su MacOS:
    ```bash
    brew install python@3.12
    ```

### Creazione ambiente virtuale
Una volta certi della presenza della corretta versione di Python, bisogna creare e attivare l'ambiente virtuale. Per farlo, aprire un terminale nella cartella Kirin ed eseguire i seguenti comandi: 
- su Windows (PowerShell):
  ```powershell
  py -3.12 -m venv .venv
  .venv\Scripts\Activate.ps1
  ```
- su MacOS / Linux:
  ```bash
  python3.12 -m venv .venv
  source .venv/bin/activate
  ```

Dopo aver attivato l'ambiente nel terminale dovrebbe apparire il prefisso (.venv).
Per verificare che l'ambiente virtuale attivo stia effettivamente usando Python 3.12:
```bash
python --version
# Output atteso: Python 3.12.x
```

### Installazione dipendenze
Tutte le dipendenze richieste dall'applicazione e le loro versioni sono raccolte nel file requirements.txt. 
Per installarle, eseguire con l'ambiente virtuale attivo (ovvero in presenza del prefisso '(.venv)'):
```bash
python -m pip install -r requirements.txt
```

### Configurazione LLM
Creare una copia del file Client/.env.example e rinominarla Client/.env.  
Il file .env va configurato in base alla volontà di usare un LLM remoto oppure uno in locale.
**Importante:** indipendentemente dalla modalità scelta, il modello deve supportare il tool/function calling per usare i tool MCP dell'applicazione.
- **Opzione A**: connessione ad un LLM remoto.
  Per utilizzare questa opzione è necessario ottenere una API key per accedere al modello che si vuole utilizzare. Possibili LLM gratuiti sono:
  - **Google Gemini**: accedere a [Google AI Studio](https://aistudio.google.com/apikey) con il proprio account Google, cliccare su "Create API key", selezionare o creare un progetto Google Cloud e copiare la chiave generata. Si consiglia di usare il modello gemini/gemini-3.5-flash-lite.
  - **Groq**: registrarsi o accedere a [GroqCloud Console](https://console.groq.com/keys), cliccare su "Create API Key", assegnare un nome alla chiave e copiarla subito poiché viene mostrata una volta sola (il piano gratuito prevede limiti di richieste e token in determinati periodi di tempo). Si consiglia di usare il modello groq/openai/gpt-oss-120b.
 
  Una volta ottenuta la chiave, impostare LLM_MODEL nel formato provider/modello richiesto da LiteLLM e LLM_API_KEY lasciando commentata o rimuovendo LLM_API_BASE.

- **Opzione B**: connessione ad un LLM locale con Ollama.
  Ollama è scaricabile dal sito ufficiale [ollama.com/download](https://ollama.com/download) oppure lanciando da terminale:
  - Su Windows (PowerShell):
    ```powershell
    winget install Ollama.Ollama
    ```
  - Su MacOS:
    ```bash
    brew install ollama
    ```
  - Su Linux:
    ```bash
    curl -fsSL https://ollama.com/install.sh | sh
    ```
  Per verificare l'installazione, eseguire:
  ```bash
  ollama --version
  ```
  Dopo l'installazione, scaricare un modello locale che supporti il tool calling scegliendo una dimensione compatibile con RAM/VRAM disponibili, esempio:
  ```bash
  ollama pull qwen2.5:7b
  ```
  Verificare che il servizio Ollama sia attivo. Se non lo è, avviarlo manualmente con:
  ```bash
  ollama serve
  ```
  Ollama rimane in ascolto su http://localhost:11434.
  Una volta che Ollama è installato e attivo, configurare il file .env usando il prefisso "ollama_chat/" per LLM_MODEL e indicando l'endpoint locale in "LLM_API_BASE", lasciando vuoto o commentato LLM_API_KEY in quanto non necessario. Esempio:
  ```env
  LLM_MODEL=ollama_chat/qwen2.5:7b
  # LLM_API_KEY=
  LLM_API_BASE=http://localhost:11434
  ```

  Per altri runtime locali compatibili con le API OpenAI, impostare LLM_MODEL=openai/\<nome_modello\> e LLM_API_BASE sull'URL del server locale.

### Database SQLite (Opzionale)
Insieme al codice è già fornito il database di esempio KirinDB.db nella cartella Database, e corrisponde esattamente a Script DDL.sql + Script DML.sql. Tuttavia se si desidera ricrearlo da zero con i dati di esempio forniti, bisogna eseguire in sequenza Database/Script DDL.sql e Database/Script DML.sql in un nuovo file Database/KirinDB.db.

---

## Avvio dell'applicazione
Per avviare l'applicazione eseguire dalla root del progetto con l'[ambiente virtuale attivo](#creazione-ambiente-virtuale) (Se non c'è il prefisso '(.venv)' nel terminale, l'ambiente virtuale non è attivo):
```bash
python Client/ui_gradio.py
```
Questo avvierà l'interfaccia Gradio all'interno di una finestra desktop dedicata tramite pywebview (con fallback automatico al browser predefinito qualora pywebview non fosse disponibile) e l'applicazione si connetterà automaticamente al server MCP (Server/server.py) tramite il canale stdio.

---

## Utilizzo e funzionalità 

L'interfaccia è suddivisa in tre schede e una barra laterale:
- **Chat con Kirin**: in questa tab è possibile interrogare l'assistente in linguaggio naturale con tracciamento in tempo reale delle chiamate ai tool MCP. Prima delle operazioni di scrittura, l'harness mette in pausa l'esecuzione e mostra una finestra di conferma human-in-the-loop con un'anteprima dei dati che verranno scritti e i pulsanti "Approva operazione" / "Rifiuta";
- **Catalogo & Policy**: tab che contiene in formato tabellare la lista dei ruoli possibili, dei permessi possibili e dei conflitti segregation of duties, recuperati dalle risorse MCP esposte dal server (kirin://ruoli, kirin://permessi, kirin://policy/conflitti);
- **Impostazioni**: consente di configurare turni e budget massimi, di impostare il numero massimo di chiamate identiche per prevenire loop e di scaricare il log strutturato della sessione in formato .txt. I log giornalieri verranno salvati in Client/Logs/kirin_log_YYYY-MM-DD.txt.
- **Barra laterale "Lista Tool"**: elenca dinamicamente i tool MCP disponibili sul server.

---

## Informazioni LiteLLM
LiteLLM è una libreria open source che funge da interfaccia unificata per chiamare numerosi LLM.
La documentazione completa di LiteLLM si trova al seguente link: [Documentazione LiteLLM](https://docs.litellm.ai/docs/).
La lista completa dei provider e il formato esatto dei nomi modello da inserire in LLM_MODEL si trovano invece al seguente link: [Lista Provider](https://docs.litellm.ai/docs/providers).

---

## Troubleshooting

### Errore 503 UNAVAILABLE / ServiceUnavailableError

Se nella chat compare un messaggio simile al seguente:

```text
Si è verificato un errore: 'litellm.ServiceUnavailableError: GeminiException - {"error": {"code": 503, "message": "This model is currently experiencing high demand...", "status": "UNAVAILABLE"}}'
```

si tratta di un errore lato provider dovuto ad un sovraccarico di richieste e non ad un errore interno all'applicazione. Per risolvere attendere qualche secondo e inviare nuovamente la richiesta. Se il problema persiste, [cambiare temporaneamente modello oppure provider](#configurazione-llm) nel file Client/.env come illustrato e riavviare l'applicazione.

---
