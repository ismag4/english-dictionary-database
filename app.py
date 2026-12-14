
import streamlit as st
import database

database.initialise_database()

st.set_page_config(
    page_title="English Dictionary",
    page_icon="📚",
    layout="wide"
)

st.title("📚 English Dictionary")
st.write("Your personal English vocabulary database.")

tab_add, tab_library, tab_edit = st.tabs([
    "➕ Add vocabulary",
    "📖 My vocabulary",
    "✏️ Edit vocabulary"
])

with tab_add:
    st.header("Add a new entry")

    with st.form("entry_form"):
        headword = st.text_input("Word or expression")

        col1, col2 = st.columns(2)

        with col1:
            entry_type = st.selectbox(
                "Category",
                [
                    "Word", "Phrasal verb", "Prepositional verb",
                    "Collocation", "Idiom", "Fixed expression",
                    "Linking expression", "Grammar structure"
                ]
            )

            cefr = st.selectbox(
                "CEFR level",
                ["B1", "B2", "C1", "C2", "Unclassified"]
            )

        with col2:
            part_of_speech = st.text_input("Part of speech")
            register = st.selectbox(
                "Register",
                ["Neutral", "Formal", "Informal", "Conversational"]
            )

        st.divider()
        st.subheader("Meaning")

        spanish = st.text_input("Spanish translation")
        definition = st.text_area("Definition in English")

        st.divider()
        st.subheader("Example")

        sentence = st.text_area("Example sentence in English")
        translation = st.text_input("Spanish translation of the example")

        submitted = st.form_submit_button("Save entry")


        if submitted:
            if not headword.strip() or not definition.strip():
                st.error("Please enter a word/expression and its definition.")
            else:
                saved = database.add_entry(
                    headword.strip(),
                    entry_type,
                    cefr,
                    part_of_speech,
                    register,
                    spanish,
                    definition,
                    sentence,
                    translation
                )

                if saved:
                    st.success(f"'{headword}' saved successfully!")
                    st.rerun()
                else:
                    st.warning(f"'{headword}' already exists in your dictionary.")




with tab_library:
    st.header("Vocabulary library")

    entries = database.get_entries()

    st.write(f"Total entries in database: **{len(entries)}**")

    if entries:
        search = st.text_input("🔎 Search vocabulary")

        col1, col2 = st.columns(2)

        categories = sorted({entry[2] for entry in entries if entry[2]})
        levels = sorted({entry[3] for entry in entries if entry[3]})

        with col1:
            selected_category = st.selectbox(
                "Category",
                ["All"] + categories
            )

        with col2:
            selected_level = st.selectbox(
                "CEFR level",
                ["All"] + levels
            )

        filtered_entries = []

        for entry in entries:
            (entry_id, headword, entry_type, cefr,
             spanish, definition, sentence, translation) = entry

            searchable_text = " ".join([
                headword or "",
                spanish or "",
                definition or ""
            ])

            if search.casefold() not in searchable_text.casefold():
                continue

            if selected_category != "All" and entry_type != selected_category:
                continue

            if selected_level != "All" and cefr != selected_level:
                continue

            filtered_entries.append(entry)

        st.divider()
        st.write(f"Showing **{len(filtered_entries)}** entries")

        for entry in filtered_entries:
            (entry_id, headword, entry_type, cefr,
             spanish, definition, sentence, translation) = entry

            with st.expander(f"{headword} — {cefr} | {entry_type}"):
                st.write(f"**Spanish:** {spanish}")
                st.write(f"**Definition:** {definition}")

                if sentence:
                    st.write(f"**Example:** {sentence}")
                    st.caption(translation or "")

    else:
        st.info("Your vocabulary library is empty.")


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

        entry_ids = list(labels.keys())

        selected_id = st.selectbox(
            "Select an entry",
            entry_ids,
            format_func=lambda x: labels[x]
        )

        entry = database.get_entry_by_id(selected_id)

        if entry:
            (
                entry_id, headword, entry_type, cefr,
                part_of_speech, register, spanish,
                definition, sentence, translation
            ) = entry

            type_options = [
                "Word", "Phrasal verb", "Prepositional verb",
                "Collocation", "Idiom", "Fixed expression",
                "Linking expression", "Grammar structure"
            ]

            cefr_options = ["B1", "B2", "C1", "C2", "Unclassified"]
            register_options = [
                "Neutral", "Formal", "Informal", "Conversational"
            ]

            with st.form("edit_entry_form"):
                new_headword = st.text_input(
                    "Word or expression",
                    value=headword or "",
                    key=f"headword_{entry_id}"
                )

                col1, col2 = st.columns(2)

                with col1:
                    new_type = st.selectbox(
                        "Category",
                        type_options,
                        index=type_options.index(entry_type)
                        if entry_type in type_options else 0,
                        key=f"type_{entry_id}"
                    )

                    new_cefr = st.selectbox(
                        "CEFR level",
                        cefr_options,
                        index=cefr_options.index(cefr)
                        if cefr in cefr_options else 4,
                        key=f"cefr_{entry_id}"
                    )

                with col2:
                    new_pos = st.text_input(
                        "Part of speech",
                        value=part_of_speech or "",
                        key=f"pos_{entry_id}"
                    )

                    new_register = st.selectbox(
                        "Register",
                        register_options,
                        index=register_options.index(register)
                        if register in register_options else 0,
                        key=f"register_{entry_id}"
                    )

                st.divider()
                st.subheader("Meaning")

                new_spanish = st.text_input(
                    "Spanish translation",
                    value=spanish or "",
                    key=f"spanish_{entry_id}"
                )

                new_definition = st.text_area(
                    "Definition in English",
                    value=definition or "",
                    key=f"definition_{entry_id}"
                )

                st.divider()
                st.subheader("Example")

                new_sentence = st.text_area(
                    "Example sentence in English",
                    value=sentence or "",
                    key=f"sentence_{entry_id}"
                )

                new_translation = st.text_input(
                    "Spanish translation of the example",
                    value=translation or "",
                    key=f"translation_{entry_id}"
                )

                submitted = st.form_submit_button("Update entry")

                if submitted:
                    if not new_headword.strip() or not new_definition.strip():
                        st.error("Headword and definition are required.")
                    else:
                        updated = database.update_entry(
                            entry_id,
                            new_headword,
                            new_type,
                            new_cefr,
                            new_pos,
                            new_register,
                            new_spanish,
                            new_definition,
                            new_sentence,
                            new_translation
                        )

                        if updated:
                            st.success("Entry updated successfully!")
                            st.rerun()
                        else:
                            st.error(
                                "Another entry with this headword already exists."
                            )
