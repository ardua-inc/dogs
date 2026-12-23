"""
Weight units, conversion and form parsing.
"""
import math
from datetime import date, datetime

WEIGHT_UNITS = ['lbs', 'kg']
LBS_PER_KG = 2.20462
MAX_WEIGHT = 500  # Either unit; heavier than any dog, so it only catches typos


def convert_weight(value, from_unit, to_unit):
    """Convert a weight between lbs and kg."""
    if from_unit == to_unit:
        return value
    return value * LBS_PER_KG if from_unit == 'kg' else value / LBS_PER_KG


def parse_weight_form(form):
    """Validate a submitted weight form.

    Returns the WeightEntry fields as a dict; raises ValueError with a message
    for the user if anything is invalid.
    """
    try:
        entry_date = datetime.strptime(form.get('date', ''), '%Y-%m-%d').date()
    except ValueError:
        raise ValueError('A valid date is required') from None
    if entry_date > date.today():
        raise ValueError('Date cannot be in the future')

    try:
        weight = float(form.get('weight', ''))
    except ValueError:
        raise ValueError('Weight must be a number') from None
    if not math.isfinite(weight) or not 0 < weight <= MAX_WEIGHT:
        raise ValueError(f'Weight must be more than 0 and at most {MAX_WEIGHT}')

    unit = form.get('unit')
    if unit not in WEIGHT_UNITS:
        raise ValueError('Unit must be lbs or kg')

    return {
        'date': entry_date,
        'weight': weight,
        'unit': unit,
        'notes': form.get('notes', '').strip() or None,
    }
