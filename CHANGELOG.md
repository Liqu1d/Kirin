# Changelog

Questo file contiene tutte le modifiche rilevanti.

## [1.1.1] - 2026-12-18

### Pulizia e documentazione
- **Server MCP (Server/server.py)**:
  - Rimosse le risorse MCP inutilizzate kirin://ruoli/{ruolo_id} (get_ruolo) e kirin://permessi/{permesso_id} (get_permesso).
- **Documentazione (Docs/)**:
  - Aggiornato il diagramma delle classi (Docs/Class diagram.drawio e Docs/Class diagram.png) rimuovendo le due risorse eliminate.

## [1.1.0] - 2026-12-17

### Novità e miglioramenti
- **Server MCP (Server/server.py)**:
  - Aggiunta la risorsa MCP kirin://ruoli per recuperare l'elenco completo dei ruoli dal database.
  - Aggiornate le ToolAnnotations di prepara_richieste_accessi (read_only_hint=False, destructive_hint=False, idempotent_hint=True) e conferma_richieste_accessi (read_only_hint=False, destructive_hint=False, idempotent_hint=False).
- **Harness agentico e provider LLM (Client/harness.py, Client/llm_provider.py)**:
  - Introdotti il protocollo LLMClient e la dataclass immutabile UsoToken per disaccoppiare l'harness dal provider LiteLLM.
  - Aggiunta la conferma esplicita Human-In-The-Loop tramite callback (conferma_cb) per i tool non read-only (escluso prepara_richieste_accessi), con gestione dell'anteprima delle bozze in memoria.
  - Aggiunta la validazione preventiva delle invocazioni ai tool: verifica esistenza del tool, parsing JSON, rilevamento di parametri sconosciuti e validazione dello schema con jsonschema, oltre alla gestione strutturata degli errori MCP.
  - Introdotti nuovi limiti di sicurezza per il ciclo agentico: TURNI_MAX_DEFAULT = 15, budget massimo di token per richiesta TOKEN_MAX_DEFAULT = 50000 e rilevamento di loop su chiamate identiche ripetute RIPETIZIONI_MAX_DEFAULT = 3, con tracciamento di ultimo_motivo_arresto e dei token totali di sessione.
  - Aggiornato PROMPT_SISTEMA correggendo il riferimento al campo conflitti_sod di calcola_delta_accessi e aggiungendo la gestione delle richieste fuori ambito.
- **Logging strutturato (Client/event_log.py, .gitignore)**:
  - Aggiunto il modulo EventLogger per salvare in file testuali leggibili tutti gli eventi della sessione in Client/Logs/kirin_log_YYYY-MM-DD.txt. L'evento di fine ciclo riporta anche la durata totale della richiesta, esclusi i tempi di attesa della conferma HITL.
  - Aggiunta Client/Logs/ a .gitignore.
- **Interfaccia utente Gradio e modalità desktop (Client/ui_gradio.py, requirements.txt)**:
  - Aggiunto l'avvio in finestra desktop nativa con pywebview (aggiunto in requirements.txt), con fallback automatico al browser e chiusura controllata della sessione MCP.
  - Aggiunto il pannello modale di conferma HITL (Approva operazione / Rifiuta) con riepilogo di parametri e bozze prima del salvataggio su database.
  - Aggiunta la scheda Catalogo & Policy per consultare direttamente le risorse MCP kirin://ruoli, kirin://permessi e kirin://policy/conflitti.
  - Estesa la scheda Impostazioni con configurazione di turni massimi, budget token e limite chiamate identiche; aggiornato il pulsante di download per esportare il log strutturato generato da EventLogger.
  - Chat con altezza responsiva rispetto alla finestra e rimozione dello spostamento dei pulsanti al passaggio del mouse.
- **Server MCP, correzioni minori**: corretti alcuni refusi nei messaggi restituiti dai tool e nelle docstring.
- **Database e documentazione (Database/, Docs/, README.md)**:
  - Ampliato il dataset di esempio in Database/Script DML.sql e Database/KirinDB.db con nuovi scenari di test (omonimia, multi-ruolo, drift con conflitti SoD, permessi scaduti, onboarding/offboarding).
  - Aggiornati i diagrammi delle classi (nuovi moduli e classi, rimozione dei metodi non più presenti, SessioneUI, ALTEZZA_TABELLE), di sequenza (correzioni di refusi e layout) e dei casi d'uso in Docs/ (.drawio e .png, esportati con scale 2 e border 10) e la struttura del progetto in README.md.
  - Aggiunti in Docs/TestLogs/ i log degli scenari di test eseguiti (12 scenari) e jsonschema in requirements.txt; .vscode/ aggiunta a .gitignore.

## [1.0.0] - 2026-12-12

Prima release stabile che include ciò che è stato sviluppato durante il lavoro sul project work:
- **Server MCP (Server/server.py)** con trasporto stdio e connessione al database SQLite:
  - Tool: cerca_dipendente, calcola_delta_accessi, verifica_offboarding, visualizza_richieste_dipendente, prepara_richieste_accessi e conferma_richieste_accessi.
  - Risorse: kirin://ruoli/{ruolo_id}, kirin://permessi, kirin://permessi/{permesso_id} e kirin://policy/conflitti.
  - Flusso richieste in due fasi con registrazione delle operazioni confermate in Registro_Operazioni.
- **Harness agentico e provider LLM (Client/harness.py, Client/llm_provider.py)**:
  - Loop agentico asincrono con limite configurabile di turni e guardrail Human-In-The-Loop che impedisce di confermare bozze nello stesso turno in cui vengono create.
  - Integrazione multi-provider tramite LiteLLM configurabile via .env (Client/.env.example), compatibile con LLM remoti (es. Gemini, Groq) e locali (Ollama / API OpenAI-compatibili).
- **Interfaccia utente Gradio (Client/ui_gradio.py)**:
  - Chat interattiva con tracciamento in tempo reale delle chiamate ai tool MCP.
  - Sidebar con l'elenco dei tool disponibili, reset della conversazione, configurazione del numero massimo di turni e download del file di log (.txt).
- **Database e documentazione (Database/, Docs/, README.md)**:
  - Database SQLite di esempio (KirinDB.db) con relativi script Script DDL.sql e Script DML.sql.
  - Diagrammi dei casi d'uso, ER, delle classi e di sequenza in formato .png e .drawio.
  - File requirements.txt e guida di installazione/configurazione in README.md.
