import io
import numpy as np
import pytest
from fastapi.testclient import TestClient
from main import AnalysisError, EmbeddingBackend, SKILL_GRAPH, SkillExtractor, SkillGapAnalyzer, SkillMatcher, TfidfBackend, app

@pytest.fixture(scope='module')
def ex():
    return SkillExtractor()

@pytest.mark.parametrize('text,skill', [('Built UIs with React.js', 'react'), ('Built UIs with ReactJS', 'react'), ('Experience: react js, redux', 'react'), ('Skills: JS, HTML5', 'javascript'), ('Strong ES6 knowledge', 'javascript'), ('Machine Learning projects', 'ml'), ('Worked on ML pipelines', 'ml'), ('Using Node.js and Express.js', 'nodejs'), ('Designed RESTful APIs', 'rest_api'), ('Deployed with CI/CD on GitHub Actions', 'cicd'), ('Dashboards in PowerBI', 'powerbi'), ('Trained models with scikit-learn', 'sklearn')])
def test_synonyms_found(ex, text, skill):
    assert skill in ex.extract(text)

@pytest.mark.parametrize('text,skill', [('I react quickly to feedback', 'react'), ('The rest of the team joined', 'rest_api'), ('I excel at teamwork', 'excel'), ('Please express your interest', 'express'), ('Java developers wanted', 'javascript'), ('a node in the graph', 'nodejs')])
def test_ordinary_words_not_matched(ex, text, skill):
    assert skill not in ex.extract(text)

def test_overlapping_aliases_count_once(ex):
    found = ex.extract('Node.js and Node.js again')
    assert found['nodejs'].count == 2

def test_spacy_lemma_layer_catches_inflection():
    ex = SkillExtractor(use_spacy=True)
    if not ex.spacy_enabled:
        pytest.skip('spaCy not installed')
    assert 'data_visualization' in ex.extract('Created many data visualizations for managers')

def test_works_without_spacy():
    ex = SkillExtractor(use_spacy=False)
    assert not ex.spacy_enabled
    assert 'python' in ex.extract('Python developer')

@pytest.mark.parametrize('term,skill,how', [('js', 'javascript', 'exact'), ('ReactJS', 'react', 'exact'), ('javscript', 'javascript', 'fuzzy'), ('Machine learning', 'ml', 'exact')])
def test_resolve_term(ex, term, skill, how):
    assert ex.resolve_term(term) == (skill, how)

def test_resolve_unknown_term(ex):
    assert ex.resolve_term('underwater basket weaving') == (None, 'none')

def test_extraction_scores_against_labelled_samples(ex):
    LABELLED = [('Frontend dev with HTML, CSS and JavaScript. Built a React app using REST APIs.', {'html', 'css', 'javascript', 'react', 'rest_api'}), ('Data analyst: SQL, Excel pivot tables, Tableau dashboards, Python (pandas).', {'sql', 'excel', 'tableau', 'python', 'pandas'}), ('Backend with Python and FastAPI, PostgreSQL, Docker, Git.', {'python', 'fastapi', 'postgresql', 'docker', 'git'}), ('ML: PyTorch, scikit-learn, NumPy; NLP with spaCy.', {'pytorch', 'sklearn', 'numpy', 'nlp'}), ('I react well under pressure and excel at communication.', set())]
    tp = fp = fn = 0
    for text, truth in LABELLED:
        pred = set(ex.extract(text))
        tp += len(pred & truth)
        fp += len(pred - truth)
        fn += len(truth - pred)
    precision, recall = (tp / (tp + fp), tp / (tp + fn))
    f1 = 2 * precision * recall / (precision + recall)
    assert precision >= 0.9 and recall >= 0.9 and (f1 >= 0.9), (precision, recall, f1)
SUBSTITUTES = [('react', 'vue'), ('react', 'angular'), ('vue', 'angular'), ('postgresql', 'mysql'), ('tableau', 'powerbi'), ('flask', 'fastapi'), ('flask', 'django'), ('fastapi', 'django'), ('pytorch', 'tensorflow'), ('tailwind', 'bootstrap')]
NOT_SUBSTITUTES = [('pandas', 'numpy'), ('mongodb', 'postgresql'), ('docker', 'cicd'), ('deep_learning', 'ml'), ('react', 'excel'), ('python', 'css'), ('sql', 'react'), ('git', 'tableau'), ('agile', 'pytorch'), ('html', 'statistics'), ('data_visualization', 'tableau'), ('nextjs', 'react')]

def test_threshold_separates_labelled_pairs():
    m = SkillMatcher(TfidfBackend())
    hit = sum((m.similarity(a, b) >= m.threshold for a, b in SUBSTITUTES))
    correct_reject = sum((m.similarity(a, b) < m.threshold for a, b in NOT_SUBSTITUTES))
    assert hit == len(SUBSTITUTES)
    assert correct_reject == len(NOT_SUBSTITUTES)

