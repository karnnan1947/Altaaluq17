# -*- coding: utf-8 -*-
import logging
from datetime import datetime

from odoo import fields
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# Text formats seen for dates typed by hand; anything else stops the install.
_LICENCE_DATE_FORMATS = ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%d.%m.%Y',
                         '%d-%b-%Y', '%d %b %Y', '%d-%B-%Y', '%d %B %Y')


def _parse_text_date(text):
    text = (text or '').strip()
    for fmt in _LICENCE_DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def pre_init_hook(env):
    """Turn hr_employee.driving_license_expiry from text into a real date column.

    Without this, Odoo would move the old text column aside (as ..._moved0) and start an
    empty date column. Here the column is converted in place and every filled-in value
    is kept. If a value cannot be read as a date, the install stops and lists it, so
    nothing is lost silently: fix those employees, then install again.
    """
    cr = env.cr
    cr.execute("""
        SELECT data_type FROM information_schema.columns
         WHERE table_name = 'hr_employee' AND column_name = 'driving_license_expiry'
    """)
    row = cr.fetchone()
    if not row or row[0] == 'date':
        return

    cr.execute("""
        SELECT id, driving_license_expiry FROM hr_employee
         WHERE COALESCE(TRIM(driving_license_expiry), '') <> ''
    """)
    parsed, unreadable = {}, []
    for emp_id, text in cr.fetchall():
        value = _parse_text_date(text)
        if value:
            parsed[emp_id] = value
        else:
            unreadable.append((emp_id, text))

    if unreadable:
        listing = ', '.join('employee %s: "%s"' % (i, t) for i, t in unreadable[:20])
        raise UserError(
            "Driving License Expiry cannot be converted to a date for %d employee(s): %s. "
            "Correct these values (for example 31-12-2027) and install the module again."
            % (len(unreadable), listing))

    cr.execute("""
        ALTER TABLE hr_employee
        ALTER COLUMN driving_license_expiry TYPE date USING NULL
    """)
    for emp_id, value in parsed.items():
        cr.execute("UPDATE hr_employee SET driving_license_expiry = %s WHERE id = %s",
                   (value, emp_id))
    _logger.info("driving_license_expiry converted to date, %d value(s) kept", len(parsed))


def post_init_hook(env):
    # Licence days were stored while the expiry was text: work them out again.
    employees = env['hr.employee'].with_context(active_test=False).search(
        [('driving_license_expiry', '!=', False)])
    if employees:
        employees._compute_license_days()

    # Units already vacant today: start "Vacant since" from the last move-out or
    # contract end, as agreed ("use the last contract end date"). Turnover status is
    # left empty: only the team knows whether each unit is still in turnover or ready.
    today = fields.Date.context_today(env['real.estate.subproperty'])
    vacant = env['real.estate.subproperty'].with_context(active_test=False).search(
        [('is_occupied', '=', 'vacant'), ('vacant_since', '=', False)])
    for unit in vacant:
        start = unit._last_vacating_date(today)
        if start:
            unit.vacant_since = start

    # First monthly occupancy record, so the trend starts on the install day.
    env['nn.occupancy.snapshot']._cron_take_snapshot()
