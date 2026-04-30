# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class TypesObligation(models.Model):
    _name = 'type.obligation'
    _description = "Types of Obligations"

    # 13.2.6. Responsabilidades fiscales:
    description = fields.Text('Description', required=True)
    code = fields.Char('Code', required=True)
    name = fields.Char('Name', related="code")

    def name_get(self):
        return [(type_obligation.id, '%s - %s' %
                 (type_obligation.code, type_obligation.description)) for type_obligation in self]
