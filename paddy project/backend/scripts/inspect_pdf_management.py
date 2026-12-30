import pypdf
from pathlib import Path

sources_dir = Path(r"c:\paddy project\AI_model\Agricultural_Sources")
for pdf in sorted(sources_dir.glob("*.pdf")):
    reader = pypdf.PdfReader(pdf)
    text = "\n".join([p.extract_text() or "" for p in reader.pages])
    print(f"\n==================================================")
    print(f"FILE: {pdf.name}")
    print(f"==================================================")
    if "How to manage" in text:
        manage_part = text.split("How to manage")[-1]
        print(manage_part[:600].strip())
    else:
        print("Last 500 characters of text:")
        print(text[-500:].strip())
