
import uuid
import random
import hashlib
import csv
import io

import streamlit as st
import database


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

database.initialise_database()

st.set_page_config(
    page_title="English Dictionary",
    page_icon="📚",
    layout="wide"
)

st.title("📚 English Dictionary")
st.write("Your personal English vocabulary database.")

TYPE_OPTIONS = [
    "Word",
    "Phrasal verb",
    "Prepositional verb",
    "Collocation",
    "Idiom",
    "Fixed expression",
    "Linking expression",
    "Grammar structure"
]

CEFR_OPTIONS = ["B1", "B2", "C1", "C2", "Unclassified"]

REGISTER_OPTIONS = [
    "Neutral",
    "Formal",
    "Informal",
    "Conversational"
]


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def new_example(db_id=None):
    return {
        "db_id": db_id,
        "uid": uuid.uuid4().hex[:8]
    }


def new_sense(db_id=None):
    return {
        "db_id": db_id,
        "uid": uuid.uuid4().hex[:8],
        "examples": [new_example()]
    }


def widget_key(prefix, sense, field):
    return f"{prefix}_sense_{sense['uid']}_{field}"


def example_key(prefix, sense, example, field):
    return (
        f"{prefix}_sense_{sense['uid']}"
        f"_example_{example['uid']}_{field}"
    )


def initialise_senses(prefix, senses):
    """Initialise widget values for a list of meanings."""
    for sense in senses:
        st.session_state[widget_key(prefix, sense, "spanish")] = (
            sense.get("spanish", "")
        )
        st.session_state[widget_key(prefix, sense, "definition")] = (
            sense.get("definition", "")
        )

        for example in sense["examples"]:
            st.session_state[
                example_key(prefix, sense, example, "sentence")
            ] = example.get("sentence", "")

            st.session_state[
                example_key(prefix, sense, example, "translation")
            ] = example.get("translation", "")


def collect_senses(prefix, senses):
    """Collect all meanings and examples from the interface."""
    result = []

    for sense in senses:
        examples = []

        for example in sense["examples"]:
            sentence = st.session_state.get(
                example_key(prefix, sense, example, "sentence"), ""
            ).strip()

            translation = st.session_state.get(
                example_key(prefix, sense, example, "translation"), ""
            ).strip()

            if sentence:
                item = {
                    "sentence": sentence,
                    "translation": translation
                }

                if example["db_id"] is not None:
                    item["id"] = example["db_id"]

                examples.append(item)

        item = {
            "spanish": st.session_state.get(
                widget_key(prefix, sense, "spanish"), ""
            ).strip(),
            "definition": st.session_state.get(
                widget_key(prefix, sense, "definition"), ""
            ).strip(),
            "examples": examples
        }

        if sense["db_id"] is not None:
            item["id"] = sense["db_id"]

        result.append(item)

    return result


def display_senses(prefix, senses):
    """Render editable meanings and examples."""
    for index, sense in enumerate(senses):
        with st.expander(f"Meaning {index + 1}", expanded=True):

            st.text_input(
                "Spanish translation",
                key=widget_key(prefix, sense, "spanish")
            )

            st.text_area(
                "Definition in English",
                key=widget_key(prefix, sense, "definition")
            )

            st.markdown("**Examples**")

            for example_index, example in enumerate(sense["examples"]):
                st.caption(f"Example {example_index + 1}")

                st.text_area(
                    "Example sentence in English",
                    key=example_key(prefix, sense, example, "sentence")
                )

                st.text_input(
                    "Spanish translation of the example",
                    key=example_key(prefix, sense, example, "translation")
                )

                if st.button(
                    "Remove example",
                    key=f"{prefix}_remove_example_{sense['uid']}_{example['uid']}"
                ):
                    sense["examples"].remove(example)
                    st.rerun()

            if st.button(
                "➕ Add another example",
                key=f"{prefix}_add_example_{sense['uid']}"
            ):
                sense["examples"].append(new_example())
                st.rerun()

            if st.button(
                "🗑️ Remove this meaning",
                key=f"{prefix}_remove_sense_{sense['uid']}"
            ):
                senses.remove(sense)
                st.rerun()

