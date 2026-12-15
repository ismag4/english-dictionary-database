
import sqlite3
from pathlib import Path
import json
import csv
import io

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
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS relationships (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_entry_id INTEGER NOT NULL,
                target_entry_id INTEGER NOT NULL,
                relation_type TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (source_entry_id)
                    REFERENCES entries(id),

                FOREIGN KEY (target_entry_id)
                    REFERENCES entries(id),

                CHECK (source_entry_id != target_entry_id),

                UNIQUE (
                    source_entry_id,
                    target_entry_id,
                    relation_type
                )
            )
        """)
        
        conn.execute("""
            CREATE TABLE IF NOT EXISTS study_progress (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sense_id INTEGER NOT NULL,
                direction TEXT NOT NULL
                    CHECK (
                        direction IN (
                            'English → Spanish',
                            'Spanish → English'
                        )
                    ),
                known_count INTEGER NOT NULL DEFAULT 0,
                review_count INTEGER NOT NULL DEFAULT 0,
                last_reviewed_at TIMESTAMP,

                FOREIGN KEY (sense_id)
                    REFERENCES senses(id)
                    ON DELETE CASCADE,

                UNIQUE (sense_id, direction)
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
    

RELATION_TYPES = [
    "Synonym",
    "Near-synonym",
    "Antonym",
    "Collocation",
    "Word family",
    "Related expression",
    "Phrasal verb",
    "Commonly confused with"
]

SYMMETRIC_RELATIONS = {
    "Synonym",
    "Near-synonym",
    "Antonym",
    "Word family",
    "Related expression",
    "Commonly confused with"
}


def add_relationship(source_id, target_id, relation_type, notes=""):

    if source_id == target_id:
        return False

    if relation_type not in RELATION_TYPES:
        return False

    with get_connection() as conn:

        entries = conn.execute("""
            SELECT id FROM entries
            WHERE id IN (?, ?)
        """, (source_id, target_id)).fetchall()

        if len(entries) != 2:
            return False

        # Symmetric relations use one canonical direction.
        if relation_type in SYMMETRIC_RELATIONS:
            source_id, target_id = sorted(
                [source_id, target_id]
            )

        try:
            conn.execute("""
                INSERT INTO relationships (
                    source_entry_id,
                    target_entry_id,
                    relation_type,
                    notes
                )
                VALUES (?, ?, ?, ?)
            """, (
                source_id,
                target_id,
                relation_type,
                notes.strip()
            ))

            return True

        except sqlite3.IntegrityError:
            return False


def get_relationships(entry_id):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT
                r.id,
                CASE
                    WHEN r.source_entry_id = ?
                    THEN r.target_entry_id
                    ELSE r.source_entry_id
                END,
                e.headword,
                r.relation_type,
                r.notes,
                CASE
                    WHEN r.source_entry_id = ?
                    THEN 'outgoing'
                    ELSE 'incoming'
                END
            FROM relationships r
            JOIN entries e
                ON e.id = CASE
                    WHEN r.source_entry_id = ?
                    THEN r.target_entry_id
                    ELSE r.source_entry_id
                END
            WHERE r.source_entry_id = ?
               OR r.target_entry_id = ?
            ORDER BY r.relation_type, e.headword
        """, (
            entry_id,
            entry_id,
            entry_id,
            entry_id,
            entry_id
        )).fetchall()

    return [
        {
            "id": row[0],
            "related_entry_id": row[1],
            "headword": row[2],
            "relation_type": row[3],
            "notes": row[4] or "",
            "direction": row[5]
        }
        for row in rows
    ]


def delete_relationship(relationship_id, entry_id):

    with get_connection() as conn:

        cursor = conn.execute("""
            DELETE FROM relationships
            WHERE id = ?
              AND (
                  source_entry_id = ?
                  OR target_entry_id = ?
              )
        """, (
            relationship_id,
            entry_id,
            entry_id
        ))

        return cursor.rowcount > 0

def record_study_result(sense_id, direction, known):

    if direction not in [
        "English → Spanish",
        "Spanish → English"
    ]:
        return False

    known_increment = 1 if known else 0
    review_increment = 0 if known else 1

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO study_progress (
                sense_id,
                direction,
                known_count,
                review_count,
                last_reviewed_at
            )
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)

            ON CONFLICT(sense_id, direction)
            DO UPDATE SET
                known_count = known_count + excluded.known_count,
                review_count = review_count + excluded.review_count,
                last_reviewed_at = CURRENT_TIMESTAMP
        """, (
            sense_id,
            direction,
            known_increment,
            review_increment
        ))

    return True


