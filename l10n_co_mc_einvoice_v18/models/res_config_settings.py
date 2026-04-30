# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, ValidationError

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    resolution_dian_emails_partner = fields.Many2many(related='company_id.resolution_dian_emails_partner', 
                                                readonly=False, string="Emails to notify expiration of resolution DIAN")
    
    days_resolution_dian_expiration_notice = fields.Integer(comodel_name="res.partner",related='company_id.days_resolution_dian_expiration_notice', 
                                                readonly=False, string="Days resolution DIAN expiration notice")
    
    automated_email_sending_in_fe = fields.Boolean(comodel_name="res.partner",related='company_id.automated_email_sending_in_fe', 
                                                readonly=False, string="Automated email sending in Electronic bill")