def get_learning_status(details, progress_en_es, progress_es_en):
    """Calculate the overall learning status of an entry."""

    statuses = {
        "New": 0,
        "Learning": 1,
        "Reviewing": 2,
        "Mastered": 3
    }

    sense_statuses = []

    for sense in details["senses"]:

        en_es = progress_en_es.get(
            sense["id"], {"known": 0, "review": 0}
        )

        es_en = progress_es_en.get(
            sense["id"], {"known": 0, "review": 0}
        )

        known = en_es["known"] + es_en["known"]
        review = en_es["review"] + es_en["review"]
        attempts = known + review

        if attempts == 0:
            status = "New"

        elif known < 3:
            status = "Learning"

        elif known < 5 or known / attempts < 0.8:
            status = "Reviewing"

        else:
            status = "Mastered"

        sense_statuses.append(status)

    if not sense_statuses:
        return "New"

    return min(sense_statuses, key=lambda x: statuses[x])

# --------------------------------------------------
# TABS
# --------------------------------------------------

tab_add, tab_library, tab_edit, tab_study, tab_backup = st.tabs([
    "➕ Add vocabulary",
    "📖 My vocabulary",
    "✏️ Edit vocabulary",
    "🧠 Study",
    "💾 Backup"
])


# ==================================================
# TAB 1: ADD VOCABULARY
# ==================================================

with tab_add:

    st.header("Add a new entry")

    if "new_senses" not in st.session_state:
        st.session_state["new_senses"] = [new_sense()]

    headword = st.text_input(
        "Word or expression",
        key="add_headword"
    )

    col1, col2 = st.columns(2)

    with col1:
        entry_type = st.selectbox(
            "Category",
            TYPE_OPTIONS,
            key="add_type"
        )

        cefr = st.selectbox(
            "CEFR level",
            CEFR_OPTIONS,
            key="add_cefr"
        )

    with col2:
        part_of_speech = st.text_input(
            "Part of speech",
            key="add_pos"
        )

        register = st.selectbox(
            "Register",
            REGISTER_OPTIONS,
            key="add_register"
        )

    st.divider()
    st.subheader("Meanings and examples")

    display_senses("add", st.session_state["new_senses"])

    if st.button("➕ Add another meaning", key="add_new_sense"):
        st.session_state["new_senses"].append(new_sense())
        st.rerun()

    st.divider()

    if st.button("💾 Save entry", type="primary"):

        senses = collect_senses(
            "add",
            st.session_state["new_senses"]
        )

        if not headword.strip():
            st.error("Please enter a word or expression.")

        elif not senses or any(not s["definition"] for s in senses):
            st.error("Every meaning must have an English definition.")

        else:
            saved = database.add_entry_full(
                headword.strip(),
                entry_type,
                cefr,
                part_of_speech,
                register,
                senses
            )

            if saved:
                st.success(f"'{headword}' saved successfully!")

                for key in list(st.session_state.keys()):
                    if key.startswith("add_"):
                        del st.session_state[key]

                st.rerun()

            else:
                st.warning(
                    "An entry with this headword already exists."
                )



# ==================================================
# TAB 2: VOCABULARY LIBRARY
# ==================================================

