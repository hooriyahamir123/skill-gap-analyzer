# AI Skill Gap Analyzer

Compares your skills (resume or typed list) with a target job role or job description, shows what is strong / partial / missing, and builds a learning roadmap in the right order.

## Files (only these!)

```
skill-gap-analyzer/
├── start.bat                 double-click to run (Windows)
├── backend/
│   ├── main.py               the WHOLE backend (Python) - 8 sections, read top to bottom
│   ├── test_main.py          automatic checks (53 tests)
│   └── requirements.txt      list of Python packages to install
└── frontend/
    ├── index.html            the web page (loads React)
    ├── App.jsx               the WHOLE website (React) - read top to bottom
    └── styles.css            the cute design
```

No npm, no node_modules, no build step.

## Run

1. Install packages (one time):  `cd backend` then `python -m pip install -r requirements.txt`
2. Start:  `python -m uvicorn main:app`   (or just double-click `start.bat`)
3. Open  http://127.0.0.1:8000

The website needs internet for React and the pixel fonts (loaded from a CDN).

Run the checks:  `cd backend` then `python -m pytest`

## How it maps to the proposal (all inside `backend/main.py`)

| Proposal module | Section | What it does |
|---|---|---|
| Resume / JD parsing (NLP, NER) | 3. EXTRACTOR | Regex matching over the skills list (handles `React.js`/`ReactJS`/`react js`, ambiguous words like `React`, `Excel`, `REST`) plus a spaCy pipeline (tokenizer + lemmatizer + PhraseMatcher). Typed skills use fuzzy matching for typos. |
| Semantic matching | 4. MATCHER | TF-IDF cosine similarity finds related skills (Vue ~ React) for partial credit. Optional sentence-transformer embeddings. |
| Gap scoring | 6. ANALYZER | Weighted match %: strong 1.0, implied 0.85, partial 0.5, missing 0. |
| Recommendation | 5. ROADMAP | NetworkX prerequisite graph + topological sort; missing prerequisites are added automatically. |
| API + UI | 8. SERVER, `App.jsx` | FastAPI + React. |

## Website features

analyze, roadmap (tick steps, export .md), planner (study days, goal-date check, weekly timetable, focus timer), notes (4 paper styles), progress (history chart), 4 colour themes. Progress/notes/theme are saved only in your browser (localStorage).

## Honest limitations

- **Role weights are curated estimates** (written by hand in section 2 of `main.py`), not computed from real job postings.
- Study-hour estimates are rough guesses.
- The sentence-embedding option (`SKILLGAP_EMBEDDINGS=1`) is tested only with a fake encoder.
- Similarity threshold (0.27) was tuned on a small hand-labelled list; extraction F1 test uses 5 labelled samples, the proposal plans ~30. Add more to `test_main.py`.
- ~55 skills and 3 roles only; others show as "unrecognized". Extend section 1 of `main.py`.
- Scanned (image-only) PDFs are not supported.
