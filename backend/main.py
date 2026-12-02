import difflib
import hashlib
import io
import json
import math
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
import networkx as nx
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer

@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    category: str
    aliases: tuple[str, ...] = ()
    prereqs: tuple[str, ...] = ()
    implies: tuple[str, ...] = ()
    tags: str = ''
    hours: int = 20
    topics: tuple[str, ...] = field(default_factory=tuple)

def _s(id, name, category, aliases=(), prereqs=(), implies=(), tags='', hours=20, topics=()):
    return Skill(id, name, category, tuple(aliases), tuple(prereqs), tuple(implies), tags, hours, tuple(topics))
_SKILLS = [_s('html', 'HTML', 'Web Fundamentals', ['HTML5', 'hypertext markup language'], [], tags='markup language web page structure semantic elements', hours=15, topics=['Semantic tags', 'Forms and validation', 'Accessibility basics', 'SEO basics']), _s('css', 'CSS', 'Web Fundamentals', ['CSS3', 'cascading style sheets', 'SCSS', 'Sass'], ['html'], tags='styling language web layout design stylesheet', hours=25, topics=['Box model', 'Flexbox', 'Grid', 'Positioning', 'Animations']), _s('responsive_design', 'Responsive Design', 'Web Fundamentals', ['responsive web design', 'mobile-first', 'media queries', 'responsive layouts'], ['css'], tags='responsive layout mobile css media queries adaptive design', hours=10, topics=['Media queries', 'Mobile-first workflow', 'Fluid layouts', 'Responsive images']), _s('javascript', 'JavaScript', 'Programming Languages', ['JS', 'ES6', 'ES2015', 'ECMAScript', 'vanilla JS', 'vanilla JavaScript'], ['html'], tags='programming language web browser scripting frontend dynamic', hours=50, topics=['Variables and types', 'Functions and closures', 'DOM manipulation', 'Async/await and promises', 'ES6+ modules', 'Fetch API']), _s('typescript', 'TypeScript', 'Programming Languages', ['TS'], ['javascript'], ['javascript'], tags='typed superset javascript programming language static types', hours=25, topics=['Types and interfaces', 'Generics', 'Type narrowing', 'Typing React and Node code']), _s('react', 'React', 'Frontend Frameworks', ['=React', 'react.js', 'reactjs'], ['javascript'], ['javascript', 'html'], tags='frontend framework javascript ui components library single page application', hours=40, topics=['Components and props', 'State and hooks', 'Routing', 'Context and state management', 'Data fetching', 'Component testing']), _s('vue', 'Vue.js', 'Frontend Frameworks', ['Vue', 'vuejs', 'vue.js'], ['javascript'], ['javascript', 'html'], tags='frontend framework javascript ui components library single page application', hours=35, topics=['Reactivity', 'Components', 'Vue Router', 'Pinia/Vuex']), _s('angular', 'Angular', 'Frontend Frameworks', ['Angular', 'angularjs'], ['typescript'], ['typescript', 'javascript', 'html'], tags='frontend framework typescript ui components single page application', hours=45, topics=['Modules and components', 'Dependency injection', 'RxJS', 'Routing']), _s('nextjs', 'Next.js', 'Frontend Frameworks', ['next.js', 'nextjs'], ['react'], ['react', 'javascript'], tags='react framework server side rendering full stack routing', hours=25, topics=['File-based routing', 'SSR and SSG', 'API routes', 'Deployment']), _s('tailwind', 'Tailwind CSS', 'Frontend Frameworks', ['Tailwind', 'tailwindcss'], ['css'], ['css'], tags='utility first css framework styling design system', hours=10, topics=['Utility classes', 'Responsive variants', 'Theming']), _s('bootstrap', 'Bootstrap', 'Frontend Frameworks', ['Bootstrap'], ['css'], ['css', 'html'], tags='css framework styling components grid responsive', hours=8, topics=['Grid system', 'Components', 'Customization']), _s('nodejs', 'Node.js', 'Backend', ['=Node', 'node.js', 'nodejs'], ['javascript'], ['javascript'], tags='backend javascript runtime server side asynchronous', hours=30, topics=['Event loop', 'Modules and npm', 'File system and streams', 'Building a server']), _s('express', 'Express.js', 'Backend', ['=Express', 'express.js', 'expressjs'], ['nodejs'], ['nodejs', 'javascript'], tags='javascript web framework backend api node server routing middleware rest', hours=20, topics=['Routing', 'Middleware', 'Error handling', 'Connecting to a database']), _s('python', 'Python', 'Programming Languages', ['Python3', 'Python 3'], [], tags='programming language scripting data science backend general purpose', hours=50, topics=['Syntax and data types', 'Functions and modules', 'Object-oriented Python', 'File handling', 'Virtual environments']), _s('flask', 'Flask', 'Backend', ['Flask'], ['python'], ['python'], tags='python web framework backend api micro routing rest', hours=15, topics=['Routes and views', 'Templates', 'Blueprints', 'REST endpoints']), _s('fastapi', 'FastAPI', 'Backend', ['FastAPI'], ['python'], ['python'], tags='python web framework backend api async rest pydantic', hours=15, topics=['Path operations', 'Pydantic models', 'Dependency injection', 'Async endpoints']), _s('django', 'Django', 'Backend', ['Django'], ['python'], ['python'], tags='python web framework backend api full stack orm admin', hours=30, topics=['Models and ORM', 'Views and templates', 'Django REST framework', 'Auth']), _s('rest_api', 'REST APIs', 'Backend', ['=REST', 'RESTful', 'REST API', 'RESTful API', 'web services'], [], tags='api http web services backend endpoints json client server', hours=15, topics=['HTTP methods and status codes', 'Resource design', 'JSON', 'API documentation (OpenAPI)', 'Pagination and validation']), _s('graphql', 'GraphQL', 'Backend', ['GraphQL'], ['rest_api'], tags='api query language backend client server schema', hours=15, topics=['Schemas and types', 'Queries and mutations', 'Resolvers', 'Apollo']), _s('auth', 'Authentication & Security', 'Backend', ['authentication', 'authorization', 'JWT', 'OAuth', 'OAuth2', 'web security', 'bcrypt', 'session management'], ['rest_api'], tags='security login tokens passwords access control backend', hours=15, topics=['Password hashing', 'JWT and sessions', 'OAuth basics', 'OWASP top 10']), _s('sql', 'SQL', 'Databases', ['structured query language', 'T-SQL', 'PL/SQL', 'SQL queries'], [], tags='relational database query language tables joins data', hours=30, topics=['SELECT, WHERE, ORDER BY', 'Joins', 'GROUP BY and aggregates', 'Subqueries and CTEs', 'Window functions', 'Indexes']), _s('postgresql', 'PostgreSQL', 'Databases', ['postgres', 'Postgre SQL'], ['sql'], ['sql'], tags='relational database sql open source tables', hours=15, topics=['Schema design', 'Transactions', 'Indexes', 'JSONB']), _s('mysql', 'MySQL', 'Databases', ['MySQL', 'MariaDB'], ['sql'], ['sql'], tags='relational database sql open source tables', hours=15, topics=['Schema design', 'Joins', 'Stored procedures', 'Indexes']), _s('mongodb', 'MongoDB', 'Databases', ['mongo', 'mongo db', 'Mongoose'], [], tags='nosql database document json backend', hours=20, topics=['Documents and collections', 'CRUD', 'Aggregation pipeline', 'Schema design with Mongoose']), _s('git', 'Git', 'Tools & Practices', ['Git', 'GitHub', 'GitLab', 'version control'], [], tags='version control collaboration repository branches', hours=10, topics=['Commits and branches', 'Merging and rebasing', 'Pull requests', 'Resolving conflicts']), _s('docker', 'Docker', 'DevOps', ['Docker', 'containerization', 'docker compose', 'containers'], [], tags='containers deployment devops images environment', hours=15, topics=['Images and containers', 'Dockerfile', 'Docker Compose', 'Volumes and networks']), _s('cicd', 'CI/CD', 'DevOps', ['CI/CD', 'continuous integration', 'continuous deployment', 'GitHub Actions', 'Jenkins'], ['git'], tags='automation pipeline deployment devops testing build', hours=12, topics=['Build pipelines', 'Automated tests in CI', 'Deployment automation']), _s('testing', 'Software Testing', 'Tools & Practices', ['unit testing', 'integration testing', 'Jest', 'pytest', 'TDD', 'test-driven development', 'Mocha', 'Cypress'], [], tags='quality assurance tests automated bugs coverage', hours=15, topics=['Unit vs integration tests', 'Mocking', 'Test coverage', 'End-to-end tests']), _s('cloud', 'Cloud Platforms', 'DevOps', ['AWS', 'Azure', 'GCP', 'Google Cloud', 'Amazon Web Services', 'cloud computing', 'cloud platforms'], [], tags='cloud hosting deployment infrastructure services scalability', hours=25, topics=['Compute and storage basics', 'Managed databases', 'Deploying a web app', 'IAM basics']), _s('linux', 'Linux', 'Tools & Practices', ['Linux', 'bash', 'shell scripting', 'unix', 'command line'], [], tags='operating system terminal shell scripting servers', hours=12, topics=['File system and permissions', 'Shell commands', 'Bash scripting', 'Processes']), _s('oop', 'Object-Oriented Programming', 'Computer Science', ['OOP', 'object oriented', 'object-oriented design'], [], tags='programming paradigm classes objects inheritance design', hours=15, topics=['Classes and objects', 'Inheritance and polymorphism', 'SOLID principles', 'Design patterns']), _s('dsa', 'Data Structures & Algorithms', 'Computer Science', ['DSA', 'data structures', 'algorithms', 'LeetCode', 'problem solving'], [], tags='computer science algorithms complexity problem solving interview', hours=60, topics=['Arrays and hashing', 'Trees and graphs', 'Sorting and searching', 'Dynamic programming', 'Big-O analysis']), _s('system_design', 'System Design', 'Computer Science', ['system design', 'software architecture', 'scalable systems', 'microservices'], ['rest_api', 'sql'], tags='architecture scalability distributed systems design backend', hours=30, topics=['Load balancing and caching', 'Database scaling', 'Message queues', 'Trade-off analysis']), _s('agile', 'Agile & Scrum', 'Tools & Practices', ['agile', 'scrum', 'kanban', 'Jira', 'sprint planning'], [], tags='project management teamwork process iterations', hours=5, topics=['Scrum ceremonies', 'User stories', 'Sprint planning']), _s('excel', 'Excel', 'Data Analysis', ['=Excel', 'Microsoft Excel', 'MS Excel', 'spreadsheets', 'pivot tables', 'Google Sheets', 'VLOOKUP'], [], tags='spreadsheet data analysis formulas tables reporting', hours=20, topics=['Formulas and lookups', 'Pivot tables', 'Charts', 'Data validation']), _s('statistics', 'Statistics', 'Data Analysis', ['statistical analysis', 'hypothesis testing', 'probability', 'descriptive statistics', 'A/B testing', 'regression analysis'], [], tags='mathematics probability inference data analysis testing distributions', hours=40, topics=['Descriptive statistics', 'Probability distributions', 'Hypothesis testing', 'Regression', 'A/B testing']), _s('pandas', 'Pandas', 'Data Analysis', ['Pandas', 'dataframes'], ['python'], ['python'], tags='python library data analysis dataframes tables manipulation', hours=25, topics=['Series and DataFrames', 'Filtering and grouping', 'Merging and joining', 'Time series']), _s('numpy', 'NumPy', 'Data Analysis', ['NumPy'], ['python'], ['python'], tags='python library numerical arrays computing mathematics', hours=15, topics=['Arrays and broadcasting', 'Vectorization', 'Linear algebra routines']), _s('data_cleaning', 'Data Cleaning', 'Data Analysis', ['data wrangling', 'data preprocessing', 'data preparation', 'data cleansing', 'data cleaning'], ['pandas'], tags='data preparation missing values quality preprocessing', hours=12, topics=['Missing values', 'Outliers', 'Type conversion', 'Deduplication']), _s('eda', 'Exploratory Data Analysis', 'Data Analysis', ['EDA', 'exploratory data analysis', 'data exploration'], ['pandas', 'statistics'], tags='data analysis exploration patterns summary statistics visualization', hours=15, topics=['Summary statistics', 'Distributions and correlations', 'Finding patterns', 'Reporting findings']), _s('data_visualization', 'Data Visualization', 'Data Analysis', ['data visualisation', 'matplotlib', 'seaborn', 'plotly', 'data viz', 'charts and graphs'], ['python'], tags='charts graphs visual analytics plots dashboards communication', hours=20, topics=['Choosing the right chart', 'Matplotlib and Seaborn', 'Interactive charts (Plotly)', 'Design principles']), _s('tableau', 'Tableau', 'Data Analysis', ['Tableau'], ['data_visualization'], tags='business intelligence dashboard visualization tool reporting', hours=20, topics=['Connecting data', 'Calculated fields', 'Dashboards', 'Publishing']), _s('powerbi', 'Power BI', 'Data Analysis', ['Power BI', 'PowerBI', 'DAX'], ['data_visualization'], tags='business intelligence dashboard visualization tool reporting', hours=20, topics=['Data modeling', 'DAX basics', 'Reports and dashboards', 'Publishing']), _s('communication', 'Communication & Storytelling', 'Soft Skills', ['communication skills', 'stakeholder communication', 'data storytelling', 'presentation skills', 'technical writing'], [], tags='soft skills presenting stakeholders storytelling teamwork', hours=10, topics=['Structuring a narrative', 'Presenting insights', 'Writing clear reports']), _s('jupyter', 'Jupyter / Colab', 'Data Analysis', ['Jupyter', 'Jupyter Notebook', 'Google Colab', 'Colab', 'Jupyter notebooks'], ['python'], ['python'], tags='notebook python interactive data science environment', hours=4, topics=['Notebook workflow', 'Markdown cells', 'Sharing notebooks']), _s('math', 'Linear Algebra & Calculus', 'Foundations', ['linear algebra', 'calculus', 'mathematics for machine learning'], [], tags='mathematics matrices derivatives optimization foundations', hours=40, topics=['Vectors and matrices', 'Eigenvalues', 'Derivatives and gradients', 'Optimization']), _s('ml', 'Machine Learning', 'Machine Learning', ['ML', 'machine learning', 'supervised learning', 'unsupervised learning'], ['python', 'statistics', 'numpy'], tags='machine learning models training prediction data science algorithms', hours=80, topics=['Regression and classification', 'Decision trees and ensembles', 'Clustering', 'Bias-variance trade-off', 'Train/validation/test splits']), _s('sklearn', 'scikit-learn', 'Machine Learning', ['scikit-learn', 'sklearn', 'scikit learn'], ['python', 'numpy', 'pandas'], ['python', 'ml'], tags='python library machine learning models classical algorithms pipelines', hours=20, topics=['Estimators and pipelines', 'Model selection', 'Preprocessing', 'Metrics']), _s('feature_engineering', 'Feature Engineering', 'Machine Learning', ['feature engineering', 'feature selection'], ['pandas', 'ml'], tags='machine learning features preprocessing encoding data preparation', hours=12, topics=['Encoding categorical data', 'Scaling', 'Feature selection', 'Handling imbalance']), _s('model_evaluation', 'Model Evaluation', 'Machine Learning', ['model evaluation', 'cross-validation', 'hyperparameter tuning', 'precision and recall', 'F1-score', 'F1 score'], ['ml'], tags='machine learning metrics validation tuning accuracy', hours=10, topics=['Confusion matrix', 'Precision, recall, F1', 'Cross-validation', 'Hyperparameter search']), _s('deep_learning', 'Deep Learning', 'Machine Learning', ['deep learning', 'neural networks', 'neural network', 'CNN', 'RNN', 'LSTM'], ['ml'], tags='deep learning neural networks layers training gpu machine learning', hours=60, topics=['Neural network basics', 'Backpropagation', 'CNNs', 'RNNs/LSTMs', 'Regularization']), _s('pytorch', 'PyTorch', 'Machine Learning', ['PyTorch', 'torch'], ['python', 'ml'], ['python'], tags='deep learning framework python tensors neural networks library', hours=30, topics=['Tensors and autograd', 'Building models', 'Training loops', 'Datasets and dataloaders']), _s('tensorflow', 'TensorFlow', 'Machine Learning', ['TensorFlow', 'Keras'], ['python', 'ml'], ['python'], tags='deep learning framework python tensors neural networks library', hours=30, topics=['Keras API', 'Training and callbacks', 'Saving models', 'TF Data']), _s('nlp', 'Natural Language Processing', 'Machine Learning', ['NLP', 'natural language processing', 'text mining', 'named entity recognition', 'NER', 'spaCy', 'NLTK', 'text classification'], ['ml'], tags='text language processing tokenization entities machine learning', hours=40, topics=['Tokenization and lemmatization', 'TF-IDF', 'Named entity recognition', 'Word embeddings', 'Text classification']), _s('llm', 'Transformers & LLMs', 'Machine Learning', ['LLM', 'LLMs', 'large language models', 'Hugging Face', 'transformers', 'BERT', 'GPT', 'prompt engineering', 'RAG'], ['deep_learning', 'nlp'], tags='language models transformers attention generative text deep learning', hours=40, topics=['Attention and transformers', 'Fine-tuning', 'Prompting', 'Retrieval-augmented generation']), _s('computer_vision', 'Computer Vision', 'Machine Learning', ['computer vision', 'OpenCV', 'image processing', 'image classification', 'object detection'], ['deep_learning'], tags='images vision cnn detection deep learning', hours=40, topics=['Image preprocessing', 'CNN architectures', 'Object detection', 'Transfer learning']), _s('mlops', 'MLOps & Model Deployment', 'Machine Learning', ['MLOps', 'model deployment', 'model serving', 'MLflow'], ['ml', 'docker'], tags='deployment machine learning production serving monitoring devops', hours=25, topics=['Packaging models', 'Serving with an API', 'Experiment tracking', 'Monitoring'])]
SKILLS: dict[str, Skill] = {s.id: s for s in _SKILLS}

