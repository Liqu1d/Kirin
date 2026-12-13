-- Script DML di esempio per il popolamento di KirinDB (SQLite)
-- Include al massimo una decina di righe per ciascuna tabella definita nello Script DDL.sql

PRAGMA foreign_keys = ON;

-- 1. Dipendenti (8 righe)
INSERT INTO "Dipendenti" ("Dipendente_id", "Nome", "Email", "Dipartimento", "Stato") VALUES
(1, 'Marco Rossi', 'marco.rossi@kirin.it', 'Engineering', 'ATTIVO'),
(2, 'Laura Bianchi', 'laura.bianchi@kirin.it', 'Engineering', 'ATTIVO'),
(3, 'Giuseppe Verdi', 'giuseppe.verdi@kirin.it', 'Finance', 'ATTIVO'),
(4, 'Sofia Neri', 'sofia.neri@kirin.it', 'Finance', 'ONBOARDING'),
(5, 'Alessandro Gialli', 'alessandro.gialli@kirin.it', 'HR', 'ATTIVO'),
(6, 'Chiara Esposito', 'chiara.esposito@kirin.it', 'Security', 'ATTIVO'),
(7, 'Davide Romano', 'davide.romano@kirin.it', 'Operations', 'OFFBOARDING'),
(8, 'Elena Colombo', 'elena.colombo@kirin.it', 'Engineering', 'ONBOARDING');

-- 2. Ruoli (6 righe)
INSERT INTO "Ruoli" ("Ruolo_id", "Nome", "Descrizione") VALUES
(1, 'Software Developer', 'Sviluppatore software con accesso ai repository e agli ambienti di sviluppo'),
(2, 'DevOps Engineer', 'Gestione infrastruttura cloud, pipeline CI/CD e ambienti di produzione'),
(3, 'Financial Analyst', 'Analisi finanziaria, reportistica e preparazione pagamenti'),
(4, 'Finance Approver', 'Revisione e approvazione di pagamenti, budget e fatture'),
(5, 'HR Specialist', 'Gestione anagrafica dipendenti, onboarding e offboarding'),
(6, 'Security Auditor', 'Monitoraggio accessi, revisione log di sicurezza e conformità SoD');

-- 3. Permessi (8 righe)
INSERT INTO "Permessi" ("Permesso_id", "Nome_sistema", "Ambito_risorsa", "Criticita", "Gruppo_approvatore") VALUES
(1, 'GitHub_Read_Write', 'Repository Codice Sorgente', 'MEDIA', 'ENG_LEADS'),
(2, 'Cloud_Prod_Admin', 'Infrastruttura Produzione AWS/GCP', 'ALTA', 'SEC_BOARD'),
(3, 'ERP_Payment_Create', 'Creazione Distinte di Pagamento', 'MEDIA', 'FINANCE_MGR'),
(4, 'ERP_Payment_Approve', 'Approvazione Bonifici e Pagamenti', 'ALTA', 'CFO_OFFICE'),
(5, 'HR_Portal_Admin', 'Gestione Anagrafiche e Contratti', 'ALTA', 'HR_DIRECTORS'),
(6, 'SIEM_Audit_Read', 'Lettura Log di Sicurezza e Audit', 'MEDIA', 'SEC_BOARD'),
(7, 'Slack_Workspace_User', 'Comunicazione Interna Aziendale', 'BASSA', 'IT_HELPDESK'),
(8, 'DB_Prod_Read', 'Lettura Database di Produzione', 'MEDIA', 'ENG_LEADS');

-- 4. Dipendenti_Ruoli (8 righe)
INSERT INTO "Dipendenti_Ruoli" ("Dipendente_ID", "Ruolo_ID", "Data_assegnazione") VALUES
(1, 1, '2026-01-15'),
(2, 2, '2026-02-01'),
(3, 3, '2026-01-20'),
(4, 4, '2026-11-10'),
(5, 5, '2026-03-05'),
(6, 6, '2026-01-10'),
(7, 1, '2025-06-15'),
(8, 1, '2026-11-20');

