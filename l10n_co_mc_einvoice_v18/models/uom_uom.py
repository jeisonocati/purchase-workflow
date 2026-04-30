# -*- coding: utf-8 -*-

from datetime import date
from dateutil.relativedelta import relativedelta

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, ValidationError

class UomUom(models.Model):
    _inherit = "uom.uom"

    code_fe = fields.Char('Code DIAN')

