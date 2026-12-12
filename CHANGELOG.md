# Changelog

Questo file contiene tutte le modifiche rilevanti.

## [1.0.0] - 2026-12-12

Prima release stabile che include ciò che è stato svillupato durante il lavoro sul project work:
- **Server MCP (Server/server.py)** con trasporto stdio e connessione al database SQLite:
  - Tool: cerca_dipendente, calcola_delta_accessi,verifica_offboarding, visualizza_richieste_dipendente, prepara_richieste_accessi e conferma_richieste_accessi.
  - Risorse: kirin://ruoli/{ruolo_id}, kirin://permessi, kirin://permessi/{permesso_id} e kirin://policy/conflitti.
  - Flusso richieste in due fasi con registrazione delle operazioni confermate in Registro_Operazioni.
- **Harness agentico e provider LLM (Client/harness.py, Client/llm_provider.py)**:
  - Loop agentico asincrono con limite configurabile di turni e guardrail Human-In-The-Loop che impedisce di confermare bozze nello stesso turno in cui vengono create.
  - Integrazione multi-provider tramite LiteLLM configurabile via .en` (Client/.env.example), compatibile con LLM remoti (es. Gemini, Groq) e locali (Ollama / API OpenAI-compatibili).
- **Interfaccia utente Gradio (Client/ui_gradio.py)**:
  - Chat interattiva con tracciamento in tempo reale delle chiamate ai tool MCP.
  - Sidebar con l'elenco dei tool disponibili, reset della conversazione, configurazione del numero massimo di turni e download del file di log (.txt).
- **Database e documentazione (Database/, Docs/, README.md)**:
  - Database SQLite di esempio (KirinDB.db) con relativi script Script DDL.sql e Script DML.sql.
  - Diagrammi dei casi d'uso, ER, delle classi e di sequenza in formato .png e .drawio.
  - File requirements.txt e guida di installazione/configurazione in README.md.