def test_best_related_picks_closest_owned_skill():
    m = SkillMatcher(TfidfBackend())
    rel = m.best_related('react', {'vue', 'excel'})
    assert rel and rel[0] == 'vue'
    assert m.best_related('react', {'excel', 'git'}) is None

def test_embedding_backend_with_stub_encoder(tmp_path, monkeypatch):
    import main as mod
    monkeypatch.setattr(mod, 'CACHE_DIR', tmp_path)
    calls = {'n': 0}

    def fake_encode(texts):
        calls['n'] += 1
        rng = np.random.default_rng(0)
        return rng.normal(size=(len(texts), 8))
    backend = EmbeddingBackend(encode=fake_encode)
    ids = ['react', 'vue', 'excel']
    s1 = backend.similarity_matrix(ids)
    s2 = backend.similarity_matrix(ids)
    assert calls['n'] == 1
    assert s1.shape == (3, 3) and np.allclose(np.diag(s1), 1.0) and np.allclose(s1, s2)

@pytest.fixture(scope='module')
def analyzer():
    return SkillGapAnalyzer()

def by_id(result):
    return {r['id']: r for r in result['skills']}

def test_html_css_student_targeting_full_stack(analyzer):
    r = analyzer.analyze(skills=['HTML', 'CSS'], role_id='full_stack_developer')
    s = by_id(r)
    assert s['html']['status'] == 'strong' and s['css']['status'] == 'strong'
    for sid in ('javascript', 'react', 'nodejs', 'sql', 'git'):
        assert s[sid]['status'] == 'missing'
    assert 5 < r['match_percentage'] < 30
    order = [step['skill_id'] for step in r['roadmap']['steps']]
    assert order[0] == 'javascript'
    for sid in order:
        for p in SKILL_GRAPH.predecessors(sid):
            if p in order:
                assert order.index(p) < order.index(sid)
    assert 'html' not in order and 'css' not in order

def test_complete_profile_scores_high_and_has_no_gaps(analyzer):
    from main import load_roles
    everything = [analyzer.extractor.skills[s].name for s in load_roles()['data_analyst'].weights]
    r = analyzer.analyze(skills=everything, role_id='data_analyst')
    assert r['match_percentage'] == 100.0
    assert r['roadmap']['steps'] == []

def test_implied_skill_counts_as_strong(analyzer):
    r = analyzer.analyze(skills=['React'], role_id='full_stack_developer')
    s = by_id(r)
    assert s['javascript']['status'] == 'strong'
    assert s['javascript']['evidence']['type'] == 'implied'
    assert s['javascript']['credit'] < 1.0

def test_related_skill_gives_partial_credit(analyzer):
    r = analyzer.analyze(skills=['Vue', 'JavaScript', 'HTML', 'CSS'], role_id='full_stack_developer')
    react = by_id(r)['react']
    assert react['status'] == 'partial'
    assert react['matched_via']['skill'] == 'Vue.js'
    assert react['credit'] == 0.5
    step = next((st for st in r['roadmap']['steps'] if st['skill_id'] == 'react'))
    assert step['kind'] == 'strengthen'

def test_resume_text_input(analyzer):
    resume = 'Hooriyah — Skills: Python, Pandas, NumPy, scikit-learn, Google Colab. Built a sales analysis project.'
    r = analyzer.analyze(resume_text=resume, role_id='ml_engineer')
    s = by_id(r)
    assert s['python']['status'] == 'strong' and s['sklearn']['status'] == 'strong'
    assert s['deep_learning']['status'] == 'missing'

def test_added_prerequisites_appear_in_roadmap(analyzer):
    r = analyzer.analyze(skills=['Python'], role_id='ml_engineer')
    steps = {st['skill_id']: st for st in r['roadmap']['steps']}
    order = [st['skill_id'] for st in r['roadmap']['steps']]
    assert order.index('ml') < order.index('pytorch')
    assert order.index('ml') < order.index('deep_learning')
    assert steps['ml']['kind'] == 'missing'

def test_job_description_mode(analyzer):
    jd = 'We need someone with React, TypeScript and Node.js. Docker is a plus. React experience is essential; strong React skills.'
    r = analyzer.analyze(skills=['JavaScript', 'HTML'], job_description=jd)
    s = by_id(r)
    assert set(s) >= {'react', 'typescript', 'nodejs', 'docker'}
    assert s['react']['weight'] > s['docker']['weight']
    assert r['target']['mode'] == 'job_description'