with tab_library:

    st.header("Vocabulary library")

    entries = database.get_entries()

    st.write(f"Total entries in database: **{len(entries)}**")

    if entries:

        # Load complete entry information, including all meanings.
        all_details = [
            database.get_entry_details(entry[0])
            for entry in entries
        ]
        
        # Load study progress for both directions.
        progress_en_es = database.get_study_progress("English → Spanish")
        progress_es_en = database.get_study_progress("Spanish → English")

        # GENERAL LEARNING STATISTICS
        status_counts = {
            "New": 0,
            "Learning": 0,
            "Reviewing": 0,
            "Mastered": 0
        }

        for details in all_details:
            status = get_learning_status(
                details,
                progress_en_es,
                progress_es_en
            )
            status_counts[status] += 1

        total_entries = len(all_details)

        mastered_percentage = (
            status_counts["Mastered"] / total_entries
            if total_entries > 0 else 0
        )
        
        st.divider()
        st.subheader("📊 Learning overview")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.badge("New", color="orange")
            st.metric("New entries", status_counts["New"])

        with col2:
            st.badge("Learning", color="red")
            st.metric("Learning entries", status_counts["Learning"])

        with col3:
            st.badge("Reviewing", color="green")
            st.metric("Reviewing entries", status_counts["Reviewing"])

        with col4:
            st.badge("Mastered", color="violet")
            st.metric("Mastered entries", status_counts["Mastered"])

        st.markdown("**Vocabulary mastered**")

        st.progress(mastered_percentage)

        st.caption(
            f"{mastered_percentage:.1%} of your vocabulary mastered "
            f"({status_counts['Mastered']} / {total_entries} entries)"
        )

        st.divider()

        search = st.text_input("🔎 Search vocabulary")

        categories = sorted({
            item["entry_type"]
            for item in all_details
            if item["entry_type"]
        })

        levels = sorted({
            item["cefr"]
            for item in all_details
            if item["cefr"]
        })

        registers = sorted({
            item["register"]
            for item in all_details
            if item["register"]
        })

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            selected_category = st.selectbox(
                "Category",
                ["All"] + categories,
                key="library_category"
            )

        with col2:
            selected_level = st.selectbox(
                "CEFR level",
                ["All"] + levels,
                key="library_level"
            )

        with col3:
            selected_register = st.selectbox(
                "Register",
                ["All"] + registers,
                key="library_register"
            )
            
        with col4:
            selected_status = st.selectbox(
                "Learning status",
                [
                    "All statuses",
                    "New",
                    "Learning",
                    "Reviewing",
                    "Mastered"
                ],
                key="library_status"
            )

        st.divider()

        matching_entries = []

        for details in all_details:

            if (
                selected_category != "All"
                and details["entry_type"] != selected_category
            ):
                continue

            if (
                selected_level != "All"
                and details["cefr"] != selected_level
            ):
                continue

            if (
                selected_register != "All"
                and details["register"] != selected_register
            ):
                continue
            
            learning_status = get_learning_status(
                details,
                progress_en_es,
                progress_es_en
            )

            if (
                selected_status != "All statuses"
                and learning_status != selected_status
            ):
                continue            

            searchable_text = [
                details["headword"] or "",
                details["part_of_speech"] or ""
            ]

            for sense in details["senses"]:

                searchable_text.extend([
                    sense["spanish"] or "",
                    sense["definition"] or ""
                ])

                for example in sense["examples"]:
                    searchable_text.extend([
                        example["sentence"] or "",
                        example["translation"] or ""
                    ])

            # Include synonyms in the search
            relationships = database.get_relationships(details["id"])

            for relationship in relationships:
                if relationship["relation_type"] == "Synonym":
                    searchable_text.append(
                        relationship["headword"] or ""
                    )
            searchable_text = " ".join(searchable_text)

            if search.casefold() not in searchable_text.casefold():
                continue

            matching_entries.append(details)

        st.write(f"Showing **{len(matching_entries)}** entries")

        
        for details in matching_entries:

            with st.expander(
                f"{details['headword']} — {details['cefr']} | "
                f"{details['entry_type']}"
            ):

                if details["part_of_speech"]:
                    st.caption(details["part_of_speech"])

                st.caption(
                    f"Register: {details['register'] or 'Not specified'}"
                )
                
                learning_status = get_learning_status(
                    details,
                    progress_en_es,
                    progress_es_en
                )

                status_colors = {
                    "New": "orange",
                    "Learning": "red",
                    "Reviewing": "green",
                    "Mastered": "violet"
                }

                st.markdown("**Learning status:**")

                st.badge(
                    learning_status,
                    color=status_colors[learning_status]
                )
                
                # STUDY STATISTICS
                st.divider()
                st.markdown("**Study statistics**")

                total_known = 0
                total_review = 0

                for sense in details["senses"]:

                    en_es = progress_en_es.get(
                        sense["id"], {"known": 0, "review": 0}
                    )

                    es_en = progress_es_en.get(
                        sense["id"], {"known": 0, "review": 0}
                    )

                    total_known += en_es["known"] + es_en["known"]
                    total_review += en_es["review"] + es_en["review"]

                col1, col2, col3, col4 = st.columns(4)

                with col1:
                    st.metric(
                        "EN → ES · Known",
                        sum(
                            progress_en_es.get(s["id"], {}).get("known", 0)
                            for s in details["senses"]
                        )
                    )

                with col2:
                    st.metric(
                        "EN → ES · Errors",
                        sum(
                            progress_en_es.get(s["id"], {}).get("review", 0)
                            for s in details["senses"]
                        )
                    )

                with col3:
                    st.metric(
                        "ES → EN · Known",
                        sum(
                            progress_es_en.get(s["id"], {}).get("known", 0)
                            for s in details["senses"]
                        )
                    )

                with col4:
                    st.metric(
                        "ES → EN · Errors",
                        sum(
                            progress_es_en.get(s["id"], {}).get("review", 0)
                            for s in details["senses"]
                        )
                    )

                st.caption(
                    f"Combined total: {total_known} correct answers · "
                    f"{total_review} incorrect answers"
                )

                # MEANINGS AND EXAMPLES
                for index, sense in enumerate(details["senses"]):

                    st.markdown(f"**Meaning {index + 1}**")
                    
                    en_es = progress_en_es.get(
                        sense["id"], {"known": 0, "review": 0}
                    )

                    es_en = progress_es_en.get(
                        sense["id"], {"known": 0, "review": 0}
                    )

                    st.caption(
                        f"EN → ES: {en_es['known']} correct / "
                        f"{en_es['review']} incorrect | "
                        f"ES → EN: {es_en['known']} correct / "
                        f"{es_en['review']} incorrect"
                    )

                    st.write(
                        f"Spanish: {sense['spanish'] or '—'}"
                    )

                    st.write(
                        f"Definition: {sense['definition'] or '—'}"
                    )

                    for example in sense["examples"]:

                        st.markdown(
                            f"- *{example['sentence']}*"
                        )

                        if example["translation"]:
                            st.caption(example["translation"])

                    if index < len(details["senses"]) - 1:
                        st.divider()

                # LEXICAL RELATIONSHIPS
                relationships = database.get_relationships(details["id"])

                if relationships:

                    st.divider()
                    st.markdown("**Lexical relationships**")

                    grouped_relationships = {}

                    for relationship in relationships:
                        relation_type = relationship["relation_type"]

                        grouped_relationships.setdefault(
                            relation_type, []
                        ).append(relationship)

                    for relation_type, related_entries in grouped_relationships.items():

                        names = ", ".join(
                            item["headword"]
                            for item in related_entries
                        )

                        st.markdown(
                            f"- **{relation_type}:** {names}"
                        )

                        for item in related_entries:
                            if item["notes"]:
                                st.caption(
                                    f"{item['headword']}: {item['notes']}"
                                )


    else:
        st.info("Your vocabulary library is empty.")


