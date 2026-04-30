# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class NotesConcept(models.Model):
    _name= 'notes.concept'
    _description = "Notes Concepts"

    # 13.2.4. Concepto de Corrección para Notas crédito
    name = fields.Text('Name', required=True)
    code = fields.Char('Code', required=True)
    type = fields.Selection([('out_refund','Credit Note'),
                        ('out_debit','Debit Note')], index=True, required=True)
