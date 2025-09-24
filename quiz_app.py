import pdfplumber
import re
import json
import streamlit as st
import os

# Define the file paths
PDF_FILE = "questions.pdf"
JSON_FILE = "questions.json"

def clean_and_prepare_text(pdf_path):
    """
    Reads all pages, merges them, and aggressively cleans the text to remove
    all known noise like headers and page numbers. This is the crucial first step.
    """
    full_text = ""
    print("Reading and cleaning PDF text...")
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text(x_tolerance=2)
            if page_text:
                full_text += page_text + "\n"

    # --- Aggressive Cleaning Stage ---
    # Remove all "Question Paper - X" headers
    full_text = re.sub(r'Question Paper – \d+', '', full_text)
    # Remove any line that consists ONLY of a number (i.e., page numbers)
    full_text = re.sub(r'^\s*\d+\s*$', '', full_text, flags=re.MULTILINE)
    # Remove excessive blank lines to normalize spacing
    full_text = re.sub(r'\n{2,}', '\n', full_text)
    
    return full_text

def parse_pdf_to_json(pdf_path):
    """
    Parses the cleaned PDF text with a robust, multi-step logic to handle
    complex layouts, multi-line content, and options on the same line.
    """
    full_text = clean_and_prepare_text(pdf_path)

    # Regex to split the entire text into blocks, each starting with a question number.
    question_splitter_pattern = re.compile(r'\n(?=\d{1,3}\.\s)')

    # Regex to find the answer line. More flexible for formats like "Ans. a", "Ans.(c)".
    answer_pattern = re.compile(r'Ans\.\s*\(?([a-zA-Z])\)?')
    
    question_blocks = question_splitter_pattern.split(full_text)
    
    questions_data = []
    
    for i, block in enumerate(question_blocks[1:]): # Skip content before the first question
        block = block.strip()
        
        answer_match = answer_pattern.search(block)
        if not answer_match:
            print(f"--> Warning: Could not find an answer in block starting with: '{block[:70]}...'")
            continue

        correct_answer_letter = answer_match.group(1).lower()
        
        # Isolate the main content by cutting off the answer part
        content_part = block[:answer_match.start()].strip()
        
        # Find the question number and text
        question_match = re.match(r'(\d+\.\s)(.*)', content_part, re.DOTALL)
        if not question_match:
            print(f"--> Warning: Could not find question text in block: '{content_part[:70]}...'")
            continue
            
        question_text_and_options = question_match.group(2).strip()
        
        # This is the key part for separating questions from options, even with multiple lines.
        # We split the content at the first sign of an option pattern like "a)", "a.", etc.
        # This prevents the "a)" from being part of the question text.
        option_start_match = re.search(r'\s[a-d][.)]', question_text_and_options)
        
        if not option_start_match:
            print(f"--> Warning: Could not find the start of options in block: '{content_part[:70]}...'")
            continue

        q_text_end_pos = option_start_match.start()
        question_text = " ".join(question_text_and_options[:q_text_end_pos].strip().split())
        options_text = question_text_and_options[q_text_end_pos:].strip()

        # Now, parse the options_text, which may contain multiple options on one line.
        # We split the string by the option letters themselves.
        # This correctly handles "a) ... b) ..." on the same line.
        option_parts = re.split(r'([a-d])[.)]\s*', options_text)
        
        options_dict = {}
        # Iterate through the split parts to rebuild the options dictionary
        for j in range(1, len(option_parts), 2):
            opt_letter = option_parts[j].lower()
            opt_text = " ".join(option_parts[j+1].strip().split())
            options_dict[opt_letter] = opt_text

        # Final check and data assembly
        if correct_answer_letter in options_dict:
            correct_answer_text = options_dict[correct_answer_letter]
            questions_data.append({
                "question": question_text,
                "options": [
                    options_dict.get('a', ''), 
                    options_dict.get('b', ''), 
                    options_dict.get('c', ''), 
                    options_dict.get('d', '')
                ],
                "answer": correct_answer_text
            })
        else:
            print(f"--> Warning: Answer key '{correct_answer_letter}' not found in parsed options for block: '{question_text[:50]}...'")

    # Save the clean data
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        json.dump(questions_data, f, indent=2, ensure_ascii=False)
    
    print(f"✅ Successfully parsed and saved {len(questions_data)} questions to {JSON_FILE}")
    return questions_data

