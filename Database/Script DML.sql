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
(1, 4, 4, 'CONCESSIONE', 'ATTESA_APPROVAZIONE', 'CFO_OFFICE', '2026-11-12'),
(2, 3, 4, 'CONCESSIONE', 'RIFIUTATA', 'CFO_OFFICE', '2026-10-05'),
(3, 1, 8, 'CONCESSIONE', 'APPROVATA', 'ENG_LEADS', '2026-09-20'),
(4, 7, 1, 'REVOCA', 'APPROVATA', 'ENG_LEADS', '2026-11-18'),
(5, 8, 1, 'CONCESSIONE', 'BOZZA', 'ENG_LEADS', '2026-11-21'),
(6, 8, 7, 'CONCESSIONE', 'APPROVATA', 'IT_HELPDESK', '2026-11-20');

-- 9. Registri_Operiazioni (6 righe)
INSERT INTO "Registro_Operazioni" ("Registro_ID", "Timestamp", "Nome_tool", "Attore", "Dipendente_ID", "Messaggio") VALUES
(1, '2026-10-05 14:16:00', 'verify_sod_conflict', 'Kirin_Agent', 3, 'Rilevato conflitto SoD tra ERP_Payment_Create (ID 3) e ERP_Payment_Approve (ID 4)'),
(2, '2026-11-12 09:30:05', 'request_access', 'HR_Onboarding_Bot', 4, 'Creata richiesta di concessione permesso ERP_Payment_Approve per nuovo dipendente'),
(3, '2026-11-18 16:45:10', 'revoke_access', 'SecOps_Admin', 7, 'Revocato permesso GitHub_Read_Write per procedura di offboarding'),
(4, '2026-11-20 08:50:12', 'grant_access', 'IT_Provisioning', 8, 'Concesso permesso base Slack_Workspace_User in fase di onboarding'),
(5, '2026-11-21 10:00:00', 'draft_access_request', 'Kirin_Agent', 8, 'Salificata bozza richiesta accesso GitHub_Read_Write in attesa conferma team lead'),
(6, '2026-11-25 18:00:00', 'audit_permissions', 'Security_Scanner', 2, 'Verifica periodica completata per permessi ad alta criticita su Cloud_Prod_Admin');

--dati di test ondata 2
PRAGMA foreign_keys = ON;

-- 1. Dipendenti - ondata 2 (8 righe, ID 9-18)
INSERT INTO "Dipendenti" ("Dipendente_id", "Nome", "Email", "Dipartimento", "Stato") VALUES
(9, 'Marco Rossi', 'marco.rossi.fin@kirin.it', 'Finance', 'ATTIVO'),
(10, 'Francesca Conti', 'francesca.conti@kirin.it', 'Data', 'ONBOARDING'),
(11, 'Matteo Ricci', 'matteo.ricci@kirin.it', 'Operations', 'OFFBOARDING'),
(12, 'Valentina Moretti', 'valentina.moretti@kirin.it', 'Engineering', 'ATTIVO'),
(13, 'Lorenzo Barbieri', 'lorenzo.barbieri@kirin.it', 'Procurement', 'ATTIVO'),
(14, 'Sara Fontana', 'sara.fontana@kirin.it', 'IT', 'ATTIVO'),
(15, 'Federico Galli', 'federico.galli@kirin.it', 'Compliance', 'ATTIVO'),
(16, 'Giulia Lombardi', 'giulia.lombardi@kirin.it', 'Security', 'OFFBOARDING'),
(17, 'Andrea Ferretti', 'andrea.ferretti@kirin.it', 'Engineering', 'ONBOARDING'),
(18, 'Beatrice Rinaldi', 'beatrice.rinaldi@kirin.it', 'IT', 'ONBOARDING');

