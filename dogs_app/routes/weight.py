"""
Weight history routes.
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort, session
from flask_login import login_required, current_user
from dogs_app.models import Dog, WeightEntry
from dogs_app.utils.weight import MAX_WEIGHT, WEIGHT_UNITS, convert_weight, parse_weight_form
from dogs_app import db

weight_bp = Blueprint('weight', __name__)


def remember_unit(unit):
    """Keep the user's preferred display unit across visits."""
    session.permanent = True
    session['weight_unit'] = unit


def get_weight_history(dog):
    """Build a dog's weight history in the user's display unit, newest first.

    A valid ?unit= in the URL switches the preferred unit.
    """
    if request.args.get('unit') in WEIGHT_UNITS:
        remember_unit(request.args['unit'])
    unit = session.get('weight_unit', WEIGHT_UNITS[0])

    entries = dog.weight_entries.order_by(WeightEntry.date.desc(), WeightEntry.id.desc()).all()
    rows = [{'entry': entry, 'value': convert_weight(entry.weight, entry.unit, unit)}
            for entry in entries]

    return {
        'unit': unit,
        'units': WEIGHT_UNITS,
        'max': MAX_WEIGHT,
        'rows': rows,
        'change': rows[0]['value'] - rows[1]['value'] if len(rows) >= 2 else None,
        'points': [{'date': row['entry'].date.isoformat(), 'value': round(row['value'], 1)}
                   for row in reversed(rows)],
    }


def edit_page(dog_id):
    """Redirect to the weight section of the dog's edit page."""
    return redirect(url_for('dogs.edit_dog', dog_id=dog_id, _anchor='weight'))


@weight_bp.route('/add_weight/<int:dog_id>', methods=['POST'])
@login_required
def add_weight(dog_id):
    """Log a weight."""
    if current_user.role not in ['admin', 'doctor']:
        abort(403)

    dog = db.get_or_404(Dog, dog_id)

    try:
        fields = parse_weight_form(request.form)
    except ValueError as error:
        flash(str(error))
        return edit_page(dog_id)

    db.session.add(WeightEntry(dog_id=dog.id, **fields))
    db.session.commit()
    remember_unit(fields['unit'])

    flash('Weight logged')
    return edit_page(dog_id)


@weight_bp.route('/edit_weight/<int:dog_id>/<int:entry_id>', methods=['GET', 'POST'])
@login_required
def edit_weight(dog_id, entry_id):
    """Edit a weight entry."""
    if current_user.role not in ['admin', 'doctor']:
        abort(403)

    entry = WeightEntry.query.filter_by(id=entry_id, dog_id=dog_id).first_or_404()

    if request.method == 'POST':
        try:
            fields = parse_weight_form(request.form)
        except ValueError as error:
            flash(str(error))
            return redirect(url_for('weight.edit_weight', dog_id=dog_id, entry_id=entry_id))

        for name, value in fields.items():
            setattr(entry, name, value)
        db.session.commit()
        flash('Weight entry updated')
        return edit_page(dog_id)

    return render_template('edit_weight.html',
                           entry=entry,
                           units=WEIGHT_UNITS,
                           max_weight=MAX_WEIGHT)


@weight_bp.route('/delete_weight/<int:dog_id>/<int:entry_id>', methods=['POST'])
@login_required
def delete_weight(dog_id, entry_id):
    """Delete a weight entry."""
    if current_user.role not in ['admin', 'doctor']:
        abort(403)

    entry = WeightEntry.query.filter_by(id=entry_id, dog_id=dog_id).first_or_404()
    db.session.delete(entry)
    db.session.commit()

    flash('Weight entry deleted')
    return edit_page(dog_id)
