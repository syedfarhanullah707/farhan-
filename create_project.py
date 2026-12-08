
from pathlib import Path

PROJECT = Path("ai_study_assistant")

FILES = {
    "requirements.txt": """
streamlit
groq
PyMuPDF
scikit-learn
numpy
pandas
python-pptx
gTTS
graphviz
matplotlib
Pillow
pytest
python-dotenv
""",

    ".gitignore": """
.env
.streamlit/secrets.toml
__pycache__/
.pytest_cache/
.venv/
venv/
*.pyc
*.log
.DS_Store
uploads/
temp/
""",

    ".streamlit/config.toml": """
[theme]
primaryColor = "#6366F1"
backgroundColor = "#FFFFFF"
secondaryBackgroundColor = "#F1F5F9"
textColor = "#1E293B"
font = "sans serif"

[server]
maxUploadSize = 50
""",

    "ai_engine.py": '''
import os
import streamlit as st
from groq import Groq

DEFAULT_MODEL = "openai/gpt-oss-120b"


def get_client():
    key = os.getenv("GROQ_API_KEY")

    try:
        key = key or st.secrets["GROQ_API_KEY"]
    except Exception:
        pass

    if not key:
        raise ValueError("GROQ_API_KEY is missing.")

    return Groq(api_key=key)


def ask_groq(prompt, system_prompt=None):
    client = get_client()

    response = client.chat.completions.create(
        model=os.getenv("GROQ_MODEL", DEFAULT_MODEL),
        messages=[
            {
                "role": "system",
                "content": system_prompt or
                "You are an expert academic study assistant."
            },
            {"role": "user", "content": prompt}
        ],
        temperature=0.4,
        max_completion_tokens=4000
    )

    return response.choices[0].message.content or ""


def answer_question(context, question):
    return ask_groq(
        f"Document:\\n{context}\\n\\nQuestion:\\n{question}\\n"
        "Answer only from the document. If absent, say so."
    )


def generate_content(context, task):
    return ask_groq(
        f"Source document:\\n{context}\\n\\nTask:\\n{task}"
    )
''',

    "pdf_processor.py": '''
import fitz
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def extract_pdf_text(pdf_file):
    doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
    pages = []

    for number, page in enumerate(doc):
        text = page.get_text("text")
        if text.strip():
            pages.append(f"Page {number + 1}:\\n{text}")

    doc.close()
    return "\\n\\n".join(pages)


def split_text(text, chunk_size=1500, overlap=200):
    if chunk_size <= overlap:
        raise ValueError("chunk_size must exceed overlap")

    words = text.split()
    chunks = []

    for start in range(0, len(words), chunk_size - overlap):
        chunks.append(" ".join(words[start:start + chunk_size]))

    return chunks


def search_relevant_chunks(chunks, question, top_k=4):
    if not chunks or not question.strip():
        return []

    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2)
    )

    try:
        matrix = vectorizer.fit_transform(chunks + [question])
        scores = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
        indices = scores.argsort()[::-1][:top_k]

        return [chunks[i] for i in indices if scores[i] > 0]

    except ValueError:
        return []
''',

    "generators.py": '''
import io
import json
import re
import pandas as pd
import matplotlib.pyplot as plt

from gtts import gTTS
from graphviz import Digraph
from pptx import Presentation
from pptx.util import Pt


def make_audio(text):
    output = io.BytesIO()
    gTTS(text=text, lang="en").write_to_fp(output)
    output.seek(0)
    return output


def make_presentation(content):
    prs = Presentation()
    sections = re.split(r"\\n(?=#+ )", content)

    for section in sections:
        lines = section.strip().splitlines()
        if not lines:
            continue

        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = lines[0].replace("#", "").strip()

        body = slide.placeholders[1].text_frame
        body.clear()

        for line in lines[1:]:
            line = line.strip().lstrip("-* ")
            if line:
                paragraph = body.add_paragraph()
                paragraph.text = line
                paragraph.font.size = Pt(18)

    output = io.BytesIO()
    prs.save(output)
    output.seek(0)
    return output


def make_mindmap(title, topics):
    graph = Digraph(format="png")
    graph.attr(rankdir="LR")
    graph.node("root", title, shape="ellipse",
               style="filled", fillcolor="lightblue")

    for i, topic in enumerate(topics):
        node = f"topic_{i}"
        graph.node(node, topic, shape="box")
        graph.edge("root", node)

    return graph.pipe()


def make_infographic(title, topics):
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.axis("off")
    ax.set_title(title, fontsize=22)

    for i, topic in enumerate(topics):
        ax.text(0.1, 0.9 - i * 0.13,
                f"• {topic}", fontsize=14,
                transform=ax.transAxes)

    output = io.BytesIO()
    fig.savefig(output, format="png", bbox_inches="tight")
    plt.close(fig)
    output.seek(0)
    return output


def make_table(data):
    if isinstance(data, str):
        data = json.loads(data)

    if not isinstance(data, list):
        raise ValueError("Expected a JSON list.")

    return pd.DataFrame(data)


def make_video_storyboard(content):
    return "# Video Overview\\n\\n" + content
''',

    "app.py": '''
import streamlit as st

from ai_engine import answer_question, generate_content
from pdf_processor import (
    extract_pdf_text,
    split_text,
    search_relevant_chunks
)
from generators import (
    make_audio,
    make_presentation,
    make_mindmap,
    make_infographic,
    make_table,
    make_video_storyboard
)

st.set_page_config(
    page_title="AI Study Assistant",
    page_icon="📚",
    layout="wide"
)

st.title("📚 AI Study Assistant")
st.caption("Your AI-powered learning workspace")

FEATURES = [
    "Chat with PDF", "Audio Overview", "Video Overview",
    "Mind Maps", "Flashcards", "Quizzes", "Study Guide",
    "Reports", "Infographics", "Slide Decks", "Data Tables"
]

with st.sidebar:
    feature = st.radio("Choose a feature", FEATURES)
    uploaded_file = st.file_uploader("Upload PDF", type=["pdf"])

if not uploaded_file:
    st.info("Upload a PDF to begin.")
    st.stop()

try:
    if st.session_state.get("pdf_name") != uploaded_file.name:
        with st.spinner("Processing PDF..."):
            text = extract_pdf_text(uploaded_file)

            if not text.strip():
                st.error("No readable text found in this PDF.")
                st.stop()

            st.session_state.pdf_name = uploaded_file.name
            st.session_state.document_text = text
            st.session_state.chunks = split_text(text)

    context = st.session_state.document_text

except Exception as error:
    st.error(f"PDF error: {error}")
    st.stop()


def generate(task):
    with st.spinner("Generating with Groq AI..."):
        return generate_content(context, task)


if feature == "Chat with PDF":
    st.header("💬 Chat with PDF")
    question = st.text_input("Ask a question")

    if st.button("Ask AI") and question.strip():
        chunks = search_relevant_chunks(
            st.session_state.chunks, question
        )

        if chunks:
            try:
                st.markdown(answer_question("\\n\\n".join(chunks), question))
            except Exception as error:
                st.error(str(error))
        else:
            st.warning("No relevant information found.")

elif feature == "Audio Overview":
    st.header("🎧 Audio Overview")

    if st.button("Generate Audio"):
        try:
            audio = make_audio(generate(
                "Create a podcast-style educational summary."
            ))
            st.audio(audio, format="audio/mp3")
            st.download_button("Download MP3", audio, "overview.mp3")
        except Exception as error:
            st.error(str(error))

elif feature == "Video Overview":
    st.header("🎬 Video Overview")

    if st.button("Generate Storyboard"):
        result = make_video_storyboard(generate(
            "Create a video narration and scene-by-scene storyboard."
        ))
        st.markdown(result)
        st.download_button("Download Storyboard", result, "storyboard.md")

elif feature == "Mind Maps":
    st.header("🧠 Mind Maps")

    if st.button("Generate Mind Map"):
        result = generate("List eight main concepts as bullet points.")
        topics = [x.strip("- *0123456789. ") for x in result.splitlines()
                  if x.strip()][:8]

        image = make_mindmap("Document Overview", topics)
        st.image(image)
        st.download_button("Download PNG", image, "mindmap.png")

elif feature == "Flashcards":
    st.header("🗂️ Flashcards")

    if st.button("Generate Flashcards"):
        st.session_state.flashcards = generate(
            "Create 10 question and answer flashcards."
        )

    if "flashcards" in st.session_state:
        st.markdown(st.session_state.flashcards)

elif feature == "Quizzes":
    st.header("📝 Quizzes")

    if st.button("Generate Quiz"):
        st.session_state.quiz = generate(
            "Create 10 MCQs with four options, correct answers and explanations."
        )

    if "quiz" in st.session_state:
        st.markdown(st.session_state.quiz)

elif feature == "Study Guide":
    st.header("📖 Study Guide")

    if st.button("Generate Study Guide"):
        result = generate(
            "Create a study guide with definitions, examples and revision notes."
        )
        st.markdown(result)
        st.download_button("Download Guide", result, "study_guide.md")

elif feature == "Reports":
    st.header("📊 Reports")

    if st.button("Generate Report"):
        result = generate(
            "Write an academic report with introduction, findings and conclusion."
        )
        st.markdown(result)
        st.download_button("Download Report", result, "report.md")

elif feature == "Infographics":
    st.header("🎨 Infographics")

    if st.button("Generate Infographic"):
        result = generate("Extract six concise educational points.")
        topics = [x.strip("- *") for x in result.splitlines()
                  if x.strip()][:6]

        image = make_infographic("Learning Summary", topics)
        st.image(image)
        st.download_button("Download PNG", image, "infographic.png")

elif feature == "Slide Decks":
    st.header("📽️ Slide Decks")

    if st.button("Generate PowerPoint"):
        result = generate(
            "Create an eight-slide presentation using markdown headings."
        )
        pptx = make_presentation(result)
        st.download_button("Download PPTX", pptx, "presentation.pptx")

elif feature == "Data Tables":
    st.header("📋 Data Tables")

    if st.button("Extract Data"):
        result = generate(
            "Return structured information as a valid JSON array only."
        )

        try:
            df = make_table(result)
            st.dataframe(df, use_container_width=True)
            st.download_button(
                "Download CSV",
                df.to_csv(index=False),
                "data.csv"
            )
        except Exception as error:
            st.error(f"Table error: {error}")
''',

    "tests/__init__.py": "# Test package\\n",

    "tests/test_app.py": '''
import io
import fitz

from pdf_processor import (
    extract_pdf_text,
    split_text,
    search_relevant_chunks
)
from generators import (
    make_table,
    make_mindmap,
    make_infographic,
    make_presentation
)


def test_pdf_extraction():
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((50, 50), "Artificial Intelligence")
    data = pdf.tobytes()
    pdf.close()

    assert "Artificial Intelligence" in extract_pdf_text(
        io.BytesIO(data)
    )


def test_split_text():
    assert len(split_text("learning " * 4000)) > 1


def test_search():
    chunks = [
        "Python is a programming language.",
        "Machine learning uses data."
    ]
    assert search_relevant_chunks(chunks, "machine learning")


def test_table():
    df = make_table([{"Name": "AI"}])
    assert len(df) == 1


def test_mindmap():
    result = make_mindmap("AI", ["Learning"])
    assert result.startswith(b"\\x89PNG")


def test_infographic():
    result = make_infographic("AI", ["Data"])
    assert result.read(2) == b"\\x89P"


def test_presentation():
    result = make_presentation("# Introduction\\n- First point")
    assert result.read(2) == b"PK"
''',

    "README.md": '''
# AI Study Assistant

An AI-powered educational application built using Streamlit and Groq.

## Features

- Chat with PDF
- Audio Overview
- Video Storyboard
- Mind Maps
- Flashcards
- Quizzes
- Study Guides
- Reports
- Infographics
- PowerPoint Slides
- Data Tables

## Installation

    python -m venv venv

Windows:

    venv\\Scripts\\activate

Install:

    pip install -r requirements.txt

Configure `.streamlit/secrets.toml`:

    GROQ_API_KEY = "your_api_key"

Run:

    streamlit run app.py

Test:

    pytest -v

## Deployment

Upload this project to GitHub and deploy app.py using Streamlit Community Cloud.

Never commit your API key.
'''
}


def create_project():
    PROJECT.mkdir(exist_ok=True)

    for filename, content in FILES.items():
        path = PROJECT / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content.strip() + "\\n", encoding="utf-8")
        print(f"Created: {path}")

    print("\\nProject created successfully!")
    print(f"Project location: {PROJECT.resolve()}")
    print("Add your Groq API key before running the app.")


if __name__ == "__main__":
    create_project()