def _validate() -> None:
    for s in SKILLS.values():
        for ref in (*s.prereqs, *s.implies):
            if ref not in SKILLS:
                raise ValueError(f'{s.id} references unknown skill {ref!r}')
_validate()
DATA_FILE = Path(__file__).resolve().parent / 'data' / 'role_profiles.json'

@dataclass(frozen=True)
class Role:
    id: str
    name: str
    description: str
    weights: dict[str, float]
    source: str
_CURATED = {'full_stack_developer': Role('full_stack_developer', 'Full-Stack Developer', 'Builds both the user interface and the server/database side of web applications.', {'html': 0.9, 'css': 0.88, 'javascript': 0.95, 'react': 0.75, 'typescript': 0.55, 'nodejs': 0.65, 'express': 0.45, 'rest_api': 0.7, 'sql': 0.65, 'mongodb': 0.45, 'postgresql': 0.3, 'git': 0.8, 'docker': 0.35, 'cicd': 0.25, 'testing': 0.4, 'auth': 0.35, 'cloud': 0.3, 'responsive_design': 0.45, 'agile': 0.35, 'dsa': 0.25, 'system_design': 0.2, 'nextjs': 0.25, 'graphql': 0.15}, 'curated-estimate'), 'data_analyst': Role('data_analyst', 'Data Analyst', 'Turns raw data into insight using SQL, spreadsheets, Python and dashboards.', {'sql': 0.9, 'excel': 0.75, 'python': 0.7, 'pandas': 0.55, 'statistics': 0.55, 'data_visualization': 0.7, 'tableau': 0.45, 'powerbi': 0.45, 'data_cleaning': 0.5, 'eda': 0.4, 'communication': 0.45, 'numpy': 0.25, 'jupyter': 0.2, 'git': 0.15, 'ml': 0.15}, 'curated-estimate'), 'ml_engineer': Role('ml_engineer', 'AI / ML Engineer', 'Builds, evaluates and deploys machine-learning models.', {'python': 0.95, 'ml': 0.9, 'sklearn': 0.65, 'pandas': 0.65, 'numpy': 0.6, 'deep_learning': 0.65, 'pytorch': 0.55, 'tensorflow': 0.4, 'nlp': 0.35, 'statistics': 0.5, 'math': 0.4, 'sql': 0.45, 'git': 0.6, 'docker': 0.45, 'mlops': 0.4, 'cloud': 0.4, 'model_evaluation': 0.45, 'feature_engineering': 0.4, 'jupyter': 0.3, 'llm': 0.35, 'computer_vision': 0.25, 'linux': 0.25, 'testing': 0.2}, 'curated-estimate')}