-- 5. Ruoli_Permessi (9 righe)
INSERT INTO "Ruoli_Permessi" ("Ruolo_id", "Permesso_id") VALUES
(1, 1),
(1, 7),
(2, 1),
(2, 2),
(2, 8),
(3, 3),
(4, 4),
(5, 5),
(6, 6);

-- 6. Dipendenti_Permessi (8 righe)
INSERT INTO "Dipendenti_Permessi" ("Dipendente_ID", "Permesso_ID", "Data_assegnazione", "Data_scadenza") VALUES
(1, 1, '2026-01-15', NULL),
(1, 7, '2026-01-15', NULL),
(2, 2, '2026-02-01', '2027-02-01'),
(2, 8, '2026-02-01', '2027-02-01'),
(3, 3, '2026-01-20', NULL),
(5, 5, '2026-03-05', NULL),
(6, 6, '2026-01-10', NULL),
(7, 7, '2025-06-15', '2026-11-30');

-- 7. Permessi_Incompatibili (4 righe - regole di Segregation of Duties)
INSERT INTO "Permessi_Incompatibili" ("Permesso_a_ID", "Permesso_b_ID", "Motivo") VALUES
(3, 4, 'SoD Finance: chi prepara un pagamento non puo approvarlo'),
(1, 2, 'SoD Engineering: chi modifica il codice non puo avere accesso admin diretto in produzione senza revisione'),
(2, 6, 'SoD Security: un amministratore di produzione non puo essere auditor indipendente dei propri log'),
(5, 3, 'SoD HR/Finance: chi gestisce anagrafiche dipendenti non puo emettere pagamenti verso gli stessi');

-- 8. Richieste_Accesso (6 righe)
INSERT INTO "Richieste_Accesso" ("Richiesta_ID", "Dipendente_ID", "Permesso_ID", "Azione", "Stato", "Gruppo_approvatore", "Data_creazione") VALUES
(1, 4, 4, 'CONCESSIONE', 'ATTESA_APPROVAZIONE', 'CFO_OFFICE', '2026-11-12 09:30:00'),
(2, 3, 4, 'CONCESSIONE', 'RIFIUTATA', 'CFO_OFFICE', '2026-10-05 14:15:00'),
(3, 1, 8, 'CONCESSIONE', 'APPROVATA', 'ENG_LEADS', '2026-09-20 11:00:00'),
(4, 7, 1, 'REVOCA', 'APPROVATA', 'ENG_LEADS', '2026-11-18 16:45:00'),
(5, 8, 1, 'CONCESSIONE', 'BOZZA', 'ENG_LEADS', '2026-11-21 10:00:00'),
(6, 8, 7, 'CONCESSIONE', 'APPROVATA', 'IT_HELPDESK', '2026-11-20 08:50:00');

-- 9. Registri_Operiazioni (6 righe)
INSERT INTO "Registro_Operazioni" ("Registro_ID", "Timestamp", "Nome_tool", "Attore", "Dipendente_ID", "Messaggio") VALUES
(1, '2026-10-05 14:16:00', 'verify_sod_conflict', 'Kirin_Agent', 3, 'Rilevato conflitto SoD tra ERP_Payment_Create (ID 3) e ERP_Payment_Approve (ID 4)'),
(2, '2026-11-12 09:30:05', 'request_access', 'HR_Onboarding_Bot', 4, 'Creata richiesta di concessione permesso ERP_Payment_Approve per nuovo dipendente'),
(3, '2026-11-18 16:45:10', 'revoke_access', 'SecOps_Admin', 7, 'Revocato permesso GitHub_Read_Write per procedura di offboarding'),
(4, '2026-11-20 08:50:12', 'grant_access', 'IT_Provisioning', 8, 'Concesso permesso base Slack_Workspace_User in fase di onboarding'),
(5, '2026-11-21 10:00:00', 'draft_access_request', 'Kirin_Agent', 8, 'Salificata bozza richiesta accesso GitHub_Read_Write in attesa conferma team lead'),
(6, '2026-11-25 18:00:00', 'audit_permissions', 'Security_Scanner', 2, 'Verifica periodica completata per permessi ad alta criticita su Cloud_Prod_Admin');
