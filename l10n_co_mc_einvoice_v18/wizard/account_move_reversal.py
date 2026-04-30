# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.tools.translate import _
from odoo.exceptions import UserError


class AccountMoveReversal(models.TransientModel):
    _inherit = 'account.move.reversal'

    note_concept = fields.Many2one('notes.concept', string='Notes Concept',
                                   domain=[('type', '=', 'out_refund')])

    def _prepare_default_reversal(self, move):
        res = super()._prepare_default_reversal(move)
        res['invoice_orig_id'] = move.id
        res['note_concept'] = self.note_concept.id
        res['invoice_rate'] = move.invoice_rate
        res['invoice_payment_term_id'] = move.invoice_payment_term_id.id

        return res