-- 2. Ruoli - ondata 2 (4 righe, ID 7-10)
INSERT INTO "Ruoli" ("Ruolo_id", "Nome", "Descrizione") VALUES
(7, 'Data Engineer', 'Gestione pipeline dati, data warehouse e consultazione database'),
(8, 'IT Support Specialist', 'Supporto tecnico utenti, gestione ticket e strumenti collaborativi'),
(9, 'Procurement Officer', 'Gestione anagrafiche fornitori, ordini di acquisto e contratti'),
(10, 'Compliance Manager', 'Verifica conformita normativa, audit di sistema e controlli interni');

-- 3. Permessi - ondata 2 (6 righe, ID 9-14)
INSERT INTO "Permessi" ("Permesso_id", "Nome_sistema", "Ambito_risorsa", "Criticita", "Gruppo_approvatore") VALUES
(9, 'DB_Prod_Write', 'Scrittura Database di Produzione', 'ALTA', 'SEC_BOARD'),
(10, 'VPN_Corporate_Access', 'Accesso VPN Aziendale Remota', 'BASSA', 'IT_HELPDESK'),
(11, 'Jira_Project_Admin', 'Amministrazione Progetti e Workflow Jira', 'MEDIA', 'ENG_LEADS'),
(12, 'ERP_Vendor_Manage', 'Gestione Anagrafiche Fornitori ERP', 'MEDIA', 'PROCUREMENT_MGR'),
(13, 'BI_Dashboard_Viewer', 'Consultazione Report e Dashboard BI', 'BASSA', 'DATA_LEADS'),
(14, 'Vault_Secrets_Admin', 'Gestione Segreti e Chiavi Produzione', 'ALTA', 'SEC_BOARD');

-- 4. Dipendenti_Ruoli - ondata 2 (9 righe, incluso dipendente multi-ruolo ID 13)
INSERT INTO "Dipendenti_Ruoli" ("Dipendente_id", "Ruolo_id", "Data_assegnazione") VALUES
(9, 3, '2026-04-01'),
(10, 7, '2026-12-01'),
(11, 2, '2025-03-10'),
(12, 1, '2025-09-01'),
(13, 9, '2025-05-15'),
(13, 3, '2026-10-01'),
(14, 8, '2026-02-20'),
(15, 10, '2025-11-01'),
(16, 6, '2025-04-10'),
(17, 1, '2026-12-13'),
(18, 8, '2026-12-13');

-- 5. Ruoli_Permessi - ondata 2 (12 righe per i nuovi ruoli ID 7-10)
INSERT INTO "Ruoli_Permessi" ("Ruolo_id", "Permesso_id") VALUES
(7, 1),
(7, 8),
(7, 10),
(7, 13),
(8, 7),
(8, 10),
(8, 11),
(9, 10),
(9, 12),
(10, 6),
(10, 10),
(10, 13);

-- 6. Dipendenti_Permessi - ondata 2 (22 righe, inclusi permessi scaduti e in eccesso)
INSERT INTO "Dipendenti_Permessi" ("Dipendente_id", "Permesso_id", "Data_assegnazione", "Data_scadenza") VALUES
(9, 3, '2026-04-01', NULL),
(9, 10, '2026-04-01', NULL),
(10, 10, '2026-12-01', NULL),
(11, 2, '2025-03-10', NULL),
(11, 14, '2025-06-01', '2027-06-30'),
(11, 8, '2025-03-10', NULL),
(11, 10, '2025-03-10', NULL),
(11, 11, '2025-03-10', '2025-12-31'),
(12, 1, '2025-09-01', NULL),
(12, 9, '2026-03-15', '2027-03-15'),
(12, 14, '2026-05-01', '2027-05-01'),
(13, 12, '2025-05-15', NULL),
(13, 10, '2025-05-15', NULL),
(13, 7, '2025-05-15', NULL),
(14, 7, '2026-02-20', NULL),
(14, 10, '2026-02-20', NULL),
(14, 11, '2026-02-20', '2028-02-20'),
(15, 6, '2025-11-01', '2026-01-15'),
(15, 10, '2025-11-01', '2028-01-01'),
(15, 13, '2025-11-01', NULL),
(16, 6, '2025-04-10', '2026-05-01'),
(16, 10, '2025-04-10', '2026-05-01'),
(18, 7, '2026-12-13', NULL);