def get_study_stats():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT
                direction,
                SUM(known_count),
                SUM(review_count)
            FROM study_progress
            GROUP BY direction
        """).fetchall()

    stats = {
        "English → Spanish": {
            "known": 0,
            "review": 0
        },
        "Spanish → English": {
            "known": 0,
            "review": 0
        }
    }

    for direction, known, review in rows:
        stats[direction] = {
            "known": known or 0,
            "review": review or 0
        }

    return stats


def get_study_progress(direction):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT
                sense_id,
                known_count,
                review_count
            FROM study_progress
            WHERE direction = ?
        """, (direction,)).fetchall()

    return {
        row[0]: {
            "known": row[1],
            "review": row[2]
        }
        for row in rows
    }

def export_database_json():
    """Export the complete database to a portable JSON string."""

    tables = [
        "entries",
        "senses",
        "examples",
        "relationships",
        "study_progress"
    ]

    backup = {
        "format": "english_dictionary_backup",
        "version": 1,
        "tables": {}
    }

    with get_connection() as conn:

        for table in tables:
            columns = [
                row[1]
                for row in conn.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            ]

            rows = conn.execute(
                f"SELECT * FROM {table}"
            ).fetchall()

            backup["tables"][table] = [
                dict(zip(columns, row))
                for row in rows
            ]

    return json.dumps(
        backup,
        ensure_ascii=False,
        indent=4
    )
    
# ==================================================
# JSON BACKUP IMPORT
# ==================================================

BACKUP_TABLES = {
    "entries": [
        "id", "headword", "entry_type", "cefr",
        "part_of_speech", "register", "created_at"
    ],
    "senses": [
        "id", "entry_id", "spanish", "definition"
    ],
    "examples": [
        "id", "sense_id", "sentence", "translation"
    ],
    "relationships": [
        "id", "source_entry_id", "target_entry_id",
        "relation_type", "notes", "created_at"
    ],
    "study_progress": [
        "id", "sense_id", "direction",
        "known_count", "review_count", "last_reviewed_at"
    ]
}


