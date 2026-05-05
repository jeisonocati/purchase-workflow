# -*- coding: utf-8 -*-

from odoo import fields, models


class ResPartnerStreet(models.Model):
    _name = "res.partner.street"
    _order = "sequence"
    _description = "Address options"

    code = fields.Char("DIAN Code", required=True)
    name = fields.Char("Street Name", required=True)
    sequence = fields.Integer("Sequence", required=True, default=1)
    street_type = fields.Selection(
        [
            ("main", "Main"),
            ("first", "First Complement"),
            ("second", "Second Complement"),
        ],
        "Type",
        required=True,
    )
