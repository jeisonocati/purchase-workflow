# -*- coding: utf-8 -*-

from odoo import api, fields, models, tools, _


class ResBank(models.Model):
    _inherit = 'res.bank'

    code = fields.Char('Code')
