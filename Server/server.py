# Modulo che contiene il server MCP con tool e risorse.
# Ogni funzione è corredata da una docstring per spiegare sia 
# ad un modello sia ad un lettore umano il suo contenuto

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from datetime import date, datetime
import sqlite3
import json
import logging
import os
import sys

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..","Database", "KirinDB.db"))

# per conservare bozze di richieste che se confermate verrano poi inserite nel db
BOZZE_IN_ATTESA: dict[int, list[dict]] = {}

mcp = MCPServer("Server Kirin")

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
log = logging.getLogger("kirin")
log.setLevel(logging.INFO)

def get_db():
    """Apre la connessione al database SQLite e restituisce le righe come dizionari."""
    conn = sqlite3.connect(DB_PATH)
    log.info("[SERVER] DB connesso!")
    conn.row_factory = sqlite3.Row
    return conn

@mcp.resource("kirin://ruoli", mime_type="application/json")
def get_ruoli() -> str:
    """Restituisce tutti i ruoli disponibili nel database"""
    try:
        with get_db() as conn:
            rows = conn.cursor().execute("SELECT * FROM Ruoli").fetchall()
            ret = json.dumps([dict(r) for r in rows], indent = 2)
            log.info(f"[SERVER] Ruoli trovati da get_ruoli: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.resource("kirin://ruoli/{ruolo_id}", mime_type="application/json")
def get_ruolo(ruolo_id: int) -> str:
    """Restituisce i dati di un singolo ruolo in base al suo ID"""
    try:
        with get_db() as conn:
            row = conn.cursor().execute("""SELECT * FROM Ruoli WHERE Ruolo_id = ?""", (ruolo_id,)).fetchone()
            ret = ""
            if row is None:
                ret = json.dumps({"error": "Ruolo non trovato"}, indent=2)
            else:
                ret = json.dumps(dict(row))
            log.info(f"[SERVER] Ruoli trovati da get_ruolo: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.resource("kirin://permessi", mime_type="application/json")
def get_permessi() -> str:
    """Restituisce tutti i permessi disponibili nel database"""
    try:
        with get_db() as conn:
            rows = conn.cursor().execute("SELECT * FROM Permessi").fetchall()
            ret = json.dumps([dict(r) for r in rows], indent = 2)
            log.info(f"[SERVER] Permessi trovati da get_permessi: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.resource("kirin://permessi/{permesso_id}", mime_type="application/json")
def get_permesso(permesso_id: int) -> str:
    """Restituisce i dati di un singolo permesso in base al suo ID"""
    try:
        with get_db() as conn:
            row = conn.cursor().execute("""SELECT * FROM Permessi WHERE Permesso_id = ?""", (permesso_id,)).fetchone()
            ret = ""
            if row is None:
                ret = json.dumps({"error": "Permesso non trovato"}, indent=2)
            else:
                ret = json.dumps(dict(row))
            log.info(f"[SERVER] Permesso trovato da get_permesso: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.resource("kirin://policy/conflitti", mime_type="application/json")
def get_conflitti() -> str:
    """Restituisce la lista dei conflitti tra i permessi"""
    try:
        with get_db() as conn:
            rows = conn.cursor().execute("""SELECT * FROM Permessi_Incompatibili""").fetchall()
            ret = json.dumps([dict(r) for r in rows], indent = 2)
            log.info(f"[SERVER] Conflitti trovati da get_conflitti: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def calcola_delta_accessi(dipendente_id: int, ruoli_target: list[str] | None = None) -> str:
    """Calcola la differenza dei permessi di un dipendente rispetto ai suoi ruoli attuali oppure
    ad una lista di ruoli specificata nel parametro opzionale ruoli_target, rilevando anche 
    eventuali conflitti di permessi incompatibili tra loro per il principio di segregazione
    dei compiti (SoD) e le eventuali richieste di accesso già aperte per il dipendente."""
    log.info("[SERVER] Inzio calcola_delta_accessi.")
    try:
        with get_db() as conn:
            cur = conn.cursor()
            dip = cur.execute("""SELECT Dipendente_id, Nome, Stato 
                FROM Dipendenti WHERE Dipendente_id = ?""", (dipendente_id,)).fetchone()
            if dip is None:
                return json.dumps({"error": f"Dipendente con ID {dipendente_id} non trovato"})
            if ruoli_target:
                temp = ",".join("?" for _ in ruoli_target)
                ruoli_rows = cur.execute(
                    f"SELECT Ruolo_id, Nome FROM Ruoli WHERE Nome IN ({temp}) OR CAST(Ruolo_id AS TEXT) IN ({temp})",
                    (*ruoli_target, *ruoli_target)).fetchall()
                ruoli_ids = [r["Ruolo_id"] for r in ruoli_rows]
            else:
                ruoli_rows = cur.execute("""
                    SELECT r.Ruolo_id, r.Nome
                    FROM Ruoli r 
                    JOIN Dipendenti_Ruoli dr ON r.Ruolo_id = dr.Ruolo_id
                    WHERE dr.Dipendente_ID = ?
                """, (dipendente_id,)).fetchall()
                ruoli_ids = [r["Ruolo_id"] for r in ruoli_rows]
            permessi_attuali_rows = cur.execute("""
                SELECT p.Permesso_id, p.Nome_sistema, p.Ambito_risorsa, p.Criticita, p.Gruppo_approvatore
                FROM Permessi p
                JOIN Dipendenti_Permessi dp ON p.Permesso_id = dp.Permesso_id
                WHERE dp.Dipendente_id = ?
                AND (dp.Data_scadenza IS NULL OR dp.Data_scadenza >= date('now'))
            """, (dipendente_id,)).fetchall()
            attuali_list = {r["Permesso_id"]: dict(r) for r in permessi_attuali_rows}
            target_list = {}
            if ruoli_ids:
                temp = ",".join("?" for _ in ruoli_ids)
                permessi_attuali_rows = cur.execute(f"""
                    SELECT DISTINCT p.Permesso_id, p.Nome_sistema, p.Ambito_risorsa, p.Criticita, p.Gruppo_approvatore
                    FROM Permessi p
                    JOIN Ruoli_Permessi rp ON p.Permesso_id = rp.Permesso_id
                    WHERE rp.Ruolo_id IN ({temp})
                """, tuple(ruoli_ids)).fetchall()
                target_list = {r["Permesso_id"]: dict(r) for r in permessi_attuali_rows}
            attuali_ids = set(attuali_list.keys())
            target_ids = set(target_list.keys())
            permessi_mancanti = [target_list[pid] for pid in sorted(target_ids - attuali_ids)]
            peremssi_eccesso = [attuali_list[pid] for pid in sorted(attuali_ids - target_ids)]
            combinati_ids = attuali_ids | target_ids
            conflitti_sod = []
            if len(combinati_ids) >= 2:
                temp = ",".join("?" for _ in combinati_ids)
                parms = tuple(combinati_ids)
                conflitti_rows = cur.execute(f"""
                    SELECT pi.Permesso_a_id, pa.Nome_sistema as Permesso_a_nome,
                           pi.Permesso_b_id, pb.Nome_sistema as Permesso_b_nome,
                           pi.Motivo 
                    FROM Permessi_incompatibili pi 
                    JOIN Permessi pa ON pi.Permesso_a_id = pa.Permesso_id 
                    JOIN Permessi pb ON pi.Permesso_b_id = pb.Permesso_id
                    WHERE pi.Permesso_a_id IN ({temp})
                    AND PI.Permesso_b_id IN ({temp})
                """, (*parms, *parms)).fetchall()
                conflitti_sod = [dict(r) for r in conflitti_rows]
            richieste_esistenti = _get_richieste_esistenti(cur, dipendente_id)
            ret = json.dumps({
                "permessi_mancanti": permessi_mancanti,
                "permessi_eccesso": peremssi_eccesso,
                "conflitti_sod": conflitti_sod,
                "richieste_esistenti": richieste_esistenti
            }, ensure_ascii = False, indent = 2)
            log.info(f"[SERVER] Termino calcola_delta_accessi con ritorno: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True))
def prepara_richieste_accessi(dipendente_id: int, permessi_ids: list[str], azione: str = "CONCESSIONE"):
    """La preparazione delle richieste per gli accessi avviene in due fasi: una di salvataggio
    in memoria delle bozze e, in caso di conferma dell'utente, salvataggio nel database delle
    richieste. Questa funzione è la FASE 1 di questo processo"""
    log.info("[SERVER] Inzio prepara_richieste_accessi.")       
    try:
        if not permessi_ids: 
            return json.dumps({"error": "Non sono stati specificati i permessi da richiedere"})
        azione_up = azione.upper()
        if azione_up not in ("CONCESSIONE", "REVOCA"):
            return json.dumps({"error": "Azione non valida. Valori ammessi: 'CONCESSIONE', 'REVOCA'"})
        with get_db() as conn:
            cur = conn.cursor()
            dip = cur.execute("""SELECT * FROM Dipendenti WHERE Dipendente_id = ?""", (dipendente_id,)).fetchone()
            if dip is None:
                return json.dumps({"error": f"Dipendente con ID {dipendente_id} non trovato"})
            temp = ",".join("?" for _ in permessi_ids)
            permessi_rows = cur.execute(f"""
                SELECT *
                FROM Permessi
                WHERE Permesso_id IN ({temp})
                ORDER BY Gruppo_approvatore ASC, Criticita DESC, Permesso_id ASC 
            """, tuple(permessi_ids)).fetchall()
            if not permessi_rows:
                return json.dumps({"error": "Nessuno dei permessi specificati è stato trovato nel DB"})
            trovati = {str(r["Permesso_id"]) for r in permessi_rows}
            non_trovati = [pid for pid in permessi_ids if str(pid) not in trovati]
            richieste_esistenti = _get_richieste_esistenti(cur, dipendente_id, permessi_ids, azione_up)
            permessi_gia_richiesti_ids = {r["Permesso_id"] for r in richieste_esistenti}
            oggi = date.today().isoformat()
            bozze = []
            for p in permessi_rows:
                if p["Permesso_id"] in permessi_gia_richiesti_ids:
                    continue
                bozze.append({
                    "Dipendente_id": dip["Dipendente_id"],
                    "Dipendente_nome": dip["Nome"],
                    "Permesso_id": p["Permesso_id"],
                    "Nome_sistema": p["Nome_sistema"],
                    "Ambito_risorsa": p["Ambito_risorsa"],
                    "Criticità": p["Criticita"],
                    "Azione": azione_up,
                    "Stato": "BOZZA",
                    "Gruppo_approvatore": p["Gruppo_approvatore"],
                    "Data_creazione": oggi
                })
            if not bozze:
                ris = {
                    "chiedi_conferma_utente": False,
                    "messaggio": (
                        "Nessuna nuova bozza creata: per tutti i permessi validi richiesti "
                        "esiste già una richiesta aperta (BOZZA o ATTESA_APPROVAZIONE) con la stessa azione."
                    ),
                    "dipendente": dict(dip),
                    "totale_bozze": 0,
                    "richieste_gia_esistenti_ignorate": richieste_esistenti
                }
                if non_trovati:
                    ris["pemessi_non_trovati_warning"] = non_trovati
                ret = json.dumps(ris, ensure_ascii = False, indent = 2)
                log.info(f"[SERVER] Termino prepara_richieste_accessi con ritorno: \n{ret}\n")
                return ret
            BOZZE_IN_ATTESA[dipendente_id] = bozze
            ris = {
                "chiedi_conferma_utente": True,
                "messaggio": (
                    "Anteprima delle bozze (nessuna modifica salvata nel DB). "
                    "Mostra queste bozze all'utente raggruppate per Gruppo_approvatore "
                    "e attendi la sua conferma esplicita prima di procedere con l'inserimento."
                ),
                "dipendente": dict(dip),
                "totale_bozze": len(bozze),
                "bozze_richieste": bozze
            }
            if richieste_esistenti:
                ris["richieste_gia_esistenti_ignorate"] = richieste_esistenti
            if non_trovati:
                ris["pemessi_non_trovati_warning"] = non_trovati
            ret = json.dumps(ris, ensure_ascii = False, indent = 2)
            log.info(f"[SERVER] Termino prepara_richieste_accessi con ritorno: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False))
def conferma_richieste_accessi(dipendente_id: int) -> str:
    """Questa funzione è la seconda Fase 2 dell'inserimento delle richieste per gli accessi utente.
    Inserisce effettivamente nel database le bozze preparate nella Fase 1 
    con prepara_richieste_accessi per il dipendente_id specificato, soltanto dopo conferma 
    dell'utente per il principio human-in-the-loop."""
    log.info("[SERVER] Inzio conferma_richieste_accessi.")
    try:
        bozze = BOZZE_IN_ATTESA.get(dipendente_id)
        if not bozze:
            return json.dumps({
                "error": f"Nessuna bozza in attesa di conferma per il dipendente {dipendente_id}. "
                "Devi prima chiamare 'prepara_richieste_accessi' e mostrare l'anteprima all'utente"
            }, indent = 2)
        with get_db() as conn:
            cur = conn.cursor()
            cur.executemany("""
                INSERT INTO Richieste_Accesso (Dipendente_id, Permesso_id, Azione, Stato, Gruppo_approvatore, Data_creazione)
                VALUES (:Dipendente_id, :Permesso_id, :Azione, :Stato, :Gruppo_approvatore, :Data_creazione)
            """, bozze)
            permessi_desc = ", ".join(f"{b['Nome_sistema']} (ID {b['Permesso_id']})" for b in bozze)
            azione = bozze[0]["Azione"]
            messaggio = f"Conferma HITL: inserite {len(bozze)} richieste di {azione} per i permessi:{permessi_desc}"
            cur.execute("""
                INSERT INTO Registro_Operazioni (Timestamp, Nome_tool, Attore, Dipendente_id, Messaggio)
                VALUES (?, ?, ?, ?, ?)
            """, (
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "conferma_richieste_accessi",
                "Operatore_HITL",
                dipendente_id,
                messaggio
            ))
            conn.commit()
            BOZZE_IN_ATTESA.pop(dipendente_id, None)
            ret = json.dumps({"esito": "Successo",
                              "messaggio": f"Inserite con successo {len(bozze)} richieste nel database",
                              "richieste_inserite": bozze}, indent = 2)
            log.info(f"[SERVER] Termino conferma_richieste_accessi con ritorno: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def verifica_offboarding(dipendente_id: int) -> str:
    """Restituisce i permessi attivi da revocare del dipendente con id uguale a dipendente_id,
    ordinati per criticità decrescente"""
    log.info("[SERVER] Inzio verifica_offboarding.")
    try:
        with get_db() as conn:
            cur = conn.cursor()
            permessi_attivi = cur.execute("""
                SELECT p.Permesso_id, p.Nome_sistema, p.Ambito_risorsa, p.Criticita, p.Gruppo_approvatore
                FROM Permessi p
                JOIN Dipendenti_Permessi dp ON p.Permesso_id = dp.Permesso_id
                WHERE dp.Dipendente_id = ?
                AND (dp.Data_scadenza IS NULL OR dp.Data_scadenza >= date('now'))
                ORDER BY CASE p.Criticita
                    WHEN 'ALTA'  THEN 3
                    WHEN 'MEDIA' THEN 2
                    WHEN 'BASSA' THEN 1
                    ELSE 0
                END DESC
            """, (dipendente_id,)).fetchall()
            ret = json.dumps([dict(p) for p in permessi_attivi], indent = 2)
            log.info(f"[SERVER] Termino verifica_offboarding con ritorno: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def cerca_dipendente(nome: str = "", email: str = "") -> str:
    """Cerca un dipendente nel database in base al nome, email oppure entrambi.
    I parametri nome e email sono opzionali ma deve esserne valorizzato almeno uno.
    Se viene restituito più di un dipendente viene segnalato un warning."""
    log.info("[SERVER] Inzio cerca_dipendente.")
    try:
        if nome == "" and email == "":
            return json.dumps({"error": f"Fornire almeno uno tra nome o email del dipendente"}, indent = 2)
        with get_db() as conn:
            cur = conn.cursor()
            sqlquery = """SELECT * FROM DIPENDENTI WHERE 1=1"""
            params = ()
            if nome != "":
                sqlquery += "\nAND LOWER(Nome) = LOWER(?)"
                params += (nome,)
            if email != "":
                sqlquery += "\nAND LOWER(Email) = LOWER(?)"
                params += (email,)
            rows = cur.execute(sqlquery, params).fetchall()
            ret = ""
            if not rows:
                ret = json.dumps({"error": "Dipendente non trovato"})
            elif len(rows) == 1:
                ret = json.dumps(dict(rows[0]), indent = 2)
            else:
                ret = json.dumps({"warning": f"Trovati {len(rows)} dipendenti omonimi. Specificare anche l'email per restringere la ricerca",
                            "dipendenti": [dict(r) for r in rows]}, indent = 2)
            log.info(f"[SERVER] Termino cerca_dipendente con ritorno: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def visualizza_richieste_dipendente(dipendente_id: int, permessi_ids: list[str] | None = None, azione: str | None = None) -> str:
    """Recupera nel database tutte le richieste in stato BOZZA o ATTESA_APPROVAZIONE per il dipendente in input.
    Possono essere specificati i permessi per i quali ricercare le richieste oppure l'azione (CONCESSIONE o REVOCA)."""
    log.info("[SERVER] Inzio visualizza_richieste_dipendente.")
    try:
        azione_up = None
        if azione is not None:
            azione_up = azione.upper()
            if azione_up not in ("CONCESSIONE", "REVOCA"):
                return json.dumps({"error": "Azione non valida. Valori ammessi: 'CONCESSIONE', 'REVOCA'"}, ensure_ascii = False)
        with get_db() as conn:
            cur = conn.cursor()
            richieste = _get_richieste_esistenti(cur, dipendente_id, permessi_ids, azione_up)
            ret = ""
            if len(richieste) == 0:
                ret = json.dumps({"messaggio": "Richieste non trovate."}, ensure_ascii = False)
            else:
                ret = json.dumps({"richieste": richieste}, indent = 2, ensure_ascii = False)
            log.info(f"[SERVER] Termino visualizza_richieste_dipendente con ritorno: \n{ret}\n")
            return ret
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

def _get_richieste_esistenti(cur, dipendente_id: int, permessi_ids: list[str] | None = None, azione: str | None = None) -> list[dict]:
    """Cerca nel database richieste aperte (BOZZA o ATTESA_APPROVAZIONE) per il dipendente specificato,
    arricchite con i dettagli del permesso."""
    log.info("[SERVER] Inzio _get_richieste_esistenti.")
    try:
        sqlQuery = """
            SELECT ra.Richiesta_id, ra.Dipendente_id, ra.Permesso_id,
                   p.Nome_sistema, p.Ambito_risorsa, p.Criticita,
                   ra.Azione, ra.Stato, ra.Gruppo_approvatore, ra.Data_creazione
            FROM Richieste_Accesso ra
            JOIN Permessi p ON ra.Permesso_id = p.Permesso_id
            WHERE ra.Dipendente_id = ?
            AND ra.Stato IN ('BOZZA', 'ATTESA_APPROVAZIONE')
        """
        params = (dipendente_id,)
        if permessi_ids:
            temp = ",".join("?" for _ in permessi_ids)
            sqlQuery += f"\nAND ra.Permesso_id IN ({temp})"
            params += tuple(permessi_ids)
        if azione:
            sqlQuery += "\nAND ra.Azione = ?"
            params += (azione.upper(),)
        rows = cur.execute(sqlQuery, params).fetchall()
        log.info("[SERVER] Fine _get_richieste_esistenti.")
        return [dict(r) for r in rows]
    except Exception as ex:
        log.error("[ERRORE][SERVER] " + str(ex))
        raise RuntimeError(str(ex))

if __name__ == "__main__":
    mcp.run()