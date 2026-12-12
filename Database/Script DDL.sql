-- Script DDL esportati manualmente a partire dall'interfaccia di creazione
-- tabella di DB Browser per SQLite e incollati in questo file
-- per tracciabilità

CREATE TABLE "Dipendenti" (
	"Dipendente_id"	INTEGER,
	"Nome"	TEXT NOT NULL,
	"Email"	TEXT UNIQUE,
	"Dipartimento"	TEXT,
	"Stato"	TEXT NOT NULL DEFAULT 'ONBOARDING',
	PRIMARY KEY("Dipendente_id" AUTOINCREMENT),
	CHECK("Stato" IN ('ONBOARDING', 'ATTIVO', 'OFFBOARDING'))
);

CREATE TABLE "Ruoli" (
	"Ruolo_id"	INTEGER,
	"Nome"	TEXT,
	"Descrizione"	TEXT,
	PRIMARY KEY("Ruolo_id" AUTOINCREMENT)
);

CREATE TABLE "Permessi" (
	"Permesso_id"	INTEGER,
	"Nome_sistema"	TEXT NOT NULL,
	"Ambito_risorsa"	TEXT,
	"Criticita"	TEXT NOT NULL DEFAULT 'MEDIA',
	"Gruppo_approvatore"	TEXT,
	PRIMARY KEY("Permesso_id" AUTOINCREMENT),
	CHECK("Criticita" IN ('BASSA', 'MEDIA', 'ALTA'))
);

CREATE TABLE "Dipendenti_Ruoli" (
	"Dipendente_id"	INTEGER NOT NULL,
	"Ruolo_id"	INTEGER NOT NULL,
	"Data_assegnazione"	TEXT,
	PRIMARY KEY("Dipendente_id","Ruolo_id"),
	FOREIGN KEY("Dipendente_id") REFERENCES "Dipendenti"("Dipendente_id") ON DELETE CASCADE,
	FOREIGN KEY("Ruolo_id") REFERENCES "Ruoli"("Ruolo_id") ON DELETE CASCADE
);

CREATE TABLE "Dipendenti_Permessi" (
	"Dipendente_id"	INTEGER NOT NULL,
	"Permesso_id"	INTEGER NOT NULL,
	"Data_assegnazione"	TEXT,
	"Data_scadenza"	TEXT,
	PRIMARY KEY("Dipendente_id","Permesso_id"),
	FOREIGN KEY("Dipendente_id") REFERENCES "Dipendenti"("Dipendente_id") ON DELETE CASCADE,
	FOREIGN KEY("Permesso_id") REFERENCES "Permessi"("Permesso_id") ON DELETE CASCADE
);

CREATE TABLE "Ruoli_Permessi" (
	"Ruolo_id"	INTEGER NOT NULL,
	"Permesso_id"	INTEGER NOT NULL,
	PRIMARY KEY("Ruolo_id","Permesso_id"),
	FOREIGN KEY("Permesso_id") REFERENCES "Permessi"("Permesso_id") ON DELETE CASCADE,
	FOREIGN KEY("Ruolo_id") REFERENCES "Ruoli"("Ruolo_id") ON DELETE CASCADE
);

CREATE TABLE "Permessi_Incompatibili" (
	"Permesso_a_id"	INTEGER NOT NULL,
	"Permesso_b_id"	INTEGER NOT NULL,
	"Motivo"	TEXT,
	PRIMARY KEY("Permesso_a_id","Permesso_b_id"),
	FOREIGN KEY("Permesso_a_id") REFERENCES "Permessi"("Permesso_id") ON DELETE CASCADE,
	FOREIGN KEY("Permesso_b_id") REFERENCES "Permessi"("Permesso_id") ON DELETE CASCADE,
	CHECK("Permesso_a_id" <> "Permesso_b_id")
);

CREATE TABLE "Richieste_Accesso" (
	"Richiesta_id"	INTEGER,
	"Dipendente_id"	INTEGER NOT NULL,
	"Permesso_id"	INTEGER NOT NULL,
	"Azione"	TEXT,
	"Stato"	TEXT NOT NULL DEFAULT 'BOZZA',
	"Gruppo_approvatore"	TEXT,
	"Data_creazione"	TEXT,
	PRIMARY KEY("Richiesta_id" AUTOINCREMENT),
	FOREIGN KEY("Dipendente_id") REFERENCES "Dipendenti"("Dipendente_id"),
	FOREIGN KEY("Permesso_id") REFERENCES "Permessi"("Permesso_id"),
	CHECK("Azione" IN ('CONCESSIONE', 'REVOCA')),
	CHECK("Stato" IN ('BOZZA', 'ATTESA_APPROVAZIONE', 'APPROVATA', 'RIFIUTATA'))
);

CREATE TABLE "Registro_Operazioni" (
	"Registro_id"	INTEGER,
	"Timestamp"	TEXT,
	"Nome_tool"	TEXT,
	"Attore"	TEXT,
	"Dipendente_id"	INTEGER,
	"Messaggio"	INTEGER,
	PRIMARY KEY("Registro_id" AUTOINCREMENT),
	FOREIGN KEY("Dipendente_id") REFERENCES "Dipendenti"("Dipendente_id")
);