def _load_dataset_roles() -> dict[str, Role]:
    if not DATA_FILE.exists():
        return {}
    raw = json.loads(DATA_FILE.read_text(encoding='utf-8'))
    roles = {}
    for rid, r in raw.items():
        roles[rid] = Role(rid, r['name'], r.get('description', ''), {k: float(v) for k, v in r['weights'].items()}, 'dataset')
    return roles

def load_roles() -> dict[str, Role]:
    roles = dict(_CURATED)
    roles.update(_load_dataset_roles())
    return roles
SEPARATOR = '[\\s.\\-/]?'

class Evidence:

    def __init__(self):
        self.count = 0
        self.matched = set()

    def add(self, text):
        self.count += 1
        self.matched.add(text.strip())

def make_pattern(alias):
    case_sensitive = alias.startswith('=') or len(alias) <= 3
    alias = alias.lstrip('=')
    words = [re.escape(w) for w in re.split('[\\s.\\-/]+', alias) if w]
    body = SEPARATOR.join(words)
    if len(alias) >= 4 and alias[-1].isalpha():
        body += 's?'
    if len(alias) <= 3:
        before = '(?<![A-Za-z0-9.])'
    else:
        before = '(?<![A-Za-z0-9])'
    after = '(?![A-Za-z0-9])'
    flags = 0 if case_sensitive else re.IGNORECASE
    return (re.compile(before + '(' + body + ')' + after, flags), alias)

