PRAGMA foreign_keys = ON;

CREATE TABLE tecnico_solicitante (
    id_tecnico INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    matricula TEXT NOT NULL UNIQUE,
    email TEXT,
    setor TEXT
);

CREATE TABLE equipamento (
    id_equipamento INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo TEXT NOT NULL UNIQUE,
    descricao TEXT NOT NULL,
    fabricante TEXT,
    modelo TEXT,
    numero_serie TEXT
);

CREATE TABLE medicao (
    id_medicao INTEGER PRIMARY KEY AUTOINCREMENT,
    id_tecnico INTEGER NOT NULL,
    id_equipamento INTEGER NOT NULL,
    codigo_parametro TEXT NOT NULL,
    parametro TEXT NOT NULL,
    valor_nominal REAL NOT NULL,
    tolerancia_inferior REAL NOT NULL,
    tolerancia_superior REAL NOT NULL,
    valor_obtido REAL NOT NULL,
    unidade TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('CONFORME', 'NAO_CONFORME')),
    data_medicao TEXT NOT NULL,
    FOREIGN KEY (id_tecnico)
        REFERENCES tecnico_solicitante (id_tecnico)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (id_equipamento)
        REFERENCES equipamento (id_equipamento)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CHECK (tolerancia_inferior <= tolerancia_superior)
);

CREATE INDEX idx_medicao_tecnico
    ON medicao (id_tecnico);

CREATE INDEX idx_medicao_equipamento
    ON medicao (id_equipamento);

CREATE INDEX idx_medicao_parametro
    ON medicao (codigo_parametro);