def load_questions():
    if os.path.exists(JSON_FILE):
        print(f"Loading questions from existing '{JSON_FILE}'...")
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    else:
        if not os.path.exists(PDF_FILE):
            st.error(f"❌ PDF file not found! Please place your PDF in the same folder and name it '{PDF_FILE}'.")
            return []
        return parse_pdf_to_json(PDF_FILE)

# # ---------------- STREAMLIT APP (No changes needed) ----------------
# def main():
#     st.set_page_config(page_title="DGCA CPL Quiz", page_icon="✈️", layout="centered")
#     st.title("✈️ DGCA CPL Interactive Quiz")

#     questions = load_questions()
#     if not questions:
#         st.warning("No questions were loaded. Please check the console for errors.")
#         return

#     if 'answers' not in st.session_state:
#         st.session_state.answers = {}

#     for i, q in enumerate(questions):
#         q_text = q['question']
#         st.subheader(f"Question {i+1}: {q_text}")
        
#         valid_options = [opt for opt in q["options"] if opt]
        
#         if valid_options:
#             choice = st.radio("Choose your answer:", valid_options, key=f"q_{i}")
#             st.session_state.answers[i] = choice
#         else:
#             st.warning("This question appears to have no valid options.")
#             st.session_state.answers[i] = None
#         st.markdown("---")

#     if st.button("Submit and See My Score", type="primary"):
#         score = sum(1 for i, q in enumerate(questions) if st.session_state.answers.get(i) == q["answer"])
        
#         st.success(f"## 🎯 Your Final Score: {score} out of {len(questions)}")
        
#         with st.expander("Review Your Answers"):
#             for i, q in enumerate(questions):
#                 user_answer = st.session_state.answers.get(i)
#                 correct_answer = q['answer']
#                 q_text = q['question']

#                 if user_answer == correct_answer:
#                     st.markdown(f"**Q{i+1}: {q_text}**")
#                     st.markdown(f"✅ Your answer: `{user_answer}` (Correct)")
#                 else:
#                     st.markdown(f"**Q{i+1}: {q_text}**")
#                     st.markdown(f"❌ Your answer: `{user_answer}`")
#                     st.markdown(f"Correct answer: `{correct_answer}`")
#                 st.markdown("---")

# if __name__ == "__main__":
#     main()

# ---------------- NEW, CORRECTED INTERACTIVE STREAMLIT APP ----------------
# ---------------- FINAL INTERACTIVE STREAMLIT APP (with locked answers) ----------------

# ---------------- FINAL, CORRECTED AND INTERACTIVE STREAMLIT APP ----------------

