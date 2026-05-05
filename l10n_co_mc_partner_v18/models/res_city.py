# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ResCity(models.Model):
    _inherit = 'res.city'

    code = fields.Char(string='Code')

    @api.constrains('code', 'country_id')
    def get_code_unique(self):
        for city in self:
            if city.code and city.country_id:
                city_id = self.env['res.city'].search([
                    ('code', '=', city.code),
                    ('country_id', '=', city.country_id.id),
                    ('id', '!=', city.id)
                ], limit=1)
                if city_id:
                    raise ValidationError(_('The city already exists with the code - %s') % city.code)

    def complex_name_get(self):
        res = []
        for city in self:
            name = city.name
            if city.state_id:
                name += ' / ' + city.state_id.name

            res.append((city.id, name))
        return res

    @api.depends('name', 'state_id', 'zipcode')
    def _compute_display_name(self):
        for city in self:
            name = city.name or ''
            if city.state_id:
                name += ' / ' + city.state_id.name
            if city.zipcode:
                name += f' ({city.zipcode})'
            city.display_name = name
