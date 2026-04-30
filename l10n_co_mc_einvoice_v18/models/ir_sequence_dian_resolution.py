# -*- coding: utf-8 -*-

from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.addons.l10n_co_mc_einvoice_v18.models.template_xml import *
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.Signing import Signing
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.SOAPSing import SOAPSing
from odoo.exceptions import UserError, AccessError, ValidationError
from odoo.addons.base.models.ir_sequence import _update_nogap

from lxml import etree
from lxml.etree import Element, SubElement
import xml.etree.ElementTree as ET

try:
    import requests 
except:    
    _logger.warning("no se ha cargado requests")

class IrSequenceDianResolution(models.Model):
    _name = 'ir.sequence.dian_resolution'
    _description = "Ir Sequence Dian Resolution"
    _order = "date_from desc"

    def _get_number_next_actual(self):
        for element in self:
            element.number_next_actual = element.number_next

    def _set_number_next_actual(self):
        for record in self:
            record.write({'number_next': record.number_next_actual or 0})

    @api.depends('from_range')
    def _get_initial_number(self):
        for record in self:
            if not record.number_next:
                record.number_next = record.from_range

    resolution_number = fields.Char('Resolution number', required=True, size=16)
    resolution_date = fields.Datetime('Resolution Date', required=True)
    resolution_prefix = fields.Char('Resolution prefix', required=True, size=4)
    from_range = fields.Integer('Initial Range', required=True)
    to_range = fields.Integer('Final Range', required=True)    
    date_from = fields.Date('From Date', required=True)
    date_to = fields.Date('To Date', required=True)
    technical_key = fields.Char('Technical Key', size=64)
    active_resolution = fields.Boolean('Active resolution', required=False, default=True)
    number_next = fields.Integer('Next Number', compute='_get_initial_number', store=True)
    number_next_actual = fields.Integer(compute='_get_number_next_actual', inverse='_set_number_next_actual',
                                 string='Next Number', required=True, default=1, help="Next number of this sequence")    
    sequence_id = fields.Many2one("ir.sequence", 'Main Sequence', required=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', string='Company', required=True,
        default=lambda self: self.env['res.company']._company_default_get('account.account'))
    xml_envio = fields.Text(string='XML Eviado')        
    
    def get_next_char(self, number_next):
        return self.resolution_prefix + str(number_next)

    def _next(self):
        number_next = _update_nogap(self, 1)
        return self.get_next_char(number_next)

    @api.model
    def create(self, values):
        seq = super(IrSequenceDianResolution, self).create(values)
        return seq

    def do_range_wizard(self):
        view_id = self.env.ref('l10n_co_mc_einvoice_v18.numbering_range_wizard_form').id
        return {
            'name':_("Numbering Range Wizard"),
            'view_mode': 'form',
            'view_id': view_id,
            'res_model': 'numbering.range.wizard',
            'type': 'ir.actions.act_window',
            'nodestroy': True,
            'target': 'new',
            'domain': '[]'
        }

    def get_numbering_range(self):
        self.ensure_one()
        values = {}
        if self.company_id.connection_id.type == '1':
            values['company_vat'] = self.company_id.partner_id.vat
            values['company_vat'] = self.company_id.partner_id.vat
            values['SoftwareID'] = self.company_id.connection_id.software_code
            XML_send = GetNumberingRange['body']
            SOAP_action = GetNumberingRange['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            values['company_vat'] = self.company_id.partner_id.vat
            values['company_vat'] = self.company_id.partner_id.vat
            values['SoftwareID'] = self.company_id.connection_id.software_code
            XML_send = GetNumberingRange['body']
            SOAP_action = GetNumberingRange['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return
        XML_send = XML_send % values
        self.send(XML_send, SOAP_action, WS_URL)

    def sign_SOAP(self, xml_send, soap_action):
        keyfile = self.company_id.connection_id.certificate_id.cert_file
        password = self.company_id.connection_id.certificate_id.cert_pass
        singing = Signing(keyfile, password)
        element = etree.fromstring(xml_send, parser=etree.XMLParser(recover=True, remove_blank_text=True))
        singner = SOAPSing(singing)
        soapSinged = singner.sing(element, soap_action)
        xml_sign = etree.tostring(soapSinged)
        return xml_sign

    def send(self, xml_send, soap_action, ws_url):
        xml_sign = self.sign_SOAP(xml_send, soap_action)
        headers = {'Accept': 'application/xml', 
           'Content-type': 'application/soap+xml;charset=UTF-8', 
           'Content-length': str(len(xml_sign.decode('UTF-8')))}
        response = requests.post(url=ws_url, data=xml_sign.decode('UTF-8'), headers=headers)
        self.xml_envio = response.request.body
        print (
         '** RESPONSE CODE: ', response.status_code)
        print (response.text)

    
    def cron_resolution(self):
        result = self.env['ir.sequence.dian_resolution'].search([])
        for record in result:
            if record.active_resolution:
                if not record.company_id.days_resolution_dian_expiration_notice:
                    record.company_id.days_resolution_dian_expiration_notice = 0
                d = datetime.today() + timedelta(days=record.company_id.days_resolution_dian_expiration_notice)
                date_today = d.date()
                
                
                for partner in record.company_id.resolution_dian_emails_partner:
                    if record.date_to <= date_today:
                        mail_template = self.env['mail.template'].browse(self.env.ref('l10n_co_mc_einvoice_v18.resolution_expired_email').id)
                        mail_template.with_context(email_to=partner.email, name=partner.name).send_mail(record.id)

    def activation_inactivation_dian_resolution(self):
        result = self.env['ir.sequence.dian_resolution'].search([])
        for record in result:
            date_today = datetime.today().date()

            if record.date_from <= date_today and record.date_to >= date_today and not record.active_resolution:
                record.active_resolution = True
            elif (record.date_to < date_today and record.active_resolution) or (record.date_from > date_today and record.active_resolution):
                record.active_resolution = False


            