def normalize(text):
    return re.sub('[\\s.\\-/_]+', '', text.lower())

def names_for(skill):
    case_sensitive_forms = {a[1:].lower() for a in skill.aliases if a.startswith('=')}
    names = list(skill.aliases)
    if skill.name.lower() not in case_sensitive_forms:
        names.insert(0, skill.name)
    return names

class SkillExtractor:

    def __init__(self, skills=None, use_spacy=True):
        self.skills = skills or SKILLS
        self.patterns = []
        self.term_index = {}
        for skill in self.skills.values():
            for name in names_for(skill):
                regex, clean = make_pattern(name)
                self.patterns.append((skill.id, regex))
                self.term_index.setdefault(normalize(clean), skill.id)
        self.nlp = None
        self.phrase_matcher = None
        if use_spacy:
            self.setup_spacy()

    def setup_spacy(self):
        try:
            import spacy
            from spacy.matcher import PhraseMatcher
            nlp = spacy.blank('en')
            nlp.add_pipe('lemmatizer', config={'mode': 'lookup'})
            nlp.initialize()
            matcher = PhraseMatcher(nlp.vocab, attr='LEMMA')
            phrases = {}
            for skill in self.skills.values():
                for name in names_for(skill):
                    clean = name.lstrip('=')
                    if ' ' in clean and re.fullmatch('[A-Za-z ]+', clean):
                        phrases[clean.lower()] = skill.id
            texts = list(phrases)
            for text, doc in zip(texts, nlp.pipe(texts)):
                matcher.add(phrases[text] + '::' + text, [doc])
            self.nlp = nlp
            self.phrase_matcher = matcher
        except Exception:
            self.nlp = None
            self.phrase_matcher = None

    @property
    def spacy_enabled(self):
        return self.nlp is not None

    def find_with_regex(self, text):
        matches = {}
        for skill_id, regex in self.patterns:
            for m in regex.finditer(text):
                matches.setdefault(skill_id, []).append((m.start(1), m.end(1), m.group(1)))
        found = {}
        for skill_id, spans in matches.items():
            spans.sort(key=lambda s: (s[0], -(s[1] - s[0])))
            last_end = -1
            for start, end, word in spans:
                if start >= last_end:
                    found.setdefault(skill_id, Evidence()).add(word)
                    last_end = end
        return found

    def add_spacy_matches(self, text, found):
        doc = self.nlp(text)
        for match_id, start, end in self.phrase_matcher(doc):
            skill_id = self.nlp.vocab.strings[match_id].split('::', 1)[0]
            if skill_id not in found:
                found.setdefault(skill_id, Evidence()).add(doc[start:end].text)

    def extract(self, text):
        text = re.sub('\\s+', ' ', text or '')
        found = self.find_with_regex(text)
        if self.phrase_matcher is not None and text:
            self.add_spacy_matches(text, found)
        return found

    def resolve_term(self, term):
        term = term.strip()
        if not term:
            return (None, 'none')
        key = normalize(term)
        if key in self.term_index:
            return (self.term_index[key], 'exact')
        found = self.extract(term)
        if found:
            best_id = max(found, key=lambda sid: found[sid].count)
            return (best_id, 'pattern')
        close = difflib.get_close_matches(key, list(self.term_index), n=1, cutoff=0.84)
        if close:
            return (self.term_index[close[0]], 'fuzzy')
        return (None, 'none')
