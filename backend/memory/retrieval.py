import re
from pathlib import Path

from .knowledge import read_knowledge


STOP = {"a", "and", "are", "for", "in", "is", "my", "of", "on", "the", "to", "we", "with"}


def match_expression(query):
    words = list(dict.fromkeys(word for word in re.findall(r"[^\W_]+", query.casefold()) if word not in STOP))
    return " OR ".join(f'"{word}"' for word in words[:16])


def refresh(settings, cases):
    root = settings.runtime / "knowledge"
    product = root / "products" / "collections-app"
    if not product.is_dir() or root.resolve() != root:
        return
    indexed = []
    for section in ("sources", "wiki", "history", "prds"):
        directory = product / section
        for path in sorted(directory.glob("*.md")):
            relative = path.relative_to(root).as_posix()
            indexed.append((relative, section, read_knowledge(settings, relative)))
    with cases.connect(write=True) as db:
        lessons = db.execute("SELECT id,text,tags FROM lessons WHERE status='approved' ORDER BY id").fetchall()
        indexed.extend((f"lesson:{row['id']}", "lesson", row["text"] + " " + row["tags"]) for row in lessons)
        db.execute("DELETE FROM knowledge_fts")
        db.executemany("INSERT INTO knowledge_fts(source,authority,body) VALUES (?,?,?)", indexed)


def lookup(cases, query, *, similar=False):
    term = match_expression(query)
    if not term:
        return []
    with cases.connect() as db:
        if similar:
            rows = db.execute("""
                SELECT source,'closed_case' AS authority,snippet(cases_fts,1,'[',']',' … ',24) AS excerpt
                FROM cases_fts WHERE cases_fts MATCH ? ORDER BY bm25(cases_fts) LIMIT 4
                """, (term,)).fetchall()
            if len(rows) < 4:
                historical = db.execute("""
                    SELECT source,authority,snippet(knowledge_fts,2,'[',']',' … ',24) AS excerpt
                    FROM knowledge_fts WHERE knowledge_fts MATCH ? AND authority='history'
                    ORDER BY bm25(knowledge_fts) LIMIT ?
                    """, (term, 4 - len(rows))).fetchall()
                rows = [*rows, *historical]
        else:
            rows = db.execute("""
                SELECT source,authority,snippet(knowledge_fts,2,'[',']',' … ',24) AS excerpt
                FROM knowledge_fts WHERE knowledge_fts MATCH ?
                ORDER BY CASE authority WHEN 'sources' THEN 0 WHEN 'lesson' THEN 1 ELSE 2 END,bm25(knowledge_fts)
                LIMIT 5
                """, (term,)).fetchall()
        return [dict(row) for row in rows]
