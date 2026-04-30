# -*- coding: utf-8 -*-
from datetime import date, datetime, timedelta
from lxml import etree
from lxml.etree import Element, SubElement
import xml.etree.ElementTree as ET

from xml.dom import minidom
from datetime import date
from dateutil.relativedelta import relativedelta

try:
    import requests 
except:    
    _logger.warning("no se ha cargado requests")

from odoo import models, fields, api, _
from odoo.addons.l10n_co_mc_einvoice_v18.models.template_xml import *
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.Signing import Signing
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.SOAPSing import SOAPSing
from odoo.exceptions import AccessError, ValidationError

class AccountJournal(models.Model):
    _inherit = "account.journal"


    sequence_id = fields.Many2one('ir.sequence', string='Entry Sequence',
        help="This field contains the information related to the numbering of the journal entries of this journal.", 
        copy=False, tracking=True)
    refund_sequence_id = fields.Many2one('ir.sequence', string='Credit Note Entry Sequence',
        help="This field contains the information related to the numbering of the credit note entries of this journal.", 
        copy=False, tracking=True)
    refund_sequence = fields.Boolean(string='Dedicated Credit Note Sequence', default=False, copy=False)
    sequence_number_next = fields.Integer(string='Next Number',
        help='The next sequence number will be used for the next invoice.',
        compute='_compute_seq_number_next',
        inverse='_inverse_seq_number_next', tracking=True)
    refund_sequence_number_next = fields.Integer(string='Credit Notes Next Number',
        help='The next sequence number will be used for the next credit note.',
        compute='_compute_refund_seq_number_next',
        inverse='_inverse_refund_seq_number_next', tracking=True)
    einvoice_journal = fields.Boolean('eInvoice Journal', default=False)
    type_document_id = fields.Many2one('type.edocument', string='Documentos requeridos por la DIAN', required=False)
    method_send = fields.Selection([('manual', 'Manual'), ('auto', 'Automático')], string='Method Send', default='manual')



    # do not depend on 'sequence_id.date_range_ids', because
    # sequence_id._get_current_sequence() may invalidate it!
    @api.depends('sequence_id.use_date_range', 'sequence_id.number_next_actual')
    def _compute_seq_number_next(self):
        '''Compute 'sequence_number_next' according to the current sequence in use,
        an ir.sequence or an ir.sequence.date_range.
        '''
        for journal in self:
            if journal.sequence_id:
                sequence = journal.sequence_id._get_current_sequence()
                journal.sequence_number_next = sequence.number_next_actual
            else:
                journal.sequence_number_next = 1

    def _inverse_seq_number_next(self):
        '''Inverse 'sequence_number_next' to edit the current sequence next number.
        '''
        for journal in self:
            if journal.sequence_id and journal.sequence_number_next:
                sequence = journal.sequence_id._get_current_sequence()
                sequence.sudo().number_next = journal.sequence_number_next

    # do not depend on 'refund_sequence_id.date_range_ids', because
    # refund_sequence_id._get_current_sequence() may invalidate it!
    @api.depends('refund_sequence_id.use_date_range', 'refund_sequence_id.number_next_actual')
    def _compute_refund_seq_number_next(self):
        '''Compute 'sequence_number_next' according to the current sequence in use,
        an ir.sequence or an ir.sequence.date_range.
        '''
        for journal in self:
            if journal.refund_sequence_id and journal.refund_sequence:
                sequence = journal.refund_sequence_id._get_current_sequence()
                journal.refund_sequence_number_next = sequence.number_next_actual
            else:
                journal.refund_sequence_number_next = 1

    def _inverse_refund_seq_number_next(self):
        '''Inverse 'refund_sequence_number_next' to edit the current sequence next number.
        '''
        for journal in self:
            if journal.refund_sequence_id and journal.refund_sequence and journal.refund_sequence_number_next:
                sequence = journal.refund_sequence_id._get_current_sequence()
                sequence.sudo().number_next = journal.refund_sequence_number_next

    def sign_SOAP(self, xml_send, soap_action):
        keyfile = self.company_id.connection_id.certificate_id.cert_file
        password = self.company_id.connection_id.certificate_id.cert_pass
        singing = Signing(keyfile, password)
        element = etree.fromstring(xml_send, parser=etree.XMLParser(recover=True, remove_blank_text=True))
        singner = SOAPSing(singing)
        soapSinged = singner.sing(element, soap_action)
        xml_sign = etree.tostring(soapSinged)
        return xml_sign

    def send_xml(self):
        values = {}
        if self.company_id.connection_id.type == '1':
            XML_send = GetNumberingRange['body']
            SOAP_action = GetNumberingRange['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            XML_send = GetNumberingRange['body']
            SOAP_action = GetNumberingRange['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return

        values['company_vat'] = self.company_id.vat
        values['SoftwareID'] = self.company_id.connection_id.software_code
        XML_send = XML_send % values

        return self.send(XML_send, SOAP_action, WS_URL)


    def send(self, xml_send, soap_action, ws_url):

        xml_sign = self.sign_SOAP(xml_send, soap_action)
        headers = {'Accept': 'application/xml', 
           'Content-type': 'application/soap+xml;charset=UTF-8', 
           'Content-length': str(len(xml_sign.decode('UTF-8')))}
        response = requests.post(url=ws_url, data=xml_sign.decode('UTF-8'), headers=headers)
        print (
         '** RESPONSE CODE: ', response.status_code)

        xmldoc = minidom.parseString((response.text).encode('utf-8'))

        operationCode = xmldoc.getElementsByTagName('b:OperationCode')[0].firstChild.nodeValue
        operationDescription = xmldoc.getElementsByTagName('b:OperationDescription')[0].firstChild.nodeValue
        if operationCode != '100':
            raise ValidationError(_(operationDescription))
        
        new_context = dict(self.env.context).copy()
        new_context.update( { 
        'default_text' : xmldoc.toprettyxml(),
        } )
        return {
        'name': 'Consult Technical Key',
        'view_mode': 'form',
        'res_model': 'consult.technical.key.wizard',
        'type': 'ir.actions.act_window',
        'target': 'new',
        'context': new_context,
        }
            #resolutionNumber = xmldoc.getElementsByTagName('c:ResolutionNumber')[0].firstChild.nodeValue
            #resolutionDate = xmldoc.getElementsByTagName('c:ResolutionDate')[0].firstChild.nodeValue
            #prefix = xmldoc.getElementsByTagName('c:Prefix')[0].firstChild.nodeValue
            #fromNumber = xmldoc.getElementsByTagName('c:FromNumber')[0].firstChild.nodeValue
            #toNumber = xmldoc.getElementsByTagName('c:ToNumber')[0].firstChild.nodeValue
            #validDateFrom = xmldoc.getElementsByTagName('c:ValidDateFrom')[0].firstChild.nodeValue
            #validDateTo = xmldoc.getElementsByTagName('c:ValidDateTo')[0].firstChild.nodeValue
            #technicalKey = xmldoc.getElementsByTagName('c:TechnicalKey')[0].firstChild.nodeValue
#
            #dian_resolutions_ids = self.sequence_id.dian_resolution_ids
#
            #for dian_resolution in dian_resolutions_ids:
            #    if resolutionNumber == dian_resolution.resolution_number:
            #        raise ValidationError(_('Resolución ya existe'))
            #
            #resolutionDate = resolutionDate + ' 10:10:10'
            #resolutionDate_datetime = datetime.strptime(resolutionDate, '%Y-%m-%d %H:%M:%S')
            #validDateFrom_date = datetime.strptime(validDateFrom, '%Y-%m-%d')
            #validDateTo_date = datetime.strptime(validDateTo, '%Y-%m-%d')
#
            #values = {
            #    'resolution_number': resolutionNumber,
            #    'resolution_date': resolutionDate_datetime,
            #    'resolution_prefix': prefix,
            #    'from_range': int(fromNumber),
            #    'to_range': int(toNumber),
            #    'number_next': int(fromNumber),
            #    'date_from': validDateFrom_date,
            #    'date_to': validDateTo_date,
            #    'technical_key': technicalKey,
            #    'sequence_id': self.sequence_id.id
            #}
#
            #today = date.today()
            #date_today = datetime.strptime(today.strftime('%Y-%m-%d'), '%Y-%m-%d')
            #if date_today >= validDateFrom_date and date_today <= validDateTo_date:
            #    values['active_resolution'] = True
#
            #resolution_id = self.env['ir.sequence.dian_resolution'].create(values)
            #self.sequence_id.write(
            #    {
            #        'dian_resolution_ids': [(4, resolution_id.id)]
            #    }
            #)
