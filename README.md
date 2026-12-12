# Kirin
Questo progetto consiste in un assistente AI per RBAC e governance degli accessi

---

## Indice
- [Struttura del progetto](#struttura-del-progetto)
- [Documentazione](#documentazione)
- [Prerequisiti](#prerequisiti)
- [Installazione e configurazione](#installazione-e-configurazione)
    - [Creazione ambiente virtuale](#creazione-ambiente-virtuale)
    - [Installazione dipendenze](#installazione-dipendenze)
    - [Configurazione LLM](#configurazione-llm)
    - [Database SQLite (Opzionale)](#database-sqlite-opzionale)
- [Avvio dell'applicazione](#avvio-dellapplicazione)
- [Informazioni LiteLLM](#informazioni-litellm)

---


## Struttura del progetto
```text
Kirin/
├── Client/
│   ├── .env.example          
│   ├── harness.py            # Client MCP (stdio), loop agentico e guardrail HITL
│   ├── llm_provider.py       # Wrapper asincrono LiteLLM
│   └── ui_gradio.py          
├── Database/                 # Contiene DB e relativi script
│   ├── KirinDB.db          
│   ├── Script DDL.sql        
│   └── Script DML.sql        # Dati di esempio per test e sviluppo
├── Docs/                     # Diagrammi vari
├── Server/
│   └── server.py             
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

---

## Prerequisiti
Per poter utilizzare Kirin c'è bisogno dell'accesso ad un LLM con la relativa API Key oppure un endpoint locale compatibile con LiteLLM.
Inoltre sono richieste la versione di Python **3.12** e le seguenti dipendenze (definite con le versioni corrette anche nel file requirements.txt):
- mcp
- litellm
- python-dotenv
- gradio
- pandas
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
Per installarle, eseguire con l'ambiente virtuale attivo:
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
Insieme al codice è già fornito il database di esempio KirinDB.db nella cartella Database. Tuttavia se si desidera ricrearlo da zero con i dati di esempio, bisogna eseguire in sequenza Database/Script DDL.sql e Database/Script DML.sql in un nuovo file Database/KirinDB.db.

---

## Avvio dell'applicazione
Per avviare l'applicazione eseguire dalla root del progetto con l'ambiente virtuale attivo:
```bash
python Client/ui_gradio.py
```
Questo aprirà il browser sull'interfaccia locale di Gradio e l'applicazione si connetterà automaticamente al server MCP (Server/server.py) tramite il canale stdio.

---


## Informazioni LiteLLM
LiteLLM è una libreria open source che funge da interfaccia unificata per chiamare numerosi LLM.
La documentazione completa di LiteLLM si trova al seguente link: [Documentazione LiteLLM](https://docs.litellm.ai/docs/).
La lista completa dei provider e il formato esatto dei nomi modello da inserire in LLM_MODEL si trovano invece al seguente link: [Lista Provider](https://docs.litellm.ai/docs/providers).