# ==================================================
# TAB 3: EDIT VOCABULARY
# ==================================================

with tab_edit:

    st.header("Edit an existing entry")

    entries = database.get_entries()

    if not entries:

        st.info("There are no entries to edit.")

    else:

        labels = {
            entry[0]: f"{entry[1]} (ID: {entry[0]})"
            for entry in entries
        }

        selected_id = st.selectbox(
            "Select an entry",
            list(labels.keys()),
            format_func=lambda x: labels[x],
            key="edit_selected_id"
        )

        # Load the selected entry when it changes.
        if st.session_state.get("loaded_edit_id") != selected_id:

            details = database.get_entry_details(selected_id)

            edit_senses = []

            for sense in details["senses"]:

                new = new_sense(sense["id"])

                new["examples"] = [
                    new_example(example["id"])
                    for example in sense["examples"]
                ]

                edit_senses.append(new)

            if not edit_senses:
                edit_senses = [new_sense()]

            st.session_state["edit_senses"] = edit_senses

            initialise_senses("edit", edit_senses)

            st.session_state["edit_headword"] = details["headword"]
            st.session_state["edit_type"] = details["entry_type"]
            st.session_state["edit_cefr"] = details["cefr"]
            st.session_state["edit_pos"] = details["part_of_speech"] or ""
            st.session_state["edit_register"] = details["register"]

            # Load the existing example text into its widgets.
            for sense, original_sense in zip(
                edit_senses, details["senses"]
            ):
                for example, original_example in zip(
                    sense["examples"], original_sense["examples"]
                ):
                    st.session_state[
                        example_key("edit", sense, example, "sentence")
                    ] = original_example["sentence"] or ""

                    st.session_state[
                        example_key("edit", sense, example, "translation")
                    ] = original_example["translation"] or ""

            st.session_state["loaded_edit_id"] = selected_id

        st.text_input(
            "Word or expression",
            key="edit_headword"
        )

        col1, col2 = st.columns(2)

        with col1:
            st.selectbox(
                "Category",
                TYPE_OPTIONS,
                key="edit_type"
            )

            st.selectbox(
                "CEFR level",
                CEFR_OPTIONS,
                key="edit_cefr"
            )

        with col2:
            st.text_input(
                "Part of speech",
                key="edit_pos"
            )

            st.selectbox(
                "Register",
                REGISTER_OPTIONS,
                key="edit_register"
            )

        st.divider()
        st.subheader("Meanings and examples")

        display_senses("edit", st.session_state["edit_senses"])

        if st.button("➕ Add another meaning", key="edit_new_sense"):
            st.session_state["edit_senses"].append(new_sense())
            st.rerun()

        st.divider()

        if st.button("💾 Update entry", type="primary"):

            senses = collect_senses(
                "edit",
                st.session_state["edit_senses"]
            )

            if not st.session_state["edit_headword"].strip():
                st.error("Please enter a word or expression.")

            elif not senses or any(not s["definition"] for s in senses):
                st.error("Every meaning must have an English definition.")

            else:

                updated = database.update_entry_full(
                    selected_id,
                    st.session_state["edit_headword"].strip(),
                    st.session_state["edit_type"],
                    st.session_state["edit_cefr"],
                    st.session_state["edit_pos"],
                    st.session_state["edit_register"],
                    senses
                )

                if updated:
                    st.success("Entry updated successfully!")
                    st.session_state.pop("loaded_edit_id", None)
                    st.rerun()

                else:
                    st.error(
                        "The entry could not be updated. "
                        "Check whether another entry has the same headword."
                    )


        # ------------------------------------------
        # LEXICAL RELATIONSHIPS
        # ------------------------------------------

        st.divider()
        st.subheader("Lexical relationships")

        current_headword = st.session_state["edit_headword"]

        other_entries = [
            (entry[0], entry[1])
            for entry in database.get_entries()
            if entry[0] != selected_id
        ]

        if other_entries:

            target_labels = {
                entry_id: headword
                for entry_id, headword in other_entries
            }

            st.markdown("**Add a relationship**")

            target_id = st.selectbox(
                "Related vocabulary",
                list(target_labels.keys()),
                format_func=lambda x: target_labels[x],
                key="relationship_target"
            )

            relation_type = st.selectbox(
                "Relationship type",
                database.RELATION_TYPES,
                key="relationship_type"
            )

            relation_notes = st.text_input(
                "Notes (optional)",
                key="relationship_notes"
            )

            if st.button(
                "➕ Add relationship",
                key="add_relationship"
            ):

                added = database.add_relationship(
                    selected_id,
                    target_id,
                    relation_type,
                    relation_notes
                )

                if added:
                    st.success("Relationship added!")
                    st.rerun()
                else:
                    st.warning(
                        "This relationship already exists "
                        "or could not be created."
                    )

        else:
            st.info(
                "Add another vocabulary entry before creating relationships."
            )

        st.divider()
        st.markdown("**Existing relationships**")

        relationships = database.get_relationships(selected_id)

        if relationships:

            for relationship in relationships:

                col1, col2 = st.columns([5, 1])

                with col1:
                    st.write(
                        f"**{relationship['relation_type']}** — "
                        f"{relationship['headword']}"
                    )

                    if relationship["notes"]:
                        st.caption(relationship["notes"])

                with col2:
                    if st.button(
                        "🗑️",
                        key=f"delete_relationship_{relationship['id']}"
                    ):
                        database.delete_relationship(
                            relationship["id"],
                            selected_id
                        )
                        st.rerun()

        else:
            st.info("No lexical relationships yet.")



