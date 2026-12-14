
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "dictionary.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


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


def headword_exists(headword, exclude_id=None):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, headword FROM entries"
        ).fetchall()

    target = headword.strip().casefold()

    return any(
        name.strip().casefold() == target and entry_id != exclude_id
        for entry_id, name in rows
    )


def add_entry(headword, entry_type, cefr, part_of_speech,
              register, spanish, definition, sentence, translation):

    headword = headword.strip()

    if not headword or not definition.strip():
        return False

    if headword_exists(headword):
        return False

    with get_connection() as conn:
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
    """Return one row per entry, using its first sense and example."""

    with get_connection() as conn:
        return conn.execute("""
            SELECT
                e.id,
                e.headword,
                e.entry_type,
                e.cefr,
                (
                    SELECT s.spanish
                    FROM senses s
                    WHERE s.entry_id = e.id
                    ORDER BY s.id LIMIT 1
                ),
                (
                    SELECT s.definition
                    FROM senses s
                    WHERE s.entry_id = e.id
                    ORDER BY s.id LIMIT 1
                ),
                (
                    SELECT x.sentence
                    FROM senses s
                    JOIN examples x ON x.sense_id = s.id
                    WHERE s.entry_id = e.id
                    ORDER BY s.id, x.id LIMIT 1
                ),
                (
                    SELECT x.translation
                    FROM senses s
                    JOIN examples x ON x.sense_id = s.id
                    WHERE s.entry_id = e.id
                    ORDER BY s.id, x.id LIMIT 1
                )
            FROM entries e
            ORDER BY e.headword COLLATE NOCASE
        """).fetchall()


def get_entry_by_id(entry_id):
    """Legacy function: return the first sense and example."""

    with get_connection() as conn:
        return conn.execute("""
            SELECT
                e.id, e.headword, e.entry_type, e.cefr,
                e.part_of_speech, e.register,
                s.spanish, s.definition,
                x.sentence, x.translation
            FROM entries e
            LEFT JOIN senses s ON s.entry_id = e.id
            LEFT JOIN examples x ON x.sense_id = s.id
            WHERE e.id = ?
            ORDER BY s.id, x.id
            LIMIT 1
        """, (entry_id,)).fetchone()


def get_entry_details(entry_id):
    """Return an entry with all its senses and examples."""

    with get_connection() as conn:
        entry = conn.execute("""
            SELECT id, headword, entry_type, cefr,
                   part_of_speech, register
            FROM entries
            WHERE id = ?
        """, (entry_id,)).fetchone()

        if not entry:
            return None

        senses = conn.execute("""
            SELECT id, spanish, definition
            FROM senses
            WHERE entry_id = ?
            ORDER BY id
        """, (entry_id,)).fetchall()

        result = []

        for sense_id, spanish, definition in senses:
            examples = conn.execute("""
                SELECT id, sentence, translation
                FROM examples
                WHERE sense_id = ?
                ORDER BY id
            """, (sense_id,)).fetchall()

            result.append({
                "id": sense_id,
                "spanish": spanish or "",
                "definition": definition or "",
                "examples": [
                    {
                        "id": example_id,
                        "sentence": sentence,
                        "translation": translation or ""
                    }
                    for example_id, sentence, translation in examples
                ]
            })

        return {
            "id": entry[0],
            "headword": entry[1],
            "entry_type": entry[2],
            "cefr": entry[3],
            "part_of_speech": entry[4] or "",
            "register": entry[5] or "",
            "senses": result
        }


def add_entry_full(headword, entry_type, cefr, part_of_speech,
                   register, senses):

    headword = headword.strip()

    if not headword or not senses:
        return False

    if headword_exists(headword):
        return False

    if any(not sense["definition"].strip() for sense in senses):
        return False

    with get_connection() as conn:
        cursor = conn.execute("""
            INSERT INTO entries
            (headword, entry_type, cefr, part_of_speech, register)
            VALUES (?, ?, ?, ?, ?)
        """, (headword, entry_type, cefr, part_of_speech, register))

        entry_id = cursor.lastrowid

        for sense in senses:
            cursor = conn.execute("""
                INSERT INTO senses (entry_id, spanish, definition)
                VALUES (?, ?, ?)
            """, (
                entry_id,
                sense.get("spanish", ""),
                sense["definition"].strip()
            ))

            sense_id = cursor.lastrowid

            for example in sense.get("examples", []):
                sentence = example.get("sentence", "").strip()

                if sentence:
                    conn.execute("""
                        INSERT INTO examples
                        (sense_id, sentence, translation)
                        VALUES (?, ?, ?)
                    """, (
                        sense_id,
                        sentence,
                        example.get("translation", "")
                    ))

    return True


