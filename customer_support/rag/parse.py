from docling.document_converter import DocumentConverter
from docling.datamodel.document import DoclingDocument
 
 
def parse_pdf(pdf_path: str) -> DoclingDocument:
    """Convert a PDF into a structured Docling document.
 
    Args:
        pdf_path: Path to the source PDF.
 
    Returns:
        The parsed DoclingDocument, with layout, tables and reading order
        recovered — ready for the chunking stage.
    """
    converter = DocumentConverter()
    result = converter.convert(pdf_path)
    return result.document
 