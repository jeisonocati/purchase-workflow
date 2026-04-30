# -*- coding: utf-8 -*-

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import date_utils

import base64


class NumberingRangeWizard(models.TransientModel):
    _name = 'numbering.range.wizard'
    _description = 'Numbering Range Wizard'

    resolution_number = fields.Char('Resolution number', required=True, size=16)
    date_from = fields.Date('From Date', required=True)
    date_to = fields.Date('To Date', required=True)    

    def do_numbering_range(self):
        context = dict(self._context or {})
        line_id = self.env['ir.sequence.dian_resolution'].browse(context.get('active_ids'))
        resolution_id = self.env['ir.sequence.dian_resolution'].browse(context.get('active_ids'))
        lines = []        
        if resolution_id and resolution_id.active_resolution:
            resolution_id.get_numbering_range()
        return {'type': 'ir.actions.act_window_close'}

    @api.model
    def default_get(self, fields):
        res = super(NumberingRangeWizard, self).default_get(fields)
        context = dict(self._context or {})
        active_ids = context.get('active_ids', []) or []
        active_id = context.get('active_ids', False)

        resolution_id = self.env['ir.sequence.dian_resolution'].browse(context.get('active_ids'))
        if resolution_id and resolution_id.active_resolution:
            res.update({'resolution_number': resolution_id.resolution_number})
            res.update({'date_from': resolution_id.date_from})
            res.update({'date_to': resolution_id.date_to})
        return res
