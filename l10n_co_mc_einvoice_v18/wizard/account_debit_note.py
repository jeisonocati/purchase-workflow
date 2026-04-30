# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.tools.translate import _
from odoo.exceptions import UserError


class AccountDebitNote(models.TransientModel):
    _inherit = 'account.debit.note'

    note_concept = fields.Many2one('notes.concept', string='Notes Concept',
                                   domain=[('type', '=', 'out_debit')])

    def _prepare_default_values(self, move):
        res = super()._prepare_default_values(move)
        res['invoice_orig_id'] = move.id
        res['note_concept'] = self.note_concept.id
        res['invoice_rate'] = move.invoice_rate

        return res
