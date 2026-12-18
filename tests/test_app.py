import os
import re
import pytest
from sqlalchemy import select
from werkzeug.security import generate_password_hash
from app import create_app
from models import db, User, Entry, Schedule, Faculty, Subject, Course
from seed import seed_data


@pytest.fixture
def app():
    # TEST_DATABASE_URL must point to a dedicated, disposable CI database.
    app = create_app({'TESTING': True, 'SECRET_KEY': 'test-only-secret',
                      'SQLALCHEMY_DATABASE_URI': os.getenv('TEST_DATABASE_URL', 'sqlite://')})
    with app.app_context():
        db.create_all()
        db.session.add(User(username='admin', password_hash=generate_password_hash('test-password-123')))
        db.session.flush()
        seed_data(db.session.scalar(select(User.id)))
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def token(client, url='/login'):
    response = client.get(url)
    return re.search(r'name="csrf_token" value="([^"]+)"', response.text).group(1)


def login(client):
    return client.post('/login', data={'csrf_token':token(client), 'username':'admin', 'password':'test-password-123'})


def test_authentication_and_csrf(app):
    client = app.test_client()
    assert client.get('/').status_code == 302
    assert client.post('/generate').status_code == 400
    csrf = token(client)
    bad = client.post('/login', data={'csrf_token':csrf,'username':'admin','password':'wrong'})
    assert 'Incorrect username' in bad.text
    assert login(client).status_code == 302
    assert client.get('/').status_code == 200
    assert client.get('/').headers['X-Frame-Options'] == 'DENY'


def test_all_pages_generation_filters_and_exports(app):
    client = app.test_client(); login(client)
    for path in ('/', '/timetable', '/manage/faculty','/manage/sections','/manage/rooms','/manage/subjects','/manage/allocations','/manage/availability'):
        assert client.get(path).status_code == 200, path
    response = client.post('/generate', data={'csrf_token':token(client,'/')}, follow_redirects=True)
    assert response.status_code == 200
    assert 'Timetable generated: 38 sessions' in response.text
    with app.app_context():
        assert db.session.query(Entry).count() == 38
        assert sum(e.duration for e in db.session.scalars(select(Entry))) == 46
    for view in ('section','faculty','room'):
        assert client.get('/timetable?view='+view).status_code == 200
        csv = client.get('/export.csv?view='+view)
        assert csv.status_code == 200 and 'attachment' in csv.headers['Content-Disposition']
        assert 'Subject code' in csv.text
    assert client.get('/timetable?view=invalid').status_code == 400
    assert client.get('/timetable?id=99999').status_code == 404


def test_edit_invalidates_timetable_and_duplicate_rolls_back(app):
    client = app.test_client(); login(client)
    csrf = token(client,'/')
    client.post('/generate',data={'csrf_token':csrf})
    duplicate = client.post('/manage/faculty',data={'csrf_token':csrf,'name':'Dr. Ananya Rao','max_daily':'4','max_weekly':'20'})
    assert 'already exists' in duplicate.text
    with app.app_context():
        assert db.session.query(Entry).count() == 38
    result = client.post('/manage/faculty',data={'csrf_token':csrf,'id':'1','name':'Updated Teacher','max_daily':'4','max_weekly':'20'})
    assert result.status_code == 302
    with app.app_context():
        assert db.session.get(Faculty,1).name == 'Updated Teacher'
        assert db.session.query(Entry).count() == 0
        assert db.session.query(Schedule).count() == 0


def test_validation_and_referenced_delete(app):
    client=app.test_client(); login(client); csrf=token(client,'/')
    invalid=client.post('/manage/sections',data={'csrf_token':csrf,'class_name':'CSE','year':'1','name':'Bad','size':'0'})
    assert 'between 1 and 1000' in invalid.text
    bad_fk=client.post('/manage/allocations',data={'csrf_token':csrf,'subject_id':'999','section_id':'1','faculty_id':'1','sessions':'3'})
    assert 'Choose a valid subject' in bad_fk.text
    deletion=client.post('/manage/faculty/1/delete',data={'csrf_token':csrf},follow_redirects=True)
    assert 'Remove the related teaching allocations first' in deletion.text
    with app.app_context():
        assert db.session.get(Faculty,1)


