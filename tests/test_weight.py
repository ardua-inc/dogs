"""
Tests for weight history.
"""
import importlib.util
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.exc import OperationalError

from dogs_app import _create_tables, db
from dogs_app.models import Dog, WeightEntry
from dogs_app.utils.weight import MAX_WEIGHT, convert_weight, parse_weight_form

VALID = {'date': '2024-03-01', 'weight': '62.5', 'unit': 'lbs', 'notes': 'At the vet'}


@pytest.fixture
def dog_id(sample_dog):
    """ID of the sample dog."""
    return Dog.query.first().id


@pytest.fixture
def add_entry(dog_id):
    """Factory that stores a weight entry and returns its ID."""
    def add(day, weight, unit='lbs', notes=None):
        entry = WeightEntry(dog_id=dog_id, date=date.fromisoformat(day),
                            weight=weight, unit=unit, notes=notes)
        db.session.add(entry)
        db.session.commit()
        return entry.id
    return add


def chart_points(html):
    """Extract the data passed to the chart."""
    return json.loads(re.search(r"'weight-chart'\), (\[.*?\]),", html).group(1))


class TestConvertWeight:
    """Tests for unit conversion."""

    @pytest.mark.parametrize('value, from_unit, to_unit, expected', [
        (10, 'kg', 'lbs', 22.0462),
        (22.0462, 'lbs', 'kg', 10),
        (62.5, 'lbs', 'lbs', 62.5),
        (28.3, 'kg', 'kg', 28.3),
    ])
    def test_convert(self, value, from_unit, to_unit, expected):
        assert convert_weight(value, from_unit, to_unit) == pytest.approx(expected)


class TestParseWeightForm:
    """Tests for form validation."""

    def test_valid(self):
        assert parse_weight_form(VALID) == {
            'date': date(2024, 3, 1), 'weight': 62.5, 'unit': 'lbs', 'notes': 'At the vet'}

    def test_blank_notes_become_none(self):
        assert parse_weight_form({**VALID, 'notes': '   '})['notes'] is None

    def test_today_and_maximum_allowed(self):
        fields = parse_weight_form(
            {**VALID, 'date': date.today().isoformat(), 'weight': str(MAX_WEIGHT)})
        assert fields['weight'] == MAX_WEIGHT

    @pytest.mark.parametrize('field, value, message', [
        ('date', '', 'valid date'),
        ('date', '03/01/2024', 'valid date'),
        ('date', '2024-02-30', 'valid date'),
        ('date', (date.today() + timedelta(days=1)).isoformat(), 'future'),
        ('weight', '', 'number'),
        ('weight', 'heavy', 'number'),
        ('weight', '0', 'more than 0'),
        ('weight', '-5', 'more than 0'),
        ('weight', 'nan', 'more than 0'),
        ('weight', 'inf', 'more than 0'),
        ('weight', str(MAX_WEIGHT + 1), 'at most'),
        ('unit', 'stone', 'lbs or kg'),
        ('unit', '', 'lbs or kg'),
    ])
    def test_invalid(self, field, value, message):
        with pytest.raises(ValueError, match=message):
            parse_weight_form({**VALID, field: value})

    def test_missing_fields(self):
        with pytest.raises(ValueError):
            parse_weight_form({})


