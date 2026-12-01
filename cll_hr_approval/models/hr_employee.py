# Part of Odoo. See LICENSE file for full copyright and licensing details.

from collections import defaultdict
from datetime import date, datetime, time, timedelta, UTC
from odoo import api, fields, models, _


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def _get_consumed_leaves(self, work_entry_types, target_date=False, ignore_future=False, precomputed_allocations={},
                             same_year_only=False):
        """Compute, per allocation, the time off taken and the balance of the employees.

        The requests to approve or approved (``'confirm'``, ``'validate1'``, ``'validate'``) of
        the given types are deducted from the validated allocations covering them, in this
        order: allocations with an end date (the earliest first), accrual allocations, then the
        others. Requests starting after ``target_date`` while an accrual allocation runs are not
        deducted but rechecked against the future accrual. The amounts are in the
        ``unit_of_measure`` of each type. Requests listed in the context key
        ``ignored_leave_ids`` are ignored.

        :param work_entry_types: ``hr.work.entry.type`` records to consider
        :param datetime.date target_date: date of the balance, today by default; the accrual
            allocations include what they will have accrued by then
        :param bool ignore_future: only consider requests starting by ``target_date`` and no
            future accrual
        :param dict precomputed_allocations: ``{allocation: allocation_data}`` already computed
            for ``target_date`` (see ``hr.leave.allocation._process_accrual_plans()``), used as
            is
        :param bool same_year_only: only consider requests starting in the year of
            ``target_date``
        :return: ``(consumed, to_recheck)``:

            - ``consumed[employee][work_entry_type][allocation]`` is a dict with the keys
              ``<unit>_max_leaves``, ``<unit>_accrual_bonus`` (accrual granted by
              ``target_date``), ``<unit>_leaves_taken`` and ``<unit>_remaining_leaves`` (approved
              requests only), ``<unit>_virtual_leaves_taken`` and
              ``<unit>_virtual_remaining_leaves`` (all requests), where ``<unit>`` is ``days`` or
              ``hours`` after the type's unit, plus ``<other unit>_taken`` and
              ``<other unit>_remaining`` in the other unit. Types without allocation use the key
              ``False`` instead of an allocation.
            - ``to_recheck[employee][work_entry_type]`` is a dict with ``excess_days``
              (``{date: {'amount', 'is_virtual', 'leave_id'}}``, the time not covered by any
              allocation), ``to_recheck_leaves`` (the future requests not deducted) and
              ``exceeding_duration`` (negative or zero, what the future accrual will miss to cover
              them).
        :rtype: tuple
        """
        employees = self or self._get_contextual_employee()
        leaves_domain = [
            ('work_entry_type_id', 'in', work_entry_types.ids),
            ('employee_id', 'in', employees.ids),
            ('state', 'in', ['confirm', 'validate1', 'validate', 'submit']),
        ]
        if self.env.context.get('ignored_leave_ids'):
            leaves_domain.append(('id', 'not in', self.env.context.get('ignored_leave_ids')))

        if not target_date:
            target_date = fields.Date.today()
        if ignore_future:
            leaves_domain.append(('date_from', '<=', target_date))
        if same_year_only:
            leaves_domain.append(('date_from', '>=', datetime.combine(date(target_date.year, 1, 1), time.min)))
            leaves_domain.append(('date_from', '<=', datetime.combine(date(target_date.year, 12, 31), time.max)))
        leaves = self.env['hr.leave'].search(leaves_domain)
        leaves_per_employee_type = defaultdict(lambda: defaultdict(lambda: self.env['hr.leave']))
        for leave in leaves:
            leaves_per_employee_type[leave.employee_id][leave.work_entry_type_id] |= leave

        allocations = self.env['hr.leave.allocation'].with_context(active_test=False).search([
            ('employee_id', 'in', employees.ids),
            ('work_entry_type_id', 'in', work_entry_types.ids),
            ('state', '=', 'validate'),
        ])
        allocations_per_employee_type = defaultdict(lambda: defaultdict(lambda: self.env['hr.leave.allocation']))
        for allocation in allocations:
            allocations_per_employee_type[allocation.employee_id][allocation.work_entry_type_id] |= allocation

        # _get_consumed_leaves returns a tuple of two dictionnaries.
        # 1) The first is a dictionary to map the number of days/hours of leaves taken per allocation
        # The structure is the following:
        # - KEYS:
        # allocation_leaves_consumed
        #  |--employee_id
        #      |--work_entry_type_id
        #          |--allocation
        #              |--{days,hours}_virtual_leaves_taken
        #              |--{days,hours}_leaves_taken
        #              |--{days,hours}_virtual_remaining_leaves
        #              |--{days,hours}_remaining_leaves
        #              |--{days,hours}_max_leaves
        #              |--{days,hours}_accrual_bonus
        # - VALUES:
        # Integer representing the number of (virtual) remaining leaves, (virtual) leaves taken or max leaves
        # for each allocation.
        # leaves_taken and remaining_leaves only take into account validated leaves, while the "virtual" equivalent are
        # also based on leaves in "confirm" or "validate1" state.
        # Accrual bonus gives the amount of additional leaves that will have been granted at the given
        # target_date in comparison to today.
        # These 6 keys are always prefixed with the unit they're expressed in. The leave type's own
        # request unit (the "primary" one) gets the full set above; the complementary unit is always
        # also tracked in the same pass, but only exposed as its `_taken`/`_remaining` pair (e.g. a
        # day-based type's hours_taken/hours_remaining) - see l10n_be_hr_payroll's negative-hours warning.
        # 2) The second is a dictionary mapping the remaining days per employee and per leave type that are either
        # not taken into account by the allocations, mainly because accruals don't take future leaves into account.
        # This is used to warn the user if the leaves they takes bring them above their available limit.
        # - KEYS:
        # allocation_leaves_consumed
        #  |--employee_id
        #      |--work_entry_type_id
        #          |--to_recheck_leaves
        #          |--excess_days
        #          |--exceeding_duration
        # - VALUES:
        # "to_recheck_leaves" stores every leave that is not yet taken into account by the "allocation_leaves_consumed" dictionary.
        # "excess_days" represents the excess amount that somehow isn't taken into account by the first dictionary.
        # "exceeding_duration" sum up the to_recheck_leaves duration and compares it to the maximum allocated for that time period.
        allocations_leaves_consumed = defaultdict(
            lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: 0))))

        to_recheck_leaves_per_work_entry_type = defaultdict(lambda:
                                                            defaultdict(lambda: {
                                                                'excess_days': defaultdict(lambda: {
                                                                    'amount': 0,
                                                                    'is_virtual': True,
                                                                }),
                                                                'exceeding_duration': 0,
                                                                'to_recheck_leaves': self.env['hr.leave']
                                                            })
                                                            )
        for allocation in allocations:
            allocation_data = allocations_leaves_consumed[allocation.employee_id][allocation.work_entry_type_id][
                allocation]
            future_leaves = 0
            if precomputed_alloc := precomputed_allocations.get(allocation):
                max_leaves = allocation._convert_from_type_request_unit(
                    precomputed_alloc['allocated_duration'], allocation.work_entry_type_id.unit_of_measure,
                    precomputed_alloc)
            else:
                if allocation.accrual_plan_id and not ignore_future:
                    future_leaves = allocation._get_additionnal_future_leaves_on(target_date, precomputed_allocations)
                max_leaves = (allocation.number_of_hours
                              if allocation.work_entry_type_id.unit_of_measure == 'hour'
                              else allocation.number_of_days) + future_leaves
            allocation_data.update({
                'max_leaves': max_leaves,
                'accrual_bonus': future_leaves,
                'virtual_remaining_leaves': max_leaves,
                'remaining_leaves': max_leaves,
                'leaves_taken': 0,
                'virtual_leaves_taken': 0,
            })

        for employee in employees:
            for work_entry_type in work_entry_types:
                if not work_entry_type.requires_allocation:
                    # Ensure that time types that do not require allocation are
                    # still stored in the consumed allocation leaves.
                    # False is the special key used for this type of leave
                    allocations_leaves_consumed[employee][
                        work_entry_type
                    ][False].update(
                        {
                            "max_leaves": 0,
                            "accrual_bonus": 0,
                            "virtual_remaining_leaves": 0,
                            "remaining_leaves": 0,
                            "leaves_taken": 0,
                            "virtual_leaves_taken": 0,
                        }
                    )

                if work_entry_type.unit_of_measure == 'day':
                    primary_amount_field, primary_unit = 'number_of_days', 'days'
                    secondary_amount_field, secondary_unit = 'number_of_hours', 'hours'
                else:
                    primary_amount_field, primary_unit = 'number_of_hours', 'hours'
                    secondary_amount_field, secondary_unit = 'number_of_days', 'days'

                # Always also track the complementary unit in the same pass (e.g. hours
                # alongside a day-based type's own days), so any caller can read it without
                # needing its own extra query - see l10n_be_hr_payroll's negative-hours warning.
                # It never blocks: unlike the primary counter, its leftover just goes negative
                # on the last allocation touched instead of raising an excess.
                secondary_data = defaultdict(lambda: {
                    'virtual_remaining_leaves': 0, 'remaining_leaves': 0, 'leaves_taken': 0, 'virtual_leaves_taken': 0,
                })
                for allocation in allocations_per_employee_type[employee][work_entry_type]:
                    secondary_max = allocation[secondary_amount_field]
                    secondary_data[allocation].update(
                        {'virtual_remaining_leaves': secondary_max, 'remaining_leaves': secondary_max})

                # primary is the blocking one: unfit leftover is real excess, recorded into its
                # own to_recheck['excess_days']. secondary never blocks: its leftover is applied
                # to the last allocation touched instead, let it go negative.
                primary = {
                    'amount_field': primary_amount_field, 'unit': primary_unit,
                    'data': allocations_leaves_consumed[employee][work_entry_type],
                    'to_recheck': to_recheck_leaves_per_work_entry_type[employee][work_entry_type],
                }
                secondary = {
                    'amount_field': secondary_amount_field, 'unit': secondary_unit,
                    'data': secondary_data,
                    'to_recheck': {
                        'to_recheck_leaves': self.env['hr.leave'],
                        'excess_days': defaultdict(lambda: {'amount': 0, 'is_virtual': True}),
                        'exceeding_duration': 0,
                    },
                }

                def _consume_from_allocation(counter, remaining, allocation, duration_info, partial, leave):
                    """Take as much of `remaining` as `allocation` can still give `counter`, and
                    return what's left of it."""
                    if not remaining:
                        return remaining
                    duration = duration_info[counter['unit']] if partial else leave[counter['amount_field']]
                    max_allowed_duration = min(duration, counter['data'][allocation]['virtual_remaining_leaves'])
                    if not max_allowed_duration:
                        return remaining
                    allocated_time = min(max_allowed_duration, remaining)
                    counter['data'][allocation]['virtual_leaves_taken'] += allocated_time
                    counter['data'][allocation]['virtual_remaining_leaves'] -= allocated_time
                    if leave.state == 'validate':
                        counter['data'][allocation]['leaves_taken'] += allocated_time
                        counter['data'][allocation]['remaining_leaves'] -= allocated_time
                    return remaining - allocated_time

                allocations_with_date_to = allocations_per_employee_type[employee][work_entry_type].filtered('date_to')
                allocations_without_date_to = allocations_per_employee_type[employee][
                                                  work_entry_type] - allocations_with_date_to
                # Defines the order in which allocation will be used to take the leaves in priority
                sorted_leave_allocations = (
                        allocations_with_date_to.sorted(key='date_to') +
                        allocations_without_date_to.filtered('accrual_plan_id') +
                        allocations_without_date_to.filtered(lambda alloc: not alloc.accrual_plan_id))

                for leave in leaves_per_employee_type[employee][work_entry_type].sorted('date_from'):
                    if leave.date_from.date() > target_date and sorted_leave_allocations.filtered(lambda a:
                                                                                                  a.accrual_plan_id and
                                                                                                  (
                                                                                                          not a.date_to or a.date_to >= target_date) and
                                                                                                  a.date_from <= leave.date_to.date()
                                                                                                  ):
                        for counter in (primary, secondary):
                            counter['to_recheck']['to_recheck_leaves'] |= leave
                        continue

                    if work_entry_type.requires_allocation:
                        # primary and secondary each track their own remaining amount; the loop
                        # stops once both are done.
                        remaining_primary = leave[primary['amount_field']]
                        remaining_secondary = leave[secondary['amount_field']]
                        last_allocation = None
                        for allocation in sorted_leave_allocations:
                            if not remaining_primary and not remaining_secondary:
                                break
                            # We don't want to include future leaves linked to accruals into the total count of available leaves.
                            # However, we'll need to check if those leaves take more than what will be accrued in total of those days
                            # to give a warning if the total exceeds what will be accrued.
                            if allocation.date_from > leave.date_to.date() or (
                                    allocation.date_to and allocation.date_to < leave.date_from.date()):
                                continue
                            last_allocation = allocation
                            interval_start = max(
                                leave.date_from,
                                datetime.combine(allocation.date_from, time.min)
                            )
                            interval_end = min(
                                leave.date_to,
                                datetime.combine(allocation.date_to, time.max)
                                if allocation.date_to else leave.date_to
                            )
                            partial = leave.date_from != interval_start or leave.date_to != interval_end
                            duration_info = employee._get_calendar_attendances(
                                interval_start.replace(tzinfo=UTC), interval_end.replace(tzinfo=UTC)
                            ) if partial else None

                            remaining_primary = _consume_from_allocation(primary, remaining_primary, allocation,
                                                                         duration_info, partial, leave)
                            remaining_secondary = _consume_from_allocation(secondary, remaining_secondary, allocation,
                                                                           duration_info, partial, leave)

                        leave_duration = round(remaining_primary, 2)
                        if leave_duration > 0:
                            primary['to_recheck']['excess_days'][leave.date_to.date()] = {
                                'amount': leave_duration,
                                'is_virtual': leave.state != 'validate',
                                'leave_id': leave.id,
                            }
                        if last_allocation is not None:
                            deficit = round(remaining_secondary, 2)
                            if deficit > 0:
                                secondary['data'][last_allocation]['virtual_leaves_taken'] += deficit
                                secondary['data'][last_allocation]['virtual_remaining_leaves'] -= deficit
                                if leave.state == 'validate':
                                    secondary['data'][last_allocation]['leaves_taken'] += deficit
                                    secondary['data'][last_allocation]['remaining_leaves'] -= deficit
                    else:
                        for counter in (primary, secondary):
                            allocated_time = leave[counter['amount_field']]
                            counter['data'][False]['virtual_leaves_taken'] += allocated_time
                            counter['data'][False]['virtual_remaining_leaves'] -= allocated_time
                            if leave.state == 'validate':
                                counter['data'][False]['remaining_leaves'] -= allocated_time
                                counter['data'][False]['leaves_taken'] += allocated_time

                for data in allocations_leaves_consumed[employee][work_entry_type].values():
                    for generic_key in ('max_leaves', 'accrual_bonus', 'leaves_taken', 'virtual_leaves_taken',
                                        'remaining_leaves', 'virtual_remaining_leaves'):
                        data[f'{primary_unit}_{generic_key}'] = data.pop(generic_key)

                for allocation, data in secondary_data.items():
                    allocations_leaves_consumed[employee][work_entry_type][allocation].update({
                        f'{secondary_unit}_taken': data['leaves_taken'],
                        f'{secondary_unit}_remaining': data['virtual_remaining_leaves'],
                    })
        for employee in to_recheck_leaves_per_work_entry_type:
            for work_entry_type in to_recheck_leaves_per_work_entry_type[employee]:
                content = to_recheck_leaves_per_work_entry_type[employee][work_entry_type]
                consumed_content = allocations_leaves_consumed[employee][work_entry_type]
                primary_unit = 'hours' if work_entry_type.unit_of_measure == 'hour' else 'days'
                if content['to_recheck_leaves']:
                    date_to_simulate = max(content['to_recheck_leaves'].mapped('date_from')).date()
                    latest_accrual_bonus = 0
                    date_accrual_bonus = 0
                    virtual_remaining = 0
                    additional_leaves_duration = 0
                    for allocation in consumed_content:
                        latest_accrual_bonus += allocation and allocation._get_additionnal_future_leaves_on(
                            date_to_simulate, precomputed_allocations)
                        date_accrual_bonus += consumed_content[allocation][f'{primary_unit}_accrual_bonus']
                        virtual_remaining += consumed_content[allocation][f'{primary_unit}_virtual_remaining_leaves']
                    for leave in content['to_recheck_leaves']:
                        additional_leaves_duration += leave.number_of_hours if work_entry_type.unit_of_measure == 'hour' else leave.number_of_days
                    latest_remaining = virtual_remaining - date_accrual_bonus + latest_accrual_bonus
                    content['exceeding_duration'] = round(min(0, latest_remaining - additional_leaves_duration), 2)

        return (allocations_leaves_consumed, to_recheck_leaves_per_work_entry_type)

