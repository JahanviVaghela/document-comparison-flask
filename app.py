from flask import Flask, render_template_string, request, send_file
import difflib, os, html
from docx import Document
import PyPDF2
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from io import BytesIO

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------- FILE READ ----------------
def read_file(path):
    if path.endswith(".txt"):
        return open(path, "r", encoding="utf-8", errors="ignore").read()

    if path.endswith(".docx"):
        doc = Document(path)
        return "\n".join(p.text for p in doc.paragraphs)

    if path.endswith(".pdf"):
        text = ""
        with open(path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            for p in reader.pages:
                text += p.extract_text() or ""
        return text

    return ""

# ---------------- DIFF LOGIC ----------------
def generate_diff(a, b):
    a_w, b_w = a.split(), b.split()
    matcher = difflib.SequenceMatcher(None, a_w, b_w)

    left, right = [], []
    changed = 0

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            left.append(" ".join(a_w[i1:i2]))
            right.append(" ".join(b_w[j1:j2]))

        elif tag == "delete":
            changed += i2 - i1
            left.append(f"<del>{html.escape(' '.join(a_w[i1:i2]))}</del>")

        elif tag == "insert":
            changed += j2 - j1
            right.append(f"<ins>{html.escape(' '.join(b_w[j1:j2]))}</ins>")

        elif tag == "replace":
            changed += max(i2 - i1, j2 - j1)
            left.append(f"<del>{html.escape(' '.join(a_w[i1:i2]))}</del>")
            right.append(f"<ins>{html.escape(' '.join(b_w[j1:j2]))}</ins>")

    percent = round((changed / max(len(a_w), 1)) * 100, 2)
    return " ".join(left), " ".join(right), percent

# ---------------- PDF ----------------
def create_pdf(o, m, pct):
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    w, h = A4

    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, h - 50, "Document Comparison Report")
    c.setFont("Helvetica", 11)
    c.drawString(50, h - 80, f"Change Summary: {pct}%")

    c.save()
    buf.seek(0)
    return buf

# ---------------- UI ----------------
HTML = """ (YOUR SAME HTML – NO CHANGE HERE) """

LAST = {}

@app.route("/", methods=["GET","POST"])
def home():
    left = right = pct = None

    if request.method == "POST":
        f1, f2 = request.files["file1"], request.files["file2"]
        p1, p2 = os.path.join(UPLOAD_FOLDER, f1.filename), os.path.join(UPLOAD_FOLDER, f2.filename)

        f1.save(p1)
        f2.save(p2)

        t1, t2 = read_file(p1), read_file(p2)
        left, right, pct = generate_diff(t1, t2)

        LAST["o"], LAST["m"], LAST["p"] = t1, t2, pct

        os.remove(p1)
        os.remove(p2)

    return render_template_string(HTML, left=left, right=right, pct=pct)

@app.route("/download", methods=["POST"])
def download():
    pdf = create_pdf(LAST["o"], LAST["m"], LAST["p"])
    return send_file(pdf, as_attachment=True, download_name="comparison.pdf")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