def _parse_and_validate_backup(json_text):
    """Parse and validate a complete dictionary backup."""

    try:
        backup = json.loads(json_text)
    except (json.JSONDecodeError, TypeError):
        raise ValueError("The selected file is not valid JSON.")

    if not isinstance(backup, dict):
        raise ValueError("Invalid backup structure.")

    if backup.get("format") != "english_dictionary_backup":
        raise ValueError("This file is not an English Dictionary backup.")

    if backup.get("version") != 1:
        raise ValueError("Unsupported backup version.")

    tables = backup.get("tables")

    if not isinstance(tables, dict):
        raise ValueError("The backup does not contain valid tables.")

    if set(tables.keys()) != set(BACKUP_TABLES.keys()):
        raise ValueError("The backup is incomplete or contains unexpected tables.")

    for table, columns in BACKUP_TABLES.items():

        rows = tables[table]

        if not isinstance(rows, list):
            raise ValueError(f"Invalid data in table: {table}")

        for row in rows:

            if not isinstance(row, dict):
                raise ValueError(f"Invalid row in table: {table}")

            if set(row.keys()) != set(columns):
                raise ValueError(f"Unexpected columns in table: {table}")

    # Check primary keys and required values.

    for table in BACKUP_TABLES:
        ids = [row["id"] for row in tables[table]]

        if any(type(value) is not int or value <= 0 for value in ids):
            raise ValueError(f"Invalid ID in table: {table}")

        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate IDs in table: {table}")

    entries = tables["entries"]
    senses = tables["senses"]
    examples = tables["examples"]
    relationships = tables["relationships"]
    progress = tables["study_progress"]

    entry_ids = {row["id"] for row in entries}
    sense_ids = {row["id"] for row in senses}

    headwords = []

    for row in entries:
        if not isinstance(row["headword"], str) or not row["headword"].strip():
            raise ValueError("An entry has an empty or invalid headword.")

        if not isinstance(row["entry_type"], str) or not row["entry_type"].strip():
            raise ValueError("An entry has an invalid entry type.")

        headwords.append(row["headword"].strip().casefold())

    if len(headwords) != len(set(headwords)):
        raise ValueError("The backup contains duplicate headwords.")

    for row in senses:
        if row["entry_id"] not in entry_ids:
            raise ValueError("A meaning refers to a non-existent entry.")

    for row in examples:
        if row["sense_id"] not in sense_ids:
            raise ValueError("An example refers to a non-existent meaning.")

    for row in relationships:
        if (
            row["source_entry_id"] not in entry_ids
            or row["target_entry_id"] not in entry_ids
        ):
            raise ValueError("A relationship refers to a non-existent entry.")

        if row["source_entry_id"] == row["target_entry_id"]:
            raise ValueError("An entry cannot be related to itself.")

        if row["relation_type"] not in RELATION_TYPES:
            raise ValueError("The backup contains an unknown relationship type.")

    valid_directions = {
        "English → Spanish",
        "Spanish → English"
    }

    for row in progress:
        if row["sense_id"] not in sense_ids:
            raise ValueError("Study statistics refer to a non-existent meaning.")

        if row["direction"] not in valid_directions:
            raise ValueError("The backup contains an invalid study direction.")

        for field in ("known_count", "review_count"):
            value = row[field]

            if type(value) is not int or value < 0:
                raise ValueError("The backup contains invalid study statistics.")

    return backup


def validate_backup_json(json_text):
    """Validate a backup and return its entry counts."""

    backup = _parse_and_validate_backup(json_text)

    return {
        table: len(rows)
        for table, rows in backup["tables"].items()
    }


def import_database_json(json_text):
    """Replace the current database with a validated JSON backup."""

    backup = _parse_and_validate_backup(json_text)
    tables = backup["tables"]

    # The transaction is rolled back automatically if an insertion fails.
    with get_connection() as conn:

        # Delete existing data in foreign-key-safe order.
        conn.execute("DELETE FROM study_progress")
        conn.execute("DELETE FROM examples")
        conn.execute("DELETE FROM relationships")
        conn.execute("DELETE FROM senses")
        conn.execute("DELETE FROM entries")

        # Restore data in parent-to-child order.
        for table in (
            "entries",
            "senses",
            "examples",
            "relationships",
            "study_progress"
        ):
            columns = BACKUP_TABLES[table]

            if not tables[table]:
                continue

            column_sql = ", ".join(columns)
            placeholders = ", ".join("?" for _ in columns)

            query = (
                f"INSERT INTO {table} ({column_sql}) "
                f"VALUES ({placeholders})"
            )

            values = [
                tuple(row[column] for column in columns)
                for row in tables[table]
            ]

            conn.executemany(query, values)
            

CSV_COLUMNS = [
    "headword",
    "entry_type",
    "cefr",
    "part_of_speech",
    "register",
    "spanish",
    "definition",
    "examples",
    "translations",
    "synonyms"
]

CSV_TYPE_OPTIONS = [
    "Word",
    "Phrasal verb",
    "Prepositional verb",
    "Collocation",
    "Idiom",
    "Fixed expression",
    "Linking expression",
    "Grammar structure"
]

CSV_CEFR_OPTIONS = [
    "B1",
    "B2",
    "C1",
    "C2",
    "Unclassified"
]

