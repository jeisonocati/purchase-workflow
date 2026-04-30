# -*- coding: utf-8 -*-

from datetime import date, datetime, timedelta

from odoo import models, fields, api, _

from odoo.exceptions import AccessError, ValidationError, UserError


class EinvoiceEvent(models.Model):
    _name = 'einvoice.event'
    _description = "Einvoice event"

    name = fields.Char('Event Name')
    account_move_id = fields.Many2one('account.move', string="Account move")
    event = fields.Many2one('type.edocument',
                                  string='Type EDocument')
    send_date = fields.Datetime(string="Send Date")
    response_msj = fields.Char(string="Response message")
    track_id = fields.Char('Tracking')
    cufe = fields.Char('CUFE')
    xml = fields.Text(string='XML')
    state = fields.Selection([
                        ('draft', 'Draft'),
                        ('send', 'Send'),
                        ('error', 'Error'),], default='draft')
    user_id = fields.Many2one('res.users', string='User')
    identification_number_user = fields.Char('identification number')
    position = fields.Char('Employee position')
    department = fields.Char('department')
    number = fields.Char('Number')
    cude_application = fields.Char('CUDE Application', readonly=False)
    state_event = fields.Selection([
                        ('na', 'N/A'),
                        ('error', 'No CUFE'),
                        ('registered', 'Registered'),
                        ('received', 'Received'),
                        ('reception', 'Reception of Goods or Services'),
                        ('accepted', 'Accepted'),
                        ('tacitlyaccepted', 'Tacitly Accepted'),
                        ('refused', 'Refused')], default='na')
    bug_ids = fields.One2many('eresponse.bugs', 'event_id', string='Errores')
    color = fields.Integer(related='event.color')

    def get_received_bill(self):
        for event in self:
            if event.account_move_id:
                event.account_move_id.get_received_bill(event)

    def get_reception_bill(self):
        for event in self:
            event.xml = None
            if event.account_move_id:
                event.account_move_id.get_received_bill(event)

    def get_reception_bill_reject(self):
        for event in self:
            event.xml = None
            if event.account_move_id:
                event.account_move_id.get_received_bill_reject(event)

    @api.model
    def create(self, values):
        #sequence_id = self.env.ref('l10n_co_mc_epayroll.seq_epayslip_slip')
        number = self.env['ir.sequence'].next_by_code('seq.event.fe')
        values['number'] = number or False
        return super(EinvoiceEvent, self).create(values)
