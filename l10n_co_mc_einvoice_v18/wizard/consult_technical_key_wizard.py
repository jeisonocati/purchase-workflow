from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import date_utils



class ConsultTechnicalKeyWizard(models.TransientModel):
    _name = 'consult.technical.key.wizard'

    text = fields.Text('Resolution number', required=True)