def update_entry_full(entry_id, headword, entry_type, cefr,
                      part_of_speech, register, senses):

    headword = headword.strip()

    if not headword or not senses:
        return False

    if headword_exists(headword, exclude_id=entry_id):
        return False

    if any(not sense["definition"].strip() for sense in senses):
        return False

    with get_connection() as conn:
        current = conn.execute(
            "SELECT id FROM entries WHERE id = ?",
            (entry_id,)
        ).fetchone()

        if not current:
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

        existing_senses = {
            row[0] for row in conn.execute(
                "SELECT id FROM senses WHERE entry_id = ?",
                (entry_id,)
            ).fetchall()
        }

        retained_senses = set()

        for sense in senses:
            sense_id = sense.get("id")

            if sense_id in existing_senses:
                retained_senses.add(sense_id)

                conn.execute("""
                    UPDATE senses
                    SET spanish = ?, definition = ?
                    WHERE id = ? AND entry_id = ?
                """, (
                    sense.get("spanish", ""),
                    sense["definition"].strip(),
                    sense_id,
                    entry_id
                ))

                existing_examples = {
                    row[0] for row in conn.execute(
                        "SELECT id FROM examples WHERE sense_id = ?",
                        (sense_id,)
                    ).fetchall()
                }

                retained_examples = set()

                for example in sense.get("examples", []):
                    example_id = example.get("id")
                    sentence = example.get("sentence", "").strip()

                    if not sentence:
                        continue

                    if example_id in existing_examples:
                        retained_examples.add(example_id)

                        conn.execute("""
                            UPDATE examples
                            SET sentence = ?, translation = ?
                            WHERE id = ? AND sense_id = ?
                        """, (
                            sentence,
                            example.get("translation", ""),
                            example_id,
                            sense_id
                        ))
                    else:
                        conn.execute("""
                            INSERT INTO examples
                            (sense_id, sentence, translation)
                            VALUES (?, ?, ?)
                        """, (
                            sense_id,
                            sentence,
                            example.get("translation", "")
                        ))

                for old_id in existing_examples - retained_examples:
                    conn.execute(
                        "DELETE FROM examples WHERE id = ?",
                        (old_id,)
                    )

            else:
                cursor = conn.execute("""
                    INSERT INTO senses (entry_id, spanish, definition)
                    VALUES (?, ?, ?)
                """, (
                    entry_id,
                    sense.get("spanish", ""),
                    sense["definition"].strip()
                ))

                new_sense_id = cursor.lastrowid

                for example in sense.get("examples", []):
                    sentence = example.get("sentence", "").strip()

                    if sentence:
                        conn.execute("""
                            INSERT INTO examples
                            (sense_id, sentence, translation)
                            VALUES (?, ?, ?)
                        """, (
                            new_sense_id,
                            sentence,
                            example.get("translation", "")
                        ))

        for old_id in existing_senses - retained_senses:
            conn.execute(
                "DELETE FROM examples WHERE sense_id = ?",
                (old_id,)
            )
            conn.execute(
                "DELETE FROM senses WHERE id = ?",
                (old_id,)
            )

    return True


# Legacy editing function, retained for the current interface.
def update_entry(entry_id, headword, entry_type, cefr,
                 part_of_speech, register, spanish,
                 definition, sentence, translation):

    details = get_entry_details(entry_id)

    if not details:
        return False

    senses = details["senses"]

    if senses:
        senses[0]["spanish"] = spanish
        senses[0]["definition"] = definition
        senses[0]["examples"] = [{
            "sentence": sentence,
            "translation": translation
        }] if sentence.strip() else []
    else:
        senses = [{
            "spanish": spanish,
            "definition": definition,
            "examples": [{
                "sentence": sentence,
                "translation": translation
            }] if sentence.strip() else []
        }]

    return update_entry_full(
        entry_id, headword, entry_type, cefr,
        part_of_speech, register, senses
    )