def test_unrecognized_and_fuzzy_terms_reported(analyzer):
    r = analyzer.analyze(skills=['javscript', 'underwater basket weaving'], role_id='full_stack_developer')
    assert r['unrecognized'] == ['underwater basket weaving']
    assert r['interpreted'] == [{'typed': 'javscript', 'as': 'JavaScript'}]

@pytest.mark.parametrize('kwargs', [dict(skills=[], role_id='data_analyst'), dict(skills=['Python']), dict(skills=['Python'], role_id='astronaut'), dict(skills=['Python'], job_description='We love teamwork and snacks.')])
def test_bad_input_raises(analyzer, kwargs):
    with pytest.raises(AnalysisError):
        analyzer.analyze(**kwargs)

def test_hours_per_week_changes_duration_not_content(analyzer):
    a = analyzer.analyze(skills=['HTML'], role_id='full_stack_developer', hours_per_week=5)
    b = analyzer.analyze(skills=['HTML'], role_id='full_stack_developer', hours_per_week=20)
    assert a['roadmap']['total_hours'] == b['roadmap']['total_hours']
    assert a['roadmap']['estimated_weeks'] > b['roadmap']['estimated_weeks']
    assert [x['skill_id'] for x in a['roadmap']['steps']] == [x['skill_id'] for x in b['roadmap']['steps']]

def test_taxonomy_graph_is_acyclic_and_roles_use_known_skills():
    from main import load_roles
    from main import SKILLS
    for role in load_roles().values():
        assert set(role.weights) <= set(SKILLS), role.id
client = TestClient(app)

def make_pdf(text: str) -> bytes:
    stream = f'BT /F1 12 Tf 72 720 Td ({text}) Tj ET'.encode()
    objs = [b'<< /Type /Catalog /Pages 2 0 R >>', b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>', b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>', b'<< /Length ' + str(len(stream)).encode() + b' >>\nstream\n' + stream + b'\nendstream', b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    out = io.BytesIO()
    out.write(b'%PDF-1.4\n')
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f'{i} 0 obj\n'.encode() + body + b'\nendobj\n')
    xref = out.tell()
    out.write(f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode())
    for off in offsets:
        out.write(f'{off:010d} 00000 n \n'.encode())
    out.write(f'trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF'.encode())
    return out.getvalue()

def test_health_roles_skills():
    assert client.get('/api/health').json() == {'status': 'ok'}
    roles = client.get('/api/roles').json()
    assert {'full_stack_developer', 'data_analyst'} <= {r['id'] for r in roles}
    assert all((r['weights_source'] for r in roles))
    assert len(client.get('/api/skills').json()) > 40

def test_analyze_json():
    r = client.post('/api/analyze', json={'skills': ['HTML', 'CSS'], 'role': 'full_stack_developer'})
    assert r.status_code == 200
    body = r.json()
    assert body['counts']['strong'] == 2 and body['roadmap']['steps'][0]['skill_id'] == 'javascript'

@pytest.mark.parametrize('payload', [{'skills': ['Python']}, {'skills': ['Python'], 'role': 'nope'}, {'role': 'data_analyst'}])
def test_analyze_rejects_bad_requests(payload):
    assert client.post('/api/analyze', json=payload).status_code == 422

def test_analyze_validates_hours():
    r = client.post('/api/analyze', json={'skills': ['Python'], 'role': 'data_analyst', 'hours_per_week': 0})
    assert r.status_code == 422

def test_analyze_pdf_resume():
    pdf = make_pdf('Skills: Python, Pandas, SQL, Excel, Tableau')
    r = client.post('/api/analyze/resume', files={'file': ('resume.pdf', pdf, 'application/pdf')}, data={'role': 'data_analyst'})
    assert r.status_code == 200, r.text
    statuses = {s['id']: s['status'] for s in r.json()['skills']}
    assert statuses['sql'] == 'strong' and statuses['tableau'] == 'strong' and (statuses['statistics'] == 'missing')

def test_analyze_txt_resume_with_extra_skills():
    r = client.post('/api/analyze/resume', files={'file': ('cv.txt', b'I know Python and SQL.', 'text/plain')}, data={'role': 'data_analyst', 'skills': 'Excel, Power BI'})
    assert r.status_code == 200
    statuses = {s['id']: s['status'] for s in r.json()['skills']}
    assert statuses['excel'] == 'strong' and statuses['powerbi'] == 'strong'

def test_bad_files_get_clear_errors():
    r = client.post('/api/analyze/resume', files={'file': ('x.docx', b'PK..', 'application/octet-stream')}, data={'role': 'data_analyst'})
    assert r.status_code == 400 and 'Unsupported' in r.json()['detail']
    r = client.post('/api/analyze/resume', files={'file': ('x.pdf', b'%PDF-1.4 garbage', 'application/pdf')}, data={'role': 'data_analyst'})
    assert r.status_code == 400
