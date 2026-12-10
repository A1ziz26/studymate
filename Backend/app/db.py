import sqlite3
from pathlib import Path
import json
from .dedupe import canonical, fingerprint

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "books.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            pdf_path TEXT NOT NULL UNIQUE,
            page_count INTEGER NOT NULL,
            page_offset INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS indexed_pages (
            book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
            pdf_page INTEGER NOT NULL,
            PRIMARY KEY (book_id, pdf_page)
        );
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            payload TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        ); 

        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
            word_count INTEGER NOT NULL,
            allocated_sec INTEGER NOT NULL,
            extensions INTEGER NOT NULL DEFAULT 0,
            started_at REAL NOT NULL,
            ended_at REAL,
            elapsed_sec INTEGER,
            score REAL,
            rating_after REAL
        );   
        
        CREATE TABLE IF NOT EXISTS questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_name TEXT,
            text TEXT NOT NULL DEFAULT '',
            correct TEXT NOT NULL CHECK (correct IN ('A','B','C','D','E')),
            difficulty INTEGER NOT NULL CHECK (difficulty BETWEEN 1 AND 10),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        ); 

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exams (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_date TEXT NOT NULL UNIQUE,
            type TEXT NOT NULL,
            status TEXT NOT NULL,
            count INTEGER NOT NULL DEFAULT 0,
            duration_sec INTEGER NOT NULL DEFAULT 0,
            opens_at REAL NOT NULL,
            last_start REAL NOT NULL,
            started_at REAL,
            finished_at REAL,
            score INTEGER,
            total INTEGER,
            p_before REAL,
            p_after REAL
        );

        CREATE TABLE IF NOT EXISTS exam_questions (
            exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE CASCADE,
            position INTEGER NOT NULL,
            question_id INTEGER NOT NULL,
            age_days INTEGER NOT NULL,
            chosen TEXT,
            is_correct INTEGER,
            PRIMARY KEY (exam_id, position)
        );

        CREATE TABLE IF NOT EXISTS drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            disk_name TEXT NOT NULL,
            reader TEXT NOT NULL DEFAULT 'vision',
            status TEXT NOT NULL DEFAULT 'queued',
            payload TEXT,
            error TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS page_map (
            book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
            pdf_page INTEGER NOT NULL,
            printed INTEGER NOT NULL,
            PRIMARY KEY (book_id, pdf_page)
        );

        CREATE TABLE IF NOT EXISTS question_tags (
            question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
            tag TEXT NOT NULL,
            PRIMARY KEY (question_id, tag)
        );
        CREATE INDEX IF NOT EXISTS idx_qt_tag ON question_tags(tag); 

        CREATE TABLE IF NOT EXISTS intake_log (day TEXT PRIMARY KEY, n INTEGER NOT NULL);
        CREATE TRIGGER IF NOT EXISTS trg_intake AFTER INSERT ON questions
        BEGIN
          INSERT INTO intake_log (day, n) VALUES (date(NEW.created_at, 'localtime'), 1)
          ON CONFLICT(day) DO UPDATE SET n = n + 1;
        END;
        """)
        qcols = [r["name"] for r in conn.execute("PRAGMA table_info(questions)")]
        for col, ddl in (("appearance_count", "INTEGER NOT NULL DEFAULT 0"),
                         ("expected_exposure", "REAL NOT NULL DEFAULT 0"),
                         ("last_seq", "INTEGER"),
                         ("last_appeared_at", "TEXT")):
            if col not in qcols:
                conn.execute(f"ALTER TABLE questions ADD COLUMN {col} {ddl}")
        xcols = [r["name"] for r in conn.execute("PRAGMA table_info(exams)")]
        for col in ("seq", "r_target", "r_actual", "cooldown_used"):
            if col not in xcols:
                conn.execute(f"ALTER TABLE exams ADD COLUMN {col} INTEGER")
        if conn.execute("SELECT COUNT(*) FROM intake_log").fetchone()[0] == 0:
            conn.execute("INSERT INTO intake_log (day, n) "
                         "SELECT date(created_at, 'localtime'), COUNT(*) FROM questions GROUP BY 1")
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(sessions)")]
        qcols = [r["name"] for r in conn.execute("PRAGMA table_info(questions)")]
        for col in ("fingerprint", "norm"):
            if col not in qcols:
                conn.execute(f"ALTER TABLE questions ADD COLUMN {col} TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_q_fp ON questions(fingerprint)")
        qcols = [r["name"] for r in conn.execute("PRAGMA table_info(questions)")]
        if "topic" not in qcols:
            conn.execute("ALTER TABLE questions ADD COLUMN topic TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_q_topic ON questions(topic COLLATE NOCASE)")

        todo = conn.execute("SELECT id, text, options FROM questions "
                            "WHERE options IS NOT NULL AND fingerprint IS NULL").fetchall()
        for r in todo:                       # backfill the questions already saved
            canon = canonical(r["text"], json.loads(r["options"]))
            conn.execute("UPDATE questions SET fingerprint = ?, norm = ? WHERE id = ?",
                         (fingerprint(canon), canon, r["id"]))
        if "options" not in qcols:
            conn.execute("ALTER TABLE questions ADD COLUMN options TEXT")
        if "figure_name" not in qcols:
            conn.execute("ALTER TABLE questions ADD COLUMN figure_name TEXT")
        if "mode" not in cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN mode TEXT NOT NULL DEFAULT 'focus'")
        ecols = [r["name"] for r in conn.execute("PRAGMA table_info(exam_questions)")]
        if "shuffle" not in ecols:
            conn.execute("ALTER TABLE exam_questions ADD COLUMN shuffle TEXT")
