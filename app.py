
import streamlit as st
import google.generativeai as genai
import pandas as pd
import json
import time

# Page Setup
st.set_page_config(page_title="Auto-Grader Pro", layout="wide")
st.title("🛡️ Auto-Grader Pro: Critical Edition")
st.markdown("### Upload Exams -> AI Analysis -> Human Review")

# Sidebar
with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input("Enter Google API Key", type="password")
    st.markdown("---")
    rubric_text = st.text_area("Paste Answer Key Here", height=300, 
                               placeholder="Q1: Mitigation strategies (5pts)...")
    max_score = st.number_input("Max Possible Score", min_value=10, value=100)

# Main Logic
if api_key and rubric_text:
    genai.configure(api_key=api_key)
    
    uploaded_files = st.file_uploader("Upload Student PDFs", type=["pdf"], accept_multiple_files=True)
    
    if uploaded_files and st.button("Start Grading Batch"):
        progress_bar = st.progress(0)
        results = []
        live_log = st.container()

        for i, uploaded_file in enumerate(uploaded_files):
            try:
                # Process PDF
                bytes_data = uploaded_file.getvalue()
                
                # We need to save it locally for the SDK to read it as a path, 
                # OR we can upload bytes directly if using newer SDKs. 
                # For safety in Streamlit Cloud, we save temp.
                with open("temp_exam.pdf", "wb") as f:
                    f.write(bytes_data)

                # Upload to Gemini
                exam_file = genai.upload_file(path="temp_exam.pdf", display_name=uploaded_file.name)
                
                # Wait for processing
                while exam_file.state.name == "PROCESSING":
                    time.sleep(1)
                    exam_file = genai.get_file(exam_file.name)

                # Grading Prompt
                prompt = f'''
                Act as a strict academic grader.
                Rubric: {rubric_text}
                Max Score: {max_score}
                
                Analyze the attached student exam.
                Identify the Student Name/ID from the handwriting.
                
                Output PURE JSON:
                {{
                    "student_id": "Extracted Name/ID",
                    "score": 0,
                    "flag": "SAFE" or "REVIEW",
                    "reason": "Brief summary of key errors"
                }}
                '''
                
                model = genai.GenerativeModel("gemini-1.5-flash")
                response = model.generate_content([exam_file, prompt])
                
                # Parse
                text_data = response.text.replace("```json", "").replace("```", "").strip()
                data = json.loads(text_data)
                data["filename"] = uploaded_file.name
                
                # Check for critical failure
                if data["score"] < (max_score * 0.5) or data["flag"] == "REVIEW":
                    data["status"] = "⚠️ REVIEW"
                else:
                    data["status"] = "✅ PASS"

                results.append(data)
                
                with live_log:
                    st.write(f"Processed: {uploaded_file.name} - Score: {data['score']}")

                exam_file.delete()

            except Exception as e:
                st.error(f"Error on {uploaded_file.name}: {e}")
            
            progress_bar.progress((i + 1) / len(uploaded_files))

        # Final Report
        st.markdown("---")
        df = pd.DataFrame(results)
        st.dataframe(df)
        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button("Download CSV Report", csv, "grades.csv", "text/csv")

elif not api_key:
    st.warning("⚠️ Please enter your API Key in the sidebar.")
