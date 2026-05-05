# -*- coding: utf-8 -*-

from odoo import api, fields, models, tools, _


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    def _get_partner_employee_values(self, partner):
        return {
            'name': partner.name or False,
            'identification_id': partner.vat or False,
            'private_phone': partner.phone or partner.mobile or False,
            'private_email': partner.email or False,
            'private_street': partner.street or False,
            'private_street2': partner.street2 or False,
            'private_city': partner.city or False,
            'private_state_id': partner.state_id.id or False,
            'private_zip': partner.zip or False,
            'private_country_id': partner.country_id.id or False,
        }

    @api.model
    def create(self, values):
        if values.get('work_contact_id', False):
            partner_id = self.env['res.partner'].browse(values['work_contact_id'])
            if partner_id:
                values.update(self._get_partner_employee_values(partner_id))
                partner_id.sudo().write({'employee': True})
        return super(HrEmployee, self).create(values)


    def write(self, values):
        old_partners = self.mapped('work_contact_id')
        if values.get('work_contact_id', False):
            partner_id = self.env['res.partner'].browse(values['work_contact_id'])
            if partner_id:
                values.update(self._get_partner_employee_values(partner_id))
                partner_id.sudo().write({'employee': True})
        result = super(HrEmployee, self).write(values)
        if 'work_contact_id' in values:
            (old_partners - self.mapped('work_contact_id')).sudo().write({'employee': False})
        return result


    @api.onchange('work_contact_id')
    def onchange_work_contact_id(self):
        if self.work_contact_id:
            values = self._get_partner_employee_values(self.work_contact_id)
            for field_name, value in values.items():
                setattr(self, field_name, value)