DEFAULT_THRESHOLD = 0.27
CACHE_DIR = Path(__file__).resolve().parent / '.cache'

def skill_text(skill):
    aliases = ' '.join((a.lstrip('=') for a in skill.aliases))
    return f'{skill.name} {aliases} {skill.category} {skill.tags}'

class TfidfBackend:
    name = 'tfidf'

    def __init__(self, skills=None):
        self.skills = skills or SKILLS

    def similarity_matrix(self, ids):
        texts = [skill_text(self.skills[skill_id]) for skill_id in ids]
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words='english')
        vectors = vectorizer.fit_transform(texts)
        return (vectors @ vectors.T).toarray()

class EmbeddingBackend:
    name = 'embeddings'

    def __init__(self, skills=None, encode=None, model_name='sentence-transformers/all-MiniLM-L6-v2'):
        self.skills = skills or SKILLS
        self.model_name = model_name
        self.encode = encode

    def get_encoder(self):
        if self.encode is None:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(self.model_name)
            self.encode = lambda texts: model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return self.encode

    def similarity_matrix(self, ids):
        texts = [skill_text(self.skills[skill_id]) for skill_id in ids]
        key = hashlib.sha1(('|'.join(texts) + self.model_name).encode()).hexdigest()[:16]
        cache_file = CACHE_DIR / f'emb_{key}.npy'
        if cache_file.exists():
            vectors = np.load(cache_file)
        else:
            vectors = np.asarray(self.get_encoder()(texts), dtype=float)
            try:
                CACHE_DIR.mkdir(exist_ok=True)
                np.save(cache_file, vectors)
            except OSError:
                pass
        lengths = np.clip(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-09, None)
        vectors = vectors / lengths
        return vectors @ vectors.T