# ==================================================
# TAB 4: STUDY WITH FLASHCARDS
# ==================================================

with tab_study:

    st.header("Study with flashcards")

    # ------------------------------------------
    # STUDY STATISTICS
    # ------------------------------------------

    st.subheader("Study progress")

    stats = database.get_study_stats()

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**English → Spanish**")
        st.metric("Known", stats["English → Spanish"]["known"])
        st.metric("Needs review", stats["English → Spanish"]["review"])

    with col2:
        st.markdown("**Spanish → English**")
        st.metric("Known", stats["Spanish → English"]["known"])
        st.metric("Needs review", stats["Spanish → English"]["review"])

    st.divider()

    # ------------------------------------------
    # STUDY FILTERS
    # ------------------------------------------

    st.subheader("Study filters")

    col1, col2 = st.columns(2)

    with col1:
        category_filter = st.selectbox(
            "Category",
            ["All categories"] + TYPE_OPTIONS,
            key="study_category_filter"
        )

    with col2:
        cefr_filter = st.selectbox(
            "CEFR level",
            ["All levels"] + CEFR_OPTIONS,
            key="study_cefr_filter"
        )
            
    status_filter = st.selectbox(
        "Learning status",
        [
            "All cards",
            "Not studied",
            "Previously incorrect"
        ],
        key="study_status_filter"
    )
    
    order_filter = st.selectbox(
        "Card order",
        [
            "Random order",
            "Prioritise difficult cards"
        ],
        key="study_order_filter"
    )
    
    # ------------------------------------------
    # STUDY DIRECTION
    # ------------------------------------------

    direction = st.radio(
        "Study direction",
        ["English → Spanish", "Spanish → English"],
        horizontal=True,
        key="study_direction"
    )
    
    # ------------------------------------------
    # STUDY FILTERS - part 2
    # ------------------------------------------    

   
    current_filters = (
        category_filter,
        cefr_filter,
        status_filter,
        direction,
        order_filter
    )

    if st.session_state.get("study_filter_signature") != current_filters:

        for key in [
            "study_cards",
            "study_index",
            "study_answer_visible",
            "study_known",
            "study_review"
        ]:
            st.session_state.pop(key, None)

        st.session_state["study_filter_signature"] = current_filters


    st.divider()

    # ------------------------------------------
    # CREATE THE DECK
    # ------------------------------------------

    
    if "study_cards" not in st.session_state:

        cards = []

        progress = database.get_study_progress(direction)

        for entry in database.get_entries():

            details = database.get_entry_details(entry[0])

            if (
                category_filter != "All categories"
                and details["entry_type"] != category_filter
            ):
                continue

            if (
                cefr_filter != "All levels"
                and details["cefr"] != cefr_filter
            ):
                continue

            for sense in details["senses"]:

                if not sense["spanish"] or not details["headword"]:
                    continue

                sense_progress = progress.get(sense["id"])

                if status_filter == "Not studied" and sense_progress is not None:
                    continue

                if status_filter == "Previously incorrect":

                    if (
                        sense_progress is None
                        or sense_progress["review"] == 0
                    ):
                        continue

                cards.append({
                    "entry_id": details["id"],
                    "sense_id": sense["id"],
                    "headword": details["headword"],
                    "spanish": sense["spanish"],
                    "definition": sense["definition"]
                })

        # Randomise cards first, preserving random order in case of ties.
        random.shuffle(cards)

        if order_filter == "Prioritise difficult cards":

            cards.sort(
                key=lambda card: (
                    -progress.get(
                        card["sense_id"], {}
                    ).get("review", 0),

                    progress.get(
                        card["sense_id"], {}
                    ).get("known", 0)
                )
            )

        st.session_state["study_cards"] = cards
        st.session_state["study_index"] = 0
        st.session_state["study_answer_visible"] = False
        st.session_state["study_known"] = 0
        st.session_state["study_review"] = 0


    # ------------------------------------------
    # DISPLAY THE DECK
    # ------------------------------------------

    cards = st.session_state["study_cards"]

    if not cards:

        st.info("No flashcards match the selected filters.")

    else:

        index = st.session_state["study_index"]

        if index >= len(cards):

            st.success("Study session completed!")

            st.write(
                f"Known: {st.session_state['study_known']} | "
                f"Needs review: {st.session_state['study_review']}"
            )

            if st.button("🔄 Start again"):

                st.session_state.pop("study_cards", None)
                st.rerun()

        else:

            card = cards[index]

            st.caption(
                f"Card {index + 1} of {len(cards)}"
            )

            st.progress((index + 1) / len(cards))

            if direction == "English → Spanish":
                st.subheader(card["headword"])
            else:
                st.subheader(card["spanish"])

            if st.session_state["study_answer_visible"]:

                st.divider()

                if direction == "English → Spanish":

                    st.markdown(
                        f"**Spanish:** {card['spanish']}"
                    )

                else:

                    st.markdown(
                        f"**English:** {card['headword']}"
                    )

                    st.caption(card["definition"])

                col1, col2 = st.columns(2)

                with col1:

                    if st.button("✓ I knew it", use_container_width=True):

                        database.record_study_result(
                            card["sense_id"],
                            direction,
                            known=True
                        )

                        st.session_state["study_known"] += 1
                        st.session_state["study_index"] += 1
                        st.session_state["study_answer_visible"] = False

                        st.rerun()

                with col2:

                    if st.button("✗ Review again", use_container_width=True):

                        database.record_study_result(
                            card["sense_id"],
                            direction,
                            known=False
                        )

                        st.session_state["study_review"] += 1

                        # Return the failed card to the end of the deck
                        st.session_state["study_cards"].append(card)

                        st.session_state["study_index"] += 1
                        st.session_state["study_answer_visible"] = False

                        st.rerun()

            else:

                if st.button("Show answer", type="primary"):

                    st.session_state["study_answer_visible"] = True

                    st.rerun()

