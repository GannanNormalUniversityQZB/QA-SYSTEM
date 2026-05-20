import re
from config import CHUNK_SIZE, CHUNK_OVERLAP


def split_text(text, chunk_size=None, chunk_overlap=None):
    """Split text into overlapping chunks, trying to break at sentence boundaries."""
    chunk_size = chunk_size or CHUNK_SIZE
    chunk_overlap = chunk_overlap or CHUNK_OVERLAP

    # split by paragraphs first
    paragraphs = re.split(r"\n\s*\n", text)
    chunks = []

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue
        if len(para) <= chunk_size:
            chunks.append(para)
        else:
            # split paragraph into sentences
            sentences = re.split(r"(?<=[。！？.!?])\s*", para)
            current = ""
            for sent in sentences:
                if len(current) + len(sent) <= chunk_size:
                    current += sent
                else:
                    if current:
                        chunks.append(current.strip())
                    # handle very long single sentence
                    if len(sent) > chunk_size:
                        for i in range(0, len(sent), chunk_size - chunk_overlap):
                            chunks.append(sent[i:i + chunk_size].strip())
                    else:
                        current = sent
            if current.strip():
                chunks.append(current.strip())

    # merge short chunks with overlap
    merged = []
    for chunk in chunks:
        if merged and len(merged[-1]) + len(chunk) < chunk_size * 0.7:
            merged[-1] = merged[-1] + "\n" + chunk
        else:
            merged.append(chunk)

    return [m for m in merged if len(m) > 10]
