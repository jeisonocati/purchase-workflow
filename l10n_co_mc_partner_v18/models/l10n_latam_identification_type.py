# -*- coding: utf-8 -*-
from odoo import models, fields


class L10NLatamIdentificationType(models.Model):
    _inherit = "l10n_latam.identification.type"

    code_dian = fields.Char("DIAN Code")