# ==================================================
# TAB 5: BACKUP
# ==================================================

with tab_backup:

    st.header("Database backup")

    st.write(
        "Export your complete vocabulary database "
        "or download a backup for safekeeping."
    )

    st.divider()

    st.subheader("Export database")

    backup_json = database.export_database_json()

    st.download_button(
        label="⬇️ Download complete backup (JSON)",
        data=backup_json,
        file_name="english_dictionary_backup.json",
        mime="application/json",
        type="primary"
    )

    st.caption(
        "The backup includes entries, meanings, examples, "
        "lexical relationships and study statistics."
    )
    
    st.divider()

    st.subheader("Restore database")

    st.warning(
        "Restoring a backup will replace all the vocabulary "
        "and study statistics currently in your database. "
        "Download your current backup first if you want to keep it."
    )

    uploaded_file = st.file_uploader(
        "Select a JSON backup",
        type=["json"],
        key="backup_uploader"
    )

    if uploaded_file is not None:

        try:
            uploaded_bytes = uploaded_file.getvalue()
            uploaded_json = uploaded_bytes.decode("utf-8")

            counts = database.validate_backup_json(uploaded_json)

            st.success("Backup validated successfully.")

            st.write("**Backup contents:**")

            st.write(f"- Vocabulary entries: {counts['entries']}")
            st.write(f"- Meanings: {counts['senses']}")
            st.write(f"- Examples: {counts['examples']}")
            st.write(f"- Relationships: {counts['relationships']}")
            st.write(f"- Study records: {counts['study_progress']}")

            file_hash = hashlib.sha256(uploaded_bytes).hexdigest()[:12]

            confirmed = st.checkbox(
                "I understand that restoring this backup will replace all current data.",
                key=f"restore_confirm_{file_hash}"
            )

            if st.button(
                "Restore database",
                type="primary",
                disabled=not confirmed,
                key="restore_database_button"
            ):
                try:
                    database.import_database_json(uploaded_json)

                    st.success("Database restored successfully.")
                    st.rerun()

                except Exception as error:
                    st.error(f"Restore failed: {error}")

        except (ValueError, UnicodeDecodeError) as error:
            st.error(f"Invalid backup: {error}")
            
