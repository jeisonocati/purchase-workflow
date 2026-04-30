# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class NotesConceptType(models.Model):
    _name= 'notes.concept.type'
    _description = "Notes Concepts"

    # 13.1.5.2 Documento CreditNote – Nota Crédito
    # 13.1.5.3. Documento DebitNote – Nota Débito
    name = fields.Text('Name', required=True)
    code = fields.Char('Code', required=True)
    type = fields.Selection([('out_refund','Credit Note'),
                        ('out_debit','Debit Note')], index=True, required=True)
