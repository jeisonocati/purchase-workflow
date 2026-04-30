# -*- coding: utf-8 -*-

from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from odoo.tools import float_compare
import pytz

import random
from io import BytesIO
from zipfile import ZipFile
from xml.dom import minidom

import pem, xmlsig, logging
_logger = logging.getLogger(__name__)

from lxml import etree
from lxml.etree import Element, SubElement
import xml.etree.ElementTree as ET

from pytz import timezone
from six import string_types

from odoo import models, fields, api, _
from odoo.addons.l10n_co_mc_einvoice_v18.models.template_xml import *
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.Signing import Signing
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.SOAPSing import SOAPSing
from odoo.exceptions import AccessError, ValidationError

try:
    import pyqrcode
except ImportError:
    _logger.warning('Cannot import pyqrcode library ***********************')


try:
    import requests 
except:    
    _logger.warning("no se ha cargado requests")

try:
    import hashlib
except ImportError:
    _logger.warning('Cannot import hashlib library')
    
try:
    from lxml import etree
except:
    print("Cannot import  etree")
    
try:
    import xmltodict
except ImportError:
    _logger.warning('Cannot import xmltodict library')  
    
try:
    from cryptography.hazmat.backends import default_backend
    from cryptography.hazmat.primitives.serialization import load_pem_private_key
    import OpenSSL
    from OpenSSL import crypto
    type_ = crypto.FILETYPE_PEM
except:
    _logger.warning('Cannot import OpenSSL library')
    
try:
    import base64
except ImportError:
    _logger.warning('Cannot import base64 library ***********************')
    
from random import randint

try:
    import uuid
except ImportError:
    _logger.warning('Cannot import uuid library')
    
try:
    import gzip
except:
    _logger.warning("no se ha cargado gzip ***********************")

import zipfile

try:
    import zlib
    compression = zipfile.ZIP_DEFLATED
except:
    compression = zipfile.ZIP_STORED    
  

