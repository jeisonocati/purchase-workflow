# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class MoveLineTax(models.Model):
    _name= 'move.line.tax'
    _description = "Move Line Taxe"

    line_id = fields.Many2one('account.move.line', string='Line')
    move_id = fields.Many2one('account.move', string='Move')
    tax_id = fields.Many2one('account.tax', string='Tax')
    base = fields.Float('Base', default=0.0)
    amount = fields.Float('Amount', default=0.0)
    percent = fields.Float('Percent', default=0.0000)
