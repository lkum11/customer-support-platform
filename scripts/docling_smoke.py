import os
from docling.document_converter import DocumentConverter

conv = DocumentConverter()
result = conv.convert("documents/coffee_machine_manual.pdf")
md = result.document.export_to_markdown()

os.makedirs("scratch", exist_ok=True)
with open("scratch/docling_output.md", "w") as f:
    f.write(md)

print("total chars:", len(md))
print("saved to scratch/docling_output.md")