class TestWeightRoutes:
    """Tests for adding, editing and deleting entries."""

    def test_add(self, logged_in_admin, dog_id):
        response = logged_in_admin.post(f'/add_weight/{dog_id}', data=VALID)
        assert response.location.endswith(f'/edit_dog/{dog_id}#weight')
        entry = WeightEntry.query.one()
        assert (entry.dog_id, entry.date, entry.weight, entry.unit, entry.notes) == (
            dog_id, date(2024, 3, 1), 62.5, 'lbs', 'At the vet')

    def test_add_invalid_saves_nothing(self, logged_in_admin, dog_id):
        response = logged_in_admin.post(f'/add_weight/{dog_id}', data={**VALID, 'weight': '-1'},
                                        follow_redirects=True)
        assert b'Weight must be more than 0' in response.data
        assert WeightEntry.query.count() == 0

    def test_add_remembers_unit(self, logged_in_admin, dog_id):
        logged_in_admin.post(f'/add_weight/{dog_id}', data={**VALID, 'unit': 'kg'})
        html = logged_in_admin.get(f'/edit_dog/{dog_id}').data.decode()
        assert '<option value="kg" selected>' in html

    def test_add_to_missing_dog(self, logged_in_admin):
        assert logged_in_admin.post('/add_weight/999', data=VALID).status_code == 404

    def test_edit(self, logged_in_admin, dog_id, add_entry):
        entry_id = add_entry('2024-01-01', 60, notes='Old')
        url = f'/edit_weight/{dog_id}/{entry_id}'
        assert b'value="60.0"' in logged_in_admin.get(url).data
        logged_in_admin.post(url, data={
            'date': '2024-01-02', 'weight': '27.5', 'unit': 'kg', 'notes': ''})
        entry = db.session.get(WeightEntry, entry_id)
        assert (entry.date, entry.weight, entry.unit, entry.notes) == (
            date(2024, 1, 2), 27.5, 'kg', None)

    def test_edit_invalid_changes_nothing(self, logged_in_admin, dog_id, add_entry):
        entry_id = add_entry('2024-01-01', 60)
        response = logged_in_admin.post(f'/edit_weight/{dog_id}/{entry_id}',
                                        data={**VALID, 'date': ''}, follow_redirects=True)
        assert b'valid date' in response.data
        assert db.session.get(WeightEntry, entry_id).weight == 60

    def test_delete(self, logged_in_admin, dog_id, add_entry):
        keep, remove = add_entry('2024-01-01', 60), add_entry('2024-02-01', 61)
        logged_in_admin.post(f'/delete_weight/{dog_id}/{remove}')
        assert [entry.id for entry in WeightEntry.query] == [keep]

    def test_delete_requires_post(self, logged_in_admin, dog_id, add_entry):
        entry_id = add_entry('2024-01-01', 60)
        assert logged_in_admin.get(f'/delete_weight/{dog_id}/{entry_id}').status_code == 405
        assert WeightEntry.query.count() == 1

    def test_entry_must_belong_to_dog(self, logged_in_admin, dog_id, add_entry):
        entry_id = add_entry('2024-01-01', 60)
        other = Dog(name='Rex')
        db.session.add(other)
        db.session.commit()
        for action in ('edit', 'delete'):
            response = logged_in_admin.post(f'/{action}_weight/{other.id}/{entry_id}', data=VALID)
            assert response.status_code == 404
        assert db.session.get(WeightEntry, entry_id).weight == 60

    def test_viewer_cannot_change_weights(self, logged_in_viewer, dog_id, add_entry):
        entry_id = add_entry('2024-01-01', 60)
        for url in (f'/add_weight/{dog_id}', f'/edit_weight/{dog_id}/{entry_id}',
                    f'/delete_weight/{dog_id}/{entry_id}'):
            assert logged_in_viewer.post(url, data=VALID).status_code == 403
        assert WeightEntry.query.one().weight == 60

    def test_login_required(self, client, dog_id):
        response = client.post(f'/add_weight/{dog_id}', data=VALID)
        assert '/login' in response.location
        assert WeightEntry.query.count() == 0

    def test_deleting_dog_deletes_weights(self, logged_in_admin, dog_id, add_entry):
        add_entry('2024-01-01', 60)
        logged_in_admin.post(f'/delete_dog/{dog_id}')
        assert WeightEntry.query.count() == 0


