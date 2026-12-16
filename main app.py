import streamlit as st
import pdfplumber
import pandas as pd
import os
from io import BytesIO
from langchain.chat_models import ChatOpenAI
from langchain.chains import ConversationChain
from langchain.memory import ConversationBufferMemory

st.set_page_config(page_title="Fintech Billing Extractor Chatbot")

OPENAI_API_KEY = st.secrets.get("OPENAI_API_KEY") or os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    st.error("Configure OPENAI_API_KEY in Streamlit secrets or the environment before using the billing assistant.")
    st.stop()

# Keep the conversation object in session state so its memory survives reruns.
if "conversation" not in st.session_state:
    chat_model = ChatOpenAI(openai_api_key=OPENAI_API_KEY, temperature=0.3)
    memory = ConversationBufferMemory(return_messages=True)
    st.session_state.conversation = ConversationChain(llm=chat_model, memory=memory)

conversation = st.session_state.conversation

st.title("Fintech Billing Extractor Chatbot")

uploaded_files = st.file_uploader(
    "Upload multiple invoice PDFs", type=["pdf"], accept_multiple_files=True
)

extracted_rows = []

st.header("Chat with Billing Assistant")
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

user_input = st.chat_input("Ask which billing fields to extract or type 'start extraction'")

if user_input:
    st.session_state.chat_history.append({"role": "user", "content": user_input})
    response = conversation.predict(input=user_input)
    st.session_state.chat_history.append({"role": "assistant", "content": response})
    st.write("**Assistant:**", response)

def extract_text_from_pdf(file):
    text = ""
    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text += page_text + "\n"
    return text

if st.button("Extract Data and Generate Excel"):
    if not uploaded_files:
        st.error("Please upload PDF invoice files first.")
    else:
        fields = []
        if len(st.session_state.chat_history) >= 2:
            last_user_text = st.session_state.chat_history[-2]["content"].lower()
            keywords = ["invoice number", "vendor", "date", "total amount", "amount", "due date"]
            for kw in keywords:
                if kw in last_user_text:
                    fields.append(kw)
        if not fields:
            fields = ["invoice number", "vendor", "date", "total amount"]

        for file in uploaded_files:
            text = extract_text_from_pdf(file)
            row = {}
            lines = text.split("\n")
            for field in fields:
                value = ""
                for line in lines:
                    if field in line.lower():
                        parts = line.split(":")
                        if len(parts) > 1:
                            value = parts[1].strip()
                        else:
                            value = line.replace(field, "").strip()
                        break
                row[field] = value
            row["filename"] = file.name
            extracted_rows.append(row)

        if extracted_rows:
            df = pd.DataFrame(extracted_rows)
            towrite = BytesIO()
            df.to_excel(towrite, index=False, engine="openpyxl")
            towrite.seek(0)
            st.success("Excel file generated!")
            st.download_button(
                label="Download Excel",
                data=towrite,
                file_name="extracted_billing_data.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        else:
            st.warning("No data extracted. Try specifying billing fields in chat first.")

if st.session_state.chat_history:
    st.subheader("Chat History")
    for chat in st.session_state.chat_history:
        if chat["role"] == "user":
            st.markdown(f"**You:** {chat['content']}")
        else:
            st.markdown(f"**Assistant:** {chat['content']}")