class eInvoiceDocument(models.Model):
    _name= 'einvoice.document'
    _inherit = ['mail.thread']
    _description = "eInvoice Document"
    _order = "einvoice_date desc"


    name = fields.Char('File Name')
    einvoice_date = fields.Datetime('Fecha y hora', readonly=True, help='Date of Invoice with Time Zone', copy=False)
    answer_id = fields.Many2one('answer.message', string='Answer Message')
    code_cufe = fields.Char('CUFE', readonly=True, copy=False)
    cufe_no_format = fields.Char('CUFE NO FORMAT', readonly=True, copy=False)
    code_cude = fields.Char('CUDE', readonly=True, copy=False)
    state = fields.Selection([
     ('draft', 'Draft'),
     ('no_send', 'Not Send'),
     ('error', 'With Error'),
     ('send', 'Send'),
     ('done', 'Done'),
     ('rejected', 'Rejected')], default='draft')     
    invoice_id = fields.Many2one('account.move', string='Invoice')
    company_id = fields.Many2one('res.company', string='Company', required=True,
        default=lambda self: self.env['res.company']._company_default_get('account.account'))
    document_type = fields.Selection([('f','Factura'), ('c','Nota/Credito'), ('d','Nota/Debito')], string="Tipo de documento", readonly=True)
    type_document_id = fields.Many2one('type.edocument', string='Documentos DIAN', store=True, 
            help="Documentos requeridos por la DIAN", readonly=True, states={'draft': [('readonly', False)]})
    response_message_dian = fields.Text(string="Respuesta DIAN", readonly=True)
    ZipKey = fields.Char(string='Identificador del docuemnto enviado', readonly=True)
    code_qr = fields.Text(copy=False, string='Codigo QR', help='Code QR')
    # QR_code = fields.Binary(string=_('Code QR'), help='Code QR', compute='_get_barcode_img')
    QR_code = fields.Binary(string=_('Code QR'), help='Code QR')
    dian_code = fields.Char(string='Code DIAN', readonly=True)
    date_email_send = fields.Datetime(string="Fecha envio email", readonly=True)
    technical_message_dian = fields.Text(string="Respuesta technical DIAN", readonly=True)
    xml_document = fields.Text(string='Contenido XML', copy=False, readonly=True, states={'draft': [('readonly', False)]})
    xml_file_name = fields.Char(string='Nombre archivo xml', readonly=True)
    zip_file_name = fields.Char(string='Nombre archivo zip', readonly=True)
    dian_receipt = fields.Text(string='Mensaje recepci', copy=False, readonly=False, states={'Done': [('readonly', False)], 'Rejected': [('readonly', False)]})
    track_id = fields.Char(string='Track ID', required=False, readonly=True, states={'draft': [('readonly', False)]})
    bug_ids = fields.One2many('eresponse.bugs', 'send_id', string='Errores')
    user_id = fields.Many2one('res.users', string='User', readonly=True)
    filename = fields.Char(string='Nombre del archivo', required=False, readonly=True, states={'draft': [('readonly', False)]})
    xml_envio = fields.Text(string='XML Eviado', required=False, readonly=True, states={'draft': [('readonly', False)]})
    file_zip = fields.Binary(string='Archivo ZIP')
    url_dian_invoice = fields.Char('URL')
    attached_document_xml = fields.Text(string='Contenedor electrónico XML', copy=False, readonly=True, states={'draft': [('readonly', False)]})
    attachedxml = fields.Char(string='Nombre del archivo attached', required=False, readonly=True, states={'draft': [('readonly', False)]})
    response_document_xml = fields.Text(string='Contenedor electrónico XML Response', copy=False, readonly=True, states={'draft': [('readonly', False)]})
    name_response_document = fields.Char(string='Nombre del archivo Response', required=False, readonly=True, states={'draft': [('readonly', False)]})
    application_response_xml = fields.Text(string='ApplicationResponse XML', copy=False, readonly=True, states={'draft': [('readonly', False)]})
    # send_einvoice_id = fields.Many2one('send.einvoice.document', string='Notification', copy=False)


    def name_get(self):
        return [(invoice.id, '%s - %s' % (invoice.invoice_id.name, invoice.invoice_id.partner_id.name)) for invoice in self]

    def get_amount_iva(self, invoice_id):
        self._cr.execute(''' select t.amount from account_invoice_tax t 
                                inner join account_tax i on i.id=t.tax_id
                                inner join account_tax_group g on g.id=i.tax_group_id
                                where t.invoice_id=%s and g.code='01' ''', (invoice_id.id,))
        amount_iva = self._cr.fetchone()
        if amount_iva and amount_iva[0]:
            return amount_iva[0]
        else:
            return 0.0

    def get_base_iva(self, invoice_id):
        self._cr.execute(''' select t.base from account_invoice_tax t 
                                inner join account_tax i on i.id=t.tax_id
                                inner join account_tax_group g on g.id=i.tax_group_id
                                where t.invoice_id=%s and g.code='01' ''', (invoice_id.id,))
        base_iva = self._cr.fetchone()
        if base_iva and base_iva[0]:
            return base_iva[0]
        else:
            return 0.0

    def cufe(self):
        for inv in self:
            if inv.invoice_id.state in ('draft', 'cancel') or not inv.invoice_id.name:
                return
            if inv.invoice_id.journal_id.type_document_id and inv.invoice_id.journal_id.type_document_id.document_type == 'invoice' and not inv.invoice_id.journal_id.einvoice_journal:
                raise ValidationError('El diario %s no tiene asociada una resolucin de facturacin DIAN' % (inv.invoice_id.journal_id.name,))
            NumFac = inv.invoice_id.name
            if inv.einvoice_date:
                formato = '%Y-%m-%d %H:%M:%S'
                tz = pytz.timezone('America/Bogota')
                fecha_envio = inv.einvoice_date.replace(tzinfo=tz).strftime('%Y-%m-%d %H:%M:%S')
                # fecha_envio='2024-05-0721:58:00'
                FecFac = fecha_envio.replace(' ', '') + '-05:00'
                # FecFac = fecha_envio + '-05:00'
                # FecFac = fecha_envio.replace('18', '17') + '-05:00'
            else:
                FecFac = ''
            if inv.invoice_id.currency_id.id==inv.invoice_id.company_id.currency_id.id:
                ValFac = str('%.2f' % round(inv.invoice_id.amount_untaxed, 2))
            else:
                ValFac = str('%.2f' % round((inv.invoice_id.amount_untaxed*inv.invoice_id.invoice_rate), 2))
            CodImp1 = '01'
            CodImp2 = '04'
            CodImp3 = '03'
            VrImp1 = 0.0
            VrImp2 = 0.0
            VrImp3 = 0.0
            for tax_line in inv.invoice_id.line_ids:
                if tax_line.tax_line_id and tax_line.tax_group_id:
                    if tax_line.tax_group_id and not tax_line.tax_group_id.tributo_id.code:
                        continue
                        # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                        #  tax_line.tax_line_id.name,))
                    if tax_line.tax_group_id.tributo_id.code == CodImp1:
                        if tax_line.move_id.currency_id.id != tax_line.move_id.company_id.currency_id.id:
                            VrImp1 += round(abs(tax_line.amount_currency), 2)
                        else:
                            if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
                                VrImp1 += round(abs(tax_line.debit), 2)
                            else:
                                VrImp1 += round(abs(tax_line.credit), 2)
                    if tax_line.tax_group_id.tributo_id.code == CodImp2:
                        if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
                            VrImp2 += round(abs(tax_line.debit), 2)
                        else:
                            VrImp2 += round(abs(tax_line.credit), 2)
                    if tax_line.tax_group_id.tributo_id.code == CodImp3:
                        if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
                            VrImp3 += round(abs(tax_line.debit), 2)
                        else:
                            VrImp3 += round(abs(tax_line.credit), 2)
            ValIVA = VrImp1
            ValImp1 = str('%.2f' % round(abs(VrImp1), 2))
            # ValImp1 = str(11655.47)
            ValImp2 = str('%.2f' % round(abs(VrImp2), 2))
            ValImp3 = str('%.2f' % round(abs(VrImp3), 2))
            if inv.invoice_id.currency_id.id==inv.invoice_id.company_id.currency_id.id:
                ValImp = str('%.2f' % round((inv.invoice_id.amount_untaxed+ValIVA), 2))
            else:
                ValImp = str('%.2f' % round(((inv.invoice_id.amount_untaxed*inv.invoice_id.invoice_rate)+ValIVA), 2))
            # ValImp = str('%.2f' % round((inv.invoice_id.amount_untaxed+11655.46), 2))
            # ValImp = str(73000.00)
            NitOFE = inv.invoice_id.company_id.partner_id.vat or ''
            NumAdq = inv.invoice_id.partner_id.vat or ''
            ClTec = ''
            if inv.invoice_id.journal_id.type_document_id and inv.invoice_id.journal_id.type_document_id.document_type in ('invoice', 'invoice_export'):
                ClTec = inv.invoice_id.journal_id.sequence_id.dian_resolution_ids.technical_key
            if inv.invoice_id.journal_id.type_document_id and inv.invoice_id.journal_id.type_document_id.document_type in ('debit_note','credit_note'):
                ClTec = inv.invoice_id.company_id.connection_id.pin_software
            TipAmb = inv.invoice_id.company_id.connection_id.type
            if not TipAmb:
                raise ValidationError(u'Debe configurar el ambiente de FE en la company')
            cufe = NumFac + FecFac + ValFac + CodImp1 + ValImp1 + CodImp2 + ValImp2 + CodImp3 + ValImp3 + ValImp + NitOFE + NumAdq + ClTec + TipAmb
            return cufe
        return
    
    def _cufe(self):
        cufe = self.cufe()
        if cufe == None:
            return
        else:
            sha384 = hashlib.sha384(cufe.encode('utf-8'))
            code_cufe = sha384.hexdigest()
            self.write({'code_cufe': code_cufe, 'cufe_no_format': cufe})
            return code_cufe    

    def _get_barcode_img(self):
        for inv in self:
            if not inv.invoice_id.invoice_date:
                return
            cufe = inv._cufe()
            NumFac = inv.invoice_id.name
            if inv.einvoice_date:
                FecFac = str(inv.einvoice_date).replace('-', '').replace(':', '').replace(' ', '') + ';'
            elif inv.invoice_id.invoice_date:
                FecFac = inv.invoice_id.invoice_date.replace('-', '').replace(':', '').replace(' ', '') + ';'
            else:
                FecFac = ''
            NitFac = inv.invoice_id.company_id.partner_id.vat or ''
            DocAdq = inv.invoice_id.partner_id.vat or ''
            ValFac = str('%.2f' % round(inv.invoice_id.amount_untaxed, 2))
            ValFacIm = str('%.2f' % round(inv.invoice_id.amount_total, 2))
            ValIva = 0
            ValOtroIm = 0
            for tax_line in inv.invoice_id.line_ids:
                if tax_line.tax_line_id and tax_line.tax_group_id:
                    if tax_line.tax_group_id and not tax_line.tax_group_id.tributo_id.code:
                        continue
                        # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                        #  tax_line.tax_line_id.name,))
                    if tax_line.tax_group_id.tributo_id.code == '01':
                        ValIva += tax_line.credit
                    else:
                        ValOtroIm += tax_line.credit
            if cufe == None:
                cufe = ''
            if not NumFac:
                NumFac = ''
            texto = 'NroFactura=' + NumFac + '                 NitFacturador=' + NitFac + '                 NitAdquiriente=' + DocAdq + '                 ValorTotalFactura=' + ValFac + '                 CUFE=' + cufe + '                 URL=https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey=' + cufe
            qr_code = pyqrcode.create(texto)
            inv.write({'code_qr': texto})
            img_as_str = qr_code.png_as_base64_str(scale=5)
            inv.QR_code = img_as_str
        return    

    def action_einvoice_generate(self, n_atencion=None):
        ids = []
        for inv in self:
            if inv.state in ('', 'no_send', 'rejected'):
                inv.state = 'in_line'
                ids.append(inv.id)
        if not isinstance(n_atencion, string_types):
            n_atencion = ''
        if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('invoice', 'invoice_export'):
            envio_xml, FileName = self.generate_invoice_xml()
        elif self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
            envio_xml, FileName = self._Note_xml()
        self.xml_document = envio_xml
        if not self.name:
            self.write({'name': FileName, 'state': 'no_send', 'user_id': self.env.user.id})
        else:
            self.write({'state': 'no_send', 'user_id': self.env.user.id})
        if self.state in ('no_send', 'draft'):
            self.send_xml()

    def _party_supplier(self, Invoice):
        company_partner = self.company_id.partner_id
        if not company_partner.l10n_latam_identification_type_id.code_dian:
            raise ValidationError('El tipo de identificación %s no tiene código DIAN en el tercero de la compañía' % (
                company_partner.l10n_latam_identification_type_id.name,))
        if not company_partner.vat:
            raise ValidationError('El tercero de la compañía no tiene configurado el número de identificación %s ' % (
                company_partner.name,))        
        if company_partner.dv_code < 0 and not company_partner.dv_code:
            raise ValidationError('El tercero %s no presenta digito de velificacin' % (
             company_partner.name,))
        asp = SubElement(Invoice, 'cac__AccountingSupplierParty')
        aac = SubElement(asp, 'cbc__AdditionalAccountID')
        aac.text = '1'
        party = SubElement(asp, 'cac__Party')
        pn = SubElement(party, 'cac__PartyName')
        SubElement(pn, 'cbc__Name').text = company_partner.name
        pl = SubElement(party, 'cac__PhysicalLocation')
        addr = SubElement(pl, 'cac__Address')
        if not company_partner.city_id:
            raise ValidationError('El tercero de la compañía no tiene configurado la ciudad %s ' % (
                company_partner.name,))           
        SubElement(addr, 'cbc__ID').text = company_partner.city_id.code
        SubElement(addr, 'cbc__CityName').text = company_partner.city_id.name
        if company_partner.zip:
            SubElement(addr, 'cbc__PostalZone').text = company_partner.zip or ''
        SubElement(addr, 'cbc__CountrySubentity').text = company_partner.city_id.state_id.name
        SubElement(addr, 'cbc__CountrySubentityCode').text = company_partner.city_id.state_id.code
        addrl = SubElement(addr, 'cac__AddressLine')
        if not company_partner.street:
            raise ValidationError('El tercero de la compañía no tiene configurada una dirección %s ' % (
                company_partner.name,))           
        SubElement(addrl, 'cbc__Line').text = company_partner.street
        addrc = SubElement(addr, 'cac__Country')
        if not company_partner.country_id:
            raise ValidationError('El tercero de la compañía no tiene configurado el país %s ' % (
                company_partner.name,))          
        SubElement(addrc, 'cbc__IdentificationCode').text = company_partner.country_id and company_partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = company_partner.country_id.name
        pts = SubElement(party, 'cac__PartyTaxScheme')
        SubElement(pts, 'cbc__RegistrationName').text = company_partner.name
        if not self.company_id.partner_id.l10n_latam_identification_type_id.code_dian:
            raise ValidationError(u'El tipo de documento %s no presenta código de DIAN' % (
             self.company_id.partner_id.l10n_latam_identification_type_id.name,))            
        SubElement(pts, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.company_id.partner_id.vat
        obligaciones = ''
        for obl in company_partner.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code
        if not company_partner.obligation_ids:
            raise ValidationError(u'El tercero %s no presenta responsabilidades fiscales' % (
             company_partner.name,))
        SubElement(pts, 'cbc__TaxLevelCode', listName='05' or '').text = obligaciones
        reg_addr = SubElement(pts, 'cac__RegistrationAddress')
        SubElement(reg_addr, 'cbc__ID').text = company_partner.city_id.code
        SubElement(reg_addr, 'cbc__CityName').text = company_partner.city_id.name
        SubElement(reg_addr, 'cbc__CountrySubentity').text = company_partner.state_id.name
        SubElement(reg_addr, 'cbc__CountrySubentityCode').text = company_partner.state_id.code
        addr_line = SubElement(reg_addr, 'cac__AddressLine')
        SubElement(addr_line, 'cbc__Line').text = company_partner.street
        addrc = SubElement(reg_addr, 'cac__Country')
        SubElement(addrc, 'cbc__IdentificationCode').text = company_partner.country_id and company_partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = company_partner.country_id.name
        if not company_partner.property_account_position_id:
            raise ValidationError(u'El tercero %s no presenta un re9gimen asociado' % (
             company_partner.name,))
        tax_scheme = SubElement(pts, 'cac__TaxScheme')
        SubElement(tax_scheme, 'cbc__ID').text = '01'
        SubElement(tax_scheme, 'cbc__Name').text = 'IVA'
        ple = SubElement(party, 'cac__PartyLegalEntity')
        SubElement(ple, 'cbc__RegistrationName').text = company_partner.name or ''
        SubElement(ple, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.company_id.partner_id.vat
        cor_reg_sch = SubElement(ple, 'cac__CorporateRegistrationScheme')
        SubElement(cor_reg_sch, 'cbc__ID').text = self.invoice_id.journal_id.sequence_id.dian_resolution_ids.resolution_prefix or ''
        SubElement(cor_reg_sch, 'cbc__Name').text = self.company_id.company_registry or ''
        contacto = SubElement(party, 'cac__Contact')
        SubElement(contacto, 'cbc__Name')
        SubElement(contacto, 'cbc__Telephone')
        if company_partner.email:
            SubElement(contacto, 'cbc__ElectronicMail').text = company_partner.email or ''
        SubElement(contacto, 'cbc__Note').text = self.invoice_id.narration or ''

    def _party_customer(self, Invoice):
        partner = self.invoice_id.partner_id
        if partner.dv_code < 0 and not partner.dv_code:
            raise ValidationError(u'El tercero %s no presenta digito de velificacin' % (
             partner.name,))
        if not partner.l10n_latam_identification_type_id.code_dian:
            raise ValidationError('El tipo de identificación %s no tiene código DIAN en el cliente' % (
                partner.l10n_latam_identification_type_id.name,))
        if not partner.vat:
            raise ValidationError('El cliente no tiene configurado el número de identificación %s ' % (
                partner.name,))           
        asp = SubElement(Invoice, 'cac__AccountingCustomerParty')
        aac = SubElement(asp, 'cbc__AdditionalAccountID')
        aac.text = partner.type_company
        party = SubElement(asp, 'cac__Party')

        if partner.type_company == '2':
            pi = SubElement(party, 'cac__PartyIdentification')
            pi_id = SubElement(pi, 'cbc__ID', schemeName='13')
            pi_id.text = partner.vat

        party_name = SubElement(party, 'cac__PartyName')
        SubElement(party_name, 'cbc__Name').text = partner.name
        if not partner.city_id.code:
            raise ValidationError(u'El cliente %s no presenta una ciudad asociada' % (
             partner.name,))
        if not partner.country_id:
            raise ValidationError(u'El cliente %s no presenta un paeds asociado' % (
             partner.name,))
        if not partner.vat:
            raise ValidationError(u'El cliente %s no presenta nfamero de identificacin' % (
             partner.name,))
        pl = SubElement(party, 'cac__PhysicalLocation')
        addr = SubElement(pl, 'cac__Address')
        # if self.company_id.currency_id.id == self.invoice_id.currency_id.id:
        SubElement(addr, 'cbc__ID').text = partner.city_id.code
        SubElement(addr, 'cbc__CityName').text = partner.city_id.name
        if partner.zip:
            SubElement(addr, 'cbc__PostalZone').text = partner.zip or ''
        SubElement(addr, 'cbc__CountrySubentity').text = partner.state_id.name
        SubElement(addr, 'cbc__CountrySubentityCode').text = partner.state_id.code
        # else:
        #     SubElement(addr, 'cbc__CityName').text = partner.state_id.name
        addrl = SubElement(addr, 'cac__AddressLine')
        SubElement(addrl, 'cbc__Line').text = partner.street or ''
        addrc = SubElement(addr, 'cac__Country')
        SubElement(addrc, 'cbc__IdentificationCode').text = partner.country_id and partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = partner.country_id.name

        pts = SubElement(party, 'cac__PartyTaxScheme')
        if not partner.property_account_position_id and self.company_id.currency_id.id == self.invoice_id.currency_id.id:
            raise ValidationError(u'El cliente %s no presenta un re9gimen asociado' % (
             partner.name,))
        if not partner.obligation_ids and self.invoice_id.company_id.currency_id.id == self.invoice_id.currency_id.id:
            raise ValidationError(u'El tercero %s no presenta responsabilidades fiscales' % (
             partner.name,))
        SubElement(pts, 'cbc__RegistrationName').text = partner.name
        SubElement(pts, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(partner.dv_code) or '', schemeName=partner.l10n_latam_identification_type_id.code_dian).text = partner.vat
        obligaciones = ''
        for obl in partner.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code

        SubElement(pts, 'cbc__TaxLevelCode', listName='05' or '').text = obligaciones
        reg_addr = SubElement(pts, 'cac__RegistrationAddress')
        # if self.company_id.currency_id.id == self.invoice_id.currency_id.id:
        SubElement(reg_addr, 'cbc__ID').text = partner.city_id.code
        SubElement(reg_addr, 'cbc__CityName').text = partner.city_id.name
        SubElement(reg_addr, 'cbc__CountrySubentity').text = partner.city_id.name
        SubElement(reg_addr, 'cbc__CountrySubentityCode').text = partner.state_id.code
        # else:
        #     SubElement(reg_addr, 'cbc__CityName').text = partner.city_id.name
        addr_line = SubElement(reg_addr, 'cac__AddressLine')
        SubElement(addr_line, 'cbc__Line').text = partner.street or ''
        addrc = SubElement(reg_addr, 'cac__Country')
        SubElement(addrc, 'cbc__IdentificationCode').text = partner.country_id and partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = partner.country_id.name
        tax_scheme = SubElement(pts, 'cac__TaxScheme')
        SubElement(tax_scheme, 'cbc__ID').text = '01'
        SubElement(tax_scheme, 'cbc__Name').text = 'IVA'
        ple = SubElement(party, 'cac__PartyLegalEntity')
        SubElement(ple, 'cbc__RegistrationName').text = partner.name or ''
        SubElement(ple, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(partner.dv_code) or '', schemeName=partner.l10n_latam_identification_type_id.code_dian).text = partner.vat
        contacto = SubElement(party, 'cac__Contact')
        SubElement(contacto, 'cbc__Name')
        SubElement(contacto, 'cbc__Telephone').text = partner.phone or ''
        if partner.email:
            SubElement(contacto, 'cbc__ElectronicMail').text = partner.email or ''
        SubElement(contacto, 'cbc__Note').text = self.invoice_id.narration or ''

    def _payment_means(self, Invoice):
        if not self.invoice_id.invoice_payment_term_id:
            raise ValidationError(u'La factura %s no tiene plazo de pago' % (
             self.invoice_id.name or '',))
        if not self.invoice_id.einvice_payment_id:
            raise ValidationError(u'La factura %s no tiene medio de pago segfan listado de la DIAN' % (
             self.invoice_id.name or '',))
        if not self.invoice_id.invoice_payment_term_id.einvice_form_payment_id:
            raise ValidationError(u'La factura %s no tiene una forma de pago según listado de la DIAN, configure esta parámetro en los terminos de pago de la factura' % (
             self.invoice_id.name or '',))
        if self.invoice_id.invoice_payment_term_id and self.invoice_id.invoice_payment_term_id.einvice_form_payment_id and self.invoice_id.invoice_payment_term_id.einvice_form_payment_id.code:
            payment_id = self.invoice_id.invoice_payment_term_id.einvice_form_payment_id.code
        payment_means = SubElement(Invoice, 'cac__PaymentMeans')
        SubElement(payment_means, 'cbc__ID').text = payment_id
        SubElement(payment_means, 'cbc__PaymentMeansCode').text = self.invoice_id.einvice_payment_id.code
        if not self.invoice_id.invoice_date_due:
            raise ValidationError('La factura %s no tiene fecha de vencimiento, por favor defina una fecha' % (
             self.invoice_id.name or '',))            
        SubElement(payment_means, 'cbc__PaymentDueDate').text = str(self.invoice_id.invoice_date_due)
        SubElement(payment_means, 'cbc__PaymentID').text = '1234'

    def firmar_facturae(self, xml_facturae):

        def _sign_file(cert, password, request):
            min = 1
            max = 99999
            signature_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5'
            signed_properties_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-signedprops'
            key_info_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-keyinfo'
            reference_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-ref0'
            object_id = 'Object%05d' % random.randint(min, max)
            xades = 'http://uri.etsi.org/01903/v1.3.2#'
            algoritm = 'http://www.w3.org/2001/04/xmlenc#sha256'
            sig_policy_identifier = 'https://facturaelectronica.dian.gov.co/politicadefirma/v2/politicadefirmav2.pdf'
            sig_policy_hash_value = 'dMoMvtcG5aIzgYo0tIsSQeVJBDnUnfSOfBpxXrmor0Y='
            root = etree.fromstring(request.encode('utf-8'))
            sign = xmlsig.template.create(c14n_method=xmlsig.constants.TransformInclC14N, sign_method=xmlsig.constants.TransformRsaSha256, name=signature_id, ns='ds')
            key_info = xmlsig.template.ensure_key_info(sign, name=key_info_id)
            x509_data = xmlsig.template.add_x509_data(key_info)
            xmlsig.template.x509_data_add_certificate(x509_data)
            p12 = crypto.load_pkcs12(base64.decodestring(self.company_id.connection_id.certificate_id.cert_file), self.company_id.connection_id.certificate_id.cert_pass)
            priv_key = crypto.dump_privatekey(crypto.FILETYPE_PEM, p12.get_privatekey())
            certificate1 = p12.get_certificate()
            certificate1_pem = crypto.dump_certificate(crypto.FILETYPE_PEM, p12.get_certificate())
            ref = xmlsig.template.add_reference(sign, xmlsig.constants.TransformSha256, name=reference_id, uri=None)
            xmlsig.template.add_reference(sign, xmlsig.constants.TransformSha256, uri='#' + key_info_id)
            xmlsig.template.add_reference(sign, xmlsig.constants.TransformSha256, uri='#' + signed_properties_id, uri_type='http://uri.etsi.org/01903#SignedProperties')
            xmlsig.template.add_transform(ref, xmlsig.constants.TransformEnveloped)
            object_node = etree.SubElement(sign, etree.QName(xmlsig.constants.DSigNs, 'Object'))
            qualifying_properties = etree.SubElement(object_node, etree.QName(xades, 'QualifyingProperties'), nsmap={'xades': xades, 'xades141': 'http://uri.etsi.org/01903/v1.4.1#'}, attrib={'Target': '#' + signature_id})
            signed_properties = etree.SubElement(qualifying_properties, etree.QName(xades, 'SignedProperties'), attrib={'Id': signed_properties_id})
            signed_signature_properties = etree.SubElement(signed_properties, etree.QName(xades, 'SignedSignatureProperties'))
            now = datetime.now()
            fecha_actual = now.isoformat()
            formato = '%Y-%m-%dT%H:%M:%S'
            tz = pytz.timezone('America/Bogota')
            fecha_envio = datetime.now(tz).strftime(formato)
            fecha_envio = fecha_envio + '-05:00'
            # self.write({'signingtime': fecha_actual})
            etree.SubElement(signed_signature_properties, etree.QName(xades, 'SigningTime')).text = fecha_envio
            signing_certificate = etree.SubElement(signed_signature_properties, etree.QName(xades, 'SigningCertificate'))
            signing_certificate_cert1 = etree.SubElement(signing_certificate, etree.QName(xades, 'Cert'))
            cert_digest1 = etree.SubElement(signing_certificate_cert1, etree.QName(xades, 'CertDigest'))
            etree.SubElement(cert_digest1, etree.QName(xmlsig.constants.DSigNs, 'DigestMethod'), attrib={'Algorithm': algoritm})
            hash_cert1 = hashlib.sha256(crypto.dump_certificate(crypto.FILETYPE_ASN1, certificate1))
            etree.SubElement(cert_digest1, etree.QName(xmlsig.constants.DSigNs, 'DigestValue')).text = base64.b64encode(hash_cert1.digest())
            issuer_serial1 = etree.SubElement(signing_certificate_cert1, etree.QName(xades, 'IssuerSerial'))
            etree.SubElement(issuer_serial1, etree.QName(xmlsig.constants.DSigNs, 'X509IssuerName')).text = 'C=CO,L=Bogota D.C.,O=Andes SCD.,OU=Division de certificacion entidad final,CN=CA ANDES SCD S.A. Clase II,1.2.840.113549.1.9.1=#1614696e666f40616e6465737363642e636f6d2e636f'
            etree.SubElement(issuer_serial1, etree.QName(xmlsig.constants.DSigNs, 'X509SerialNumber')).text = str(certificate1.get_serial_number())
            signature_policy_identifier = etree.SubElement(signed_signature_properties, etree.QName(xades, 'SignaturePolicyIdentifier'))
            signature_policy_id = etree.SubElement(signature_policy_identifier, etree.QName(xades, 'SignaturePolicyId'))
            sig_policy_id = etree.SubElement(signature_policy_id, etree.QName(xades, 'SigPolicyId'))
            etree.SubElement(sig_policy_id, etree.QName(xades, 'Identifier')).text = sig_policy_identifier
            sig_policy_hash = etree.SubElement(signature_policy_id, etree.QName(xades, 'SigPolicyHash'))
            etree.SubElement(sig_policy_hash, etree.QName(xmlsig.constants.DSigNs, 'DigestMethod'), attrib={'Algorithm': algoritm})
            hash_value = sig_policy_hash_value
            etree.SubElement(sig_policy_hash, etree.QName(xmlsig.constants.DSigNs, 'DigestValue')).text = hash_value
            signer_role = etree.SubElement(signed_signature_properties, etree.QName(xades, 'SignerRole'))
            claimed_roles = etree.SubElement(signer_role, etree.QName(xades, 'ClaimedRoles'))
            etree.SubElement(claimed_roles, etree.QName(xades, 'ClaimedRole')).text = 'third party'
            ctx = xmlsig.SignatureContext()
            ctx.x509 = p12.get_certificate().to_cryptography()
            ctx.public_key = ctx.x509.public_key()
            ctx.private_key = p12.get_privatekey().to_cryptography_key()
            root.append(sign)
            uri_tag = True
            for e in root.iter():
                if e.tag == '{http://www.w3.org/2000/09/xmldsig#}SignatureValue':
                    e.set('Id', 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-sigvalue')
                if uri_tag and e.tag == '{http://www.w3.org/2000/09/xmldsig#}Reference':
                    e.set('URI', '')
                    uri_tag = False

            ctx.sign(sign)
            res = ctx.verify(sign)
            return root

        tree = etree.fromstring(xml_facturae.encode('utf-8'), etree.XMLParser(remove_blank_text=True, encoding='utf-8'))
        xml_facturae = etree.tostring(tree, xml_declaration=False, encoding='UTF-8').decode('utf8')
        cert = self.company_id.connection_id.certificate_id.cert_file
        cert_password = self.company_id.connection_id.certificate_id.cert_pass
        invoice_root = _sign_file(cert, cert_password, xml_facturae)
        invoice_signed = etree.tostring(invoice_root, xml_declaration=False, encoding='UTF-8').decode('utf8')
        signature = xmlstr = invoice_signed[invoice_signed.find('<ds:Signature'):invoice_signed.find('</ds:Signature>') + 15]
        invoice_signed = invoice_signed.replace(signature, '')
        invoice_signed = invoice_signed.replace('<ext:ExtensionContent/>', '<ext:ExtensionContent>' + signature + '</ext:ExtensionContent>')
        return invoice_signed

    def digest(self, data):
        sha256 = hashlib.new('sha256', data.encode('utf-8'))
        return sha256.digest()

    def _acortar_str(self, texto, size=1):
        c = 0
        cadena = ''
        while c < size and c < len(texto):
            cadena += texto[c]
            c += 1

        return cadena        

    def _ssc(self):
        return hashlib.new('sha384', (str(self.company_id.connection_id.software_code) + str(self.company_id.connection_id.pin_software) + str(self.invoice_id.name)).encode('utf-8')).hexdigest()

    def _rangos(self, rangos):
        if not self.company_id.connection_id:
            raise ValidationError('Debe configurar en la compañía %s la conexión a la DIAN' % (
                self.company_id.name,))            
        rango = self.invoice_id.journal_id.sequence_id.dian_resolution_ids
        if not rango:
            raise ValidationError('El diario %s no tiene una resolución electrónica, por favor agreguela o cambie la configuración diario' % (
                self.invoice_id.journal_id.name,))            
        exten = SubElement(rangos, 'ext__UBLExtension')
        content = SubElement(exten, 'ext__ExtensionContent')
        dianExt = SubElement(content, 'sts__DianExtensions')
        ic = SubElement(dianExt, 'sts__InvoiceControl')
        SubElement(ic, 'sts__InvoiceAuthorization').text = rango.resolution_number
        auth = SubElement(ic, 'sts__AuthorizationPeriod')
        SubElement(auth, 'cbc__StartDate').text = str(rango.date_from)
        SubElement(auth, 'cbc__EndDate').text = str(rango.date_to)
        auth_inv = SubElement(ic, 'sts__AuthorizedInvoices')
        SubElement(auth_inv, 'sts__Prefix').text = rango.resolution_prefix or ''
        SubElement(auth_inv, 'sts__From').text = str(rango.from_range)
        SubElement(auth_inv, 'sts__To').text = str(rango.to_range)
        inv_sec = SubElement(dianExt, 'sts__InvoiceSource')
        SubElement(inv_sec, 'cbc__IdentificationCode', attrib={'listAgencyID': '6', 'listAgencyName': 'United Nations Economic Commission for Europe', 'listSchemeURI': 'urn:oasis:names:specification:ubl:codelist:gc:CountryIdentificationCode-2.1'}).text = 'CO'
        sp = SubElement(dianExt, 'sts__SoftwareProvider')
        if not self.company_id.partner_id.l10n_latam_identification_type_id.code_dian:
            raise ValidationError('El tipo de identificación %s no tiene código DIAN en el tercero de la compañía' % (
                self.company_id.partner_id.l10n_latam_identification_type_id.name,))
        if not self.company_id.partner_id.dv_code:
            raise ValidationError('El tercero de la compañía no tiene configurado el dígito de verificación %s ' % (
                self.company_id.partner_id.name,))
        if not self.company_id.partner_id.vat:
            raise ValidationError('El tercero de la compañía no tiene configurado el número de identificación %s ' % (
                self.company_id.partner_id.name,))
        SubElement(sp, 'sts__ProviderID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.company_id.partner_id.dv_code), schemeName=str(self.company_id.partner_id.l10n_latam_identification_type_id.code_dian)).text = self.company_id.partner_id.vat
        SubElement(sp, 'sts__SoftwareID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = self.company_id.connection_id.software_code
        SubElement(dianExt, 'sts__SoftwareSecurityCode', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = str(self._ssc())
        aut_pro = SubElement(dianExt, 'sts__AuthorizationProvider')
        SubElement(aut_pro, 'sts__AuthorizationProviderID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)', 'schemeID': '4', 'schemeName': '31'}).text = '800197268'
        if not self.code_qr:
            self._get_barcode_img()
        SubElement(dianExt, 'sts__QRCode').text = self.code_qr or ''

    def _tax_totals(self, invoice):
        id = 1
        code = False
        TaxAmount = None
        amount = 0.0

        for i in range(2):
            for tax_line in self.invoice_id.line_ids:
                if tax_line.tax_line_id and not tax_line.tax_group_id.tributo_id.code:
                    continue
                    # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                    #     tax_line.tax_line_id.name,))
                if tax_line.tax_line_id and tax_line.tax_group_id:
                    if tax_line.tax_group_id and not tax_line.tax_group_id.tributo_id.code:
                        continue
                        # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                        #     tax_line.tax_line_id.name,))
                    if i == 0:
                        if tax_line.tax_group_id.tributo_id.code in ('05', '06', '07'):
                            continue
                    if i == 1:
                        #if tax_line.tax_group_id.tributo_id.code not in ('05', '06'):
                        if tax_line.tax_group_id.tributo_id.code not in ('05', '06', '07'):
                            continue
                    amount = 0.0
                    if tax_line.tax_group_id.tributo_id.code in ('05', '06', '07'):
                        if self.invoice_id.move_type == 'out_refund': # en NC no se informan tributos retenidos (WithholdingTaxTotal)
                            continue
                        tax_total = SubElement(invoice, 'cac__WithholdingTaxTotal')
                        if tax_line.move_id.currency_id.id != tax_line.move_id.company_id.currency_id.id:
                            tax_repartition_id = self.env['account.tax.repartition.line'].search([('invoice_tax_id', '=', tax_line.tax_line_id.id),
                                                                                ('repartition_type','=','tax'),
                                                                                ('factor_percent','<>',100)], order="id asc", limit=1)
                            if tax_repartition_id:
                                amount = amount + round(abs((((tax_line.amount_currency*tax_line.tax_line_id.amount)/100)*tax_repartition_id.factor_percent)/100), 2)
                                AmountBase = tax_line.tax_base_amount/(tax_line.debit/tax_line.amount_currency)
                                TaxableAmount = round(abs((AmountBase*tax_line.tax_line_id.amount)/100), 2)
                            else:
                                amount = amount + round(abs(tax_line.amount_currency), 2)
                                TaxableAmount = tax_line.tax_base_amount/(tax_line.debit/tax_line.amount_currency)
                        else:
                            tax_repartition_id = self.env['account.tax.repartition.line'].search([('invoice_tax_id', '=', tax_line.tax_line_id.id),
                                                                                ('repartition_type','=','tax'),
                                                                                ('factor_percent','<>',100)], order="id asc", limit=1)
                            if tax_repartition_id:
                                amount = amount + round(abs((((tax_line.tax_base_amount*tax_line.tax_line_id.amount)/100)*tax_repartition_id.factor_percent)/100), 2)
                                TaxableAmount = round(abs((tax_line.tax_base_amount*tax_line.tax_line_id.amount)/100), 3)
                            else:
                                if tax_line.tax_group_id.tributo_id.code in ('07'):
                                    amount = amount + round(abs(tax_line.debit), 3)
                                else:
                                    amount = amount + round(abs(tax_line.debit), 2)
                                TaxableAmount = tax_line.tax_base_amount
                        TaxAmount = SubElement(tax_total, 'cbc__TaxAmount', attrib={'currencyID': tax_line.move_id.currency_id.name})
                        TaxAmount.text = str('%.2f' % round(amount, 3))
                    else:
                        tax_total = SubElement(invoice, 'cac__TaxTotal')
                        if tax_line.move_id.currency_id.id != tax_line.move_id.company_id.currency_id:
                            amount = amount + round(abs(tax_line.amount_currency), 2)
                            TaxableAmount = tax_line.tax_base_amount / ((tax_line.credit/(tax_line.amount_currency or 1)) or 1)
                        else:
                            amount = amount + round(abs(tax_line.credit), 2)
                            TaxableAmount = tax_line.tax_base_amount
                        TaxAmount = SubElement(tax_total, 'cbc__TaxAmount', attrib={'currencyID': tax_line.move_id.currency_id.name})
                        TaxAmount.text = str('%.2f' % round(amount, 2))
                    # if TaxAmount != None:
                    #     TaxAmount.text = str('%.2f' % amount)
                    # else:
                    #     TaxAmount = SubElement(tax_total, 'cbc__TaxAmount', attrib={'currencyID': tax_line.move_id.currency_id.name})
                    #     TaxAmount.text = str('%.2f' % round(amount, 2))
    
                    ts = SubElement(tax_total, 'cac__TaxSubtotal')
                    SubElement(ts, 'cbc__TaxableAmount', attrib={'currencyID': tax_line.move_id.currency_id.name}).text = str('%.2f' % round(abs(TaxableAmount), 2))
                    if tax_line.credit > 0.0:
                        SubElement(ts, 'cbc__TaxAmount', attrib={'currencyID': tax_line.move_id.currency_id.name}).text = str('%.2f' % round(abs(amount), 2))
                    else:
                        SubElement(ts, 'cbc__TaxAmount', attrib={'currencyID': tax_line.move_id.currency_id.name}).text = str('%.2f' % round(abs(amount), 2))
                    tc = SubElement(ts, 'cac__TaxCategory')
                    if tax_line.tax_group_id.tributo_id.code in ('05', '06', '07'):
                        if tax_repartition_id:
                            SubElement(tc, 'cbc__Percent').text = str("%.3f" % float(abs(tax_repartition_id.factor_percent)))
                        else:
                            SubElement(tc, 'cbc__Percent').text = str("%.3f" % float(abs(tax_line.tax_line_id.amount)))
                    else:
                        SubElement(tc, 'cbc__Percent').text = str("%.2f" % float(abs(tax_line.tax_line_id.amount)))
                    tsc = SubElement(tc, 'cac__TaxScheme')
                    SubElement(tsc, 'cbc__ID').text = tax_line.tax_group_id.tributo_id.code
                    SubElement(tsc, 'cbc__Name').text = tax_line.tax_group_id.tributo_id.name
                    code = tax_line.tax_group_id.code
        return

    def get_amount_exclude(self, invoice_id):
        self._cr.execute(''' select price_subtotal from account_invoice_line where id not in (SELECT DISTINCT(lt.invoice_line_id) 
                                        FROM  account_invoice_line_tax lt
                                        INNER JOIN account_invoice_line l on l.id=lt.invoice_line_id
                                        WHERE l.invoice_id=%s) and invoice_id=%s ''', (invoice_id.id,invoice_id.id))
        amount_iva = self._cr.fetchone()
        if amount_iva and amount_iva[0]:
            return amount_iva[0]
        else:
            return 0.0

    def _lmt(self, lmt):
        # SubElement(lmt, 'cbc__LineExtensionAmount', attrib={'currencyID': self.invoice_id.currency_id.name}).text = str('%.2f' % round(self.invoice_id.amount_untaxed, 2))
        if self.invoice_id.currency_id.id == self.invoice_id.company_id.currency_id.id:
            SubElement(lmt, 'cbc__LineExtensionAmount', attrib={'currencyID': self.invoice_id.company_id.currency_id.name}).text = str('%.2f' % round(self.invoice_id.amount_untaxed, 2))
        else:
            SubElement(lmt, 'cbc__LineExtensionAmount', attrib={'currencyID': self.invoice_id.company_id.currency_id.name}).text = str('%.2f' % round((self.invoice_id.amount_untaxed*self.invoice_id.invoice_rate), 2))

        amount_untaxed = self.invoice_id.amount_untaxed
        tax_total = 0.00
        base_total = 0.00
        taxes_id = self.env['move.line.tax'].search([('move_id', '=', self.invoice_id.id)], order="id asc")
        for tax in taxes_id:
            if not tax.tax_id.tax_group_id:
                continue
            if not tax.tax_id.tax_group_id.tributo_id:
                continue
            if tax.tax_id.tax_group_id.tributo_id.code in ('01',):
                tax_total += abs(tax.amount)
                base_total += tax.base
        CodImp1 = '01'
        VrImp1 = 0.0
        for tax_line in self.invoice_id.line_ids:
            if tax_line.tax_line_id and tax_line.tax_group_id:
                if tax_line.tax_group_id and not tax_line.tax_group_id.tributo_id.code:
                    continue
                if tax_line.tax_group_id.tributo_id.code == CodImp1:
                    if tax_line.move_id.currency_id.id != tax_line.move_id.company_id.currency_id.id:
                        VrImp1 += round(abs(tax_line.amount_currency), 2)
                    else:
                        if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
                            VrImp1 += round(abs(tax_line.debit), 2)
                        else:
                            VrImp1 += round(abs(tax_line.credit), 2)


        diff = VrImp1 - tax_total
        if (VrImp1 - tax_total) < 1:
            tax_total = VrImp1
        TaxExclusiveAmount = abs(base_total)
        TaxInclusiveAmount = amount_untaxed + tax_total
        if self.invoice_id.currency_id.id ==self.invoice_id.company_id.currency_id.id:
            SubElement(lmt, 'cbc__TaxExclusiveAmount', attrib={'currencyID': self.invoice_id.currency_id.name}).text = str('%.2f' % round(TaxExclusiveAmount, 2))
            SubElement(lmt, 'cbc__TaxInclusiveAmount', attrib={'currencyID': self.invoice_id.currency_id.name}).text = str('%.2f' % round(TaxInclusiveAmount, 2))
            SubElement(lmt, 'cbc__PrepaidAmount', attrib={'currencyID': self.invoice_id.currency_id.name}).text = str('%.2f' % round(0, 2))
            SubElement(lmt, 'cbc__PayableAmount', attrib={'currencyID': self.invoice_id.currency_id.name}).text = str('%.2f' % round(TaxInclusiveAmount, 2))
        else:
            SubElement(lmt, 'cbc__TaxExclusiveAmount', attrib={'currencyID': self.invoice_id.company_id.currency_id.name}).text = str('%.2f' % round((TaxExclusiveAmount*self.invoice_id.invoice_rate), 2))
            SubElement(lmt, 'cbc__TaxInclusiveAmount', attrib={'currencyID': self.invoice_id.company_id.currency_id.name}).text = str('%.2f' % round((TaxInclusiveAmount*self.invoice_id.invoice_rate), 2))
            SubElement(lmt, 'cbc__PrepaidAmount', attrib={'currencyID': self.invoice_id.company_id.currency_id.name}).text = str('%.2f' % round(0, 2))
            SubElement(lmt, 'cbc__PayableAmount', attrib={'currencyID': self.invoice_id.company_id.currency_id.name}).text = str('%.2f' % round((TaxInclusiveAmount*self.invoice_id.invoice_rate), 2))




    def _lineas_detalle(self, Invoice):
        line_number = 1
        discount_line = 1
        tax_fe=1        
        if self.invoice_id.currency_id and self.invoice_id.company_id and self.invoice_id.currency_id != self.invoice_id.company_id.currency_id:
            currency_id = self.invoice_id.currency_id.with_context(date=self.invoice_id.invoice_date)
        for line_invoice in self.invoice_id.invoice_line_ids:
            line = SubElement(Invoice, 'cac__InvoiceLine')
            no_product = False
            if line_invoice.product_id.default_code == 'NO_PRODUCT':
                no_product = True
            if self.invoice_id.type_operation.code=='11':
                SubElement(line, 'cbc__ID', schemeID='1').text = str(line_number)
            else:
                SubElement(line, 'cbc__ID').text = str(line_number)
            if line_invoice.product_id.is_aiu:
                SubElement(line, 'cbc__Note').text = 'Contrato de servicios AIU por concepto de:'
            else:
                SubElement(line, 'cbc__Note').text = 'Bienes Cubiertos'
            qty = round(line_invoice.quantity, 4)
            if not no_product:
                SubElement(line, 'cbc__InvoicedQuantity', unitCode='NIU').text = str(qty)
            if qty == 0 and not no_product:
                SubElement(line, 'cbc__InvoicedQuantity', unitCode='NIU').text = str(1)
                raise ValidationError('La cantidad en la linea de la factura NO puede ser menor que 0')

            # if not no_product:
            if line_invoice.move_id.currency_id.id == line_invoice.move_id.company_id.currency_id.id:
                SubElement(line, 'cbc__LineExtensionAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str('%.2f' % round(line_invoice.price_subtotal, 2))
            else:
                SubElement(line, 'cbc__LineExtensionAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str('%.2f' % round((line_invoice.price_subtotal*line_invoice.move_id.invoice_rate), 2))
            PricingReference = SubElement(line, 'cac__PricingReference')
            AlternativeConditionPrice = SubElement(PricingReference, 'cac__AlternativeConditionPrice')
            SubElement(AlternativeConditionPrice, 'cbc__PriceAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str(round(line_invoice.price_unit, 6))
            SubElement(AlternativeConditionPrice, 'cbc__PriceTypeCode').text = str(1)
            SubElement(AlternativeConditionPrice, 'cbc__PriceType').text = str('Valor comercial')

            delivery = SubElement(line, 'cac__Delivery')
            delivery_location = SubElement(delivery, 'cac__DeliveryLocation')
            SubElement(delivery_location, 'cbc__ID')
            if line_invoice.discount != 0:
                price_unit = line_invoice.price_unit * (1 - (line_invoice.discount or 0.0) / 100.0)
                total_discount = round(line_invoice.price_unit * line_invoice.discount / 100.0 * line_invoice.quantity, 2)
                base_discount = round(line_invoice.price_unit * line_invoice.quantity, 2)
                allowancecharge = SubElement(line, 'cac__AllowanceCharge')
                SubElement(allowancecharge, 'cbc__ID').text = str(discount_line)
                SubElement(allowancecharge, 'cbc__ChargeIndicator').text = 'false'
                SubElement(allowancecharge, 'cbc__AllowanceChargeReason').text = 'Descuento por cliente frecuente'
                SubElement(allowancecharge, 'cbc__MultiplierFactorNumeric').text = str('%.2f' % round(line_invoice.discount, 2))
                SubElement(allowancecharge, 'cbc__Amount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(total_discount, 2))
                SubElement(allowancecharge, 'cbc__BaseAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(base_discount, 2))
                discount_line = discount_line + 1
            price_unit = line_invoice.price_unit * (1 - (line_invoice.discount or 0.0) / 100.0)
            # taxes = line_invoice.invoice_line_tax_ids.compute_all(price_unit, self.invoice_id.currency_id, line_invoice.quantity, product=line_invoice.product_id, partner=line_invoice.move_id.partner_id)['taxes']
            # tax_key = []
            # for line_tax in self.invoice_id.tax_line_ids:
            #     tax_key.append(line_tax.tax_id.id)

            taxes_id = self.env['move.line.tax'].search([('line_id', '=', line_invoice.id)], order="id asc")
            for i in range(2):
                for tax in taxes_id:
                    if not tax.tax_id.tax_group_id:
                        continue
                    if not tax.tax_id.tax_group_id.tributo_id:
                        continue
                    round_curr = self.invoice_id.currency_id.round
                    if i == 0:
                        if tax.tax_id.tax_group_id.tributo_id.code in ('05', '06', '07'):
                            continue
                    if i == 1:
                        #if tax.tax_id.tax_group_id.tributo_id.code not in ('05', '06'):
                        if tax.tax_id.tax_group_id.tributo_id.code not in ('05', '06', '07'):
                            continue
                    val_amount = round(abs(tax.amount), 2)
                    if tax.tax_id.tax_group_id.tributo_id.code in ('07'):
                        val_amount = round(abs(tax.amount), 3)
                    if tax.tax_id.tax_group_id.tributo_id.code in ('05', '06', '07'):
                        taxtotal = SubElement(line, 'cac__WithholdingTaxTotal')
                    else:
                        taxtotal = SubElement(line, 'cac__TaxTotal')
                    if abs(tax.amount) > 0.0:
                        SubElement(taxtotal, 'cbc__TaxAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % val_amount)
                    tax_subtotal = SubElement(taxtotal, 'cac__TaxSubtotal')
                    SubElement(tax_subtotal, 'cbc__TaxableAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(tax.base, 2))
                    if abs(tax.amount) > 0.0:
                        SubElement(tax_subtotal, 'cbc__TaxAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % val_amount)
                    tax_category = SubElement(tax_subtotal, 'cac__TaxCategory')
                    v_amount = tax.tax_id.amount 
                    if tax.tax_id.tax_group_id.tributo_id.code in ('05', '06', '07'):
                        SubElement(tax_category, 'cbc__Percent').text = str("%.3f" % float(abs(v_amount)))
                    else:
                        SubElement(tax_category, 'cbc__Percent').text = str("%.2f" % float(abs(v_amount)))
                    tax_scheme = SubElement(tax_category, 'cac__TaxScheme')
                    SubElement(tax_scheme, 'cbc__ID').text = tax.tax_id.tax_group_id.tributo_id.code or ''
                    SubElement(tax_scheme, 'cbc__Name').text = tax.tax_id.tax_group_id.tributo_id.name or ''

            item = SubElement(line, 'cac__Item')
            SubElement(item, 'cbc__Description').text = self._acortar_str(line_invoice.name, 1000)
            seller_item = SubElement(item, 'cac__SellersItemIdentification')
            SubElement(seller_item, 'cbc__ID')
            item_identificaction = SubElement(item, 'cac__AdditionalItemIdentification')
            SubElement(item_identificaction, 'cbc__ID')
            price = SubElement(line, 'cac__Price')
            # Anexo 1.9
            if line_invoice.move_id.currency_id.id == line_invoice.move_id.company_id.currency_id.id:
                SubElement(price, 'cbc__PriceAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str(round(line_invoice.price_unit, 6))
            else:
                SubElement(price, 'cbc__PriceAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str(round((line_invoice.price_unit*line_invoice.move_id.invoice_rate), 6))
            SubElement(price, 'cbc__BaseQuantity', unitCode='NIU').text = str(qty)
            line_number = line_number + 1

    def _PaymentExchangeRate(self, invoice):
        PaymentExchangeRate = SubElement(invoice, 'cac__PaymentExchangeRate')
        # Anexo 1.9
        SubElement(PaymentExchangeRate, 'cbc__SourceCurrencyCode').text = self.invoice_id.company_id.currency_id.name
        SubElement(PaymentExchangeRate, 'cbc__SourceCurrencyBaseRate').text = str(self.invoice_id.invoice_rate)
        SubElement(PaymentExchangeRate, 'cbc__TargetCurrencyCode').text = self.invoice_id.currency_id.name
        SubElement(PaymentExchangeRate, 'cbc__TargetCurrencyBaseRate').text = '1.00'
        SubElement(PaymentExchangeRate, 'cbc__CalculationRate').text = str(self.invoice_id.invoice_rate)
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = self.einvoice_date.replace(tzinfo=tz).strftime(formato)
        SubElement(PaymentExchangeRate, 'cbc__Date').text = fecha_factura[:10]

    def generate_invoice_xml(self, taxInclude=False, MntExe=0):
        Invoice = Element('Invoice', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:Invoice-2', 'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2', 
           'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2', 
           'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#', 
           'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2', 
           'xmlns__sts': 'http://www.dian.gov.co/contratos/facturaelectronica/v1/Structures', 
           'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#', 
           'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#', 
           'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance', 
           'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:Invoice-2 http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-Invoice-2.1.xsd'})
        UBLExtensions = SubElement(Invoice, 'ext__UBLExtensions')
        self._rangos(UBLExtensions)
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')
        if self.invoice_id.currency_id.id != self.invoice_id.company_id.currency_id.id:
            DescuentoDetalleCop = 0.0
            RecargoDetalleCop = 0.0
            TotalBrutoFacturaCop = 0.0
            TotIvaCop = 0.0
            TotIncCop = 0.0
            TotBolCop = 0.0
            ImpOtroCop = 0.0
            MntImpCop = 0.0
            MntDctoCop = 0.0
            MntRcgoCop = 0.0
            ReteIcaCop = 0.0
            ReteIvaCop = 0.0
            ReteFueCop = 0.0
            TotAnticiposCop = 0.0
            extennsionusd = SubElement(UBLExtensions, 'ext__UBLExtension')
            ExtensionContentUSD = SubElement(extennsionusd, 'ext__ExtensionContent')
            CustomTagGeneral = SubElement(ExtensionContentUSD, 'CustomTagGeneral')
            TotalesCop = SubElement(CustomTagGeneral, 'TotalesCop')
            SubElement(TotalesCop, 'FctConvCop').text = str('%.2f' % round(self.invoice_id.invoice_rate, 2))
            SubElement(TotalesCop, 'MonedaCop').text = self.invoice_id.currency_id.name
            SubElement(TotalesCop, 'SubTotalCop').text = str('%.2f' % round(self.invoice_id.amount_untaxed, 2))
            SubElement(TotalesCop, 'DescuentoDetalleCop').text = str('%.2f' % round(abs(DescuentoDetalleCop), 2))
            SubElement(TotalesCop, 'RecargoDetalleCop').text = str('%.2f' % round(abs(RecargoDetalleCop), 2))
            SubElement(TotalesCop, 'TotalBrutoFacturaCop').text = str('%.2f' % round(self.invoice_id.amount_untaxed, 2))
            SubElement(TotalesCop, 'TotIvaCop').text = str('%.2f' % round(abs(TotIvaCop), 2))
            SubElement(TotalesCop, 'TotIncCop').text = str('%.2f' % round(abs(TotIncCop), 2))
            SubElement(TotalesCop, 'TotBolCop').text = str('%.2f' % round(abs(TotBolCop), 2))
            SubElement(TotalesCop, 'ImpOtroCop').text = str('%.2f' % round(abs(ImpOtroCop), 2))
            SubElement(TotalesCop, 'MntImpCop').text = str('%.2f' % round(abs(MntImpCop), 2))
            SubElement(TotalesCop, 'TotalNetoFacturaCop').text = str('%.2f' % round(self.invoice_id.amount_total, 2))
            SubElement(TotalesCop, 'MntDctoCop').text = str('%.2f' % round(abs(MntDctoCop), 2))
            SubElement(TotalesCop, 'MntRcgoCop').text = str('%.2f' % round(abs(MntRcgoCop), 2))
            SubElement(TotalesCop, 'VlrPagarCop').text = str('%.2f' % round(self.invoice_id.amount_total, 2))
            SubElement(TotalesCop, 'ReteFueCop').text = str('%.2f' % round(abs(ReteFueCop), 2))
            SubElement(TotalesCop, 'ReteIvaCop').text = str('%.2f' % round(abs(ReteIvaCop), 2))
            SubElement(TotalesCop, 'ReteIcaCop').text = str('%.2f' % round(abs(ReteIcaCop), 2))
            SubElement(TotalesCop, 'TotAnticiposCop').text = str('%.2f' % round(abs(TotAnticiposCop), 2))

        SubElement(Invoice, 'cbc__UBLVersionID').text = 'UBL 2.1'
        if not self.invoice_id.type_operation.code:
            raise ValidationError('Debe configurar el tipo de operación')            
        SubElement(Invoice, 'cbc__CustomizationID').text = self.invoice_id.type_operation.code
        SubElement(Invoice, 'cbc__ProfileID').text = 'DIAN 2.1: Factura Electrónica de Venta'
        SubElement(Invoice, 'cbc__ProfileExecutionID').text = self.company_id.connection_id.type
        SubElement(Invoice, 'cbc__ID').text = self.invoice_id.name
        # uuid = SubElement(Invoice, 'cbc__UUID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        uuid = SubElement(Invoice, 'cbc__UUID', schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = self.einvoice_date.replace(tzinfo=tz).strftime(formato)
        # fecha_factura='2024-05-07 21:58:00'
        SubElement(Invoice, 'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(Invoice, 'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'
        itc = SubElement(Invoice, 'cbc__InvoiceTypeCode', attrib={'listAgencyID': '195', 'listAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)', 'listSchemeURI': 'http://www.dian.gov.co/contratos/facturaelectronica/v1/InvoiceType'})
        if self.company_id.currency_id.id == self.invoice_id.currency_id.id:
            itc.text = str(self.invoice_id.journal_id.type_document_id.ecode)
        else:
            itc.text = '02'
        SubElement(Invoice, 'cbc__Note').text = self.invoice_id.narration or ''
        SubElement(Invoice, 'cbc__DocumentCurrencyCode').text = self.invoice_id.company_id.currency_id.name
        line_count = self.env['account.move.line'].search([('move_id', '=', self.invoice_id.id),('exclude_from_invoice_tab', '=', False)])
        SubElement(Invoice, 'cbc__LineCountNumeric').text = str(len(line_count))
        if self.invoice_id.ref:
            OrderReference = SubElement(Invoice, 'cac__OrderReference')
            SubElement(OrderReference, 'cbc__ID').text = self.invoice_id.ref
            SubElement(OrderReference, 'cbc__IssueDate').text = fecha_factura[:10]
        self._party_supplier(Invoice)
        self._party_customer(Invoice)
        self._payment_means(Invoice)
        if self.invoice_id.company_id.currency_id.name != self.invoice_id.currency_id.name:
            self._PaymentExchangeRate(Invoice)  
        self._tax_totals(Invoice)
        lmt = SubElement(Invoice, 'cac__LegalMonetaryTotal')
        self._lmt(lmt)
        self._lineas_detalle(Invoice)
        uuid.text = self._cufe()
        xmlstr = etree.tostring(Invoice, method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')
        invoice_signed = self.firmar_facturae(xmlstr)
        seq = self.invoice_id.company_id.connection_id.sequence_id._next()
        if not seq:
            ValidationError('Debe configurar la sequencia')
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(10)
        prefix = self.invoice_id.journal_id.type_document_id.code_prefix_file
        if not prefix:
            raise ValidationError('No se ha encontrado el codigo prefijo del tipo de documento.')
        
        archive_xml = prefix + self.invoice_id.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        prefix = prefix.replace('face', 'ws')
        prefix = 'z'
        archive_zip = prefix + self.invoice_id.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.zip'
        self.filename = archive_zip
        return (
         invoice_signed, archive_xml)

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
        self.url_dian_invoice = 'https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey='+self.code_cufe
        xmldoc = minidom.parseString((response.text).encode('utf-8'))
        if response.ok:
            for line in self.bug_ids:
                if line.type == 'response':
                    line.unlink()

            if self.company_id.connection_id.type == '2':
                if xmldoc.getElementsByTagName('c:Success') and xmldoc.getElementsByTagName('c:Success')[0].firstChild.nodeValue == 'false':
                    self.state = 'error'
                    self.dian_receipt = xmldoc.getElementsByTagName('c:ProcessedMessage')[0].firstChild.nodeValue
                if xmldoc.getElementsByTagName('b:ZipKey') and not xmldoc.getElementsByTagName('c:ProcessedMessage'):
                    self.track_id = xmldoc.getElementsByTagName('b:ZipKey')[0].firstChild.nodeValue
                    self.state = 'send'
                    self.dian_receipt = 'Documento enviado para validaciones'
                if xmldoc.getElementsByTagName('GetStatusZipResponse'):
                    if xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName('b:IsValid')[0].firstChild.nodeValue == 'false':
                        self.state = 'error'
                        if xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild:
                            self.dian_receipt = xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.nodeValue
                            errores = xmldoc.getElementsByTagName('b:ErrorMessage')[0]
                            for node in errores.childNodes:
                                line = node.firstChild.nodeValue.split(',')
                                self.env['eresponse.bugs'].create({'send_id': self.id, 
                                   'type': 'response', 
                                   'code': line[0].replace('Regla: ', ''), 
                                   'description': line[1]})

                        elif xmldoc.getElementsByTagName('b:StatusDescription'):
                            for elem in xmldoc.getElementsByTagName('b:StatusDescription'):
                                self.dian_receipt = elem.firstChild.data

                    if xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName('b:IsValid')[0].firstChild.nodeValue == 'true':
                        for line in self.bug_ids:
                            line.unlink()
                        response_document_xml, name_response_document = self.generate_application_response_xml()
                        self.response_document_xml = response_document_xml
                        self.name_response_document = name_response_document
                        attached_document_xml, name_attached_document = self.generate_attached_document_xml()
                        self.attached_document_xml = attached_document_xml
                        self.attachedxml = name_attached_document
                        self.state = 'done'
                        self.url_dian_invoice = 'https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey='+self.code_cufe
                        errores = xmldoc.getElementsByTagName('b:ErrorMessage')[0]                             
                        self.dian_receipt = xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.nodeValue

                        filename = self.name + '.xml'
                        data = self.xml_document
                        data_attach = {'name': filename, 
                        'datas': data and base64.encodestring(bytes(bytearray(data, encoding='utf-8'))) or None, 
                        'store_fname': filename, 
                        'description': 'Factura-E XML ' + self.name, 
                        'res_model': 'account.move', 
                        'res_id': self.invoice_id.id}

                        # recibo_id = self.env['account.invoice.portal'].create({'invoice_id': self.invoice_id.id})
            if self.company_id.connection_id.type == '1':
                xml_response = etree.fromstring(response.text)
                IsValid = xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName('b:IsValid')[0].firstChild.data == 'true'
                StatusMessage = xmldoc.getElementsByTagName('b:StatusMessage') and xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.data
                StatusDescription = xmldoc.getElementsByTagName('b:StatusDescription') and xmldoc.getElementsByTagName('b:StatusDescription')[0].firstChild.data
                XmlDocumentKey = xmldoc.getElementsByTagName('b:XmlDocumentKey') and xmldoc.getElementsByTagName('b:XmlDocumentKey')[0].firstChild.data
                if IsValid:
                    for line in self.bug_ids:
                        line.unlink()                    
                    response_document_xml, name_response_document = self.generate_application_response_xml()
                    self.response_document_xml = response_document_xml
                    self.name_response_document = name_response_document
                    attached_document_xml, name_attached_document = self.generate_attached_document_xml()
                    self.attached_document_xml = attached_document_xml
                    self.attachedxml = name_attached_document
                    self.state = 'done'
                    self.url_dian_invoice = 'https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey='+self.code_cufe
                else:
                    self.state = 'error'
                self.dian_receipt = StatusDescription
                self.track_id = XmlDocumentKey
                if xmldoc.getElementsByTagName('b:ErrorMessage')[0].firstChild:
                    errores = xmldoc.getElementsByTagName('b:ErrorMessage')[0]
                    for node in errores.childNodes:
                        line = node.firstChild.nodeValue.split(',')
                        self.env['eresponse.bugs'].create({'send_id': self.id, 
                           'type': 'response', 
                           'code': line[0].replace('Regla: ', ''), 
                           'description': line[1]})

        else:
            self.state = 'error'
            self.dian_receipt = 'El servicio web no responde correctamente. C\xc3\xb3digo respuesta ' + response.status_code
        # self.invoice_id.dian_message = self.dian_receipt
        # self.invoice_id.dian_result = self.state

    def send_xml(self):
        self.ensure_one()
        values = {}
        if self.company_id.connection_id.type == '1':
            XML_send = SendBillSync['body']
            SOAP_action = SendBillSync['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            XML_send = SendTestSetAsync['body']
            SOAP_action = SendTestSetAsync['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return
        sio = BytesIO()
        zf = ZipFile(sio, 'a')
        zf.writestr(self.name, self.xml_document.encode('UTF-8'))
        zf.close()
        sio.seek(0)
        file_zip = sio.getvalue()
        document_b64 = base64.b64encode(file_zip).decode('UTF-8')
        self.file_zip = file_zip
        values['zip_fileName'] = self.filename
        values['zip_data'] = document_b64
        values['TestSetId'] = self.company_id.connection_id.test_set_id

        XML_send = XML_send % values


        self.send(XML_send, SOAP_action, WS_URL)
     
    def get_xml_file(self):
        """
        Funcion para descargar el xml
        """
        return {'type': 'ir.actions.act_url', 
           'url': ('/download/xml/envio/{}').format(self.id), 
           'target': 'self'}
           

    def get_zip_file(self):
        """
        Funcion para descargar el zip 
        """
        return {'type': 'ir.actions.act_url', 
           'url': ('/download/zip/envio/{}').format(self.id), 
           'target': 'self'}

    def get_xml_file_attachment(self):
        """
        Funcion para descargar el xml en el sistema local del usuario
        """
        if not self.attached_document_xml:
            raise ValidationError('¡Error! El documento no tiene Attached Document.')
        self.attached_document_xml = self.attached_document_xml.replace('&lt;', '<')
        self.attached_document_xml = self.attached_document_xml.replace('&gt;', '>')
        return {'type': 'ir.actions.act_url', 
           'url': ('/download/attachment/envio/{}').format(self.id), 
           'target': 'self'}

    @api.model
    def _generate_signature_ref0(self, data_xml_document, document_repository, password):
        template_basic_data_fe_xml = data_xml_document
        template_basic_data_fe_xml = etree.tostring(etree.fromstring(template_basic_data_fe_xml), method="c14n", exclusive=False,with_comments=False,inclusive_ns_prefixes=None)
        data_xml_sha256 = hashlib.new('sha256', template_basic_data_fe_xml)
        data_xml_digest = data_xml_sha256.digest()
        data_xml_signature_ref_zero = base64.b64encode(data_xml_digest)
        return data_xml_signature_ref_zero

    @api.model
    def _update_signature(self, template_signature_data_xml, data_xml_signature_ref_zero, data_public_certificate_base, 
                                data_xml_keyinfo_base, data_xml_politics, 
                                data_xml_SignedProperties_base, data_xml_SigningTime, dian_constants,
                                data_xml_SignatureValue, data_constants_document):
        data_xml_signature = template_signature_data_xml % {'data_xml_signature_ref_zero' : data_xml_signature_ref_zero,                                        
                                        'data_public_certificate_base' : data_public_certificate_base,
                                        'data_xml_keyinfo_base' : data_xml_keyinfo_base,
                                        'data_xml_politics' : data_xml_politics,
                                        'data_xml_SignedProperties_base' : data_xml_SignedProperties_base,
                                        'data_xml_SigningTime' : data_xml_SigningTime, 
                                        'CertDigestDigestValue' : dian_constants['CertDigestDigestValue'],
                                        'IssuerName' : dian_constants['IssuerName'], 
                                        'SerialNumber' : dian_constants['SerialNumber'],
                                        'SignatureValue' : data_xml_SignatureValue,
                                        'identifier' : data_constants_document['identifier'],
                                        'identifierkeyinfo' : data_constants_document['identifierkeyinfo'],                                        
                                        }
        return data_xml_signature

    def _generate_SignatureValue(self, document_repository, password, data_xml_SignedInfo_generate):
        data_xml_SignatureValue_c14n = etree.tostring(etree.fromstring(data_xml_SignedInfo_generate), method="c14n", exclusive=False, with_comments=False)
        archivo_key = document_repository+'/Certificado.pfx'
        try:
            key = crypto.load_pkcs12(open(archivo_key, 'rb').read(), password)  
        except Exception as ex:
            raise UserError(tools.ustr(ex))
        try:
            signature = crypto.sign(key.get_privatekey(), data_xml_SignatureValue_c14n, 'sha256')               
        except Exception as ex:
            raise UserError(tools.ustr(ex))
        SignatureValue = base64.b64encode(signature) 
        archivo_pem = document_repository+'/913366.pem'
        pem = crypto.load_certificate(crypto.FILETYPE_PEM, open(archivo_pem, 'rb').read())
        try:
            validacion = crypto.verify(pem, signature, data_xml_SignatureValue_c14n, 'sha256')
        except:
            raise ValidationError("Firma no fué validada exitosamente")

        return SignatureValue

    def _generate_zip_content(self, FileNameXML, FileNameZIP, data_xml_document, document_repository):
        # Almacena archvio XML
        xml_file = document_repository +'/' + FileNameXML
        f = open (xml_file,'w')
        f.write(data_xml_document)
        f.close()
        # Comprime archvio XML
        zip_file = document_repository + '/' + FileNameZIP
        zf = zipfile.ZipFile(zip_file, mode="w")
        try:
            zf.write(xml_file, compress_type=compression)
        finally:
            zf.close()
        # Obtiene datos comprimidos
        data_xml = zip_file
        data_xml = open(data_xml,'r')
        data_xml = data_xml.read()
        contenido_data_xml_b64 = base64.b64encode(data_xml)
        return contenido_data_xml_b64

    def get_amount_tax(self, codeImp):
        amount_tax=0.0
        for tax in self.invoice_id.tax_line_ids:
            if tax.tax_id.tax_group_id.einvoice_code==codeImp:
                amount_tax+=tax.amount
        return amount_tax

    def action_einvoice_send(self):
        return self.write({'state': 'send'})

    def action_einvoice_cancel(self):
        self.code_cufe = None
        self.answer_id = None
        self.xml_file_name = None
        self.zip_file_name = None
        self.response_message_dian = None
        self.technical_message_dian = None
        self.QR_code = None
        return self.write({'state': 'no_send'})

    def action_einvoice_draft(self):
        self.answer_id = None
        self.code_cufe = None
        return self.write({'state': 'draft'})

    @api.model
    def _get_date_timezone(self):
        format = '%Y-%m-%d %H:%M:%S'
        time_zone = pytz.timezone('America/Bogota')
        einvoice_date = self.einvoice_date.now(time_zone).strftime(format)
        einvoice_format = einvoice_date.replace('-', '').replace(':', '').replace(' ', '')
        return einvoice_format

    def generate_xml_fe(self):
        for document in self:
            if document.invoice_id.type in ('out_invoice', 'out_refund'):
                template_id = self.env['xml.template'].search([('function', '=', document.invoice_id.type),('active','=',True)])
                if not template_id:
                    raise ValidationError( _("There is no XML template defined for '%s'") % document.invoice_id.type)
                if document.invoice_id.type=='out_invoice':
                    type='F'
                elif document.invoice_id.type=='out_refund':
                    type='C'
                else:
                    type='D'
                xml = template_id.generate_xml(template_id, self, document.invoice_id, document.invoice_id.partner_id)
                template_id.attach_xml(template_id, attach_to=document.invoice_id, xml=xml, name=str(type) + str(document.invoice_id.number)+ ".xml",
                                         fname=str(type) + str(document.invoice_id.number), description=str(document.invoice_id.comment))

    def get_status_validation(self):
        self.ensure_one()
        values = {}
        if self.company_id.connection_id.type == '1':
            values['trackId'] = self.code_cufe
            XML_send = GetStatus['body']
            SOAP_action = GetStatus['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            values['trackId'] = self.track_id
            XML_send = GetStatusZip['body']
            SOAP_action = GetStatusZip['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return
        XML_send = XML_send % values
        self.send(XML_send, SOAP_action, WS_URL)

    def _rangos_nota(self, rangos):
        exten = SubElement(rangos, 'ext__UBLExtension')
        content = SubElement(exten, 'ext__ExtensionContent')
        dianExt = SubElement(content, 'sts__DianExtensions')
        inv_sec = SubElement(dianExt, 'sts__InvoiceSource')
        SubElement(inv_sec, 'cbc__IdentificationCode', attrib={'listAgencyID': '6', 'listAgencyName': 'United Nations Economic Commission for Europe', 'listSchemeURI': 'urn:oasis:names:specification:ubl:codelist:gc:CountryIdentificationCode-2.1'}).text = 'CO'
        sp = SubElement(dianExt, 'sts__SoftwareProvider')
        SubElement(sp, 'sts__ProviderID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.company_id.partner_id.vat
        SubElement(sp, 'sts__SoftwareID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = self.company_id.connection_id.software_code
        SubElement(dianExt, 'sts__SoftwareSecurityCode', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = str(self._ssc())
        aut_pro = SubElement(dianExt, 'sts__AuthorizationProvider')
        SubElement(aut_pro, 'sts__AuthorizationProviderID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)', 'schemeID': '4', 'schemeName': '31'}).text = '800197268'
        if not self.code_qr:
            self._get_barcode_img()
        SubElement(dianExt, 'sts__QRCode').text = self.code_qr or ''        

    def _party_supplier_note(self, Invoice):
        company_partner = self.company_id.partner_id
        if not company_partner.l10n_latam_identification_type_id.code_dian:
            raise ValidationError('El tipo de identificación %s no tiene código DIAN en el tercero de la compañía' % (
                company_partner.l10n_latam_identification_type_id.name,))
        if not company_partner.vat:
            raise ValidationError('El tercero de la compañía no tiene configurado el número de identificación %s ' % (
                company_partner.name,))        
        if company_partner.dv_code < 0 and not company_partner.dv_code:
            raise ValidationError('El tercero %s no presenta digito de velificacin' % (
             company_partner.name,))
        asp = SubElement(Invoice, 'cac__AccountingSupplierParty')
        aac = SubElement(asp, 'cbc__AdditionalAccountID')
        aac.text = '1'
        party = SubElement(asp, 'cac__Party')
        pn = SubElement(party, 'cac__PartyName')
        SubElement(pn, 'cbc__Name').text = company_partner.name
        pl = SubElement(party, 'cac__PhysicalLocation')
        addr = SubElement(pl, 'cac__Address')
        if not company_partner.city_id:
            raise ValidationError('El tercero de la compañía no tiene configurado la ciudad %s ' % (
                company_partner.name,))           
        SubElement(addr, 'cbc__ID').text = company_partner.city_id.code
        SubElement(addr, 'cbc__CityName').text = company_partner.city_id.name
        if company_partner.zip:
            SubElement(addr, 'cbc__PostalZone').text = company_partner.zip or ''
        SubElement(addr, 'cbc__CountrySubentity').text = company_partner.city_id.state_id.name
        SubElement(addr, 'cbc__CountrySubentityCode').text = company_partner.city_id.state_id.code
        addrl = SubElement(addr, 'cac__AddressLine')
        if not company_partner.street:
            raise ValidationError('El tercero de la compañía no tiene configurada una dirección %s ' % (
                company_partner.name,))           
        SubElement(addrl, 'cbc__Line').text = company_partner.street
        addrc = SubElement(addr, 'cac__Country')
        if not company_partner.country_id:
            raise ValidationError('El tercero de la compañía no tiene configurado el país %s ' % (
                company_partner.name,))          
        SubElement(addrc, 'cbc__IdentificationCode').text = company_partner.country_id and company_partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = company_partner.country_id.name
        pts = SubElement(party, 'cac__PartyTaxScheme')
        SubElement(pts, 'cbc__RegistrationName').text = company_partner.name
        if not self.company_id.partner_id.l10n_latam_identification_type_id.code_dian:
            raise ValidationError(u'El tipo de documento %s no presenta código de DIAN' % (
             self.company_id.partner_id.l10n_latam_identification_type_id.name,))            
        SubElement(pts, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.company_id.partner_id.vat
        obligaciones = ''
        for obl in company_partner.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code
        if not company_partner.obligation_ids:
            raise ValidationError(u'El tercero %s no presenta responsabilidades fiscales' % (
             company_partner.name,))
        SubElement(pts, 'cbc__TaxLevelCode', listName='05' or '').text = obligaciones
        reg_addr = SubElement(pts, 'cac__RegistrationAddress')
        SubElement(reg_addr, 'cbc__ID').text = company_partner.city_id.code
        SubElement(reg_addr, 'cbc__CityName').text = company_partner.city_id.name
        SubElement(reg_addr, 'cbc__CountrySubentity').text = company_partner.state_id.name
        SubElement(reg_addr, 'cbc__CountrySubentityCode').text = company_partner.state_id.code
        addr_line = SubElement(reg_addr, 'cac__AddressLine')
        SubElement(addr_line, 'cbc__Line').text = company_partner.street
        addrc = SubElement(reg_addr, 'cac__Country')
        SubElement(addrc, 'cbc__IdentificationCode').text = company_partner.country_id and company_partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = company_partner.country_id.name
        if not company_partner.property_account_position_id:
            raise ValidationError(u'El tercero %s no presenta un re9gimen asociado' % (
             company_partner.name,))
        tax_scheme = SubElement(pts, 'cac__TaxScheme')
        SubElement(tax_scheme, 'cbc__ID').text = '01'
        SubElement(tax_scheme, 'cbc__Name').text = 'IVA'
        ple = SubElement(party, 'cac__PartyLegalEntity')
        SubElement(ple, 'cbc__RegistrationName').text = company_partner.name or ''
        SubElement(ple, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.company_id.partner_id.vat
        cor_reg_sch = SubElement(ple, 'cac__CorporateRegistrationScheme')
        SubElement(cor_reg_sch, 'cbc__ID').text = self.invoice_id.journal_id.sequence_id.dian_resolution_ids.resolution_prefix or ''
        SubElement(cor_reg_sch, 'cbc__Name').text = self.company_id.company_registry or ''
        contacto = SubElement(party, 'cac__Contact')
        SubElement(contacto, 'cbc__Name')
        SubElement(contacto, 'cbc__Telephone')
        if company_partner.email:
            SubElement(contacto, 'cbc__ElectronicMail').text = company_partner.email or ''
        SubElement(contacto, 'cbc__Note').text = self.invoice_id.narration or ''

    def _party_customer_note(self, Invoice):
        partner = self.invoice_id.partner_id
        if partner.dv_code < 0 and not partner.dv_code:
            raise ValidationError(u'El tercero %s no presenta digito de velificacin' % (
             partner.name,))
        if not partner.l10n_latam_identification_type_id.code_dian:
            raise ValidationError('El tipo de identificación %s no tiene código DIAN en el cliente' % (
                partner.l10n_latam_identification_type_id.name,))
        if not partner.vat:
            raise ValidationError('El cliente no tiene configurado el número de identificación %s ' % (
                partner.name,))           
        asp = SubElement(Invoice, 'cac__AccountingCustomerParty')
        aac = SubElement(asp, 'cbc__AdditionalAccountID')
        aac.text = partner.type_company
        party = SubElement(asp, 'cac__Party')

        if partner.type_company == '2':
            pi = SubElement(party, 'cac__PartyIdentification')
            pi_id = SubElement(pi, 'cbc__ID', schemeName='13')
            pi_id.text = partner.vat

        party_name = SubElement(party, 'cac__PartyName')
        SubElement(party_name, 'cbc__Name').text = partner.name
        if not partner.city_id.code:
            raise ValidationError(u'El cliente %s no presenta una ciudad asociada' % (
             partner.name,))
        if not partner.country_id:
            raise ValidationError(u'El cliente %s no presenta un paeds asociado' % (
             partner.name,))
        if not partner.vat:
            raise ValidationError(u'El cliente %s no presenta nfamero de identificacin' % (
             partner.name,))
        pl = SubElement(party, 'cac__PhysicalLocation')
        addr = SubElement(pl, 'cac__Address')
        # if self.company_id.currency_id.id == self.invoice_id.currency_id.id:
        SubElement(addr, 'cbc__ID').text = partner.city_id.code
        SubElement(addr, 'cbc__CityName').text = partner.city_id.name
        if partner.zip:
            SubElement(addr, 'cbc__PostalZone').text = partner.zip or ''
        SubElement(addr, 'cbc__CountrySubentity').text = partner.state_id.name
        SubElement(addr, 'cbc__CountrySubentityCode').text = partner.state_id.code
        # else:
        #     SubElement(addr, 'cbc__CityName').text = partner.state_id.name
        addrl = SubElement(addr, 'cac__AddressLine')
        SubElement(addrl, 'cbc__Line').text = partner.street or ''
        addrc = SubElement(addr, 'cac__Country')
        SubElement(addrc, 'cbc__IdentificationCode').text = partner.country_id and partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = partner.country_id.name

        pts = SubElement(party, 'cac__PartyTaxScheme')
        if not partner.property_account_position_id and self.company_id.currency_id.id == self.invoice_id.currency_id.id:
            raise ValidationError(u'El cliente %s no presenta un re9gimen asociado' % (
             partner.name,))
        if not partner.obligation_ids and self.invoice_id.company_id.currency_id.id == self.invoice_id.currency_id.id:
            raise ValidationError(u'El tercero %s no presenta responsabilidades fiscales' % (
             partner.name,))
        SubElement(pts, 'cbc__RegistrationName').text = partner.name
        SubElement(pts, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(partner.dv_code) or '', schemeName=partner.l10n_latam_identification_type_id.code_dian).text = partner.vat
        obligaciones = ''
        for obl in partner.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code

        SubElement(pts, 'cbc__TaxLevelCode', listName='05' or '').text = obligaciones
        reg_addr = SubElement(pts, 'cac__RegistrationAddress')
        # if self.company_id.currency_id.id == self.invoice_id.currency_id.id:
        SubElement(reg_addr, 'cbc__ID').text = partner.city_id.code
        SubElement(reg_addr, 'cbc__CityName').text = partner.city_id.name
        SubElement(reg_addr, 'cbc__CountrySubentity').text = partner.city_id.name
        SubElement(reg_addr, 'cbc__CountrySubentityCode').text = partner.state_id.code
        # else:
        #     SubElement(reg_addr, 'cbc__CityName').text = partner.city_id.name
        addr_line = SubElement(reg_addr, 'cac__AddressLine')
        SubElement(addr_line, 'cbc__Line').text = partner.street or ''
        addrc = SubElement(reg_addr, 'cac__Country')
        SubElement(addrc, 'cbc__IdentificationCode').text = partner.country_id and partner.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = partner.country_id.name
        tax_scheme = SubElement(pts, 'cac__TaxScheme')
        SubElement(tax_scheme, 'cbc__ID').text = '01'
        SubElement(tax_scheme, 'cbc__Name').text = 'IVA'
        ple = SubElement(party, 'cac__PartyLegalEntity')
        SubElement(ple, 'cbc__RegistrationName').text = partner.name or ''
        SubElement(ple, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(partner.dv_code) or '', schemeName=partner.l10n_latam_identification_type_id.code_dian).text = partner.vat
        contacto = SubElement(party, 'cac__Contact')
        SubElement(contacto, 'cbc__Name')
        SubElement(contacto, 'cbc__Telephone').text = partner.phone or ''
        if partner.email:
            SubElement(contacto, 'cbc__ElectronicMail').text = partner.email or ''
        SubElement(contacto, 'cbc__Note').text = self.invoice_id.narration or ''

    def _lineas_nota(self, Invoice):
        line_number = 1
        discount_line = 1
        tax_fe=1
        if self.invoice_id.currency_id and self.invoice_id.company_id and self.invoice_id.currency_id != self.invoice_id.company_id.currency_id:
            currency_id = self.invoice_id.currency_id.with_context(date=self.invoice_id.invoice_date)
        for line_invoice in self.invoice_id.invoice_line_ids:
            if self.invoice_id.journal_id.type_document_id.document_type == 'credit_note':
                line = SubElement(Invoice, 'cac__CreditNoteLine')
            else:
                line = SubElement(Invoice, 'cac__DebitNoteLine')
            no_product = False
            if line_invoice.product_id.default_code == 'NO_PRODUCT':
                no_product = True
            if self.invoice_id.type_operation.code=='11':
                SubElement(line, 'cbc__ID', schemeID='1').text = str(line_number)
            else:
                SubElement(line, 'cbc__ID').text = str(line_number)

            if line_invoice.product_id.is_aiu:
                SubElement(line, 'cbc__Note').text = 'Contrato de servicios AIU por concepto de:'
            else:
                SubElement(line, 'cbc__Note').text = 'Bienes Cubiertos'
            qty = round(line_invoice.quantity, 4)
            if self.invoice_id.journal_id.type_document_id.document_type == 'credit_note':
                SubElement(line, 'cbc__CreditedQuantity', unitCode='NIU').text = str(qty)
            else:
                SubElement(line, 'cbc__DebitedQuantity').text = str(qty)
            if qty == 0 and not no_product:
                SubElement(line, 'cbc__InvoicedQuantity', unitCode='NIU').text = str(1)
                raise ValidationError('La cantidad en la linea de la factura NO puede ser menor que 0')

            if line_invoice.move_id.currency_id.id == line_invoice.move_id.company_id.currency_id.id:
                SubElement(line, 'cbc__LineExtensionAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str('%.2f' % round(line_invoice.price_subtotal, 2))
            else:
                SubElement(line, 'cbc__LineExtensionAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str('%.2f' % round((line_invoice.price_subtotal*line_invoice.move_id.invoice_rate), 2))

            if line_invoice.discount != 0:
                price_unit = line_invoice.price_unit * (1 - (line_invoice.discount or 0.0) / 100.0)
                total_discount = round(line_invoice.price_unit * line_invoice.discount / 100.0 * line_invoice.quantity, 2)
                base_discount = round(line_invoice.price_unit * line_invoice.quantity, 2)
                allowancecharge = SubElement(line, 'cac__AllowanceCharge')
                SubElement(allowancecharge, 'cbc__ID').text = str(discount_line)
                SubElement(allowancecharge, 'cbc__ChargeIndicator').text = 'false'
                SubElement(allowancecharge, 'cbc__AllowanceChargeReason').text = 'Descuento por cliente frecuente'
                SubElement(allowancecharge, 'cbc__MultiplierFactorNumeric').text = str('%.2f' % round(line_invoice.discount, 2))
                SubElement(allowancecharge, 'cbc__Amount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(total_discount, 2))
                SubElement(allowancecharge, 'cbc__BaseAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(base_discount, 2))
                discount_line = discount_line + 1
            price_unit = line_invoice.price_unit * (1 - (line_invoice.discount or 0.0) / 100.0)
            # taxes = line_invoice.invoice_line_tax_ids.compute_all(price_unit, self.invoice_id.currency_id, line_invoice.quantity, product=line_invoice.product_id, partner=line_invoice.move_id.partner_id)['taxes']
            # tax_key = []
            # for line_tax in self.invoice_id.tax_line_ids:
            #     tax_key.append(line_tax.tax_id.id)

            taxes_id = self.env['move.line.tax'].search([('line_id', '=', line_invoice.id)], order="id asc")
            for i in range(2):
                for tax in taxes_id:
                    if not tax.tax_id.tax_group_id:
                        continue
                    if not tax.tax_id.tax_group_id.tributo_id:
                        continue
                    if i == 0:
                        if tax.tax_id.tax_group_id.tributo_id.code in ('05', '06', '07'):
                            continue
                    if i == 1:
                        if tax.tax_id.tax_group_id.tributo_id.code not in ('05', '06', '07'):
                            continue
                    round_curr = self.invoice_id.currency_id.round
                    if tax.tax_id.tax_group_id.tributo_id.code in ('05', '06', '07'):
                        if self.invoice_id.move_type == 'out_refund': # en NC no se informan tributos retenidos (WithholdingTaxTotal)
                            continue
                        taxtotal = SubElement(line, 'cac__WithholdingTaxTotal')
                    else:
                        taxtotal = SubElement(line, 'cac__TaxTotal')
                    if abs(tax.amount) > 0.0:
                        SubElement(taxtotal, 'cbc__TaxAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(abs(tax.amount), 2))
                    tax_subtotal = SubElement(taxtotal, 'cac__TaxSubtotal')
                    SubElement(tax_subtotal, 'cbc__TaxableAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(tax.base, 2))
                    if abs(tax.amount) > 0.0:
                        SubElement(tax_subtotal, 'cbc__TaxAmount', attrib={'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(abs(tax.amount), 2))
                    tax_category = SubElement(tax_subtotal, 'cac__TaxCategory')
                    if tax.tax_id.tax_group_id.tributo_id.code in ('05', '06', '07'):
                        SubElement(tax_category, 'cbc__Percent').text = str("%.3f" % float(abs(tax.tax_id.amount)))
                    else:
                        SubElement(tax_category, 'cbc__Percent').text = str("%.2f" % float(abs(tax.tax_id.amount)))
                    tax_scheme = SubElement(tax_category, 'cac__TaxScheme')
                    SubElement(tax_scheme, 'cbc__ID').text = tax.tax_id.tax_group_id.tributo_id.code or ''
                    SubElement(tax_scheme, 'cbc__Name').text = tax.tax_id.tax_group_id.tributo_id.name or ''


            item = SubElement(line, 'cac__Item')
            SubElement(item, 'cbc__Description').text = self._acortar_str(line_invoice.name, 1000)
            #standard_iden = SubElement(item, 'cac__StandardItemIdentification')
            #SubElement(standard_iden, 'cbc__ID', attrib={'schemeID': '999'}).text = 'LPITEM'
            #seller_item = SubElement(item, 'cac__SellersItemIdentification')
            #SubElement(seller_item, 'cbc__ID')
            item_identificaction = SubElement(item, 'cac__AdditionalItemIdentification')
            SubElement(item_identificaction, 'cbc__ID')

            info_cont_prov = SubElement(item, 'cac__InformationContentProviderParty')
            power_of_att = SubElement(info_cont_prov, 'cac__PowerOfAttorney')
            ag_party = SubElement(power_of_att, 'cac__AgentParty')
            party_ident = SubElement(ag_party, 'cac__PartyIdentification')
            partner = self.invoice_id.partner_id
            SubElement(party_ident, 'cbc__ID', attrib={'schemeAgencyID': '195','schemeID': str(partner.dv_code) or '', 'schemeName':partner.l10n_latam_identification_type_id.code_dian}).text = partner.vat

            price = SubElement(line, 'cac__Price')
            # Anexo 1.9
            if line_invoice.move_id.currency_id.id == line_invoice.move_id.company_id.currency_id.id:
                SubElement(price, 'cbc__PriceAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str(round(line_invoice.price_unit, 6))
            else:
                SubElement(price, 'cbc__PriceAmount', attrib={'currencyID': line_invoice.move_id.company_id.currency_id.name}).text = str(round((line_invoice.price_unit*line_invoice.move_id.invoice_rate), 6))
            SubElement(price, 'cbc__BaseQuantity', unitCode='NIU').text = str(qty)
            line_number = line_number + 1

    def _Note_xml(self, taxInclude=False, MntExe=0):
        if self.invoice_id.journal_id.type_document_id.document_type == 'credit_note':
            Invoice = Element('CreditNote', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2', 'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2', 
               'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2', 
               'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#', 
               'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2', 
               'xmlns__sts': 'http://www.dian.gov.co/contratos/facturaelectronica/v1/Structures', 
               'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#', 
               'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#', 
               'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance', 
               'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2     http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-CreditNote-2.1.xsd'})
        else:
            Invoice = Element('DebitNote', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2', 'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2', 
               'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2', 
               'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#', 
               'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2', 
               'xmlns__sts': 'http://www.dian.gov.co/contratos/facturaelectronica/v1/Structures', 
               'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#', 
               'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#', 
               'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance', 
               'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2     http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-CreditNote-2.1.xsd'})
        UBLExtensions = SubElement(Invoice, 'ext__UBLExtensions')
        self._rangos_nota(UBLExtensions)
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')
        SubElement(Invoice, 'cbc__UBLVersionID').text = 'UBL 2.1'
        if not self.invoice_id.type_operation:
            raise ValidationError(u'No ha definido un tipo de operation')
        # SubElement(Invoice, 'cbc__CustomizationID').text = self.invoice_id.type_operation.code
        SubElement(Invoice, 'cbc__CustomizationID').text = '20'
        SubElement(Invoice, 'cbc__ProfileID').text = 'DIAN 2.1: Nota Crédito de Factura Electrónica de Venta'
        SubElement(Invoice, 'cbc__ProfileExecutionID').text = self.company_id.connection_id.type
        if not self.invoice_id.invoice_orig_id:
            raise ValidationError(u'No tiene una factura asociada a la nota %s' % (
             self.invoice_id.name,))
        if not self.invoice_id.note_concept:
            raise ValidationError(u'No ha definido un tipo de nota en %s' % (
             self.invoice_id.name,))
        SubElement(Invoice, 'cbc__ID').text = self.invoice_id.name
        uuid = SubElement(Invoice, 'cbc__UUID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=self.company_id.connection_id.type, schemeName='CUDE-SHA384')
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        obj_datetime = self.einvoice_date
        # obj_datetime = datetime.strptime(self.einvoice_date, formato)
        fecha_nota = self.einvoice_date.replace(tzinfo=tz).strftime(formato)
        SubElement(Invoice, 'cbc__IssueDate').text = fecha_nota[:10]
        SubElement(Invoice, 'cbc__IssueTime').text = fecha_nota[11:] + '-05:00'
        SubElement(Invoice, 'cbc__CreditNoteTypeCode').text = str(self.invoice_id.journal_id.type_document_id.ecode)
        SubElement(Invoice, 'cbc__Note').text = self.invoice_id.narration or 'Devolucion'
        # SubElement(Invoice, 'cbc__DocumentCurrencyCode', attrib={'listAgencyID': '6', 'listAgencyName': 'United Nations Economic Commission for Europe', 'listSchemeURI': 'urn:oasis:names:specification:ubl:codelist:gc:CountryIdentificationCode-2.1'}).text = self.invoice_id.currency_id.name
                # Anexo 1.9
        SubElement(Invoice, 'cbc__DocumentCurrencyCode').text = self.invoice_id.company_id.currency_id.name

        line_count = self.env['account.move.line'].search([('move_id', '=', self.invoice_id.id),('exclude_from_invoice_tab', '=', False)])
        SubElement(Invoice, 'cbc__LineCountNumeric').text = str(len(line_count))
        DiscrepancyResponse = SubElement(Invoice, 'cac__DiscrepancyResponse')
        SubElement(DiscrepancyResponse, 'cbc__ReferenceID')
        SubElement(DiscrepancyResponse, 'cbc__ResponseCode', attrib={'listName': 'concepto de notas credito', 'listSchemeURI': 'http://www.dian.gov.co/micrositios/fac_electronica/documentos/Anexo_Tecnico_001_Formatos_de_los_Documentos_XML_de_Facturacion_Electron.pdf', 'name': self.invoice_id.note_concept.name}).text = self.invoice_id.note_concept.name
        if self.invoice_id.invoice_orig_id:
            factura = self.invoice_id.invoice_orig_id
            BillingReference = SubElement(Invoice, 'cac__BillingReference')
            InvoiceDocumentReference = SubElement(BillingReference, 'cac__InvoiceDocumentReference')
            SubElement(InvoiceDocumentReference, 'cbc__ID', attrib={'schemeName': 'numero de la factura a anular'}).text = factura.name
            if not factura.einvoice_document.code_cufe:
                raise ValidationError('La factura origen %s no tiene CUFE' % (
                factura.code_cufe,))                
            SubElement(InvoiceDocumentReference, 'cbc__UUID', attrib={'schemeName': 'CUFE-SHA384'}).text = factura.einvoice_document.code_cufe
            formato = '%Y-%m-%d %H:%M:%S'
            tz = pytz.timezone('America/Bogota')
            # obj_datetime = datetime.strptime(factura.einvoice_document.einvoice_date, formato)
            fecha_factura = factura.einvoice_document.einvoice_date.replace(tzinfo=tz).strftime(formato)
            SubElement(InvoiceDocumentReference, 'cbc__IssueDate').text = fecha_factura[:10]
        self._party_supplier_note(Invoice)
        self._party_customer_note(Invoice)
        self._payment_means(Invoice)
        if self.company_id.currency_id.name != self.invoice_id.currency_id.name:
            self._PaymentExchangeRate(Invoice)
        self._tax_totals(Invoice)
        if self.invoice_id.journal_id.type_document_id.document_type == 'credit_note':
            lmt = SubElement(Invoice, 'cac__LegalMonetaryTotal')
        else:
            lmt = SubElement(Invoice, 'cac__RequestedMonetaryTotal')
        self._lmt(lmt)
        self._lineas_nota(Invoice)
        uuid.text = self._cufe()
        xmlstr = etree.tostring(Invoice, method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')
        invoice_signed = self.firmar_facturae(xmlstr)
        seq = self.company_id.connection_id.sequence_id._next()
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(10)
        prefix = self.invoice_id.journal_id.type_document_id.code_prefix_file
        archive_xml = prefix + self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        archive_zip = prefix + self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.zip'
        self.filename = archive_zip
        return (
         invoice_signed, archive_xml)

    def firmar_facturae_attachment(self, xml_facturae):

        def _sign_file(cert, password, request):
            min = 1
            max = 99999
            signature_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5'
            signed_properties_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-signedprops'
            key_info_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-keyinfo'
            reference_id = 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-ref0'
            object_id = 'Object%05d' % random.randint(min, max)
            xades = 'http://uri.etsi.org/01903/v1.3.2#'
            algoritm = 'http://www.w3.org/2001/04/xmlenc#sha256'
            sig_policy_identifier = 'https://facturaelectronica.dian.gov.co/politicadefirma/v2/politicadefirmav2.pdf'
            sig_policy_hash_value = 'dMoMvtcG5aIzgYo0tIsSQeVJBDnUnfSOfBpxXrmor0Y='
            root = etree.fromstring(request.encode('utf-8'))
            sign = xmlsig.template.create(c14n_method=xmlsig.constants.TransformInclC14N, sign_method=xmlsig.constants.TransformRsaSha256, name=signature_id, ns='ds')
            key_info = xmlsig.template.ensure_key_info(sign, name=key_info_id)
            x509_data = xmlsig.template.add_x509_data(key_info)
            xmlsig.template.x509_data_add_certificate(x509_data)
            p12 = crypto.load_pkcs12(base64.decodestring(self.company_id.connection_id.certificate_id.cert_file), self.company_id.connection_id.certificate_id.cert_pass)
            priv_key = crypto.dump_privatekey(crypto.FILETYPE_PEM, p12.get_privatekey())
            certificate1 = p12.get_certificate()
            certificate1_pem = crypto.dump_certificate(crypto.FILETYPE_PEM, p12.get_certificate())
            ref = xmlsig.template.add_reference(sign, xmlsig.constants.TransformSha256, name=reference_id, uri=None)
            xmlsig.template.add_reference(sign, xmlsig.constants.TransformSha256, uri='#' + key_info_id)
            xmlsig.template.add_reference(sign, xmlsig.constants.TransformSha256, uri='#' + signed_properties_id, uri_type='http://uri.etsi.org/01903#SignedProperties')
            xmlsig.template.add_transform(ref, xmlsig.constants.TransformEnveloped)
            object_node = etree.SubElement(sign, etree.QName(xmlsig.constants.DSigNs, 'Object'))
            qualifying_properties = etree.SubElement(object_node, etree.QName(xades, 'QualifyingProperties'), nsmap={'xades': xades, 'xades141': 'http://uri.etsi.org/01903/v1.4.1#'}, attrib={'Target': '#' + signature_id})
            signed_properties = etree.SubElement(qualifying_properties, etree.QName(xades, 'SignedProperties'), attrib={'Id': signed_properties_id})
            signed_signature_properties = etree.SubElement(signed_properties, etree.QName(xades, 'SignedSignatureProperties'))
            now = datetime.now()
            fecha_actual = now.isoformat()
            formato = '%Y-%m-%dT%H:%M:%S'
            tz = pytz.timezone('America/Bogota')
            fecha_envio = datetime.now(tz).strftime(formato)
            fecha_envio = fecha_envio + '-05:00'
            etree.SubElement(signed_signature_properties, etree.QName(xades, 'SigningTime')).text = fecha_envio
            signing_certificate = etree.SubElement(signed_signature_properties, etree.QName(xades, 'SigningCertificate'))
            signing_certificate_cert1 = etree.SubElement(signing_certificate, etree.QName(xades, 'Cert'))
            cert_digest1 = etree.SubElement(signing_certificate_cert1, etree.QName(xades, 'CertDigest'))
            etree.SubElement(cert_digest1, etree.QName(xmlsig.constants.DSigNs, 'DigestMethod'), attrib={'Algorithm': algoritm})
            hash_cert1 = hashlib.sha256(crypto.dump_certificate(crypto.FILETYPE_ASN1, certificate1))
            etree.SubElement(cert_digest1, etree.QName(xmlsig.constants.DSigNs, 'DigestValue')).text = base64.b64encode(hash_cert1.digest())
            issuer_serial1 = etree.SubElement(signing_certificate_cert1, etree.QName(xades, 'IssuerSerial'))
            etree.SubElement(issuer_serial1, etree.QName(xmlsig.constants.DSigNs, 'X509IssuerName')).text = 'C=CO,L=Bogota D.C.,O=Andes SCD.,OU=Division de certificacion entidad final,CN=CA ANDES SCD S.A. Clase II,1.2.840.113549.1.9.1=#1614696e666f40616e6465737363642e636f6d2e636f'
            etree.SubElement(issuer_serial1, etree.QName(xmlsig.constants.DSigNs, 'X509SerialNumber')).text = str(certificate1.get_serial_number())
            signature_policy_identifier = etree.SubElement(signed_signature_properties, etree.QName(xades, 'SignaturePolicyIdentifier'))
            signature_policy_id = etree.SubElement(signature_policy_identifier, etree.QName(xades, 'SignaturePolicyId'))
            sig_policy_id = etree.SubElement(signature_policy_id, etree.QName(xades, 'SigPolicyId'))
            etree.SubElement(sig_policy_id, etree.QName(xades, 'Identifier')).text = sig_policy_identifier
            sig_policy_hash = etree.SubElement(signature_policy_id, etree.QName(xades, 'SigPolicyHash'))
            etree.SubElement(sig_policy_hash, etree.QName(xmlsig.constants.DSigNs, 'DigestMethod'), attrib={'Algorithm': algoritm})
            hash_value = sig_policy_hash_value
            etree.SubElement(sig_policy_hash, etree.QName(xmlsig.constants.DSigNs, 'DigestValue')).text = hash_value
            signer_role = etree.SubElement(signed_signature_properties, etree.QName(xades, 'SignerRole'))
            claimed_roles = etree.SubElement(signer_role, etree.QName(xades, 'ClaimedRoles'))
            etree.SubElement(claimed_roles, etree.QName(xades, 'ClaimedRole')).text = 'third party'
            ctx = xmlsig.SignatureContext()
            ctx.x509 = p12.get_certificate().to_cryptography()
            ctx.public_key = ctx.x509.public_key()
            ctx.private_key = p12.get_privatekey().to_cryptography_key()
            root.append(sign)
            uri_tag = True
            for e in root.iter():
                if e.tag == '{http://www.w3.org/2000/09/xmldsig#}SignatureValue':
                    e.set('Id', 'xmldsig-88fbfc45-3be2-4c4a-83ac-0796e1bad4c5-sigvalue')
                if uri_tag and e.tag == '{http://www.w3.org/2000/09/xmldsig#}Reference':
                    e.set('URI', '')
                    uri_tag = False

            ctx.sign(sign)
            res = ctx.verify(sign)
            return root

        tree = etree.fromstring(xml_facturae.encode('utf-8'), etree.XMLParser(remove_blank_text=True, encoding='utf-8'))
        xml_facturae = etree.tostring(tree, xml_declaration=False, encoding='UTF-8').decode('utf8')
        cert = self.company_id.connection_id.certificate_id.cert_file
        cert_password = self.company_id.connection_id.certificate_id.cert_pass
        invoice_root = _sign_file(cert, cert_password, xml_facturae)
        invoice_signed = etree.tostring(invoice_root, xml_declaration=False, encoding='UTF-8').decode('utf8')
        signature = xmlstr = invoice_signed[invoice_signed.find('<ds:Signature'):invoice_signed.find('</ds:Signature>') + 15]
        invoice_signed = invoice_signed.replace(signature, '')
        invoice_signed = invoice_signed.replace('<ext:ExtensionContent/>', '<ext:ExtensionContent>' + signature + '</ext:ExtensionContent>')
        return invoice_signed

    def generate_attached_document_xml(self):
        AttachedDocument = Element('AttachedDocument', 
            attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:AttachedDocument-2',
            'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
            'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
            'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
            'xmlns__xsd': 'http://www.w3.org/2001/XMLSchema',
            'xmlns__ccts': 'urn:un:unece:uncefact:documentation:2',
            'targetNamespace': 'urn:oasis:names:specification:ubl:schema:xsd:AttachedDocument-2',
            'elementFormDefault': 'qualified',
            'attributeFormDefault': 'unqualified',
            'version': '2.1'})

        UBLExtensions = SubElement(AttachedDocument, 'ext__UBLExtensions')
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')

        SubElement(AttachedDocument, 'cbc__UBLVersionID').text = 'UBL 2.1'
        SubElement(AttachedDocument, 'cbc__CustomizationID').text = 'Documentos adjuntos'
        SubElement(AttachedDocument, 'cbc__ProfileID').text = 'DIAN 2.1: Factura Electrónica de Venta'
        SubElement(AttachedDocument, 'cbc__ProfileExecutionID').text = '1'
        SubElement(AttachedDocument, 'cbc__ID').text = '558002'
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = self.einvoice_date.replace(tzinfo=tz).strftime(formato)
        SubElement(AttachedDocument, 'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(AttachedDocument, 'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'
        SubElement(AttachedDocument, 'cbc__DocumentType').text = 'Contenedor de Factura Electrónica'
        SubElement(AttachedDocument, 'cbc__ParentDocumentID').text = self.invoice_id.name

        SenderParty = SubElement(AttachedDocument, 'cac__SenderParty')
        PartyTaxScheme = SubElement(SenderParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxScheme, 'cbc__RegistrationName').text = self.invoice_id.company_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', schemeID=str(self.invoice_id.company_id.partner_id.dv_code), schemeName=self.invoice_id.company_id.partner_id.l10n_latam_identification_type_id.code_dian, attrib={'schemeAgencyID': '195'}).text = self.invoice_id.company_id.partner_id.vat
        company_partner = self.invoice_id.company_id.partner_id
        obligaciones = ''
        for obl in company_partner.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code       
        SubElement(PartyTaxScheme, 'cbc__TaxLevelCode').text = obligaciones
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        ReceiverParty = SubElement(AttachedDocument, 'cac__ReceiverParty')
        PartyTaxScheme = SubElement(ReceiverParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxScheme, 'cbc__RegistrationName').text = self.invoice_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195'}, schemeID=str(self.invoice_id.company_id.partner_id.dv_code), schemeName=self.invoice_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.invoice_id.partner_id.vat
        company_partner = self.invoice_id.partner_id
        obligaciones = ''
        for obl in company_partner.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code
        SubElement(PartyTaxScheme, 'cbc__TaxLevelCode').text = obligaciones
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        Attachment = SubElement(AttachedDocument, 'cac__Attachment')
        ExternalReference = SubElement(Attachment, 'cac__ExternalReference')
        SubElement(ExternalReference, 'cbc__MimeCode').text = 'text/xml'
        SubElement(ExternalReference, 'cbc__EncodingCode').text = 'UTF-8'
        SubElement(ExternalReference, 'cbc__Description').text = ('<![CDATA[<?xml version="1.0" encoding="utf-8"?>') + (self.xml_document) + (']]>')

        ParentDocumentLineReference = SubElement(AttachedDocument, 'cac__ParentDocumentLineReference')
        SubElement(ParentDocumentLineReference, 'cbc__LineID').text = '1'
        DocumentReference = SubElement(ParentDocumentLineReference, 'cac__DocumentReference')
        SubElement(DocumentReference, 'cbc__ID').text = self.invoice_id.name
        SubElement(DocumentReference, 'cbc__UUID', attrib={'schemeName': 'CUFE-SHA384'}).text = self.code_cufe
        SubElement(DocumentReference, 'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(DocumentReference, 'cbc__DocumentType').text = 'ApplicationResponse'
        Attachment = SubElement(DocumentReference, 'cac__Attachment')
        ExternalReference = SubElement(Attachment, 'cac__ExternalReference')
        SubElement(ExternalReference, 'cbc__MimeCode').text = 'text/xml'
        SubElement(ExternalReference, 'cbc__EncodingCode').text = 'UTF-8'
        SubElement(ExternalReference, 'cbc__Description').text = ('<![CDATA[<?xml version="1.0" encoding="utf-8"?>') + (self.response_document_xml) + (']]>')

        ResultOfVerification = SubElement(DocumentReference, 'cac__ResultOfVerification')
        SubElement(ResultOfVerification, 'cbc__ValidatorID').text = 'Unidad Especial Dirección de Impuestos y Aduanas Nacionales'
        SubElement(ResultOfVerification, 'cbc__ValidationResultCode').text = '02'
        SubElement(ResultOfVerification, 'cbc__ValidationDate').text = fecha_factura[:10]
        SubElement(ResultOfVerification, 'cbc__ValidationTime').text = fecha_factura[11:] + '-05:00'

        xmlstr = etree.tostring(AttachedDocument, method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')
        xmlstr = xmlstr.replace('&lt;', '<')
        xmlstr = xmlstr.replace('&gt;', '>')
        attached_document_signed = self.firmar_facturae_attachment(xmlstr)
        
        seq = self.invoice_id.company_id.connection_id.sequence_id._next()
        if not seq:
            ValidationError('Debe configurar la sequencia')        
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(8)
        prefix = 'ad'
        archive_xml = prefix + self.invoice_id.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        return (
         xmlstr, archive_xml)

    def cude(self):
        for inv in self:
            if inv.invoice_id.state in ('draft', 'cancel') or not inv.invoice_id.name:
                return
            if inv.invoice_id.journal_id.type_document_id and inv.invoice_id.journal_id.type_document_id.document_type == 'invoice' and not inv.invoice_id.journal_id.einvoice_journal:
                raise ValidationError('El diario %s no tiene asociada una resolucin de facturacin DIAN' % (inv.invoice_id.journal_id.name,))
            NumFac = inv.invoice_id.name
            if inv.einvoice_date:
                formato = '%Y-%m-%d %H:%M:%S'
                tz = pytz.timezone('America/Bogota')
                fecha_envio = inv.einvoice_date.replace(tzinfo=tz).strftime('%Y-%m-%d %H:%M:%S')
                # fecha_envio = inv.einvoice_date
                FecFac = fecha_envio.replace(' ', '') + '-05:00'
            else:
                FecFac = ''
            ValFac = str('%.2f' % round(inv.invoice_id.amount_untaxed, 2))
            CodImp1 = '01'
            CodImp2 = '04'
            CodImp3 = '03'
            VrImp1 = 0.0
            VrImp2 = 0.0
            VrImp3 = 0.0
            for tax_line in inv.invoice_id.line_ids:
                if tax_line.tax_line_id and tax_line.tax_group_id:
                    if tax_line.tax_group_id and not tax_line.tax_group_id.tributo_id.code:
                        continue
                        # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                        #  tax_line.tax_line_id.name,))
                    if tax_line.tax_group_id.tributo_id.code == CodImp1:
                        if tax_line.move_id.currency_id.id != tax_line.move_id.company_id.currency_id.id:
                            VrImp1 += round(abs(tax_line.amount_currency), 2)
                        else:
                            if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
                                VrImp1 += round(abs(tax_line.debit), 2)
                            else:
                                VrImp1 += round(abs(tax_line.credit), 2)
                    if tax_line.tax_group_id.tributo_id.code == CodImp2:
                        if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
                            VrImp2 += round(abs(tax_line.debit), 2)
                        else:
                            VrImp2 += round(abs(tax_line.credit), 2)
                    if tax_line.tax_group_id.tributo_id.code == CodImp3:
                        if self.invoice_id.journal_id.type_document_id and self.invoice_id.journal_id.type_document_id.document_type in ('debit_note', 'credit_note'):
                            VrImp3 += round(abs(tax_line.debit), 2)
                        else:
                            VrImp3 += round(abs(tax_line.credit), 2)
            ValIVA = VrImp1
            ValImp1 = str('%.2f' % round(abs(VrImp1), 2))
            ValImp2 = str('%.2f' % round(abs(VrImp2), 2))
            ValImp3 = str('%.2f' % round(abs(VrImp3), 2))
            ValTot = str('%.2f' % round((inv.invoice_id.amount_untaxed+ValIVA), 2))
            NitOFE = inv.invoice_id.company_id.vat or ''
            NumAdq = inv.invoice_id.partner_id.vat or ''
            ClTec = ''
            if inv.invoice_id.journal_id.type_document_id and inv.invoice_id.journal_id.type_document_id.document_type in ('invoice', 'invoice_export'):
                ClTec = inv.invoice_id.journal_id.sequence_id.dian_resolution_ids.technical_key
            if inv.invoice_id.journal_id.type_document_id and inv.invoice_id.journal_id.type_document_id.document_type in ('debit_note','credit_note'):
                ClTec = inv.invoice_id.company_id.connection_id.pin_software
            TipAmb = inv.invoice_id.company_id.connection_id.type
            cude = NumFac + FecFac + ValFac + CodImp1 + ValImp1 + CodImp2 + ValImp2 + CodImp3 + ValImp3 + ValTot + NitOFE + NumAdq + ClTec + TipAmb
            return cude
        return

    def _cude(self):
        cude = self.cude()
        if cude == None:
            return
        else:
            sha384 = hashlib.sha384(cude.encode('utf-8'))
            cude_vr = sha384.hexdigest()
            self.write({'code_cude': cude_vr})
            return cude_vr
            
    def generate_application_response_xml(self):
        self.code_cude = self._cude()

        ApplicationResponse = Element('ApplicationResponse', 
            attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2',
            'xmlns__cac' : 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
            'xmlns__cbc' : 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
            'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#',
            'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2', 
            'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#',
            'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#',
            'xmlns__xs': 'http://www.w3.org/2001/XMLSchema-instance',
            'xmlns__sts': 'dian:gov:co:facturaelectronica:Structures-2-1',
            'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance',
            'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2 http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-ApplicationResponse-2.1.xsd'})

        UBLExtensions = SubElement(ApplicationResponse, 'ext__UBLExtensions')
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')

        SubElement(ApplicationResponse, 'cbc__UBLVersionID').text = 'UBL 2.1'
        SubElement(ApplicationResponse, 'cbc__CustomizationID').text = '1'
        SubElement(ApplicationResponse, 'cbc__ProfileID').text = 'DIAN 2.1: ApplicationResponse 1.0 de Factura Electrónica de Venta'
        SubElement(ApplicationResponse, 'cbc__ProfileExecutionID').text = '1'
        SubElement(ApplicationResponse, 'cbc__ID').text = str(self.invoice_id.id)
        SubElement(ApplicationResponse, 'cbc__UUID', schemeName='CUDE-SHA384').text = self.code_cude
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = self.einvoice_date.replace(tzinfo=tz).strftime(formato)
        SubElement(ApplicationResponse, 'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(ApplicationResponse, 'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'

        SenderParty = SubElement(ApplicationResponse, 'cac__SenderParty')
        PartyTaxScheme = SubElement(SenderParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxScheme, 'cbc__RegistrationName').text = 'Unidad Especial Dirección de Impuestos y Aduanas Nacionales'
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID='4', schemeName=self.invoice_id.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.invoice_id.company_id.partner_id.vat
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        ReceiverParty = SubElement(ApplicationResponse, 'cac__ReceiverParty')
        PartyTaxScheme = SubElement(ReceiverParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxScheme, 'cbc__RegistrationName').text = self.invoice_id.company_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.invoice_id.company_id.partner_id.dv_code), schemeName=self.invoice_id.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.invoice_id.company_id.partner_id.vat
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        DocumentResponse = SubElement(ApplicationResponse, 'cac__DocumentResponse')
        Response = SubElement(DocumentResponse, 'cac__Response')
        SubElement(Response, 'cbc__ResponseCode').text = '02'
        SubElement(Response, 'cbc__Description').text = 'Documento validado por la DIAN'
        DocumentReference = SubElement(DocumentResponse, 'cac__DocumentReference')
        SubElement(DocumentReference, 'cbc__ID').text = self.invoice_id.name
        SubElement(DocumentReference, 'cbc__UUID', schemeName='CUFE-SHA384').text = self.code_cufe        

        LineResponse = SubElement(DocumentResponse, 'cac__LineResponse')
        LineReference = SubElement(LineResponse, 'cac__LineReference')
        SubElement(LineReference, 'cbc__LineID').text = '1'
        Response = SubElement(LineResponse, 'cac__Response')
        SubElement(Response, 'cbc__ResponseCode').text = '0000'
        SubElement(Response, 'cbc__Description').text = '0'     
        LineResponse2 = SubElement(DocumentResponse, 'cac__LineResponse')
        LineReference2 = SubElement(LineResponse2, 'cac__LineReference')
        SubElement(LineReference2, 'cbc__LineID').text = '2'
        Response2 = SubElement(LineResponse2, 'cac__Response')
        SubElement(Response2, 'cbc__ResponseCode').text = '0'
        SubElement(Response2, 'cbc__Description').text = 'La Factura electrónica'+' '+self.invoice_id.name+','+' '+ 'ha sido autorizada.'

        xmlstr = etree.tostring(ApplicationResponse, method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')
        application_response_signed = self.firmar_facturae_attachment(xmlstr)
        seq = self.invoice_id.company_id.connection_id.sequence_id._next()
        if not seq:
            ValidationError('Debe configurar la sequencia')        
        consec = int(seq)        
        sequencia = hex(consec).split('x')[1].zfill(8)
        consec = int(seq)
        prefix = 'ad'
        archive_xml = prefix + self.invoice_id.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        return (
         application_response_signed, archive_xml)

    def get_application_response_xml(self):
        for document in self:
            response_document_xml, name_response_document = document.generate_application_response_xml()
            self.response_document_xml = response_document_xml

    def get_attached_document_xml(self):
        for document in self:
            attached_document_xml, name_attached_document = document.generate_attached_document_xml()
            self.attached_document_xml = attached_document_xml