class TestWeightDisplay:
    """Tests for the weight card on the dog's page."""

    def test_no_entries(self, logged_in_viewer, dog_id):
        html = logged_in_viewer.get(f'/dog/{dog_id}').data.decode()
        assert 'No weight entries.' in html
        assert 'weight_chart.js' not in html

    def test_single_entry_has_no_chart_or_change(self, logged_in_viewer, dog_id, add_entry):
        add_entry('2024-01-01', 60)
        html = logged_in_viewer.get(f'/dog/{dog_id}').data.decode()
        assert '60.0 lbs' in html
        assert 'Add another entry to see the chart.' in html
        assert 'weight_chart.js' not in html
        assert 'since' not in html

    def test_mixed_units_sorted_by_date(self, logged_in_viewer, dog_id, add_entry):
        add_entry('2024-03-01', 30, 'kg')
        add_entry('2024-01-01', 60)
        html = logged_in_viewer.get(f'/dog/{dog_id}').data.decode()
        assert '<strong>66.1 lbs</strong>' in html
        assert '+6.1 lbs since 2024-01-01' in html
        assert chart_points(html) == [{'date': '2024-01-01', 'value': 60.0},
                                      {'date': '2024-03-01', 'value': 66.1}]

    def test_same_day_entries_use_latest_logged(self, logged_in_viewer, dog_id, add_entry):
        add_entry('2024-01-01', 60)
        add_entry('2024-01-01', 59)
        html = logged_in_viewer.get(f'/dog/{dog_id}').data.decode()
        assert '<strong>59.0 lbs</strong>' in html
        assert '-1.0 lbs' in html

    def test_unit_switch_is_remembered(self, logged_in_viewer, dog_id, add_entry):
        add_entry('2024-01-01', 22.0462)
        for url in (f'/dog/{dog_id}?unit=kg', f'/dog/{dog_id}', f'/dog/{dog_id}?unit=bogus'):
            assert '<strong>10.0 kg</strong>' in logged_in_viewer.get(url).data.decode()

    def test_viewer_page_has_no_edit_actions(self, logged_in_viewer, dog_id, add_entry):
        add_entry('2024-01-01', 60)
        assert b'/delete_weight/' not in logged_in_viewer.get(f'/dog/{dog_id}').data

    def test_edit_page_has_actions(self, logged_in_admin, dog_id, add_entry):
        entry_id = add_entry('2024-01-01', 60)
        html = logged_in_admin.get(f'/edit_dog/{dog_id}').data.decode()
        assert f'/edit_weight/{dog_id}/{entry_id}' in html
        assert f'/delete_weight/{dog_id}/{entry_id}' in html

    def test_notes_are_escaped(self, logged_in_viewer, dog_id, add_entry):
        add_entry('2024-01-01', 60, notes='<script>alert(1)</script>')
        assert b'<script>alert(1)' not in logged_in_viewer.get(f'/dog/{dog_id}').data


class TestSchema:
    """Tests for creating the table."""

    def test_create_tables_retries_when_another_worker_wins(self, app, monkeypatch):
        calls = []

        def create_all():
            calls.append(1)
            if len(calls) == 1:
                raise OperationalError('CREATE TABLE', {}, Exception('already exists'))

        monkeypatch.setattr(db, 'create_all', create_all)
        _create_tables()
        assert len(calls) == 2

    def test_create_tables_raises_persistent_errors(self, app, monkeypatch):
        def create_all():
            raise OperationalError('CREATE TABLE', {}, Exception('disk full'))

        monkeypatch.setattr(db, 'create_all', create_all)
        with pytest.raises(OperationalError):
            _create_tables()

    def test_migration_matches_model_and_can_rerun(self):
        path = next((Path(__file__).parent.parent / 'migrations/versions')
                    .glob('*_add_weight_entries_table.py'))
        spec = importlib.util.spec_from_file_location('weight_migration', path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        with sa.create_engine('sqlite://').begin() as connection:
            with Operations.context(MigrationContext.configure(connection)):
                migration.upgrade()
                migration.upgrade()  # Table already there, as after create_all()
                columns = {column['name']: column['nullable']
                           for column in sa.inspect(connection).get_columns('weight_entries')}
                assert columns == {column.name: column.nullable
                                   for column in WeightEntry.__table__.columns}
                migration.downgrade()
                assert not sa.inspect(connection).has_table('weight_entries')