def default_backend():
    if os.environ.get('SKILLGAP_EMBEDDINGS') == '1':
        try:
            import sentence_transformers
            return EmbeddingBackend()
        except ImportError:
            pass
    return TfidfBackend()

class SkillMatcher:

    def __init__(self, backend=None, threshold=DEFAULT_THRESHOLD, skills=None):
        self.skills = skills or SKILLS
        self.backend = backend or default_backend()
        self.threshold = threshold
        self.ids = list(self.skills)
        self.position = {skill_id: i for i, skill_id in enumerate(self.ids)}
        self.table = self.backend.similarity_matrix(self.ids)

    def similarity(self, skill_a, skill_b):
        return float(self.table[self.position[skill_a], self.position[skill_b]])

    def best_related(self, required, owned):
        best = None
        for skill_id in owned:
            if skill_id == required:
                continue
            score = self.similarity(required, skill_id)
            if score >= self.threshold and (best is None or score > best[1]):
                best = (skill_id, score)
        return best

class GapItem:

    def __init__(self, skill_id, status, priority):
        self.skill_id = skill_id
        self.status = status
        self.priority = priority

def build_graph(skills=None):
    skills = skills or SKILLS
    graph = nx.DiGraph()
    for skill in skills.values():
        graph.add_node(skill.id)
        for prereq in skill.prereqs:
            graph.add_edge(prereq, skill.id)
    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError('Skill dependency graph contains a cycle')
    return graph
SKILL_GRAPH = build_graph()

def downstream_gap_counts(gap_ids):
    counts = {}
    for skill_id in gap_ids:
        dependents = nx.descendants(SKILL_GRAPH, skill_id)
        counts[skill_id] = len(dependents & gap_ids - {skill_id})
    return counts

def add_missing_prerequisites(gap_ids, owned, skills):
    needed = set(gap_ids)
    to_check = list(gap_ids)
    while to_check:
        skill_id = to_check.pop()
        for prereq in skills[skill_id].prereqs:
            if prereq not in owned and prereq not in needed:
                needed.add(prereq)
                to_check.append(prereq)
    return needed

def set_priorities(subgraph, gap_by_id):
    priority = {sid: gap.priority for sid, gap in gap_by_id.items() if sid in subgraph}
    backwards = list(reversed(list(nx.topological_sort(subgraph))))
    for skill_id in backwards:
        if skill_id not in priority:
            dependents = [priority[c] for c in subgraph.successors(skill_id)]
            priority[skill_id] = max(dependents, default=0.0) * 0.95
    for skill_id in backwards:
        for child in subgraph.successors(skill_id):
            priority[skill_id] = max(priority[skill_id], priority[child] * 1.001)
    return priority

def describe_step(skill, gap, subgraph):
    if gap is None:
        needed_by = [SKILLS[c].name for c in subgraph.successors(skill.id)]
        if needed_by:
            reason = 'Prerequisite for ' + ', '.join(needed_by[:3]) + '.'
        else:
            reason = 'Prerequisite skill.'
        return ('prerequisite', reason, skill.hours)
    if gap.status == 'partial':
        reason = 'You have related experience, so focus on what is specific to this skill.'
        return ('strengthen', reason, max(4, math.ceil(skill.hours * 0.5)))
    reason = 'Required for the target role and not found in your skills.'
    return ('missing', reason, skill.hours)

def build_roadmap(gaps, owned, hours_per_week=10.0, skills=None):
    skills = skills or SKILLS
    gap_by_id = {gap.skill_id: gap for gap in gaps}
    needed = add_missing_prerequisites(set(gap_by_id), owned, skills)
    subgraph = SKILL_GRAPH.subgraph(needed).copy()
    priority = set_priorities(subgraph, gap_by_id)
    order = list(nx.lexicographical_topological_sort(subgraph, key=lambda sid: (-round(priority[sid], 6), sid)))
    steps = []
    hours_so_far = 0.0
    for number, skill_id in enumerate(order, 1):
        skill = skills[skill_id]
        kind, reason, hours = describe_step(skill, gap_by_id.get(skill_id), subgraph)
        if hours_per_week > 0:
            start_week = math.floor(hours_so_far / hours_per_week) + 1
            hours_so_far += hours
            end_week = math.ceil(hours_so_far / hours_per_week)
        else:
            start_week = end_week = None
        steps.append({'order': number, 'skill_id': skill_id, 'name': skill.name, 'kind': kind, 'priority_score': round(priority[skill_id], 3), 'hours': hours, 'start_week': start_week, 'end_week': end_week, 'topics': list(skill.topics), 'prerequisites': [skills[p].name for p in skill.prereqs], 'reason': reason})
    total_hours = sum((step['hours'] for step in steps))
    return {'steps': steps, 'total_hours': total_hours, 'hours_per_week': hours_per_week, 'estimated_weeks': math.ceil(total_hours / hours_per_week) if hours_per_week > 0 else None, 'hours_note': 'Hour figures are rough heuristic estimates to reach working level, not measurements.'}
