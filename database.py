
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "dictionary.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


def initialise_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                headword TEXT NOT NULL,
                entry_type TEXT NOT NULL,
                cefr TEXT,
                part_of_speech TEXT,
                register TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS senses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entry_id INTEGER NOT NULL,
                spanish TEXT,
                definition TEXT,
                FOREIGN KEY (entry_id) REFERENCES entries(id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS examples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sense_id INTEGER NOT NULL,
                sentence TEXT NOT NULL,
                translation TEXT,
                FOREIGN KEY (sense_id) REFERENCES senses(id)
            )
        """)



def add_entry(headword, entry_type, cefr, part_of_speech,
              register, spanish, definition, sentence, translation):

    headword = headword.strip()

    with get_connection() as conn:

        existing = conn.execute("""
            SELECT id FROM entries
            WHERE LOWER(TRIM(headword)) = LOWER(?)
        """, (headword,)).fetchone()

        if existing:
            return False

        cursor = conn.execute("""
            INSERT INTO entries
            (headword, entry_type, cefr, part_of_speech, register)
            VALUES (?, ?, ?, ?, ?)
        """, (headword, entry_type, cefr, part_of_speech, register))

        entry_id = cursor.lastrowid

        cursor = conn.execute("""
            INSERT INTO senses (entry_id, spanish, definition)
            VALUES (?, ?, ?)
        """, (entry_id, spanish, definition))

        sense_id = cursor.lastrowid

        if sentence.strip():
            conn.execute("""
                INSERT INTO examples (sense_id, sentence, translation)
                VALUES (?, ?, ?)
            """, (sense_id, sentence, translation))

        return True



def get_entries():
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                entries.id,
                entries.headword,
                entries.entry_type,
                entries.cefr,
                senses.spanish,
                senses.definition,
                examples.sentence,
                examples.translation
            FROM entries
            LEFT JOIN senses ON entries.id = senses.entry_id
            LEFT JOIN examples ON senses.id = examples.sense_id
            ORDER BY entries.headword COLLATE NOCASE
        """).fetchall()


def get_entry_by_id(entry_id):
    with get_connection() as conn:
        return conn.execute("""
            SELECT
                entries.id,
                entries.headword,
                entries.entry_type,
                entries.cefr,
                entries.part_of_speech,
                entries.register,
                senses.spanish,
                senses.definition,
                examples.sentence,
                examples.translation
            FROM entries
            LEFT JOIN senses ON entries.id = senses.entry_id
            LEFT JOIN examples ON senses.id = examples.sense_id
            WHERE entries.id = ?
            LIMIT 1
        """, (entry_id,)).fetchone()


def update_entry(entry_id, headword, entry_type, cefr,
                 part_of_speech, register, spanish,
                 definition, sentence, translation):

    headword = headword.strip()

    with get_connection() as conn:

        current = conn.execute(
            "SELECT headword FROM entries WHERE id = ?",
            (entry_id,)
        ).fetchone()

        if current is None:
            return False

        # Prevent changing the entry to another existing headword.
        if headword.casefold() != current[0].strip().casefold():
            existing = conn.execute(
                "SELECT id, headword FROM entries WHERE id != ?",
                (entry_id,)
            ).fetchall()

            if any(name.strip().casefold() == headword.casefold()
                   for _, name in existing):
                return False

        conn.execute("""
            UPDATE entries
            SET headword = ?, entry_type = ?, cefr = ?,
                part_of_speech = ?, register = ?
            WHERE id = ?
        """, (
            headword, entry_type, cefr,
            part_of_speech, register, entry_id
        ))

        sense = conn.execute(
            "SELECT id FROM senses WHERE entry_id = ? ORDER BY id LIMIT 1",
            (entry_id,)
        ).fetchone()

        if sense:
            sense_id = sense[0]
            conn.execute("""
                UPDATE senses
                SET spanish = ?, definition = ?
                WHERE id = ?
            """, (spanish, definition, sense_id))
        else:
            cursor = conn.execute("""
                INSERT INTO senses (entry_id, spanish, definition)
                VALUES (?, ?, ?)
            """, (entry_id, spanish, definition))
            sense_id = cursor.lastrowid

        example = conn.execute(
            "SELECT id FROM examples WHERE sense_id = ? ORDER BY id LIMIT 1",
            (sense_id,)
        ).fetchone()

        if example:
            conn.execute("""
                UPDATE examples
                SET sentence = ?, translation = ?
                WHERE id = ?
            """, (sentence, translation, example[0]))
        elif sentence.strip():
            conn.execute("""
                INSERT INTO examples (sense_id, sentence, translation)
                VALUES (?, ?, ?)
            """, (sense_id, sentence, translation))

        return True