def test_failed_generation_preserves_existing_schedule(app):
    client=app.test_client(); login(client); csrf=token(client,'/')
    client.post('/generate',data={'csrf_token':csrf})
    # Simulate invalid external data to exercise failure atomicity.
    with app.app_context():
        db.session.get(Faculty,1).max_weekly=1
        db.session.commit()
    response=client.post('/generate',data={'csrf_token':csrf},follow_redirects=True)
    assert 'workload' in response.text
    with app.app_context():
        assert db.session.query(Entry).count()==38


def test_csv_formula_injection_and_html_escaping(app):
    client=app.test_client(); login(client); csrf=token(client,'/')
    with app.app_context():
        subject=db.session.get(Subject,1)
        subject.name='=HYPERLINK("bad")'
        db.session.get(Faculty,1).name='<script>alert(1)</script>'
        db.session.commit()
    client.post('/generate',data={'csrf_token':csrf})
    assert "'=HYPERLINK" in client.get('/export.csv').text
    page=client.get('/timetable').text
    assert '<script>alert(1)</script>' not in page
    assert '&lt;script&gt;' in page


def test_delete_allocation_and_logout(app):
    client=app.test_client(); login(client); csrf=token(client,'/')
    client.post('/generate',data={'csrf_token':csrf})
    assert client.post('/manage/allocations/1/delete',data={'csrf_token':csrf}).status_code==302
    with app.app_context():
        assert db.session.get(Course,1) is None
        assert db.session.query(Entry).count()==0
    client.post('/logout',data={'csrf_token':csrf})
    assert client.get('/timetable').status_code==302


def test_new_workspace_is_empty_and_sections_require_year(app):
    client=app.test_client(); login(client); csrf=token(client,'/')
    response=client.post('/manage/sections',data={'csrf_token':csrf,'class_name':'ECE','year':'2','name':'A','size':'45'})
    assert response.status_code==302
    assert 'ECE' in client.get('/manage/sections').text
    invalid=client.post('/manage/sections',data={'csrf_token':csrf,'class_name':'ECE','year':'99','name':'B','size':'45'})
    assert 'Choose a valid year' in invalid.text
    assert app.test_cli_runner().invoke(args=['seed-demo']).exit_code != 0


def test_private_workspaces(app):
    first, second = app.test_client(), app.test_client()
    login(first)
    first.post('/generate', data={'csrf_token': token(first, '/')})
    original = first.get('/export.csv').data
    assert b'CS301' in original
    credentials = dict(username='another-user', password='another-password')
    page = second.post('/register', data=dict(credentials, csrf_token=token(second, '/register')),
                       follow_redirects=True)
    assert 'Your workspace is empty' in page.text
    csrf = token(second, '/')
    assert 'Ananya' not in second.get('/manage/faculty').text
    assert second.get('/manage/faculty?edit=1').status_code == 404
    assert second.get('/export.csv?id=1').status_code == 404
    assert b'CS301' not in second.get('/export.csv').data
    fields = dict(name='Dr. Ananya Rao', max_daily=4, max_weekly=22, csrf_token=csrf)
    assert second.post('/manage/faculty', data=dict(fields, id=1)).status_code == 404
    assert second.post('/manage/faculty/1/delete', data={'csrf_token':csrf}).status_code == 404
    assert second.post('/manage/faculty', data=fields).status_code == 302
    assert first.get('/export.csv').data == original
    second.post('/logout', data={'csrf_token':csrf})
    third = app.test_client()
    third.post('/login', data=dict(credentials, csrf_token=token(third)))
    assert 'Ananya' in third.get('/manage/faculty').text
    assert 'Vikram' not in third.get('/manage/faculty').text
    assert 'Not generated yet' in third.get('/').text
