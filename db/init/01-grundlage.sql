-- hestia Grundlage. Teildatenbanken sind Schemata in einer Datenbank.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE SCHEMA IF NOT EXISTS dateien;
CREATE SCHEMA IF NOT EXISTS wissen;
CREATE SCHEMA IF NOT EXISTS vorgang;

-- Dateiverzeichnis (Aufgabe 9): nur Metadaten, die Originale bleiben, wo sie sind.
CREATE TABLE IF NOT EXISTS dateien.datei (
  id          bigserial PRIMARY KEY,
  wurzel      text        NOT NULL,           -- Startordner des Durchlaufs
  pfad        text        NOT NULL,           -- relativ zur Wurzel
  name        text        NOT NULL,
  endung      text,
  groesse     bigint,
  erstellt    timestamptz,
  geaendert   timestamptz,
  sha256      text,
  gesehen     timestamptz NOT NULL DEFAULT now(),
  UNIQUE (wurzel, pfad)
);
CREATE INDEX IF NOT EXISTS datei_hash ON dateien.datei (sha256);
CREATE INDEX IF NOT EXISTS datei_name ON dateien.datei USING gin (to_tsvector('simple', name));

-- Wissensdatenbank (Aufgabe 6): Aussagen mit Quelle. Vektoren kommen, sobald das Embedding-Modell feststeht.
CREATE TABLE IF NOT EXISTS wissen.aussage (
  id        bigserial PRIMARY KEY,
  thema     text        NOT NULL,
  text      text        NOT NULL,
  quelle    text        NOT NULL,             -- Datei, Briefkasten-Eintrag oder Abruf mit Datum
  stand     date        NOT NULL DEFAULT current_date,
  freigabe  boolean     NOT NULL DEFAULT false, -- true = darf nach ausgabe/ (für Claude lesbar)
  angelegt  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS aussage_text ON wissen.aussage USING gin (to_tsvector('german', text));

-- Briefkasten-Eingang: welche Dateien wurden schon verarbeitet.
CREATE TABLE IF NOT EXISTS wissen.eingang (
  id         bigserial PRIMARY KEY,
  datei      text        NOT NULL UNIQUE,
  sha256     text        NOT NULL,
  verarbeitet timestamptz NOT NULL DEFAULT now()
);

-- Vorgang (Arbeitsnachweis): Verweis auf den Ordner mit den Dateien.
CREATE TABLE IF NOT EXISTS vorgang.vorgang (
  id        bigserial PRIMARY KEY,
  nummer    text        NOT NULL UNIQUE,      -- z. B. 2026-001
  projekt   text,
  auftrag   text        NOT NULL,
  ordner    text        NOT NULL,
  beginn    timestamptz NOT NULL DEFAULT now(),
  freigabe  timestamptz
);
