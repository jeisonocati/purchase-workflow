# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class AdjustmentConceptDS(models.Model):
    _name = 'adjustment.concept.ds'
    _description = "Adjustment Concept DS"

    # 16.2.4 Concepto de Corrección para Notas de Ajuste:cac:DiscrepancyResponse/cbc:ResponseCode
    name = fields.Text('Name', required=True)
    code = fields.Char('Code', required=True)

    def name_get(self):
        return [(adjustment_ds.id, '%s - %s' %
                 (adjustment_ds.code, adjustment_ds.name)) for adjustment_ds in self]