-- 7. Permessi_Incompatibili - ondata 2 (5 nuove regole SoD)
INSERT INTO "Permessi_Incompatibili" ("Permesso_a_id", "Permesso_b_id", "Motivo") VALUES
(12, 3, 'SoD Procurement/Finance: chi gestisce anagrafiche fornitori non puo creare distinte di pagamento'),
(12, 4, 'SoD Procurement/Finance: chi gestisce anagrafiche fornitori non puo approvare bonifici'),
(9, 6, 'SoD Security/Data: chi ha scrittura sul DB di produzione non puo fare audit indipendente sui log SIEM'),
(14, 1, 'SoD DevSecOps: chi modifica il codice sorgente non puo amministrare direttamente i segreti di produzione'),
(9, 4, 'SoD Finance/IT: chi scrive direttamente sul DB di produzione non puo approvare pagamenti ERP');

-- 8. Richieste_Accesso - ondata 2 (7 righe, Richiesta_id assegnato via AUTOINCREMENT)
INSERT INTO "Richieste_Accesso" ("Dipendente_id", "Permesso_id", "Azione", "Stato", "Gruppo_approvatore", "Data_creazione") VALUES
(10, 13, 'CONCESSIONE', 'BOZZA', 'DATA_LEADS', '2026-12-02'),
(11, 2, 'REVOCA', 'ATTESA_APPROVAZIONE', 'SEC_BOARD', '2026-12-05'),
(12, 9, 'REVOCA', 'BOZZA', 'SEC_BOARD', '2026-12-06'),
(13, 3, 'CONCESSIONE', 'RIFIUTATA', 'FINANCE_MGR', '2026-10-03'),
(15, 6, 'CONCESSIONE', 'ATTESA_APPROVAZIONE', 'SEC_BOARD', '2026-12-08'),
(9, 4, 'CONCESSIONE', 'RIFIUTATA', 'CFO_OFFICE', '2026-09-14'),
(16, 6, 'REVOCA', 'APPROVATA', 'SEC_BOARD', '2026-05-01');

-- 9. Registro_Operazioni - ondata 2 (6 righe, Registro_id assegnato via AUTOINCREMENT)
INSERT INTO "Registro_Operazioni" ("Timestamp", "Nome_tool", "Attore", "Dipendente_id", "Messaggio") VALUES
('2026-05-01 17:10:05', 'conferma_richieste_accessi', 'Operatore_HITL', 16, 'Conferma HITL: revocato permesso SIEM_Audit_Read (ID 6) per chiusura offboarding'),
('2026-09-14 16:01:00', 'calcola_delta_accessi', 'Kirin_Agent', 9, 'Rilevato conflitto SoD tra ERP_Payment_Create (ID 3) e ERP_Payment_Approve (ID 4)'),
('2026-10-03 10:21:00', 'calcola_delta_accessi', 'Kirin_Agent', 13, 'Rilevato conflitto SoD tra ERP_Vendor_Manage (ID 12) e ERP_Payment_Create (ID 3) per doppio ruolo'),
('2026-12-02 09:15:10', 'conferma_richieste_accessi', 'Operatore_HITL', 10, 'Conferma HITL: inserita bozza di CONCESSIONE per BI_Dashboard_Viewer (ID 13)'),
('2026-12-05 11:30:12', 'verifica_offboarding', 'SecOps_Admin', 11, 'Avviata verifica offboarding: individuati 4 permessi attivi e 1 permesso gia scaduto'),
('2026-12-08 08:45:05', 'conferma_richieste_accessi', 'Operatore_HITL', 15, 'Conferma HITL: richiesta di rinnovo SIEM_Audit_Read (ID 6) inviata a SEC_BOARD');