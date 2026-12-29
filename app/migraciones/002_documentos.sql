CREATE TABLE documentos (
  id INTEGER PRIMARY KEY,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  nombre TEXT NOT NULL,
  paginas INTEGER NOT NULL,
  paginas_ocr INTEGER NOT NULL DEFAULT 0,
  paginas_vacias INTEGER NOT NULL DEFAULT 0,     -- sin texto y sin OCR disponible
  datos BLOB NOT NULL,
  resumen TEXT,                                  -- JSON; se calcula cuando se pide
  creado TEXT NOT NULL
);
CREATE INDEX idx_documentos_usuario ON documentos(usuario_id);

CREATE TABLE fragmentos (
  id INTEGER PRIMARY KEY,
  documento_id INTEGER NOT NULL REFERENCES documentos(id) ON DELETE CASCADE,
  pagina INTEGER NOT NULL,
  texto TEXT NOT NULL
);
CREATE INDEX idx_fragmentos_documento ON fragmentos(documento_id);

CREATE TABLE consultas (
  id INTEGER PRIMARY KEY,
  usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
  documento_id INTEGER REFERENCES documentos(id) ON DELETE CASCADE,   -- NULL: todos los documentos
  pregunta TEXT NOT NULL,
  respuesta TEXT NOT NULL,                       -- JSON con afirmaciones y citas
  fecha TEXT NOT NULL
);
CREATE INDEX idx_consultas_usuario ON consultas(usuario_id);
