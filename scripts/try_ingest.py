import sys
from pathlib import Path

from app.services.ingestion import chunk_pages, clean_pages, extract


def main() -> None:
    if len(sys.argv) != 2:
        print("usage: python /scripts/try_ingest.py <fichier>", file=sys.stderr)
        raise SystemExit(2)

    path = Path(sys.argv[1])
    pages = extract(path)
    cleaned = clean_pages(pages)
    chunks = chunk_pages(cleaned, filename=path.name)

    print(f"file={path.name} pages={len(cleaned)} chunks={len(chunks)}")
    for chunk in chunks[:3]:
        print(
            f"--- chunk_index={chunk.chunk_index} page={chunk.page_number} "
            f"chars={len(chunk.content)}"
        )
        print(chunk.content)


if __name__ == "__main__":
    main()