CSV_REGISTER_OPTIONS = [
    "Neutral",
    "Formal",
    "Informal",
    "Conversational"
]


def normalise_option(value, options):
    """Match an option without case sensitivity."""
    value = value.strip().casefold()

    for option in options:
        if value == option.casefold():
            return option

    return None


def preview_csv_import(csv_text):
    """Validate a CSV file and prepare entries without modifying the database."""

    reader = csv.DictReader(
        io.StringIO(csv_text.lstrip("\ufeff")),
        delimiter=";"
    )

    if not reader.fieldnames:
        raise ValueError("The CSV file is empty.")

    headers = [
        header.strip() if header else ""
        for header in reader.fieldnames
    ]

    if len(headers) != len(set(headers)):
        raise ValueError("The CSV contains duplicated column names.")

    missing = set(CSV_COLUMNS) - set(headers)

    if missing:
        raise ValueError(
            f"Missing columns: {', '.join(sorted(missing))}"
        )

    unexpected = set(headers) - set(CSV_COLUMNS)

    if unexpected:
        raise ValueError(
            f"Unexpected columns: {', '.join(sorted(unexpected))}"
        )

    groups = {}
    errors = []

    for row_number, row in enumerate(reader, start=2):

        if None in row:
            errors.append(
                f"Row {row_number}: too many values for the CSV columns."
            )
            continue

        row = {
            key.strip(): (value or "").strip()
            for key, value in row.items()
        }

        # Ignore completely empty rows.
        if not any(row.values()):
            continue

        headword = row["headword"]

        if not headword:
            errors.append(f"Row {row_number}: missing headword.")
            continue

        if not row["spanish"] or not row["definition"]:
            errors.append(
                f"Row {row_number}: Spanish translation and "
                "definition are required."
            )
            continue

        # Validate and normalise controlled fields.
        entry_type = normalise_option(
            row["entry_type"],
            CSV_TYPE_OPTIONS
        )

        cefr = normalise_option(
            row["cefr"] or "Unclassified",
            CSV_CEFR_OPTIONS
        )

        register = (
            normalise_option(
                row["register"],
                CSV_REGISTER_OPTIONS
            )
            if row["register"] else None
        )

        if entry_type is None:
            errors.append(
                f"Row {row_number}: invalid entry type "
                f"'{row['entry_type']}'."
            )
            continue

        if cefr is None:
            errors.append(
                f"Row {row_number}: invalid CEFR level "
                f"'{row['cefr']}'."
            )
            continue

        if row["register"] and register is None:
            errors.append(
                f"Row {row_number}: invalid register "
                f"'{row['register']}'."
            )
            continue

        key = headword.casefold()

        metadata = (
            entry_type,
            cefr,
            row["part_of_speech"].casefold(),
            register or ""
        )

        if key not in groups:
            groups[key] = {
                "headword": headword,
                "entry_type": entry_type,
                "cefr": cefr,
                "part_of_speech": row["part_of_speech"] or None,
                "register": register,
                "senses": [],
                "sense_keys": set(),
                "synonyms": set()
            }

        group = groups[key]

        existing_metadata = (
            group["entry_type"],
            group["cefr"],
            (group["part_of_speech"] or "").casefold(),
            group["register"] or ""
        )

        if metadata != existing_metadata:
            errors.append(
                f"Row {row_number}: inconsistent metadata for "
                f"'{headword}'."
            )
            continue

        # Detect duplicate meanings within the same entry.
        sense_key = (
            " ".join(row["spanish"].casefold().split()),
            " ".join(row["definition"].casefold().split())
        )

        if sense_key in group["sense_keys"]:
            errors.append(
                f"Row {row_number}: duplicated meaning for "
                f"'{headword}'."
            )
            continue

        examples = [
            item.strip()
            for item in row["examples"].split("||")
            if item.strip()
        ]

        translations = [
            item.strip()
            for item in row["translations"].split("||")
        ]

        if translations == [""]:
            translations = [""] * len(examples)

        if len(examples) != len(translations):
            errors.append(
                f"Row {row_number}: the number of examples and "
                "translations does not match."
            )
            continue

        group["senses"].append({
            "spanish": row["spanish"],
            "definition": row["definition"],
            "examples": [
                {
                    "sentence": sentence,
                    "translation": translation
                }
                for sentence, translation in zip(examples, translations)
            ]
        })

        group["sense_keys"].add(sense_key)

        for synonym in row["synonyms"].split(";"):
            synonym = synonym.strip()

            if synonym:
                group["synonyms"].add(synonym)

    if not groups and not errors:
        errors.append("The CSV contains no vocabulary entries.")

    # Remove internal validation-only fields before returning the preview.
    for group in groups.values():
        group.pop("sense_keys")

    # Check which headwords already exist in the database.
    with get_connection() as conn:
        existing = {
            row[0].casefold()
            for row in conn.execute(
                "SELECT headword FROM entries"
            ).fetchall()
        }

    duplicates = [
        group["headword"]
        for key, group in groups.items()
        if key in existing
    ]

    return {
        "entries": list(groups.values()),
        "duplicates": duplicates,
        "errors": errors
    }

