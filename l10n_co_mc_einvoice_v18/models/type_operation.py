# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError, ValidationError


class TypeOperation(models.Model):
    _name= 'type.operation'
    _description = "Types of Operation"

    # 13.1.5 Tipos de Operación
    name = fields.Text('Name', required=True)
    code = fields.Char('Code', required=True)

    def name_get(self):
        return [(type.id, '%s - %s' % (type.code, type.name)) for type in self]