####### CSV #######

    st.divider()

    st.subheader("CSV import template")

    csv_buffer = io.StringIO()

    writer = csv.writer(
        csv_buffer,
        delimiter=";",
        quoting=csv.QUOTE_MINIMAL
    )

    writer.writerow([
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
    ])

    writer.writerow([
        "postpone",
        "Word",
        "B2",
        "verb",
        "neutral",
        "posponer",
        "to arrange for something to happen at a later time",
        "I had to postpone the meeting || They postponed the decision",
        "Tuve que aplazar la reunión || Aplazaron la decisión",
        "put off;delay"
    ])

    csv_template = "\ufeff" + csv_buffer.getvalue()

    st.download_button(
        label="⬇️ Download CSV template",
        data=csv_template,
        file_name="vocabulary_template.csv",
        mime="text/csv"
    )                

    st.divider()

    st.subheader("Import vocabulary from CSV")

    st.write(
        "Upload a CSV file prepared using the dictionary template."
    )

    uploaded_file = st.file_uploader(
        "Choose a CSV file",
        type=["csv"],
        key="csv_import_uploader"
    )

    if uploaded_file is not None:

        raw_csv = uploaded_file.getvalue()
        file_hash = hashlib.sha256(raw_csv).hexdigest()[:12]

        try:
            csv_text = raw_csv.decode("utf-8-sig")
            preview = database.preview_csv_import(csv_text)

            st.divider()
            st.subheader("Import preview")

            entries = preview["entries"]
            duplicates = preview["duplicates"]
            errors = preview["errors"]

            new_count = len(entries) - len(duplicates)
            meaning_count = sum(
                len(entry["senses"]) for entry in entries
            )

            col1, col2, col3 = st.columns(3)

            col1.metric("Entries in CSV", len(entries))
            col2.metric("New entries", new_count)
            col3.metric("Meanings", meaning_count)

            if duplicates:
                st.warning(
                    f"{len(duplicates)} existing entries detected. "
                    "They will not be imported again."
                )

                with st.expander("View duplicates"):
                    for word in duplicates:
                        st.write(f"• {word}")

            if errors:
                st.error(
                    f"The CSV contains {len(errors)} validation error(s)."
                )

                for error in errors:
                    st.write(f"• {error}")

            if entries:
                preview_table = [
                    {
                        "Headword": entry["headword"],
                        "Type": entry["entry_type"],
                        "CEFR": entry["cefr"],
                        "Meanings": len(entry["senses"]),
                        "Synonyms": "; ".join(
                            sorted(entry["synonyms"])
                        )
                    }
                    for entry in entries
                ]

                st.dataframe(
                    preview_table,
                    use_container_width=True,
                    hide_index=True
                )

            if not errors:

                confirmed = st.checkbox(
                    "I have reviewed the data and confirm the import.",
                    key=f"csv_confirm_{file_hash}"
                )

                if st.button(
                    "Import vocabulary",
                    type="primary",
                    disabled=not confirmed,
                    key=f"csv_import_button_{file_hash}"
                ):

                    try:
                        result = database.import_csv_entries(preview)

                        st.success("CSV import completed successfully.")

                        col1, col2, col3 = st.columns(3)

                        col1.metric(
                            "Entries imported",
                            result["imported"]
                        )

                        col2.metric(
                            "Synonym relationships added",
                            result["relationships_added"]
                        )

                        col3.metric(
                            "Unresolved synonyms",
                            result["unresolved_synonyms"]
                        )

                        st.info(
                            "Existing entries were not overwritten. "
                            "Unresolved synonyms were skipped."
                        )

                    except Exception as error:
                        st.error(f"Import failed: {error}")

        except (UnicodeDecodeError, ValueError) as error:
            st.error(f"Could not read the CSV file: {error}")