def main():
    st.set_page_config(page_title="PDF Quiz Generator", page_icon="✈️", layout="centered")
    st.title("✈️ PDF to Interactive Quiz Generator")

    # --- Initialize Session State ---
    # This dictionary holds all our persistent variables.
    if 'state' not in st.session_state:
        st.session_state.state = 'initial'
        st.session_state.questions = []
        st.session_state.current_question = 0
        st.session_state.score = 0
        st.session_state.user_answers = []

    # --- STATE 1: Initial Upload Screen ---
    if st.session_state.state == 'initial':
        uploaded_file = st.file_uploader("Upload your PDF quiz file", type="pdf")
        if uploaded_file is not None:
            with st.spinner('Parsing your PDF... Please wait.'):
                temp_file_path = os.path.join("uploads", uploaded_file.name)
                os.makedirs("uploads", exist_ok=True)
                with open(temp_file_path, "wb") as f:
                    f.write(uploaded_file.getbuffer())
                
                st.session_state.questions = parse_pdf_to_json(temp_file_path)
                
                if st.session_state.questions:
                    st.session_state.state = 'quiz_started' # Move to the next state
                    st.rerun()
                else:
                    st.error("Could not find any valid questions in the uploaded PDF.")
        return # Stop the script here

    # --- STATE 2: Quiz is Finished Screen ---
    if st.session_state.state == 'finished':
        st.success(f"## 🎯 Quiz Complete!")
        st.write(f"### Your Final Score: {st.session_state.score} out of {len(st.session_state.questions)}")

        with st.expander("Review Your Answers"):
             for i, q in enumerate(st.session_state.questions):
                user_answer = st.session_state.user_answers[i]
                correct_answer = q['answer']
                if user_answer == correct_answer:
                    st.markdown(f"**Q{i+1}: {q['question']}**\n\n✅ Your answer: `{user_answer}` (Correct)")
                else:
                    st.markdown(f"**Q{i+1}: {q['question']}**\n\n❌ Your answer: `{user_answer}`\n\nCorrect answer: `{correct_answer}`")
                st.markdown("---")

        if st.button("Take a New Quiz"):
            # Reset all state variables
            for key in st.session_state.keys():
                del st.session_state[key]
            st.rerun()
        return

    # --- STATE 3: Quiz is In-Progress ---
    if st.session_state.state == 'quiz_started':
        q_index = st.session_state.current_question
        q_data = st.session_state.questions[q_index]

        st.subheader(f"Question {q_index + 1} of {len(st.session_state.questions)}")
        # st.write(q_data['question'])
        st.markdown(f"<p style='font-size: 20px; font-weight: 500;'>{q_data['question']}</p>", unsafe_allow_html=True)
        
        valid_options = [opt for opt in q_data["options"] if opt]

        # Display the form for the user to answer
        with st.form(key=f"form_{q_index}"):
            user_choice = st.radio("Choose your answer:", options=valid_options, key=f"radio_{q_index}")
            submitted = st.form_submit_button("Check Answer")

            if submitted:
                st.session_state.user_answers.append(user_choice)
                correct_answer = q_data['answer']
                
                # Provide instant feedback inside the form after submission
                if user_choice == correct_answer:
                    st.success("✅ Correct!")
                    st.session_state.score += 1
                else:
                    st.error(f"❌ Incorrect! The correct answer was: **{correct_answer}**")
                
                # Change state to show the "Next" button
                st.session_state.state = 'show_feedback'
                st.rerun()

    # --- STATE 4: Show Feedback and "Next" Button ---
    if st.session_state.state == 'show_feedback':
        q_index = st.session_state.current_question
        q_data = st.session_state.questions[q_index]

        # Re-display the question and the (now disabled) choice
        st.subheader(f"Question {q_index + 1} of {len(st.session_state.questions)}")
        # st.write(q_data['question'])
        st.markdown(f"<p style='font-size: 20px; font-weight: 500;'>{q_data['question']}</p>", unsafe_allow_html=True)
        
                
        last_answer = st.session_state.user_answers[q_index]
        st.radio("Your Answer:", options=[last_answer], index=0, disabled=True)
        
        # Re-display the feedback message
        correct_answer = q_data['answer']
        if last_answer == correct_answer:
            st.success("✅ Correct!")
        else:
            st.error(f"❌ Incorrect! The correct answer was: **{correct_answer}**")
        
        # The "Next" button is now outside the form
        button_text = "Next Question"
        if q_index + 1 == len(st.session_state.questions):
            button_text = "Finish Quiz and See Score"
            
        if st.button(button_text):
            next_q_index = q_index + 1
            if next_q_index < len(st.session_state.questions):
                st.session_state.current_question += 1
                st.session_state.state = 'quiz_started' # Go back to the answering state
            else:
                st.session_state.state = 'finished' # Finish the quiz
            st.rerun()


if __name__ == "__main__":
    main()