PARTIAL_CREDIT = 0.5
IMPLIED_CREDIT = 0.85
JD_BASE_WEIGHT = 0.55
JD_MENTION_BOOST = 0.15

class AnalysisError(ValueError):
    pass

def importance_label(weight):
    if weight >= 0.7:
        return 'critical'
    if weight >= 0.4:
        return 'important'
    return 'nice-to-have'

class UserSkills:

    def __init__(self, evidence, unrecognized, interpreted):
        self.evidence = evidence
        self.unrecognized = unrecognized
        self.interpreted = interpreted

class SkillGapAnalyzer:

    def __init__(self, extractor=None, matcher=None, roles=None):
        self.extractor = extractor or SkillExtractor()
        self.matcher = matcher or SkillMatcher()
        self.roles = roles or load_roles()

    def read_user_skills(self, resume_text='', skills=None):
        evidence = {}
        unrecognized = []
        interpreted = []
        if resume_text.strip():
            evidence.update(self.extractor.extract(resume_text))
        for term in skills or []:
            skill_id, how = self.extractor.resolve_term(term)
            if skill_id is None:
                if term.strip():
                    unrecognized.append(term.strip())
                continue
            evidence.setdefault(skill_id, Evidence()).add(term)
            if how == 'fuzzy':
                interpreted.append({'typed': term.strip(), 'as': SKILLS[skill_id].name})
        return UserSkills(evidence, unrecognized, interpreted)

    def required_skills(self, role_id, job_description):
        role = self.roles.get(role_id) if role_id else None
        if role_id and role is None:
            raise AnalysisError(f"Unknown role '{role_id}'.")
        if job_description and job_description.strip():
            found = self.extractor.extract(job_description)
            if not found:
                raise AnalysisError('No known skills were found in the job description. Try pasting the requirements section or choose a role instead.')
            weights = {}
            for skill_id, evidence in found.items():
                weight = min(1.0, JD_BASE_WEIGHT + JD_MENTION_BOOST * (evidence.count - 1))
                if role:
                    weight = max(weight, role.weights.get(skill_id, 0.0))
                weights[skill_id] = weight
            source = 'job description' + (f' + {role.source}' if role else ' (mention count)')
            info = {'mode': 'job_description', 'role': role.name if role else None, 'weights_source': source}
            return (weights, info)
        if role is None:
            raise AnalysisError('Choose a target role or paste a job description.')
        info = {'mode': 'role', 'role': role.name, 'weights_source': role.source}
        return (dict(role.weights), info)

    def judge_skill(self, skill_id, weight, user, implied, owned):
        skill = SKILLS[skill_id]
        row = {'id': skill_id, 'name': skill.name, 'category': skill.category, 'weight': round(weight, 2), 'importance': importance_label(weight), 'matched_via': None, 'evidence': None}
        if skill_id in user.evidence:
            evidence = user.evidence[skill_id]
            row.update(status='strong', credit=1.0, evidence={'type': 'explicit', 'mentions': evidence.count, 'found_as': sorted(evidence.matched)[:5]})
        elif skill_id in implied:
            row.update(status='strong', credit=IMPLIED_CREDIT, evidence={'type': 'implied', 'by': implied[skill_id]})
        else:
            related = self.matcher.best_related(skill_id, owned)
            if related:
                other_id, similarity = related
                row.update(status='partial', credit=PARTIAL_CREDIT, matched_via={'skill': SKILLS[other_id].name, 'similarity': round(similarity, 2)})
            else:
                row.update(status='missing', credit=0.0)
        return row

    def find_implied_skills(self, explicit):
        implied = {}
        for skill_id in explicit:
            for other_id in SKILLS[skill_id].implies:
                if other_id not in explicit:
                    implied.setdefault(other_id, SKILLS[skill_id].name)
        return implied

    def add_priorities(self, rows):
        gap_ids = {row['id'] for row in rows if row['status'] != 'strong'}
        unlocks = downstream_gap_counts(gap_ids)
        for row in rows:
            if row['status'] == 'strong':
                row['priority_score'] = 0.0
            else:
                still_missing = 1.0 - row['credit']
                bonus = 1 + 0.15 * unlocks[row['id']]
                row['priority_score'] = round(row['weight'] * still_missing * bonus, 3)

    def analyze(self, resume_text='', skills=None, role_id=None, job_description=None, hours_per_week=10.0):
        user = self.read_user_skills(resume_text, skills)
        if not user.evidence and (not user.unrecognized):
            raise AnalysisError('Provide a resume or at least one skill.')
        required, target = self.required_skills(role_id, job_description)
        explicit = set(user.evidence)
        implied = self.find_implied_skills(explicit)
        owned = explicit | set(implied)
        rows = [self.judge_skill(sid, weight, user, implied, owned) for sid, weight in required.items()]
        total_weight = sum((row['weight'] for row in rows)) or 1.0
        earned = sum((row['weight'] * row['credit'] for row in rows))
        match_percentage = round(100 * earned / total_weight, 1)
        self.add_priorities(rows)
        status_order = {'missing': 0, 'partial': 1, 'strong': 2}
        rows.sort(key=lambda r: (status_order[r['status']], -r['priority_score'], r['name']))
        gaps = [GapItem(r['id'], r['status'], r['priority_score']) for r in rows if r['status'] != 'strong']
        roadmap = build_roadmap(gaps, owned, hours_per_week)
        counts = {status: sum((1 for r in rows if r['status'] == status)) for status in ('strong', 'partial', 'missing')}
        counts['required'] = len(rows)
        extra_skills = sorted((SKILLS[sid].name for sid in owned if sid not in required))
        return {'target': target, 'match_percentage': match_percentage, 'counts': counts, 'skills': rows, 'extra_skills': extra_skills, 'unrecognized': user.unrecognized, 'interpreted': user.interpreted, 'roadmap': roadmap, 'summary': self.make_summary(target, match_percentage, rows), 'engine': {'similarity': self.matcher.backend.name, 'spacy': self.extractor.spacy_enabled, 'similarity_threshold': self.matcher.threshold}}

    @staticmethod
    def make_summary(target, match_percentage, rows):
        who = target['role'] or 'the pasted job description'
        text = f'You match about {match_percentage:g}% of the weighted requirements for {who}.'
        gaps = [row for row in rows if row['status'] != 'strong']
        if not gaps:
            return text + ' No gaps found.'
        top_three = ', '.join((row['name'] for row in gaps[:3]))
        return text + f' Highest-priority gaps: {top_three}.'
