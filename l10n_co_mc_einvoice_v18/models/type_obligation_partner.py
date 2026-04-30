# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class TypesObligationPartner(models.Model):
    _name = 'type.obligation.partner'
    _description = "Types of Fiscal responsibilities"

    partner_id = fields.Many2one('res.partner', string='Partner', readonly=True)
    type_id = fields.Many2one('type.obligation', string='Type', required=True)
    code = fields.Char('Code', related='type_id.code', readonly=True, store=False)