def import_csv_entries(preview):
    """Import validated CSV entries without overwriting existing entries."""

    if preview["errors"]:
        raise ValueError(
            "The CSV contains validation errors. "
            "Correct them before importing."
        )

    imported = 0
    relationships_added = 0
    unresolved_synonyms = 0

    with get_connection() as conn:

        # Get existing vocabulary.
        existing_rows = conn.execute(
            "SELECT id, headword FROM entries"
        ).fetchall()

        entry_ids = {
            headword.casefold(): entry_id
            for entry_id, headword in existing_rows
        }

        # Insert new entries and their meanings.
        for group in preview["entries"]:

            key = group["headword"].casefold()

            if key in entry_ids:
                continue

            cursor = conn.execute(
                """
                INSERT INTO entries (
                    headword,
                    entry_type,
                    cefr,
                    part_of_speech,
                    register
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    group["headword"],
                    group["entry_type"],
                    group["cefr"],
                    group["part_of_speech"],
                    group["register"]
                )
            )

            entry_id = cursor.lastrowid
            entry_ids[key] = entry_id

            for sense in group["senses"]:

                cursor = conn.execute(
                    """
                    INSERT INTO senses (
                        entry_id,
                        spanish,
                        definition
                    )
                    VALUES (?, ?, ?)
                    """,
                    (
                        entry_id,
                        sense["spanish"],
                        sense["definition"]
                    )
                )

                sense_id = cursor.lastrowid

                for example in sense["examples"]:
                    conn.execute(
                        """
                        INSERT INTO examples (
                            sense_id,
                            sentence,
                            translation
                        )
                        VALUES (?, ?, ?)
                        """,
                        (
                            sense_id,
                            example["sentence"],
                            example["translation"]
                        )
                    )

            imported += 1

        # Create synonym relationships when both entries exist.
        for group in preview["entries"]:

            source_id = entry_ids.get(
                group["headword"].casefold()
            )

            for synonym in group["synonyms"]:

                target_id = entry_ids.get(synonym.casefold())

                if target_id is None:
                    unresolved_synonyms += 1
                    continue

                if source_id == target_id:
                    continue

                first_id, second_id = sorted(
                    (source_id, target_id)
                )

                cursor = conn.execute(
                    """
                    INSERT OR IGNORE INTO relationships (
                        source_entry_id,
                        target_entry_id,
                        relation_type
                    )
                    VALUES (?, ?, 'Synonym')
                    """,
                    (first_id, second_id)
                )

                relationships_added += cursor.rowcount

    return {
        "imported": imported,
        "relationships_added": relationships_added,
        "unresolved_synonyms": unresolved_synonyms,
        "duplicates": preview["duplicates"]
    }