MAX_BYTES = 5 * 1024 * 1024

class ResumeReadError(ValueError):
    pass

def read_resume(filename, data):
    if len(data) > MAX_BYTES:
        raise ResumeReadError('File is larger than 5 MB.')
    name = (filename or '').lower()
    if name.endswith('.pdf') or data[:5] == b'%PDF-':
        return read_pdf(data)
    if name.endswith(('.txt', '.md')) or not name:
        return data.decode('utf-8', errors='ignore')
    raise ResumeReadError('Unsupported file type. Upload a PDF or .txt file, or paste your resume text.')

def read_pdf(data):
    import pdfplumber
    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            pages = [page.extract_text() or '' for page in pdf.pages]
        text = '\n'.join(pages)
    except Exception as error:
        raise ResumeReadError('Could not read this PDF. It may be corrupted or password-protected.') from error
    if not text.strip():
        raise ResumeReadError('No text found in the PDF. It may be a scanned image; paste the text or type your skills instead.')
    return text
app = FastAPI(title='AI Skill Gap Analyzer', version='1.0.0')
analyzer = None

def get_analyzer():
    global analyzer
    if analyzer is None:
        analyzer = SkillGapAnalyzer()
    return analyzer

class AnalyzeRequest(BaseModel):
    resume_text: str = Field('', max_length=60000)
    skills: list[str] = Field(default_factory=list, max_length=200)
    role: str | None = None
    job_description: str | None = Field(None, max_length=60000)
    hours_per_week: float = Field(10, gt=0, le=80)

def run_analysis(**inputs):
    try:
        return get_analyzer().analyze(**inputs)
    except AnalysisError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error

@app.get('/api/health')
def health():
    return {'status': 'ok'}

@app.get('/api/roles')
def list_roles():
    return [{'id': role.id, 'name': role.name, 'description': role.description, 'skill_count': len(role.weights), 'weights_source': role.source} for role in get_analyzer().roles.values()]

@app.get('/api/skills')
def list_skills():
    skills = [{'id': s.id, 'name': s.name, 'category': s.category} for s in SKILLS.values()]
    return sorted(skills, key=lambda s: s['name'].lower())

@app.post('/api/analyze')
def analyze(request: AnalyzeRequest):
    return run_analysis(resume_text=request.resume_text, skills=request.skills, role_id=request.role, job_description=request.job_description, hours_per_week=request.hours_per_week)

@app.post('/api/analyze/resume')
async def analyze_resume(file: UploadFile=File(...), role: str | None=Form(None), job_description: str | None=Form(None), skills: str=Form(''), hours_per_week: float=Form(10)):
    if not 0 < hours_per_week <= 80:
        raise HTTPException(status_code=422, detail='hours_per_week must be between 1 and 80.')
    data = await file.read()
    try:
        text = read_resume(file.filename or '', data)
    except ResumeReadError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    extra_skills = [s.strip() for s in skills.split(',') if s.strip()]
    return run_analysis(resume_text=text, skills=extra_skills, role_id=role or None, job_description=job_description or None, hours_per_week=hours_per_week)
FRONTEND_FOLDER = Path(__file__).resolve().parent.parent / 'frontend'
if FRONTEND_FOLDER.exists():
    app.mount('/', StaticFiles(directory=FRONTEND_FOLDER, html=True), name='frontend')
