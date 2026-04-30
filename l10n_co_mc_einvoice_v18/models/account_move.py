# -*- coding: utf-8 -*-

from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
import pytz

import random
from io import BytesIO
from zipfile import ZipFile
from xml.dom import minidom

import pem
import xmlsig
import logging
from lxml import etree
from lxml.etree import Element, SubElement
import xml.etree.ElementTree as ET

from pytz import timezone
from six import string_types
from random import randint
import zipfile

from odoo import models, fields, api, _
from odoo.addons.l10n_co_mc_einvoice_v18.models.template_xml import *
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.Signing import Signing
from odoo.addons.l10n_co_mc_einvoice_v18.REQUESTDian.SOAPSing import SOAPSing
from odoo.exceptions import AccessError, ValidationError, UserError
from odoo.tools.misc import formatLang, format_date, get_lang


_logger = logging.getLogger(__name__)

try:
    import pyqrcode
except ImportError:
    _logger.warning('Cannot import pyqrcode library ***********************')

try:
    import requests
except ImportError:
    _logger.warning("no se ha cargado requests")

try:
    import hashlib
except ImportError:
    _logger.warning('Cannot import hashlib library')

try:
    from lxml import etree
except ImportError:
    _logger.warning('Cannot import  etree')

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
except ImportError:
    _logger.warning('Cannot import OpenSSL library')

try:
    import base64
except ImportError:
    _logger.warning('Cannot import base64 library ***********************')

try:
    import uuid
except ImportError:
    _logger.warning('Cannot import uuid library')

try:
    import gzip
except ImportError:
    _logger.warning("no se ha cargado gzip ***********************")

try:
    import zlib
    compression = zipfile.ZIP_DEFLATED
except:
    compression = zipfile.ZIP_STORED


class AccountMove(models.Model):
    _inherit = 'account.move'

    posted_seq = fields.Boolean('Posted Seq', default=False, copy=False)
    einvice_form_payment_id = fields.Many2one('form.payment.einvoice',
                                              string='form payment einvoice',
                                              readonly=True,
                                              copy=False,
                                              states={'draft': [
                                                  ('readonly', False)
                                              ]})
    einvice_payment_id = fields.Many2one('mode.payment.einvoice',
                                         string='mode payment einvoice',
                                         readonly=True,
                                         copy=False,
                                         states={'draft': [
                                             ('readonly', False)
                                         ]})
    einvoice_document = fields.Many2one('einvoice.document',
                                        string='eInvoice Document',
                                        copy=False,
                                        readonly=True,
                                        states={'draft': [
                                            ('readonly', False)
                                        ]})
    note_concept = fields.Many2one('notes.concept', string='Notes Concept')
    answer_id = fields.Many2one('answer.message', string='Answer Message')
    state_dian_document = fields.Selection(string="DIAN status",
                                           related='einvoice_document.state',
                                           store=True,
                                           copy=False,
                                           readonly=True,
                                           states={'draft': [
                                               ('readonly', False)
                                           ]})
    code_cufe = fields.Char(string="CUFE",
                            related='einvoice_document.code_cufe',
                            store=True,
                            copy=False,
                            readonly=True,
                            states={'draft': [('readonly', False)]})
    cufe_no_format = fields.Char(string="CUFE",
                            related='einvoice_document.cufe_no_format',
                            store=True,
                            copy=False,
                            readonly=True,
                            states={'draft': [('readonly', False)]})
    type_document_id = fields.Many2one('type.edocument',
                                       string='DIAN Document',
                                       store=True,
                                       copy=False,
                                       readonly=True,
                                       states={'draft': [('readonly', False)]},
                                       help="Documents required by the DIAN")
    answer_message = fields.Char('Answer', copy=False,)
    type_operation = fields.Many2one('type.operation', string='Operation Type', copy=False,)
    method_send = fields.Selection(selection=[
        ('manual', 'Manual'),
        ('auto', 'Automatic')
    ], string='Method Send', default='manual', copy=False,)
    einvoice_journal = fields.Boolean(related='journal_id.einvoice_journal')
    document_type = fields.Selection(
        related='journal_id.type_document_id.document_type')
    invoice_orig_id = fields.Many2one('account.move',
                                      ondelete='cascade',
                                      index=True,
                                      copy=False,
                                      string='Origin Invoice')
    dian_receipt = fields.Text(string='Receive message',
                               copy=False,
                               related='einvoice_document.dian_receipt',
                               readonly=False,
                               states={'Done': [('readonly', False)],
                                       'Rejected': [('readonly', False)]})
    invoice_rate = fields.Float(
        string='Invoice Rate',
        digits=(12, 2),
        default=0,
        copy=False,
        help="Use to compute values with the new currency rate.\n"
        "No to use in currency change option.",
        tracking=True)
    is_different_currency = fields.Boolean(
        compute="_compute_is_different_currency")
    invoice_date = fields.Date(tracking=True,
                               default=fields.Date.context_today, copy=False,)
    filename_recep = fields.Char(string='Nombre del archivo 030', required=False, copy=False, readonly=True, states={
                                 'draft': [('readonly', False)]})
    file_zip_ds = fields.Binary(string='Archivo ZIP', copy=False,)
    xml_envio_ds = fields.Text(string='XML Eviado', required=False, readonly=True, copy=False, states={
                               'draft': [('readonly', False)]})
    bug_ds_ids = fields.One2many(
        'eresponse.bugs', 'send_ds_id', string='Errores DS', copy=False,)
    dian_receipt_ds = fields.Text(string='Mensaje recepci', copy=False, readonly=False, states={
                                  'Done': [('readonly', False)], 'Rejected': [('readonly', False)]})
    track_ds_id = fields.Char(string='Track DS ID', required=False, copy=False, readonly=True, states={
                              'draft': [('readonly', False)]})
    state_event = fields.Selection([
        ('na', 'N/A'),
        ('error', 'No CUFE'),
        ('registered', 'Registered'),
        ('received', 'Received'),
        ('reception', 'Reception of Goods or Services'),
        ('accepted', 'Accepted'),
        ('tacitlyaccepted', 'Tacitly Accepted'),
        ('refused', 'Refused')], default='na', copy=False,)
    url_dian_invoice = fields.Char(
        'URL', related='einvoice_document.url_dian_invoice')
    url_dian_bill = fields.Char('URL', copy=False,)
    cufe_bill = fields.Char('CUFE', readonly=False, copy=False,)
    recep_date = fields.Datetime(
        'Fecha y hora', readonly=True, help='Date of Invoice with Time Zone', copy=False)
    xml_document_recep = fields.Text(
        string='Contenido XML 030', copy=False, readonly=True)
    name_recep = fields.Char('File recep Name', copy=False)
    dian_receipt_recep = fields.Text(string='Mensaje recepción', copy=False)
    track_recep_id = fields.Char(string='Track ID', copy=False, required=False, readonly=True, states={
                                 'draft': [('readonly', False)]})
    events_list = fields.One2many(
        'einvoice.event', 'account_move_id', string='Event list', copy=False)
    texes_list = fields.One2many(
        'move.line.tax', 'move_id', string='Taxes list', copy=False,)
    einvice_form_type_id = fields.Selection(
        related='invoice_payment_term_id.einvice_form_payment_id.type', string='Formas de Pago')
    cude_application = fields.Char('CUDE Application', readonly=False, copy=False)
    event = fields.Many2one('type.edocument', string='Type EDocument', copy=False)
    bug_ids = fields.One2many(related='einvoice_document.bug_ids', copy=False)
    color = fields.Integer('Color Index', compute="change_colore_on_kanban", copy=False,)
    code_event = fields.Selection([
        ('0', '0'),
        ('030', '030 Documento electrónico tipo ApplicationResponse ‐ Acuse de recibo de Factura Electrónica de Venta'),
        ('031', '031 Documento electrónico tipo ApplicationResponse ‐ Reclamo de la Factura Electrónica de Venta'),
        ('032', '032 Documento electrónico tipo ApplicationResponse ‐ Recibo del bien o prestación del servicio'),
        ('033', '033 Documento electrónico tipo ApplicationResponse ‐ Aceptación expresa'),
        ('034', '034 Documento electrónico tipo ApplicationResponse ‐ Aceptación Tácita'),
    ], string='Code event', copy=False, readonly=True, default='0')

    def change_colore_on_kanban(self):
        for record in self:
            if record.event:
                color = record.event.color
            else:
                color = 0
            record.color = color

    def get_generate_event(self):
        for record in self:
            vals = {
                'account_move_id': record.id,
                'cufe': record.code_cufe,
                'event': record.event.id,
                'state_event': record.state_event,
            }

            event_exist = self.env['einvoice.event'].search([('account_move_id', '=', record.id), 
                                                                ('state_event', '=', record.state_event)], order="id asc", limit=1)


            if record.state_event == 'na' and record.code_cufe:
                raise ValidationError('A Esta factura no le aplican eventos')
            elif record.state_event == 'na' and not record.code_cufe:
                raise ValidationError(
                    'Debe ingresar un CUFE y consultarlo para continuar')
            elif record.state_event == 'registered':
                if event_exist:
                    if event_exist.state == 'draft':
                        event_exist.get_received_bill()
                    if event_exist.state == 'send':
                        record.state_event = 'received'
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '032')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                else:
                    einvoice_event = self.env['einvoice.event'].create(vals)
                    einvoice_event.get_received_bill()
            elif record.state_event == 'received':
                if event_exist:
                    if event_exist.state == 'draft':
                        event_exist.get_reception_bill()
                    if event_exist.state == 'send':
                        record.state_event = 'reception'
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '033')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                else:
                    einvoice_event = self.env['einvoice.event'].create(vals)
                    einvoice_event.get_reception_bill()
            elif record.state_event == 'reception':
                _logger.warning('****** event reception ***********************')
                return self.action_wizard_generate_event()
            else:
                return True

    def get_generate_event_done(self):
        event_id = self.env['type.edocument'].search(
            [('event_type', '=', '033')], order="id asc", limit=1)        
        for record in self:
            vals = {
                'account_move_id': self.id,
                'cufe': self.code_cufe,
                'event': event_id.id,
                'state_event': self.state_event,
            }
            if record.state_event == 'na' and record.code_cufe:
                raise ValidationError('A Esta factura no le aplican eventos')
            elif record.state_event == 'na' and not record.code_cufe:
                raise ValidationError(
                    'Debe ingresar un CUFE y consultarlo para continuar')
            elif record.state_event == 'reception':
                einvoice_event = self.env['einvoice.event'].create(vals)
                einvoice_event.get_reception_bill()
            else:
                return True

    def get_generate_event_reject(self):
        event_exist = self.env['einvoice.event'].search([('account_move_id', '=', self.id), 
                                                            ('state_event', '=', self.state_event)], order="id asc", limit=1)

        event_id = self.env['type.edocument'].search(
            [('ecode', '=', '031')], order="id asc", limit=1)        
        for record in self:
            vals = {
                'account_move_id': self.id,
                'cufe': self.code_cufe,
                'event': event_id.id,
                'state_event': self.state_event,
            }
            if record.state_event == 'na' and record.code_cufe:
                raise ValidationError('A Esta factura no le aplican eventos')
            elif record.state_event == 'na' and not record.code_cufe:
                raise ValidationError(
                    'Debe ingresar un CUFE y consultarlo para continuar')
            elif record.state_event == 'reception':
                if event_exist:
                    if event_exist.state == 'draft':
                        event_exist.get_reception_bill_reject()
                    if event_exist.state == 'send':
                        record.state_event = 'refused'
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '031')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                else:
                    einvoice_event = self.env['einvoice.event'].create(vals)
                    einvoice_event.get_reception_bill_reject()
            else:
                return True

    def action_wizard_generate_event(self):
        return {
            'name': 'Aceptar / Rechazar Factura',
            #'view_type': 'form',
            'view_mode': 'form',
            'res_model': 'wizard.generate.event',
            'type': 'ir.actions.act_window',
            #'target': 'new',
            'context': self._context
        }                

    @api.depends('company_id', 'move_type')
    def _compute_suitable_journal_ids(self):
        for m in self:
            if m.move_type in ('out_invoice', 'out_refund'):
                journal_type = 'sale'
            elif m.move_type in ('in_invoice', 'in_refund'):
                journal_type = 'purchase'
            else:
                journal_type = 'general'
            company_id = m.company_id.id or self.env.company.id
            domain = [
                ('company_id', '=', company_id),
                ('type', '=', journal_type)]
            m.suitable_journal_ids = self.env['account.journal'].search(domain)

    @api.depends("currency_id")
    def _compute_is_different_currency(self):
        """
        If the invoice currency is different from the company currency,
        then the invoice is in a different currency.
        """
        for invoice in self:
            invoice.is_different_currency = (
                invoice.currency_id != invoice.company_currency_id
            )

    @api.onchange('partner_id', 'company_id')
    def _onchange_partner_id(self):
        parent_onchange = getattr(super(AccountMove, self), '_onchange_partner_id', None)
        res = parent_onchange() if parent_onchange else {}
        self.einvice_payment_id = self.partner_id.einvice_payment_id
        self.type_operation = self.partner_id.type_operation
        self.einvice_form_payment_id = self.partner_id.\
            property_payment_term_id.einvice_form_payment_id
        self.type_operation_ds = self.partner_id.type_operation_ds
        return res

    @api.onchange('journal_id')
    def _onchange_journal(self):
        parent_onchange = getattr(super(AccountMove, self), '_onchange_journal', None)
        res = parent_onchange() if parent_onchange else {}
        self.type_document_id = self.journal_id.type_document_id
        self.method_send = self.journal_id.method_send
        return res

    def action_invoice_sent(self):
        self.ensure_one()
        if not self.state_dian_document == 'done':
            raise ValidationError(
                'Para poder enviar e imprimir la factura debe enviar la factura a la DIAN')
        template = self.env.ref(
            'l10n_co_mc_einvoice_v18.email_template_einvoice', raise_if_not_found=False)
        self._get_or_create_einvoice_zip_attachment()
        return super(AccountMove, self.with_context(
            default_mail_template_id=template.id if template else False,
        )).action_invoice_sent()

    def _get_or_create_einvoice_zip_attachment(self):
        self.ensure_one()
        if not self.einvoice_document or not self.einvoice_document.filename:
            return self.env['ir.attachment']

        attachment_ids_search = self.env['ir.attachment'].search([('res_model', '=', 'account.move'),
                                                                  ('res_id', '=', self.id)])
        existe = attachment_ids_search.filtered(
            lambda x: x.name == self.einvoice_document.filename)
        if existe:
            return existe[:1]

        adjuntos_extras = False
        file_zip1 = False
        if attachment_ids_search:
            sio1 = BytesIO()
            zf1 = ZipFile(sio1, 'a')
            for attachment in attachment_ids_search:
                pdf_name = '%s.pdf' % self.name
                xml_name = ('%s' % self.einvoice_document.name).replace(' ', '_')
                if attachment.name not in (pdf_name, xml_name):
                    zf1.writestr(attachment.name, base64.b64decode(attachment.datas))
                    adjuntos_extras = True
            zf1.close()
            sio1.seek(0)
            file_zip1 = sio1.getvalue()

        report = self.env['ir.actions.report']._get_report_from_name(
            'account.report_invoice_with_payments')
        sio = BytesIO()
        zf = ZipFile(sio, 'a')
        name_xml = ('%s%s' % (self.type_document_id.code_prefix_file, self.einvoice_document.name[2:]))
        report_name = name_xml.replace('.xml', '')
        name_xml = name_xml.replace(self.type_document_id.code_prefix_file, 'ad')
        xml_content = self.einvoice_document.attached_document_xml or self.einvoice_document.xml_document
        zf.writestr(name_xml, xml_content.encode('UTF-8'))
        zf.writestr('%s.pdf' % report_name, report._render_qweb_pdf(self.ids)[0])
        if adjuntos_extras:
            zf.writestr('extras.zip', file_zip1)
        zf.close()
        sio.seek(0)
        encoded_data = base64.b64encode(sio.getvalue())

        return self.env['ir.attachment'].create({
            'name': self.einvoice_document.filename,
            'res_name': self.einvoice_document.filename,
            'datas': encoded_data,
            'res_model': 'account.move',
            'res_id': self.id,
            'mimetype': 'application/zip',
        })

    def _recompute_currency_lines(self):
        currency = self.currency_id or self.company_id.currency_id

        if self.is_invoice(include_receipts=True) and hasattr(self, '_get_lines_onchange_currency'):
            for line in self._get_lines_onchange_currency():
                line.currency_id = currency
                line._onchange_currency()
        else:
            for line in self.line_ids:
                line._onchange_currency()

        recompute_dynamic_lines = getattr(self, '_recompute_dynamic_lines', None)
        if recompute_dynamic_lines:
            recompute_dynamic_lines(recompute_tax_base_amount=True)

    @api.onchange('date', 'currency_id')
    def _onchange_currency(self):
        currency = self.currency_id or self.company_id.currency_id
        self.invoice_rate = self._get_invoice_rate(currency)
        self._recompute_currency_lines()

    @api.onchange('invoice_rate')
    def _onchange_invoice_rate(self):
        invoice_rate = self.invoice_rate
        ctx = self.env.context.copy()
        ctx['invoice_rate'] = invoice_rate
        move = self.with_context(check_move_validity=False)

        for line in move.line_ids:
            balance = line.amount_currency
            line.debit = balance * invoice_rate if balance > 0.0 else 0.0
            line.credit = -balance * invoice_rate if balance < 0.0 else 0.0

    # -------------------------------------------------------------------------

    def button_draft(self):
        res = super(AccountMove, self).button_draft()
        if self.einvoice_document and self.state_dian_document == 'done':
            msg = _("Cancellation is not allowed because the invoice"
                    "has already been sent to the DIAN!")
            raise ValidationError(msg)
        self.einvoice_document.bug_ids.unlink()
        self.einvoice_document.unlink()
        return res

    def _get_sequence(self):
        """ Return the sequence to be used during the post of the current move.
        :return: An ir.sequence record or False.
        """
        self.ensure_one()

        journal = self.journal_id
        if self.move_type in (
                'entry', 'out_invoice', 'in_invoice', 'out_receipt',
                'in_receipt') or not journal.refund_sequence:
            return journal.sequence_id
        if not journal.refund_sequence_id:
            return
        return journal.refund_sequence_id

    def _get_invoice_rate(self, currency):
        default_date = self.date or self._context.get(
            'date') or fields.Date.today()
        company = self.env['res.company'].browse(
            self._context.get('company_id')) or self.env.company
        currency_rates = currency._get_rates(company, default_date)
        invoice_rate = currency_rates.get(currency.id) or 1.0

        return invoice_rate

    def _check_date_fe(self):
        # 1.9 Anexo
        default_date=date.today()
        for invoice in self:
            result = True
            msg = ''
            if invoice.invoice_date != default_date:
                msg += '- La fecha de emisión ' + str(invoice.invoice_date) + ' debe ser igual a la fecha de transmisión %s\n' % str(default_date)
            if msg:
                raise ValidationError(_(msg))

    def _post(self, soft=True):
        soft_post = soft
        moves_to_post = super(AccountMove, self)._post(soft=soft_post)
        for to_post in moves_to_post:
            if not to_post:
                return to_post
            if not to_post.posted_seq:
                # Get the journal's sequence.
                sequence = to_post._get_sequence()
                if not sequence:
                    msg = _('Please define a sequence on your journal. %s'
                            % to_post.journal_id.name)
                    raise UserError(msg)
                to_post.write(
                    {'name': sequence.next_by_id(sequence_date=to_post.date),
                     'posted_seq': True})

            if not to_post.einvoice_document \
                and to_post.journal_id.einvoice_journal \
                and to_post.move_type in \
                    ('out_invoice', 'out_refund', 'out_receipt'):
                self._check_date_fe()
                to_post.type_document_id = self.journal_id.type_document_id
                line_aiu = self.verify_line_aui()
                if self.type_operation.code == '09' and not line_aiu:
                    raise ValidationError('¡Error! ha seleccionado el tipo de operación "%s" y no ha declarado el AUI en las líneas' % self.type_operation.name)
                if to_post.journal_id.method_send == 'manual':
                    einvoice_id = to_post.action_einvoice_create()
                    # einvoice_id.action_einvoice_generate()
                else:
                    einvoice_id = to_post.action_einvoice_create()
                    einvoice_id.action_einvoice_generate()
                    einvoice_id.get_status_validation()

                to_post.einvoice_document = einvoice_id.id

        return moves_to_post

    def get_name_file(self):
        # TODO: remove deprecated variables
        if not self.company_id.partner_id.vat:
            msg = _(
                'The partner of the company does not have the field vat set')
            raise ValidationError(msg)
        if self.type == 'out_invoice':
            number_next = self.journal_id.sequence_id.number_next_actual
            type = self.journal_id.sequence_id.prefix
        elif self.type == 'out_refund':
            number_next = self.journal_id.refund_sequence_id.number_next_actual
            type = self.journal_id.refund_sequence_id.prefix
        else:
            number_next = self.journal_id.sequence_id.number_next_actual
            type = 'd'
        sequence = hex(int(number_next)).split('x')[1].zfill(10)
        ref = str(self.company_id.partner_id.ref).zfill(10)
        file_name = self.number + vat + sequence
        return file_name

    @api.model
    def _get_date_timezone(self):
        # TODO: remove deprecated variables
        format_str = '%Y-%m-%d %H:%M:%S'
        time_zone = pytz.timezone('America/Bogota')
        einvoice_date = datetime.now(time_zone).strftime(format_str)
        date_invoice = datetime.now()
        return date_invoice

    def action_einvoice_create(self):
        # TODO: remove deprecated variables
        self.type_document_id = self.journal_id.type_document_id
        einvoice_document = self.env['einvoice.document']
        if self.type_document_id.document_type == 'invoice':
            document_type = 'f'
        else:
            document_type = 'c'
        document_vals = {
            # 'name': self.get_name_file(),
            'einvoice_date': self._get_date_timezone(),
            'invoice_id': self.id,
            'document_type': document_type,
            'type_document_id': self.type_document_id.id,
            'state': 'draft',
        }
        einvoice_id = einvoice_document.create(document_vals)
        return einvoice_id

    def action_view_einvoice_document(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "l10n_co_mc_einvoice_v18.action_einvoice_document")
        if self.einvoice_document:
            form_view = [(self.env.ref(
                'l10n_co_mc_einvoice_v18.einvoice_document_view_form').id, 'form')]
            action['views'] = form_view
            action['res_id'] = self.einvoice_document.id
        else:
            action = {'type': 'ir.actions.act_window_close'}

        context = {}
        action['context'] = context
        return action

    def action_einvoice_generate_move(self):
        for emove in self:
            emove.einvoice_document.action_einvoice_generate()
            if emove.state_dian_document == 'done' and emove.company_id.automated_email_sending_in_fe:
                emove.action_invoice_sent()


    def get_status_validation(self):
        for emove in self:
            emove.einvoice_document.get_status_validation()

    # def _reverse_moves(self, default_values_list=None, cancel=False):
    #     """ Reverse a recordset of account.move.
    #     If cancel parameter is true, the reconcilable or liquidity lines
    #     of each original move will be reconciled with its reverse's.

    #     :param default_values_list:
    #         A list of default values to consider per move.
    #         ('type' & 'reversed_entry_id' are computed in the method).
    #     :return:
    #         An account.move recordset, reverse of the current self.
    #     """
    #     if not default_values_list:
    #         default_values_list = [{} for move in self]

    #     if cancel:
    #         lines = self.mapped('line_ids')
    #         # Avoid maximum recursion depth.
    #         if lines:
    #             lines.remove_move_reconcile()

    #     reverse_type_map = {
    #         'entry': 'entry',
    #         'out_invoice': 'out_refund',
    #         'out_refund': 'entry',
    #         'in_invoice': 'in_refund',
    #         'in_refund': 'entry',
    #         'out_receipt': 'entry',
    #         'in_receipt': 'entry',
    #     }

    #     move_vals_list = []
    #     for move, default_values in zip(self, default_values_list):
    #         default_values.update({
    #             'move_type': reverse_type_map[move.move_type],
    #             'reversed_entry_id': move.id,
    #         })
    #         move_vals_list.append(move.with_context(
    #             move_reverse_cancel=cancel)._reverse_move_vals(default_values,
    #                                                            cancel=cancel))

    #     reverse_moves = self.env['account.move'].create(move_vals_list)
    #     for move, reverse_move in zip(self, reverse_moves.with_context(
    #             check_move_validity=False)):
    #         # Update amount_currency if the date has changed.
    #         if move.date != reverse_move.date and not move.invoice_rate:
    #             for line in reverse_move.line_ids:
    #                 if line.currency_id:
    #                     line._onchange_currency()
    #         reverse_move._recompute_dynamic_lines(recompute_all_taxes=False)
    #     reverse_moves._check_balanced()

    #     # Reconcile moves together to cancel the previous one.
    #     if cancel:
    #         reverse_moves.with_context(move_reverse_cancel=cancel)._post(
    #             soft=False)
    #         for move, reverse_move in zip(self, reverse_moves):
    #             lines = move.line_ids.filtered(
    #                 lambda x: (
    #                     x.account_id.reconcile or
    #                     x.account_id.internal_type == 'liquidity'
    #                 ) and not x.reconciled
    #             )
    #             for line in lines:
    #                 counterpart_lines = reverse_move.line_ids.filtered(
    #                     lambda x:
    #                     x.account_id == line.account_id
    #                     and x.currency_id == line.currency_id
    #                     and not x.reconciled
    #                 )
    #                 (line + counterpart_lines).with_context(
    #                     move_reverse_cancel=cancel).reconcile()

    #     return reverse_moves

    def verify_line_aui(self):
        lines = self.line_ids.filtered(
            lambda x: x.product_id.is_aiu == True
        )
        if lines:
            return True
        else:
            False

    def action_post(self):
        origin_amount = self.invoice_orig_id.amount_total if \
            self.invoice_orig_id else 0

        if self.amount_total > origin_amount and \
                self.move_type in ('out_refund', 'in_refund'):
            raise UserError(_("A credit note with an amount greater than "
                              "the original invoice cannot be validated!"))
        for line in self.invoice_line_ids:
            line_tax_id = self.env['move.line.tax'].search(
                [('line_id', '=', line.id)], order="id asc")
            line_tax_id.unlink()
            for tax in line.tax_ids:
                tax_repartition_id = self.env['account.tax.repartition.line'].search([('invoice_tax_id', '=', tax.id),
                                                                                      ('repartition_type', '=', 'tax'),
                                                                                      ('factor_percent', '<>', 100)], order="id asc", limit=1)
                if tax_repartition_id:
                    base_tax = (line.price_subtotal*tax.amount)/100
                    percent = tax_repartition_id.factor_percent
                else:
                    base_tax = line.price_subtotal
                    percent = tax.amount
                self.env['move.line.tax'].create({'line_id': line.id,
                                                  'tax_id': tax.id,
                                                  'move_id': line.move_id.id,
                                                  'percent': percent,
                                                  'base': base_tax,
                                                  'amount': (base_tax*percent)/100})
        return super().action_post()

    def _ssc(self):
        return hashlib.new('sha384', (str(self.company_id.connection_id.software_code) + str(self.company_id.connection_id.pin_software) + str(self.name)).encode('utf-8')).hexdigest()

    def _ssc_event(self, event):
        return hashlib.new('sha384', (str(self.company_id.connection_id.software_code) + str(self.company_id.connection_id.pin_software) + str(event.number)).encode('utf-8')).hexdigest()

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

    def _get_barcode_img_ds(self):
        for inv in self:
            if not inv.invoice_date:
                return
            cuds = self.cude_application
            NumFac = inv.name
            if inv.ds_date:
                FecFac = str(inv.ds_date).replace(
                    '-', '').replace(':', '').replace(' ', '') + ';'
            elif inv.ds_date:
                FecFac = inv.invoice_date.replace(
                    '-', '').replace(':', '').replace(' ', '') + ';'
            else:
                FecFac = ''
            NitFac = inv.company_id.partner_id.vat or ''
            DocAdq = inv.partner_id.vat or ''
            ValFac = str('%.2f' % round(inv.amount_untaxed, 2))
            ValFacIm = str('%.2f' % round(inv.amount_total, 2))
            ValIva = 0
            ValOtroIm = 0
            for tax_line in inv.line_ids:
                if tax_line.tax_line_id and tax_line.tax_group_id:
                    if tax_line.tax_group_id and not tax_line.tax_group_id.tributo_id.code:
                        continue
                        # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                        #  tax_line.tax_line_id.name,))
                    if tax_line.tax_group_id.tributo_id.code == '01':
                        ValIva += tax_line.credit
                    else:
                        ValOtroIm += tax_line.credit
            if cuds == None:
                cuds = ''
            if not NumFac:
                NumFac = ''
            texto = 'NroFactura=' + NumFac + '                 NitFacturador=' + NitFac + '                 NitAdquiriente=' + DocAdq + '                 ValorTotalFactura=' + \
                ValFac + '                 CUDS=' + cuds + \
                    '                 URL=https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey=' + cuds
            qr_code = pyqrcode.create(texto)
            inv.write({'code_qr_ds': texto})
            img_as_str = qr_code.png_as_base64_str(scale=5)
            inv.QR_code_ds = img_as_str
        return

    def _party_supplier(self, Invoice):
        partner_ds = self.partner_id

        if not partner_ds.l10n_latam_identification_type_id.code_dian:
            raise ValidationError('El tipo de identificación %s no tiene código DIAN en el tercero de la compañía' % (
                partner_ds.l10n_latam_identification_type_id.name,))

        if not partner_ds.vat:
            raise ValidationError('El tercero de la compañía no tiene configurado el número de identificación %s ' % (
                partner_ds.name,))

        if partner_ds.dv_code < 0 and not partner_ds.dv_code:
            raise ValidationError('El tercero %s no presenta digito de velificacin' % (
                partner_ds.name,))

        asp = SubElement(Invoice, 'cac__AccountingSupplierParty')
        aac = SubElement(asp, 'cbc__AdditionalAccountID')
        aac.text = '1'
        party = SubElement(asp, 'cac__Party')
        pl = SubElement(party, 'cac__PhysicalLocation')
        addr = SubElement(pl, 'cac__Address')
        if not partner_ds.city_id:
            raise ValidationError('El tercero de la compañía no tiene configurado la ciudad %s ' % (
                partner_ds.name,))

        SubElement(addr, 'cbc__ID').text = partner_ds.city_id.code
        SubElement(addr, 'cbc__CityName').text = partner_ds.city_id.name

        if partner_ds.zip:
            SubElement(addr, 'cbc__PostalZone').text = partner_ds.zip or ''

        SubElement(
            addr, 'cbc__CountrySubentity').text = partner_ds.city_id.state_id.name
        SubElement(
            addr, 'cbc__CountrySubentityCode').text = partner_ds.state_id.code

        addrl = SubElement(addr, 'cac__AddressLine')
        if not partner_ds.street and not partner_ds.street2:
            raise ValidationError('El tercero de la compañía no tiene configurada una dirección %s ' % (
                partner_ds.name,))
        if partner_ds.street:
            SubElement(addrl, 'cbc__Line').text = partner_ds.street
        if partner_ds.street2 and not partner_ds.street:
            SubElement(addrl, 'cbc__Line').text = partner_ds.street2
        
        addrc = SubElement(addr, 'cac__Country')
        if not partner_ds.country_id:
            raise ValidationError('El tercero de la compañía no tiene configurado el país %s ' % (
                partner_ds.name,))

        SubElement(
            addrc, 'cbc__IdentificationCode').text = partner_ds.country_id and partner_ds.country_id.code or ''
        SubElement(addrc, 'cbc__Name', attrib={
                   'languageID': 'es'}).text = partner_ds.country_id.name

        pts = SubElement(party, 'cac__PartyTaxScheme')
        SubElement(pts, 'cbc__RegistrationName').text = partner_ds.name
        if not partner_ds.l10n_latam_identification_type_id.code_dian:
            raise ValidationError(u'El tipo de documento %s no presenta código de DIAN' % (
                partner_ds.l10n_latam_identification_type_id.name,))

        SubElement(pts, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            partner_ds.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = partner_ds.vat
        obligaciones = ''
        for obl in partner_ds.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code
        if not partner_ds.obligation_ids:
            raise ValidationError(u'El tercero %s no presenta responsabilidades fiscales' % (
                partner_ds.name,))

        SubElement(pts, 'cbc__TaxLevelCode',
                   listName='05' or '').text = obligaciones
        # reg_addr = SubElement(pts, 'cac__RegistrationAddress')
        # SubElement(reg_addr, 'cbc__ID').text = partner_ds.city_id.code
        # SubElement(reg_addr, 'cbc__CityName').text = partner_ds.city_id.name
        # SubElement(reg_addr, 'cbc__CountrySubentity').text = partner_ds.state_id.name
        # SubElement(reg_addr, 'cbc__CountrySubentityCode').text = partner_ds.state_id.code
        # addr_line = SubElement(reg_addr, 'cac__AddressLine')
        # SubElement(addr_line, 'cbc__Line').text = partner_ds.street
        # addrc = SubElement(reg_addr, 'cac__Country')
        # SubElement(addrc, 'cbc__IdentificationCode').text = partner_ds.country_id and partner_ds.country_id.code or ''
        # SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = partner_ds.country_id.name
        # if not partner_ds.property_account_position_id:
        #     raise ValidationError(u'El tercero %s no presenta un re9gimen asociado' % (
        #      partner_ds.name,))
        tax_scheme = SubElement(pts, 'cac__TaxScheme')
        SubElement(tax_scheme, 'cbc__ID').text = 'ZZ'
        SubElement(tax_scheme, 'cbc__Name').text = 'No aplica'

        # ple = SubElement(party, 'cac__PartyLegalEntity')
        # SubElement(ple, 'cbc__RegistrationName').text = partner_ds.name or ''
        # SubElement(ple, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.company_id.partner_id.vat
        # cor_reg_sch = SubElement(ple, 'cac__CorporateRegistrationScheme')
        # SubElement(cor_reg_sch, 'cbc__ID').text = self.invoice_id.journal_id.sequence_id.dian_resolution_ids.resolution_prefix or ''
        # SubElement(cor_reg_sch, 'cbc__Name').text = self.company_id.company_registry or ''
        # contacto = SubElement(party, 'cac__Contact')
        # SubElement(contacto, 'cbc__Name')
        # SubElement(contacto, 'cbc__Telephone')
        # if partner_ds.email:
        #     SubElement(contacto, 'cbc__ElectronicMail').text = partner_ds.email or ''
        # SubElement(contacto, 'cbc__Note')

    def _party_customer(self, Invoice):
        partner = self.company_id.partner_id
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

        # if partner.type_company == '2':
        #     pi = SubElement(party, 'cac__PartyIdentification')
        #     pi_id = SubElement(pi, 'cbc__ID', schemeName='13')
        #     pi_id.text = partner.vat

        # party_name = SubElement(party, 'cac__PartyName')
        # SubElement(party_name, 'cbc__Name').text = partner.name
        # if not partner.city_id.code:
        #     raise ValidationError(u'El cliente %s no presenta una ciudad asociada' % (
        #      partner.name,))
        # if not partner.country_id:
        #     raise ValidationError(u'El cliente %s no presenta un paeds asociado' % (
        #      partner.name,))
        # if not partner.vat:
        #     raise ValidationError(u'El cliente %s no presenta nfamero de identificacin' % (
        #      partner.name,))
        # pl = SubElement(party, 'cac__PhysicalLocation')
        # addr = SubElement(pl, 'cac__Address')
        # # if self.company_id.currency_id.id == self.invoice_id.currency_id.id:
        # SubElement(addr, 'cbc__ID').text = partner.city_id.code
        # SubElement(addr, 'cbc__CityName').text = partner.city_id.name
        # if partner.zip:
        #     SubElement(addr, 'cbc__PostalZone').text = partner.zip or ''
        # SubElement(addr, 'cbc__CountrySubentity').text = partner.state_id.name
        # SubElement(addr, 'cbc__CountrySubentityCode').text = partner.state_id.code
        # # else:
        # #     SubElement(addr, 'cbc__CityName').text = partner.state_id.name
        # addrl = SubElement(addr, 'cac__AddressLine')
        # SubElement(addrl, 'cbc__Line').text = partner.street or ''
        # addrc = SubElement(addr, 'cac__Country')
        # SubElement(addrc, 'cbc__IdentificationCode').text = partner.country_id and partner.country_id.code or ''
        # SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = partner.country_id.name

        pts = SubElement(party, 'cac__PartyTaxScheme')
        if not partner.property_account_position_id and self.company_id.currency_id.id == self.invoice_id.currency_id.id:
            raise ValidationError(u'El cliente %s no presenta un re9gimen asociado' % (
                partner.name,))

        if not partner.obligation_ids and self.invoice_id.company_id.currency_id.id == self.invoice_id.currency_id.id:
            raise ValidationError(u'El tercero %s no presenta responsabilidades fiscales' % (
                partner.name,))

        SubElement(pts, 'cbc__RegistrationName').text = partner.name
        SubElement(pts, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            partner.dv_code) or '', schemeName=partner.l10n_latam_identification_type_id.code_dian).text = partner.vat
        obligaciones = ''
        for obl in partner.obligation_ids:
            if obligaciones == '':
                obligaciones = obl.type_id.code
            else:
                obligaciones = obligaciones + ',' + obl.type_id.code

        SubElement(pts, 'cbc__TaxLevelCode',
                   listName='05' or '').text = obligaciones
        # reg_addr = SubElement(pts, 'cac__RegistrationAddress')
        # # if self.company_id.currency_id.id == self.invoice_id.currency_id.id:
        # SubElement(reg_addr, 'cbc__ID').text = partner.city_id.code
        # SubElement(reg_addr, 'cbc__CityName').text = partner.city_id.name
        # SubElement(reg_addr, 'cbc__CountrySubentity').text = partner.city_id.name
        # SubElement(reg_addr, 'cbc__CountrySubentityCode').text = partner.state_id.code
        # # else:
        # #     SubElement(reg_addr, 'cbc__CityName').text = partner.city_id.name
        # addr_line = SubElement(reg_addr, 'cac__AddressLine')
        # SubElement(addr_line, 'cbc__Line').text = partner.street or ''
        # addrc = SubElement(reg_addr, 'cac__Country')
        # SubElement(addrc, 'cbc__IdentificationCode').text = partner.country_id and partner.country_id.code or ''
        # SubElement(addrc, 'cbc__Name', attrib={'languageID': 'es'}).text = partner.country_id.name
        tax_scheme = SubElement(pts, 'cac__TaxScheme')
        SubElement(tax_scheme, 'cbc__ID').text = '01'
        SubElement(tax_scheme, 'cbc__Name').text = 'IVA'
        # ple = SubElement(party, 'cac__PartyLegalEntity')
        # SubElement(ple, 'cbc__RegistrationName').text = partner.name or ''
        # SubElement(ple, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(partner.dv_code) or '', schemeName=partner.l10n_latam_identification_type_id.code_dian).text = partner.vat
        # contacto = SubElement(party, 'cac__Contact')
        # SubElement(contacto, 'cbc__Name')
        # SubElement(contacto, 'cbc__Telephone').text = partner.phone or ''
        # if partner.email:
        #     SubElement(contacto, 'cbc__ElectronicMail').text = partner.email or ''
        # SubElement(contacto, 'cbc__Note')

    def _payment_means(self, Invoice):
        if not self.invoice_payment_term_id:
            if self.journal_id.type_document_id.ecode == '20':
                invoice_payment_term_id = self.env['account.payment.term'].search([('einvice_form_payment_id.type', '=', '1')], order="id asc", limit=1)
                self.write({'invoice_payment_term_id': invoice_payment_term_id.id})
            else:
                raise ValidationError(u'La factura %s no tiene plazo de pago' % (
                    self.name or '',))
        if not self.einvice_payment_id:
            raise ValidationError(u'La factura %s no tiene medio de pago segfan listado de la DIAN' % (
                self.name or '',))
        if not self.invoice_payment_term_id.einvice_form_payment_id:
            raise ValidationError(u'La factura %s no tiene una forma de pago según listado de la DIAN' % (
                self.name or '',))
        if self.invoice_payment_term_id and self.invoice_payment_term_id.einvice_form_payment_id and self.invoice_payment_term_id.einvice_form_payment_id.code:
            payment_id = self.invoice_payment_term_id.einvice_form_payment_id.code

        payment_means = SubElement(Invoice, 'cac__PaymentMeans')
        SubElement(payment_means, 'cbc__ID').text = payment_id
        SubElement(payment_means,
                   'cbc__PaymentMeansCode').text = self.einvice_payment_id.code
        if not self.invoice_date_due:
            raise ValidationError('La factura %s no tiene fecha de vencimiento, por favor defina una fecha' % (
                self.name or '',))
        SubElement(payment_means, 'cbc__PaymentDueDate').text = str(
            self.invoice_date_due)
        SubElement(payment_means, 'cbc__PaymentID').text = '1234'

    def _tax_totals(self, invoice):
        id = 1
        code = False
        TaxAmount = None
        amount = 0.0
        for tax_line in self.line_ids:
            if tax_line.tax_line_id and not tax_line.tax_group_id.tributo_id.code:
                continue
                # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                #     tax_line.tax_line_id.name,))
            if tax_line.tax_line_id and tax_line.tax_group_id:
                if tax_line.tax_group_id and not tax_line.tax_group_id.tributo_id.code:
                    continue
                    # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                    #     tax_line.tax_line_id.name,))
                amount = 0.0
                if tax_line.tax_group_id.tributo_id.code in ('05', '06', '07'):
                    tax_total = SubElement(invoice, 'cac__WithholdingTaxTotal')
                    amount = amount + round(abs(tax_line.debit), 2)
                else:
                    tax_total = SubElement(invoice, 'cac__TaxTotal')
                    amount = amount + round(abs(tax_line.credit), 2)
                if TaxAmount != None:
                    TaxAmount.text = str('%.2f' % amount)
                else:
                    TaxAmount = SubElement(tax_total, 'cbc__TaxAmount', attrib={
                                           'currencyID': tax_line.move_id.currency_id.name})
                    TaxAmount.text = str('%.2f' % round(amount, 2))

                ts = SubElement(tax_total, 'cac__TaxSubtotal')
                SubElement(ts, 'cbc__TaxableAmount', attrib={'currencyID': tax_line.move_id.currency_id.name}).text = str(
                    '%.2f' % round(abs(tax_line.tax_base_amount), 2))
                if tax_line.credit > 0.0:
                    SubElement(ts, 'cbc__TaxAmount', attrib={'currencyID': tax_line.move_id.currency_id.name}).text = str(
                        '%.2f' % round(abs(tax_line.credit), 2))
                else:
                    SubElement(ts, 'cbc__TaxAmount', attrib={'currencyID': tax_line.move_id.currency_id.name}).text = str(
                        '%.2f' % round(abs(tax_line.debit), 2))
                tc = SubElement(ts, 'cac__TaxCategory')
                SubElement(tc, 'cbc__Percent').text = str("%.2f" %
                                                          float(abs(tax_line.tax_line_id.amount)))
                tsc = SubElement(tc, 'cac__TaxScheme')
                SubElement(
                    tsc, 'cbc__ID').text = tax_line.tax_group_id.tributo_id.code
                SubElement(
                    tsc, 'cbc__Name').text = tax_line.tax_group_id.tributo_id.name
                code = tax_line.tax_group_id.code
        return

    def _lmt(self, lmt):
        SubElement(lmt, 'cbc__LineExtensionAmount', attrib={
                   'currencyID': self.currency_id.name}).text = str('%.2f' % round(self.amount_untaxed, 2))
        amount_untaxed = self.amount_untaxed
        tax_total = 0.0
        base_total = 0.0
        for line_tax in self.line_ids:
            if not line_tax.tax_line_id:
                continue
            if line_tax.tax_group_id and not line_tax.tax_group_id.tributo_id.code:
                continue
                # raise ValidationError(u'El impuesto %s no presenta cdigo de impuesto DIAN' % (
                #     line_tax.tax_line_id.name,))
            if line_tax.tax_group_id.tributo_id.code in ('01',):
                tax_total += line_tax.credit
                base_total += line_tax.tax_base_amount
        TaxExclusiveAmount = base_total
        TaxInclusiveAmount = amount_untaxed + tax_total
        SubElement(lmt, 'cbc__TaxExclusiveAmount', attrib={
                   'currencyID': self.currency_id.name}).text = str('%.2f' % round(TaxExclusiveAmount, 2))
        SubElement(lmt, 'cbc__TaxInclusiveAmount', attrib={
                   'currencyID': self.currency_id.name}).text = str('%.2f' % round(TaxInclusiveAmount, 2))
        SubElement(lmt, 'cbc__PrepaidAmount', attrib={
                   'currencyID': self.currency_id.name}).text = str('%.2f' % round(0, 2))
        SubElement(lmt, 'cbc__PayableAmount', attrib={
                   'currencyID': self.currency_id.name}).text = str('%.2f' % round(TaxInclusiveAmount, 2))

    def _lineas_detalle(self, Invoice):
        line_number = 1
        discount_line = 1
        tax_fe = 1
        if self.currency_id and self.company_id and self.currency_id != self.company_id.currency_id:
            currency_id = self.currency_id.with_context(date=self.invoice_date)
        for line_invoice in self.invoice_line_ids:
            line = SubElement(Invoice, 'cac__InvoiceLine')
            no_product = False
            if line_invoice.product_id.default_code == 'NO_PRODUCT':
                no_product = True
            SubElement(line, 'cbc__ID').text = str(line_number)
            qty = round(line_invoice.quantity, 4)
            if not no_product:
                SubElement(line, 'cbc__InvoicedQuantity',
                           unitCode='NIU').text = str(qty)
            if qty == 0 and not no_product:
                SubElement(line, 'cbc__InvoicedQuantity',
                           unitCode='NIU').text = str(1)
                raise ValidationError(
                    'La cantidad en la linea de la factura NO puede ser menor que 0')
            if not no_product:
                SubElement(line, 'cbc__LineExtensionAmount', attrib={
                           'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(line_invoice.price_subtotal, 2))
            delivery = SubElement(line, 'cac__Delivery')
            delivery_location = SubElement(delivery, 'cac__DeliveryLocation')
            SubElement(delivery_location, 'cbc__ID')
            if line_invoice.discount != 0:
                price_unit = line_invoice.price_unit * \
                    (1 - (line_invoice.discount or 0.0) / 100.0)
                total_discount = round(
                    line_invoice.price_unit * line_invoice.discount / 100.0 * line_invoice.quantity, 2)
                base_discount = round(
                    line_invoice.price_unit * line_invoice.quantity, 2)
                allowancecharge = SubElement(line, 'cac__AllowanceCharge')
                SubElement(allowancecharge, 'cbc__ID').text = str(
                    discount_line)
                SubElement(allowancecharge,
                           'cbc__ChargeIndicator').text = 'false'
                SubElement(
                    allowancecharge, 'cbc__AllowanceChargeReason').text = 'Descuento por cliente frecuente'
                SubElement(allowancecharge, 'cbc__MultiplierFactorNumeric').text = str(
                    '%.2f' % round(line_invoice.discount, 2))
                SubElement(allowancecharge, 'cbc__Amount', attrib={
                           'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(total_discount, 2))
                SubElement(allowancecharge, 'cbc__BaseAmount', attrib={
                           'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(base_discount, 2))
                discount_line = discount_line + 1
            price_unit = line_invoice.price_unit * \
                (1 - (line_invoice.discount or 0.0) / 100.0)
            # taxes = line_invoice.invoice_line_tax_ids.compute_all(price_unit, self.invoice_id.currency_id, line_invoice.quantity, product=line_invoice.product_id, partner=line_invoice.move_id.partner_id)['taxes']
            # tax_key = []
            # for line_tax in self.invoice_id.tax_line_ids:
            #     tax_key.append(line_tax.tax_id.id)

            for tax in self.line_ids:
                if not tax.tax_line_id:
                    continue
                round_curr = self.currency_id.round
                taxtotal = SubElement(line, 'cac__TaxTotal')
                if tax.credit > 0.0:
                    SubElement(taxtotal, 'cbc__TaxAmount', attrib={
                               'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(abs(tax.credit), 2))
                else:
                    SubElement(taxtotal, 'cbc__TaxAmount', attrib={
                               'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(abs(tax.debit), 2))
                tax_subtotal = SubElement(taxtotal, 'cac__TaxSubtotal')
                SubElement(tax_subtotal, 'cbc__TaxableAmount', attrib={
                           'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(tax.tax_base_amount, 2))
                if tax.credit > 0.0:
                    SubElement(tax_subtotal, 'cbc__TaxAmount', attrib={
                               'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(abs(tax.credit), 2))
                else:
                    SubElement(tax_subtotal, 'cbc__TaxAmount', attrib={
                               'currencyID': line_invoice.move_id.currency_id.name}).text = str('%.2f' % round(abs(tax.debit), 2))
                tax_category = SubElement(tax_subtotal, 'cac__TaxCategory')
                SubElement(tax_category, 'cbc__Percent').text = str(
                    "%.2f" % float(abs(tax.tax_line_id.amount)))
                tax_scheme = SubElement(tax_category, 'cac__TaxScheme')
                SubElement(
                    tax_scheme, 'cbc__ID').text = tax.tax_group_id.tributo_id.code or ''
                SubElement(
                    tax_scheme, 'cbc__Name').text = tax.tax_group_id.tributo_id.name or ''
            item = SubElement(line, 'cac__Item')
            SubElement(item, 'cbc__Description').text = self._acortar_str(
                line_invoice.name, 1000)
            seller_item = SubElement(item, 'cac__SellersItemIdentification')
            SubElement(seller_item, 'cbc__ID')
            item_identificaction = SubElement(
                item, 'cac__AdditionalItemIdentification')
            SubElement(item_identificaction, 'cbc__ID')
            price = SubElement(line, 'cac__Price')
            SubElement(price, 'cbc__PriceAmount', attrib={
                       'currencyID': line_invoice.move_id.currency_id.name}).text = str(round(line_invoice.price_unit, 6))
            SubElement(price, 'cbc__BaseQuantity',
                       unitCode='NIU').text = str(qty)
            line_number = line_number + 1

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
            sign = xmlsig.template.create(c14n_method=xmlsig.constants.TransformInclC14N,
                                          sign_method=xmlsig.constants.TransformRsaSha256, name=signature_id, ns='ds')
            key_info = xmlsig.template.ensure_key_info(sign, name=key_info_id)
            x509_data = xmlsig.template.add_x509_data(key_info)
            xmlsig.template.x509_data_add_certificate(x509_data)
            p12 = crypto.load_pkcs12(base64.decodestring(
                self.company_id.connection_id.certificate_id.cert_file), self.company_id.connection_id.certificate_id.cert_pass)
            priv_key = crypto.dump_privatekey(
                crypto.FILETYPE_PEM, p12.get_privatekey())
            certificate1 = p12.get_certificate()
            certificate1_pem = crypto.dump_certificate(
                crypto.FILETYPE_PEM, p12.get_certificate())
            ref = xmlsig.template.add_reference(
                sign, xmlsig.constants.TransformSha256, name=reference_id, uri=None)
            xmlsig.template.add_reference(
                sign, xmlsig.constants.TransformSha256, uri='#' + key_info_id)
            xmlsig.template.add_reference(sign, xmlsig.constants.TransformSha256, uri='#' +
                                          signed_properties_id, uri_type='http://uri.etsi.org/01903#SignedProperties')
            xmlsig.template.add_transform(
                ref, xmlsig.constants.TransformEnveloped)
            object_node = etree.SubElement(
                sign, etree.QName(xmlsig.constants.DSigNs, 'Object'))
            qualifying_properties = etree.SubElement(object_node, etree.QName(xades, 'QualifyingProperties'), nsmap={
                                                     'xades': xades, 'xades141': 'http://uri.etsi.org/01903/v1.4.1#'}, attrib={'Target': '#' + signature_id})
            signed_properties = etree.SubElement(qualifying_properties, etree.QName(
                xades, 'SignedProperties'), attrib={'Id': signed_properties_id})
            signed_signature_properties = etree.SubElement(
                signed_properties, etree.QName(xades, 'SignedSignatureProperties'))
            now = datetime.now()
            fecha_actual = now.isoformat()
            formato = '%Y-%m-%dT%H:%M:%S'
            tz = pytz.timezone('America/Bogota')
            fecha_envio = datetime.now(tz).strftime(formato)
            fecha_envio = fecha_envio + '-05:00'
            # self.write({'signingtime': fecha_actual})
            etree.SubElement(signed_signature_properties, etree.QName(
                xades, 'SigningTime')).text = fecha_envio
            signing_certificate = etree.SubElement(
                signed_signature_properties, etree.QName(xades, 'SigningCertificate'))
            signing_certificate_cert1 = etree.SubElement(
                signing_certificate, etree.QName(xades, 'Cert'))
            cert_digest1 = etree.SubElement(
                signing_certificate_cert1, etree.QName(xades, 'CertDigest'))
            etree.SubElement(cert_digest1, etree.QName(
                xmlsig.constants.DSigNs, 'DigestMethod'), attrib={'Algorithm': algoritm})
            hash_cert1 = hashlib.sha256(crypto.dump_certificate(
                crypto.FILETYPE_ASN1, certificate1))
            etree.SubElement(cert_digest1, etree.QName(
                xmlsig.constants.DSigNs, 'DigestValue')).text = base64.b64encode(hash_cert1.digest())
            issuer_serial1 = etree.SubElement(
                signing_certificate_cert1, etree.QName(xades, 'IssuerSerial'))
            etree.SubElement(issuer_serial1, etree.QName(xmlsig.constants.DSigNs, 'X509IssuerName')
                             ).text = 'C=CO,L=Bogota D.C.,O=Andes SCD.,OU=Division de certificacion entidad final,CN=CA ANDES SCD S.A. Clase II,1.2.840.113549.1.9.1=#1614696e666f40616e6465737363642e636f6d2e636f'
            etree.SubElement(issuer_serial1, etree.QName(
                xmlsig.constants.DSigNs, 'X509SerialNumber')).text = str(certificate1.get_serial_number())
            signature_policy_identifier = etree.SubElement(
                signed_signature_properties, etree.QName(xades, 'SignaturePolicyIdentifier'))
            signature_policy_id = etree.SubElement(
                signature_policy_identifier, etree.QName(xades, 'SignaturePolicyId'))
            sig_policy_id = etree.SubElement(
                signature_policy_id, etree.QName(xades, 'SigPolicyId'))
            etree.SubElement(sig_policy_id, etree.QName(
                xades, 'Identifier')).text = sig_policy_identifier
            sig_policy_hash = etree.SubElement(
                signature_policy_id, etree.QName(xades, 'SigPolicyHash'))
            etree.SubElement(sig_policy_hash, etree.QName(
                xmlsig.constants.DSigNs, 'DigestMethod'), attrib={'Algorithm': algoritm})
            hash_value = sig_policy_hash_value
            etree.SubElement(sig_policy_hash, etree.QName(
                xmlsig.constants.DSigNs, 'DigestValue')).text = hash_value
            signer_role = etree.SubElement(
                signed_signature_properties, etree.QName(xades, 'SignerRole'))
            claimed_roles = etree.SubElement(
                signer_role, etree.QName(xades, 'ClaimedRoles'))
            etree.SubElement(claimed_roles, etree.QName(
                xades, 'ClaimedRole')).text = 'third party'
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

        tree = etree.fromstring(xml_facturae.encode(
            'utf-8'), etree.XMLParser(remove_blank_text=True, encoding='utf-8'))
        xml_facturae = etree.tostring(
            tree, xml_declaration=False, encoding='UTF-8').decode('utf8')
        cert = self.company_id.connection_id.certificate_id.cert_file
        cert_password = self.company_id.connection_id.certificate_id.cert_pass
        invoice_root = _sign_file(cert, cert_password, xml_facturae)
        invoice_signed = etree.tostring(
            invoice_root, xml_declaration=False, encoding='UTF-8').decode('utf8')
        signature = xmlstr = invoice_signed[invoice_signed.find(
            '<ds:Signature'):invoice_signed.find('</ds:Signature>') + 15]
        invoice_signed = invoice_signed.replace(signature, '')
        invoice_signed = invoice_signed.replace(
            '<ext:ExtensionContent/>', '<ext:ExtensionContent>' + signature + '</ext:ExtensionContent>')
        return invoice_signed

    def sign_SOAP(self, xml_send, soap_action):
        keyfile = self.company_id.connection_id.certificate_id.cert_file
        password = self.company_id.connection_id.certificate_id.cert_pass
        singing = Signing(keyfile, password)
        element = etree.fromstring(xml_send, parser=etree.XMLParser(
            recover=True, remove_blank_text=True))
        singner = SOAPSing(singing)
        soapSinged = singner.sing(element, soap_action)
        xml_sign = etree.tostring(soapSinged)
        return xml_sign

    def get_status_validation_ds(self):
        self.ensure_one()
        values = {}
        if self.company_id.connection_id.type == '1':
            values['trackId'] = self.code_cuds
            XML_send = GetStatus['body']
            SOAP_action = GetStatus['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            values['trackId'] = self.track_ds_id
            XML_send = GetStatusZip['body']
            SOAP_action = GetStatusZip['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return
        XML_send = XML_send % values
        self.send_ds(XML_send, SOAP_action, WS_URL)

    def get_xml_ds_file(self):
        """
        Funcion para descargar el xml
        """
        return {'type': 'ir.actions.act_url',
                'url': ('/download/xml/enviods/{}').format(self.id),
                'target': 'self'}

    def get_status_cufe(self):
        for move in self:
            if not move.einvice_form_type_id:
                form_type_id = self.env['form.payment.einvoice'].search([('code', '=', '2')], order="id asc", limit=1)
                # self.write({'einvice_form_type_id': form_type_id.id})
                if not form_type_id:
                    raise ValidationError(
                        'La factura no tiene configurado un plazo de pago')
            if move.einvice_form_type_id == '1':
                raise ValidationError(
                    'La factura no debe generar Eventos ya que es al Contado')
            if not move.code_cufe:
                raise ValidationError(
                    'Debe ingresar el CUFE para validar el status')
            if move.code_cufe and move.state_event:
                move.get_status_validation_bill()

    def get_received_bill(self, event):
        for move in self:
            if not move.code_cufe:
                raise ValidationError(
                    'Debe ingresar el CUFE para validar el status')
            if move.state_event == 'na':
                move.ensure_one()
                values = {}
                url_dian = 'https://vpfe.dian.gov.co/WcfDianCustomerServices.svc?wsdl'
                if move.company_id.connection_id.type == '1':
                    values['trackId'] = move.code_cufe
                    XML_send = GetStatus['body']
                    SOAP_action = GetStatus['action']
                    WS_URL = self.company_id.connection_id.connection_url
                    WS_URL = url_dian
                elif move.company_id.connection_id.type == '2':
                    values['trackId'] = move.track_recep_id
                    XML_send = GetStatusZip['body']
                    SOAP_action = GetStatusZip['action']
                    WS_URL = move.company_id.connection_id.connection_url
                    WS_URL = url_dian
                else:
                    return
                XML_send = XML_send % values
                move.send_status(XML_send, SOAP_action, WS_URL)
            if move.code_cufe and move.state_event == 'registered':
                event.send_date = self._get_date_timezone()
                envio_xml, FileName = move.generate_received_bill(event)
                self.xml_document_recep = envio_xml
                event.xml = envio_xml
                if not event.name:
                    event.write({'name': FileName})
                if self.state_event in ('registered'):
                    self.send_xml_recep(event)
            if move.code_cufe and move.state_event == 'received':
                event.send_date = self._get_date_timezone()
                envio_xml, FileName = move.generate_reception_bill(event)
                self.xml_document_recep = envio_xml
                event.xml = envio_xml
                if not event.name:
                    event.write({'name': FileName})
                if self.state_event in ('received'):
                    self.send_xml_recep(event)
            if move.code_cufe and move.state_event == 'reception':
                event.send_date = self._get_date_timezone()
                envio_xml, FileName = move.generate_reception_bill_done(event)
                self.xml_document_recep = envio_xml
                event.xml = envio_xml
                if not event.name:
                    event.write({'name': FileName})
                if self.state_event in ('reception'):
                    self.send_xml_recep(event)

    def get_received_bill_reject(self, event):
        for move in self:
            if not move.code_cufe:
                raise ValidationError(
                    'Debe ingresar el CUFE para validar el status')
            if move.state_event == 'na':
                move.ensure_one()
                values = {}
                url_dian = 'https://vpfe.dian.gov.co/WcfDianCustomerServices.svc?wsdl'
                if move.company_id.connection_id.type == '1':
                    values['trackId'] = move.code_cufe
                    XML_send = GetStatus['body']
                    SOAP_action = GetStatus['action']
                    WS_URL = self.company_id.connection_id.connection_url
                    WS_URL = url_dian
                elif move.company_id.connection_id.type == '2':
                    values['trackId'] = move.track_recep_id
                    XML_send = GetStatusZip['body']
                    SOAP_action = GetStatusZip['action']
                    WS_URL = move.company_id.connection_id.connection_url
                    WS_URL = url_dian
                else:
                    return
                XML_send = XML_send % values
                move.send_status(XML_send, SOAP_action, WS_URL)
            if move.code_cufe and move.state_event == 'reception':
                event.send_date = self._get_date_timezone()
                envio_xml, FileName = move.generate_reception_bill_reject(event)
                self.xml_document_recep = envio_xml
                event.xml = envio_xml
                if not event.name:
                    event.write({'name': FileName})
                if self.state_event in ('reception'):
                    self.send_xml_recep(event)

    def send_xml_recep(self, event):
        self.ensure_one()
        values = {}
        if self.company_id.connection_id.type == '1':
            XML_send = SendEventUpdateStatus['body']
            SOAP_action = SendEventUpdateStatus['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            XML_send = SendEventUpdateStatus['body']
            SOAP_action = SendEventUpdateStatus['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return
        sio = BytesIO()
        zf = ZipFile(sio, 'a')
        zf.writestr(event.name, event.xml.encode('UTF-8'))
        zf.close()
        sio.seek(0)
        file_zip = sio.getvalue()
        document_b64 = base64.b64encode(file_zip).decode('UTF-8')
        self.file_zip_ds = file_zip
        values['zip_fileName'] = self.filename_ds
        values['zip_data'] = document_b64
        # values['TestSetId'] = self.company_id.connection_id.test_set_id
        XML_send = XML_send % values
        self.send_recep(XML_send, SOAP_action, WS_URL, event)

    def send_recep(self, xml_send, soap_action, ws_url, event):
        xml_sign = self.sign_SOAP(xml_send, soap_action)
        headers = {'Accept': 'application/xml',
                   'Content-type': 'application/soap+xml;charset=UTF-8',
                   'Content-length': str(len(xml_sign.decode('UTF-8')))}
        response = requests.post(
            url=ws_url, data=xml_sign.decode('UTF-8'), headers=headers)
        self.xml_envio_ds = response.request.body
        xmldoc = minidom.parseString((response.text).encode('utf-8'))
        if response.ok:
            _logger.warning('RESPONSE ok *********************** &&&&')
            for line in event.bug_ids:
                if line.type == 'response':
                    line.unlink()
            if self.company_id.connection_id.type == '2':
                xml_response = etree.fromstring(response.text)
                IsValid = xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName(
                    'b:IsValid')[0].firstChild.data == 'true'
                StatusMessage = xmldoc.getElementsByTagName(
                    'b:StatusMessage') and xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.data
                StatusDescription = xmldoc.getElementsByTagName(
                    'b:StatusDescription') and xmldoc.getElementsByTagName('b:StatusDescription')[0].firstChild.data
                # XmlDocumentKey = xmldoc.getElementsByTagName('b:XmlDocumentKey') and xmldoc.getElementsByTagName('b:XmlDocumentKey')[0].firstChild.data
                if IsValid:
                    if event.state_event == 'registered':
                        self.state_event = 'received'
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '032')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                        # event.state_event = 'received'
                        event.state = 'send'
                    if event.state_event == 'received':
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '033')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                        self.state_event = 'reception'
                        # event.state_event = 'reception'
                        event.state = 'send'
                    if event.state_event == 'reception':
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '033')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                        self.state_event = 'accepted'
                        # event.state_event = 'reception'
                        event.state = 'send'
                self.dian_receipt_recep = StatusDescription
                event.response_msj = StatusDescription
                # self.track_recep_id = XmlDocumentKey
                if not IsValid:
                    event.state = 'error'
                    if xmldoc.getElementsByTagName('b:ErrorMessage')[0].firstChild:
                        errores = xmldoc.getElementsByTagName(
                            'b:ErrorMessage')[0]
                        for node in errores.childNodes:
                            line = node.firstChild.nodeValue.split(',')
                            self.env['eresponse.bugs'].create({'event_id': event.id,
                                                               'type': 'response',
                                                               'code': line[0].replace('Regla: ', ''),
                                                               'description': line[1]})
                # if xmldoc.getElementsByTagName('c:Success') and xmldoc.getElementsByTagName('c:Success')[0].firstChild.nodeValue == 'false':
                #     self.dian_receipt_recep = xmldoc.getElementsByTagName('c:ProcessedMessage')[0].firstChild.nodeValue
                #     event.response_msj = xmldoc.getElementsByTagName('c:ProcessedMessage')[0].firstChild.nodeValue
                # if xmldoc.getElementsByTagName('b:ZipKey') and not xmldoc.getElementsByTagName('c:ProcessedMessage'):
                #     self.track_recep_id = xmldoc.getElementsByTagName('b:ZipKey')[0].firstChild.nodeValue
                #     event.track_id = xmldoc.getElementsByTagName('b:ZipKey')[0].firstChild.nodeValue
                #     self.dian_receipt_recep = 'Documento enviado para validaciones'
                #     event.response_msj = 'Documento enviado para validaciones'
                # if xmldoc.getElementsByTagName('GetStatusZipResponse'):
                #     if xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName('b:IsValid')[0].firstChild.nodeValue == 'false':
                #         if xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild:
                #             self.dian_receipt_recep = xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.nodeValue
                #             event.response_msj = xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.nodeValue
                #             errores = xmldoc.getElementsByTagName('b:ErrorMessage')[0]
                #         elif xmldoc.getElementsByTagName('b:StatusDescription'):
                #             for elem in xmldoc.getElementsByTagName('b:StatusDescription'):
                #                 self.dian_receipt_recep = elem.firstChild.data
                #                 event.response_msj = elem.firstChild.data
                #     if xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName('b:IsValid')[0].firstChild.nodeValue == 'true':
                #         if self.state_event == 'registered':
                #             self.state_event = 'received'
                #             event.state_event = 'received'
                #             event.state = 'send'
                #         if self.state_event == 'received':
                #             self.state_event = 'reception'
                #             event.state_event = 'reception'
                #             event.state = 'send'
                #         self.dian_receipt_recep = xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.nodeValue
                #         event.response_msj = xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.nodeValue
                #         filename = self.name_recep + '.xml'
                #         data = self.xml_document_recep
                #         data_attach = {'name': filename,
                #         'datas': data and base64.encodestring(bytes(bytearray(data, encoding='utf-8'))) or None,
                #         'store_fname': filename,
                #         'description': 'Recep XML ' + self.name,
                #         'res_model': 'account.move',
                #         'res_id': self.id}
                #         attachment_id_xml = self.env['ir.attachment'].sudo().create(data_attach)
            if self.company_id.connection_id.type == '1':
                xml_response = etree.fromstring(response.text)
                IsValid = xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName(
                    'b:IsValid')[0].firstChild.data == 'true'
                StatusMessage = xmldoc.getElementsByTagName(
                    'b:StatusMessage') and xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.data
                StatusDescription = xmldoc.getElementsByTagName(
                    'b:StatusDescription') and xmldoc.getElementsByTagName('b:StatusDescription')[0].firstChild.data

                if IsValid:
                    if event.state_event == 'registered':
                        self.state_event = 'received'
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '032')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                        # event.state_event = 'received'
                        event.state = 'send'
                    if event.state_event == 'received':
                        edocument_id = self.env['type.edocument'].search(
                            [('ecode', '=', '033')], order="id asc", limit=1)
                        self.event = edocument_id.id or False
                        self.state_event = 'reception'
                        # event.state_event = 'reception'
                        event.state = 'send'
                    if event.state_event == 'reception':
                        if event.event.ecode == '033':
                            edocument_id = self.env['type.edocument'].search(
                                [('ecode', '=', '033')], order="id asc", limit=1)
                            self.event = edocument_id.id or False
                            self.state_event = 'accepted'
                            # event.state_event = 'reception'
                            event.state = 'send'
                        if event.event.ecode == '031':
                            edocument_id = self.env['type.edocument'].search(
                                [('ecode', '=', '031')], order="id asc", limit=1)
                            self.event = edocument_id.id or False
                            self.state_event = 'refused'
                            # event.state_event = 'reception'
                            event.state = 'send'

                self.dian_receipt_recep = StatusDescription
                event.response_msj = StatusDescription
                if xmldoc.getElementsByTagName('b:ErrorMessage')[0].firstChild:
                    errores = xmldoc.getElementsByTagName('b:ErrorMessage')[0]
                    for node in errores.childNodes:
                        line = node.firstChild.nodeValue.split(',')
                        if line and line[0] and line[0] == 'Regla: LGC01':
                            if event.state_event == 'registered':
                                self.state_event = 'received'
                                edocument_id = self.env['type.edocument'].search(
                                    [('ecode', '=', '032')], order="id asc", limit=1)
                                self.event = edocument_id.id or False
                                # event.state_event = 'received'
                                event.state = 'send'
                            if event.state_event == 'received':
                                edocument_id = self.env['type.edocument'].search(
                                    [('ecode', '=', '033')], order="id asc", limit=1)
                                self.event = edocument_id.id or False
                                self.state_event = 'reception'
                                # event.state_event = 'reception'
                                event.state = 'send'
                            if event.state_event == 'reception':
                                if event.event.ecode == '033':
                                    edocument_id = self.env['type.edocument'].search(
                                        [('ecode', '=', '033')], order="id asc", limit=1)
                                    self.event = edocument_id.id or False
                                    self.state_event = 'accepted'
                                    # event.state_event = 'reception'
                                    event.state = 'send'
                                if event.event.ecode == '031':
                                    edocument_id = self.env['type.edocument'].search(
                                        [('ecode', '=', '031')], order="id asc", limit=1)
                                    self.event = edocument_id.id or False
                                    self.state_event = 'refused'
                                    # event.state_event = 'reception'
                                    event.state = 'send'
                            for line in event.bug_ids:
                                if line.type == 'response':
                                    line.unlink()                                
                        else:
                            self.env['eresponse.bugs'].create({'event_id': event.id,
                                                            'type': 'response',
                                                            'code': line[0].replace('Regla: ', ''),
                                                            'description': line[1]})
        else:
            self.state_event = 'error'
            event.state = 'error'
            event.response_msj = 'El servicio web no responde correctamente. C\xc3\xb3digo respuesta ' + \
                response.status_code
            self.dian_receipt_recep = 'El servicio web no responde correctamente. C\xc3\xb3digo respuesta ' + response.status_code

    def generate_received_bs(self):
        ApplicationResponse = Element('ApplicationResponse', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2',
                                                                     'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
                                                                     'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
                                                                     'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#',
                                                                     'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
                                                                     'xmlns__sts': 'dian:gov:co:facturaelectronica:Structures-2-1',
                                                                     'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#',
                                                                     'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#',
                                                                     'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                                                     'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2 http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-ApplicationResponse-2.1.xsd'})

        UBLExtensions = SubElement(ApplicationResponse, 'ext__UBLExtensions')
        extennsion = SubElement(UBLExtensions, 'ext__UBLExtension')
        content = SubElement(extennsion, 'ext__ExtensionContent')
        dianExt = SubElement(content, 'sts__DianExtensions')
        inv_sec = SubElement(dianExt, 'sts__InvoiceSource')
        SubElement(inv_sec, 'cbc__IdentificationCode', attrib={'listAgencyID': '6', 'listAgencyName': 'United Nations Economic Commission for Europe',
                   'listSchemeURI': 'urn:oasis:names:specification:ubl:codelist:gc:CountryIdentificationCode-2.1'}).text = 'CO'
        sp = SubElement(dianExt, 'sts__SoftwareProvider')
        SubElement(sp, 'sts__ProviderID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.company_id.partner_id.dv_code), schemeName=str(self.company_id.partner_id.l10n_latam_identification_type_id.code_dian)).text = self.company_id.partner_id.vat
        SubElement(sp, 'sts__SoftwareID', attrib={
                   'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = self.company_id.connection_id.software_code
        SubElement(dianExt, 'sts__SoftwareSecurityCode', attrib={
                   'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = str(self._ssc())
        aut_pro = SubElement(dianExt, 'sts__AuthorizationProvider')
        SubElement(aut_pro, 'sts__AuthorizationProviderID', attrib={
                   'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)', 'schemeID': '4', 'schemeName': '31'}).text = '800197268'
        if not self.code_qr_ds:
            self._get_barcode_img_ds()
        SubElement(dianExt, 'sts__QRCode').text = self.code_qr_ds or ''

        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')

        # llamada a firmar

        SubElement(ApplicationResponse, 'cbc__UBLVersionID').text = 'UBL 2.1'
        SubElement(ApplicationResponse, 'cbc__CustomizationID').text = '1'
        SubElement(ApplicationResponse,
                   'cbc__ProfileID').text = 'DIAN 2.1: ApplicationResponse de la Factura Electrónica de Venta'
        SubElement(ApplicationResponse,
                   'cbc__ProfileExecutionID').text = self.company_id.connection_id.type
        SubElement(ApplicationResponse, 'cbc__ID').text = self.name

        uuid = SubElement(ApplicationResponse, 'cbc__UUID', attrib={
                          'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = self.recep_date.replace(tzinfo=tz).strftime(formato)
        SubElement(ApplicationResponse,
                   'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(ApplicationResponse,
                   'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'
        SubElement(ApplicationResponse,
                   'cbc__Note').text = self.narration or ''

        SenderParty = SubElement(ApplicationResponse, 'cac__SenderParty')
        PartyTaxScheme = SubElement(SenderParty, 'cac__PartyTaxScheme')
        SubElement(
            PartyTaxScheme, 'cbc__RegistrationName').text = self.company_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian).text = self.company_id.partner_id.vat
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        ReceiverParty = SubElement(ApplicationResponse, 'cac__ReceiverParty')
        PartyTaxSchemeReceiver = SubElement(
            ReceiverParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxSchemeReceiver,
                   'cbc__RegistrationName').text = self.partner_id.name
        SubElement(PartyTaxSchemeReceiver, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.partner_id.dv_code), schemeName=self.partner_id.l10n_latam_identification_type_id.code_dian).text = self.partner_id.vat
        TaxSchemeReceiver = SubElement(
            PartyTaxSchemeReceiver, 'cac__TaxScheme')
        SubElement(TaxSchemeReceiver, 'cbc__ID').text = '01'
        SubElement(TaxSchemeReceiver, 'cbc__Name').text = 'IVA'

        DocumentResponse = SubElement(
            ApplicationResponse, 'cac__DocumentResponse')
        Response = SubElement(DocumentResponse, 'cac__Response')
        SubElement(Response, 'cbc__ResponseCode').text = event_id.code
        SubElement(
            Response, 'cbc__Description').text = 'Acuse de recibo de Factura Electrónica de Venta'

        DocumentReference = SubElement(
            DocumentResponse, 'cac__DocumentReference')
        SubElement(DocumentReference, 'cbc__ID').text = self.ref
        SubElement(DocumentReference, 'cbc__UUID', attrib={
                   'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        SubElement(DocumentReference, 'cbc__DocumentTypeCode').text = '01'

        person = self.env.user
        IssuerParty = SubElement(DocumentResponse, 'cac__IssuerParty')
        Person = SubElement(IssuerParty, 'cac__Person')
        SubElement(Person, 'cbc__ID', attrib={
                   'schemeName': '13'}).text = person.partner_id.vat
        SubElement(Person, 'cbc__FirstName').text = person.partner_id.first_name
        SubElement(Person, 'cbc__FamilyName').text = person.partner_id.surname
        SubElement(Person, 'cbc__JobTitle').text = 'Aux contable'
        SubElement(Person, 'cbc__OrganizationDepartment').text = 'Contabilidad'

        xmlstr = etree.tostring(ApplicationResponse,
                                method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')

        invoice_signed = self.firmar_facturae(xmlstr)

        if not event_id.sequence_id:
            raise ValidationError(
                'Debe configurar la secuencia en el evento 030: Documento electrónico tipo ApplicationResponse ‐ Acuse de recibo de Factura Electrónica de Venta')
        seq = event_id.sequence_id._next()
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(10)
        prefix = event_id.code_prefix_file
        archive_xml = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        prefix = prefix.replace('ar', 'z')
        archive_zip = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.zip'
        self.filename_recep = archive_zip
        return (
            invoice_signed, archive_xml)

        return True

    def cude_application_response(self, event):
        for inv in self:
            Num_DE = event.number
            if event.send_date:
                formato = '%Y-%m-%d %H:%M:%S'
                tz = pytz.timezone('America/Bogota')
                fecha_envio = event.send_date.replace(
                    tzinfo=tz).strftime('%Y-%m-%d %H:%M:%S')
                FecNE = fecha_envio.replace(' ', '') + '-05:00'
                Fec_Emi = FecNE[0:10]
                Hor_Emi = FecNE[10:24]
            else:
                Fec_Emi = ''
                Hor_Emi = ''

            NitFE = inv.company_id.partner_id.vat or ''
            DocAdq = inv.partner_id.vat or ''
            if event.state_event == 'registered':
                ResponseCode = '030'
            if event.state_event == 'received':
                ResponseCode = '032'
            if event.state_event == 'reception':
                if event.event.ecode == '031':
                    ResponseCode = '031'
                else:
                    ResponseCode = '033'
            ID = inv.ref
            DocumentTypeCode = '01'
            SoftwarePIN = inv.company_id.connection_id.pin_software
            cude_application = Num_DE + Fec_Emi + Hor_Emi + NitFE + \
                DocAdq + ResponseCode + ID + DocumentTypeCode + SoftwarePIN
            return cude_application
        return

    def _cude_application_response(self, event):
        cude_application = self.cude_application_response(event)
        if cude_application == None:
            return
        else:
            sha384 = hashlib.sha384(cude_application.encode('utf-8'))
            code_cufe = sha384.hexdigest()
            self.write({'cude_application': code_cufe})
            return code_cufe

    def _rangos_received_bill(self, rangos, event):
        if not self.company_id.connection_id:
            raise ValidationError('Debe configurar en la compañía %s la conexión a la DIAN' % (
                self.company_id.name,))
        exten = SubElement(rangos, 'ext__UBLExtension')
        content = SubElement(exten, 'ext__ExtensionContent')
        dianExt = SubElement(content, 'sts__DianExtensions')
        inv_sec = SubElement(dianExt, 'sts__InvoiceSource')
        SubElement(inv_sec, 'cbc__IdentificationCode', attrib={'listAgencyID': '6', 'listAgencyName': 'United Nations Economic Commission for Europe',
                   'listSchemeURI': 'urn:oasis:names:specification:ubl:codelist:gc:CountryIdentificationCode-2.1'}).text = 'CO'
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
        SubElement(sp, 'sts__ProviderID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.company_id.partner_id.dv_code), schemeName=str(self.company_id.partner_id.l10n_latam_identification_type_id.code_dian)).text = self.company_id.partner_id.vat
        SubElement(sp, 'sts__SoftwareID', attrib={
                   'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = self.company_id.connection_id.software_code
        SubElement(dianExt, 'sts__SoftwareSecurityCode', attrib={
                   'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}).text = str(self._ssc_event(event))
        aut_pro = SubElement(dianExt, 'sts__AuthorizationProvider')
        SubElement(aut_pro, 'sts__AuthorizationProviderID', attrib={
                   'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)', 'schemeID': '4', 'schemeName': '31'}).text = '800197268'
        # if not self.code_qr_ds:
        #     self._get_bassrcode_img_ds()
        SubElement(
            dianExt, 'sts__QRCode').text = 'https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey=' + self.code_cufe

    def generate_received_bill(self, event):
        ApplicationResponse = Element('ApplicationResponse', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2',
                                                                     'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
                                                                     'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
                                                                     'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#',
                                                                     'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
                                                                     'xmlns__sts': 'dian:gov:co:facturaelectronica:Structures-2-1',
                                                                     'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#',
                                                                     'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#',
                                                                     'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                                                     'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2 http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-ApplicationResponse-2.1.xsd'})

        UBLExtensions = SubElement(ApplicationResponse, 'ext__UBLExtensions')
        self._rangos_received_bill(UBLExtensions, event)
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')

        SubElement(ApplicationResponse, 'cbc__UBLVersionID').text = 'UBL 2.1'
        SubElement(ApplicationResponse, 'cbc__CustomizationID').text = '1'
        SubElement(ApplicationResponse,
                   'cbc__ProfileID').text = 'DIAN 2.1: ApplicationResponse de la Factura Electrónica de Venta'
        SubElement(ApplicationResponse,
                   'cbc__ProfileExecutionID').text = self.company_id.connection_id.type
        SubElement(ApplicationResponse, 'cbc__ID').text = event.number

        uuid = SubElement(ApplicationResponse, 'cbc__UUID',
                          schemeID=self.company_id.connection_id.type, schemeName='CUDE-SHA384')
        uuid.text = self._cude_application_response(event)
        event.cude_application = self.cude_application
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = event.send_date.replace(tzinfo=tz).strftime(formato)
        SubElement(ApplicationResponse,
                   'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(ApplicationResponse,
                   'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'

        SenderParty = SubElement(ApplicationResponse, 'cac__SenderParty')
        PartyTaxScheme = SubElement(SenderParty, 'cac__PartyTaxScheme')
        SubElement(
            PartyTaxScheme, 'cbc__RegistrationName').text = self.company_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.company_id.partner_id.vat
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        ReceiverParty = SubElement(ApplicationResponse, 'cac__ReceiverParty')
        PartyTaxSchemeReceiver = SubElement(
            ReceiverParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxSchemeReceiver,
                   'cbc__RegistrationName').text = self.partner_id.name
        SubElement(PartyTaxSchemeReceiver, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.partner_id.dv_code), schemeName=self.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.partner_id.vat
        TaxSchemeReceiver = SubElement(
            PartyTaxSchemeReceiver, 'cac__TaxScheme')
        SubElement(TaxSchemeReceiver, 'cbc__ID').text = '01'
        SubElement(TaxSchemeReceiver, 'cbc__Name').text = 'IVA'

        event_id = self.env['type.edocument'].search(
            [('event_type', '=', '030')], order="id asc", limit=1)
        if not event_id:
            raise ValidationError(
                'Debe configurar el evento 030: Documento electrónico tipo ApplicationResponse ‐ Acuse de recibo de Factura Electrónica de Venta')
        DocumentResponse = SubElement(
            ApplicationResponse, 'cac__DocumentResponse')
        Response = SubElement(DocumentResponse, 'cac__Response')
        SubElement(Response, 'cbc__ResponseCode').text = event_id.ecode
        SubElement(
            Response, 'cbc__Description').text = 'Acuse de recibo de Factura Electrónica de Venta'

        DocumentReference = SubElement(
            DocumentResponse, 'cac__DocumentReference')
        SubElement(DocumentReference, 'cbc__ID').text = self.ref
        uuidd = SubElement(DocumentReference, 'cbc__UUID',
                           schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        uuidd.text = self.code_cufe
        SubElement(DocumentReference, 'cbc__DocumentTypeCode').text = '01'

        person = self.env.user
        IssuerParty = SubElement(DocumentResponse, 'cac__IssuerParty')
        Person = SubElement(IssuerParty, 'cac__Person')
        SubElement(Person, 'cbc__ID', attrib={
                   'schemeName': '13'}).text = person.partner_id.vat
        SubElement(Person, 'cbc__FirstName').text = person.partner_id.first_name
        SubElement(Person, 'cbc__FamilyName').text = person.partner_id.surname
        SubElement(Person, 'cbc__JobTitle').text = 'Aux contable'
        SubElement(Person, 'cbc__OrganizationDepartment').text = 'Contabilidad'

        xmlstr = etree.tostring(ApplicationResponse,
                                method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')

        invoice_signed = self.firmar_facturae(xmlstr)

        if not event_id.sequence_id:
            raise ValidationError(
                'Debe configurar la secuencia en el evento 030: Documento electrónico tipo ApplicationResponse ‐ Acuse de recibo de Factura Electrónica de Venta')
        seq = event_id.sequence_id._next()
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(10)
        prefix = event_id.code_prefix_file
        archive_xml = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        prefix = prefix.replace('ar', 'z')
        archive_zip = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.zip'
        self.filename_recep = archive_zip
        return (
            invoice_signed, archive_xml)

    def generate_reception_bill(self, event):
        ApplicationResponse = Element('ApplicationResponse', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2',
                                                                     'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
                                                                     'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
                                                                     'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#',
                                                                     'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
                                                                     'xmlns__sts': 'dian:gov:co:facturaelectronica:Structures-2-1',
                                                                     'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#',
                                                                     'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#',
                                                                     'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                                                     'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2 http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-ApplicationResponse-2.1.xsd'})

        UBLExtensions = SubElement(ApplicationResponse, 'ext__UBLExtensions')
        self._rangos_received_bill(UBLExtensions, event)
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')

        SubElement(ApplicationResponse, 'cbc__UBLVersionID').text = 'UBL 2.1'
        SubElement(ApplicationResponse, 'cbc__CustomizationID').text = '1'
        SubElement(ApplicationResponse,
                   'cbc__ProfileID').text = 'DIAN 2.1: ApplicationResponse de la Factura Electrónica de Venta'
        SubElement(ApplicationResponse,
                   'cbc__ProfileExecutionID').text = self.company_id.connection_id.type
        SubElement(ApplicationResponse, 'cbc__ID').text = event.number

        uuid = SubElement(ApplicationResponse, 'cbc__UUID',
                          schemeID=self.company_id.connection_id.type, schemeName='CUDE-SHA384')
        uuid.text = self._cude_application_response(event)
        event.cude_application = self.cude_application
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = event.send_date.replace(tzinfo=tz).strftime(formato)
        SubElement(ApplicationResponse,
                   'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(ApplicationResponse,
                   'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'

        SenderParty = SubElement(ApplicationResponse, 'cac__SenderParty')
        PartyTaxScheme = SubElement(SenderParty, 'cac__PartyTaxScheme')
        SubElement(
            PartyTaxScheme, 'cbc__RegistrationName').text = self.company_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.company_id.partner_id.vat
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        ReceiverParty = SubElement(ApplicationResponse, 'cac__ReceiverParty')
        PartyTaxSchemeReceiver = SubElement(
            ReceiverParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxSchemeReceiver,
                   'cbc__RegistrationName').text = self.partner_id.name
        SubElement(PartyTaxSchemeReceiver, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.partner_id.dv_code), schemeName=self.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.partner_id.vat
        TaxSchemeReceiver = SubElement(
            PartyTaxSchemeReceiver, 'cac__TaxScheme')
        SubElement(TaxSchemeReceiver, 'cbc__ID').text = '01'
        SubElement(TaxSchemeReceiver, 'cbc__Name').text = 'IVA'

        event_id = self.env['type.edocument'].search(
            [('event_type', '=', '032')], order="id asc", limit=1)
        if not event.event:
            raise ValidationError(
                'Debe configurar el evento 032: Documento electrónico tipo ApplicationResponse ‐ Recibo del bien y/o prestación del servicio')
        DocumentResponse = SubElement(
            ApplicationResponse, 'cac__DocumentResponse')
        Response = SubElement(DocumentResponse, 'cac__Response')
        SubElement(Response, 'cbc__ResponseCode').text = '032'
        SubElement(
            Response, 'cbc__Description').text = 'Recibo del bien y/o prestación del servicio'

        DocumentReference = SubElement(
            DocumentResponse, 'cac__DocumentReference')
        SubElement(DocumentReference, 'cbc__ID').text = self.ref
        uuidd = SubElement(DocumentReference, 'cbc__UUID',
                           schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        uuidd.text = self.code_cufe
        SubElement(DocumentReference, 'cbc__DocumentTypeCode').text = '01'

        person = self.env.user
        IssuerParty = SubElement(DocumentResponse, 'cac__IssuerParty')
        Person = SubElement(IssuerParty, 'cac__Person')
        SubElement(Person, 'cbc__ID', attrib={
                   'schemeName': '13'}).text = person.partner_id.vat
        SubElement(Person, 'cbc__FirstName').text = person.partner_id.first_name
        SubElement(Person, 'cbc__FamilyName').text = person.partner_id.surname
        SubElement(Person, 'cbc__JobTitle').text = 'Aux contable'
        SubElement(Person, 'cbc__OrganizationDepartment').text = 'Contabilidad'

        xmlstr = etree.tostring(ApplicationResponse,
                                method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')

        invoice_signed = self.firmar_facturae(xmlstr)

        if not event.event.sequence_id:
            raise ValidationError(
                'Debe configurar la secuencia en el evento 030: Documento electrónico tipo ApplicationResponse ‐ Acuse de recibo de Factura Electrónica de Venta')
        seq = event.event.sequence_id._next()
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(10)
        prefix = event.event.code_prefix_file
        archive_xml = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        prefix = prefix.replace('ar', 'z')
        archive_zip = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.zip'
        self.filename_recep = archive_zip
        return (
            invoice_signed, archive_xml)

    def generate_reception_bill_done(self, event):
        ApplicationResponse = Element('ApplicationResponse', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2',
                                                                     'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
                                                                     'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
                                                                     'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#',
                                                                     'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
                                                                     'xmlns__sts': 'dian:gov:co:facturaelectronica:Structures-2-1',
                                                                     'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#',
                                                                     'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#',
                                                                     'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                                                     'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2 http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-ApplicationResponse-2.1.xsd'})

        UBLExtensions = SubElement(ApplicationResponse, 'ext__UBLExtensions')
        self._rangos_received_bill(UBLExtensions, event)
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')

        SubElement(ApplicationResponse, 'cbc__UBLVersionID').text = 'UBL 2.1'
        SubElement(ApplicationResponse, 'cbc__CustomizationID').text = '1'
        SubElement(ApplicationResponse,
                   'cbc__ProfileID').text = 'DIAN 2.1: ApplicationResponse de la Factura Electrónica de Venta'
        SubElement(ApplicationResponse,
                   'cbc__ProfileExecutionID').text = self.company_id.connection_id.type
        SubElement(ApplicationResponse, 'cbc__ID').text = event.number

        uuid = SubElement(ApplicationResponse, 'cbc__UUID',
                          schemeID=self.company_id.connection_id.type, schemeName='CUDE-SHA384')
        uuid.text = self._cude_application_response(event)
        event.cude_application = self.cude_application
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = event.send_date.replace(tzinfo=tz).strftime(formato)
        SubElement(ApplicationResponse,
                   'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(ApplicationResponse,
                   'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'

        SenderParty = SubElement(ApplicationResponse, 'cac__SenderParty')
        PartyTaxScheme = SubElement(SenderParty, 'cac__PartyTaxScheme')
        SubElement(
            PartyTaxScheme, 'cbc__RegistrationName').text = self.company_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.company_id.partner_id.vat
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        ReceiverParty = SubElement(ApplicationResponse, 'cac__ReceiverParty')
        PartyTaxSchemeReceiver = SubElement(
            ReceiverParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxSchemeReceiver,
                   'cbc__RegistrationName').text = self.partner_id.name
        SubElement(PartyTaxSchemeReceiver, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.partner_id.dv_code), schemeName=self.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.partner_id.vat
        TaxSchemeReceiver = SubElement(
            PartyTaxSchemeReceiver, 'cac__TaxScheme')
        SubElement(TaxSchemeReceiver, 'cbc__ID').text = '01'
        SubElement(TaxSchemeReceiver, 'cbc__Name').text = 'IVA'

        event_id = self.env['type.edocument'].search(
            [('event_type', '=', '033')], order="id asc", limit=1)
        if not event.event:
            raise ValidationError(
                'Debe configurar el evento 033: Documento electrónico tipo ApplicationResponse ‐ Recibo del bien y/o prestación del servicio222')
        DocumentResponse = SubElement(
            ApplicationResponse, 'cac__DocumentResponse')
        Response = SubElement(DocumentResponse, 'cac__Response')
        SubElement(Response, 'cbc__ResponseCode').text = '033'
        SubElement(
            Response, 'cbc__Description').text = 'Aceptación expresa'

        DocumentReference = SubElement(
            DocumentResponse, 'cac__DocumentReference')
        SubElement(DocumentReference, 'cbc__ID').text = self.ref
        uuidd = SubElement(DocumentReference, 'cbc__UUID',
                           schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        uuidd.text = self.code_cufe
        SubElement(DocumentReference, 'cbc__DocumentTypeCode').text = '01'

        person = self.env.user
        IssuerParty = SubElement(DocumentResponse, 'cac__IssuerParty')
        Person = SubElement(IssuerParty, 'cac__Person')
        SubElement(Person, 'cbc__ID', attrib={
                   'schemeName': '13'}).text = person.partner_id.vat
        SubElement(Person, 'cbc__FirstName').text = person.partner_id.first_name
        SubElement(Person, 'cbc__FamilyName').text = person.partner_id.surname
        SubElement(Person, 'cbc__JobTitle').text = 'Aux contable'
        SubElement(Person, 'cbc__OrganizationDepartment').text = 'Contabilidad'

        xmlstr = etree.tostring(ApplicationResponse,
                                method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')

        invoice_signed = self.firmar_facturae(xmlstr)

        if not event.event.sequence_id:
            raise ValidationError(
                'Debe configurar la secuencia en el evento 030: Documento electrónico tipo ApplicationResponse ‐ Acuse de recibo de Factura Electrónica de Venta')
        seq = event_id.sequence_id._next()
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(10)
        prefix = event_id.code_prefix_file
        archive_xml = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        prefix = prefix.replace('ar', 'z')
        archive_zip = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.zip'
        self.filename_recep = archive_zip
        return (
            invoice_signed, archive_xml)

    def generate_reception_bill_reject(self, event):
        ApplicationResponse = Element('ApplicationResponse', attrib={'xmlns': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2',
                                                                     'xmlns__cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2',
                                                                     'xmlns__cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
                                                                     'xmlns__ds': 'http://www.w3.org/2000/09/xmldsig#',
                                                                     'xmlns__ext': 'urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2',
                                                                     'xmlns__sts': 'dian:gov:co:facturaelectronica:Structures-2-1',
                                                                     'xmlns__xades': 'http://uri.etsi.org/01903/v1.3.2#',
                                                                     'xmlns__xades141': 'http://uri.etsi.org/01903/v1.4.1#',
                                                                     'xmlns__xsi': 'http://www.w3.org/2001/XMLSchema-instance',
                                                                     'xsi__schemaLocation': 'urn:oasis:names:specification:ubl:schema:xsd:ApplicationResponse-2 http://docs.oasis-open.org/ubl/os-UBL-2.1/xsd/maindoc/UBL-ApplicationResponse-2.1.xsd'})

        UBLExtensions = SubElement(ApplicationResponse, 'ext__UBLExtensions')
        self._rangos_received_bill(UBLExtensions, event)
        extennsion2 = SubElement(UBLExtensions, 'ext__UBLExtension')
        content2 = SubElement(extennsion2, 'ext__ExtensionContent')

        SubElement(ApplicationResponse, 'cbc__UBLVersionID').text = 'UBL 2.1'
        SubElement(ApplicationResponse, 'cbc__CustomizationID').text = '1'
        SubElement(ApplicationResponse,
                   'cbc__ProfileID').text = 'DIAN 2.1: ApplicationResponse de la Factura Electrónica de Venta'
        SubElement(ApplicationResponse,
                   'cbc__ProfileExecutionID').text = self.company_id.connection_id.type
        SubElement(ApplicationResponse, 'cbc__ID').text = event.number

        uuid = SubElement(ApplicationResponse, 'cbc__UUID',
                          schemeID=self.company_id.connection_id.type, schemeName='CUDE-SHA384')
        uuid.text = self._cude_application_response(event)
        event.cude_application = self.cude_application
        formato = '%Y-%m-%d %H:%M:%S'
        tz = pytz.timezone('America/Bogota')
        fecha_factura = event.send_date.replace(tzinfo=tz).strftime(formato)
        SubElement(ApplicationResponse,
                   'cbc__IssueDate').text = fecha_factura[:10]
        SubElement(ApplicationResponse,
                   'cbc__IssueTime').text = fecha_factura[11:] + '-05:00'

        SenderParty = SubElement(ApplicationResponse, 'cac__SenderParty')
        PartyTaxScheme = SubElement(SenderParty, 'cac__PartyTaxScheme')
        SubElement(
            PartyTaxScheme, 'cbc__RegistrationName').text = self.company_id.partner_id.name
        SubElement(PartyTaxScheme, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.company_id.partner_id.dv_code), schemeName=self.company_id.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.company_id.partner_id.vat
        TaxScheme = SubElement(PartyTaxScheme, 'cac__TaxScheme')
        SubElement(TaxScheme, 'cbc__ID').text = '01'
        SubElement(TaxScheme, 'cbc__Name').text = 'IVA'

        ReceiverParty = SubElement(ApplicationResponse, 'cac__ReceiverParty')
        PartyTaxSchemeReceiver = SubElement(
            ReceiverParty, 'cac__PartyTaxScheme')
        SubElement(PartyTaxSchemeReceiver,
                   'cbc__RegistrationName').text = self.partner_id.name
        SubElement(PartyTaxSchemeReceiver, 'cbc__CompanyID', attrib={'schemeAgencyID': '195', 'schemeAgencyName': 'CO, DIAN (Dirección de Impuestos y Aduanas Nacionales)'}, schemeID=str(
            self.partner_id.dv_code), schemeName=self.partner_id.l10n_latam_identification_type_id.code_dian, schemeVersionID="1").text = self.partner_id.vat
        TaxSchemeReceiver = SubElement(
            PartyTaxSchemeReceiver, 'cac__TaxScheme')
        SubElement(TaxSchemeReceiver, 'cbc__ID').text = '01'
        SubElement(TaxSchemeReceiver, 'cbc__Name').text = 'IVA'

        event_id = self.env['type.edocument'].search(
            [('ecode', '=', '031')], order="id asc", limit=1)
        if not event.event:
            raise ValidationError(
                'Documento electrónico tipo ApplicationResponse ‐ Reclamo de la Factura Electrónica de Venta')
        DocumentResponse = SubElement(
            ApplicationResponse, 'cac__DocumentResponse')
        Response = SubElement(DocumentResponse, 'cac__Response')
        SubElement(Response, 'cbc__ResponseCode', name='Documento con inconsistencias', listID='1').text = '031'
        SubElement(
            Response, 'cbc__Description').text = 'Reclamo de la Factura Electrónica de Venta'

        DocumentReference = SubElement(
            DocumentResponse, 'cac__DocumentReference')
        SubElement(DocumentReference, 'cbc__ID').text = self.ref
        uuidd = SubElement(DocumentReference, 'cbc__UUID',
                           schemeID=self.company_id.connection_id.type, schemeName='CUFE-SHA384')
        uuidd.text = self.code_cufe
        SubElement(DocumentReference, 'cbc__DocumentTypeCode').text = '01'

        person = self.env.user
        IssuerParty = SubElement(DocumentResponse, 'cac__IssuerParty')
        Person = SubElement(IssuerParty, 'cac__Person')
        SubElement(Person, 'cbc__ID', attrib={
                   'schemeName': '13'}).text = person.partner_id.vat
        SubElement(Person, 'cbc__FirstName').text = person.partner_id.first_name
        SubElement(Person, 'cbc__FamilyName').text = person.partner_id.surname
        SubElement(Person, 'cbc__JobTitle').text = 'Aux contable'
        SubElement(Person, 'cbc__OrganizationDepartment').text = 'Contabilidad'

        xmlstr = etree.tostring(ApplicationResponse,
                                method='c14n').decode('utf8')
        xmlstr = xmlstr.replace('__', ':')

        invoice_signed = self.firmar_facturae(xmlstr)

        if not event.event.sequence_id:
            raise ValidationError(
                'Documento electrónico tipo ApplicationResponse ‐ Reclamo de la Factura Electrónica de Venta')
        seq = event_id.sequence_id._next()
        consec = int(seq)
        sequencia = hex(consec).split('x')[1].zfill(10)
        prefix = event_id.code_prefix_file
        archive_xml = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.xml'
        prefix = prefix.replace('ar', 'z')
        archive_zip = prefix + \
            self.company_id.partner_id.vat.zfill(10) + str(sequencia) + '.zip'
        self.filename_recep = archive_zip
        return (
            invoice_signed, archive_xml)

    def get_status_validation_bill(self):
        self.ensure_one()
        values = {}
        if self.company_id.connection_id.type == '1':
            values['trackId'] = self.code_cufe.replace(' ', '')
            XML_send = GetStatus['body']
            SOAP_action = GetStatus['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            values['trackId'] = self.code_cufe.replace(' ', '')
            XML_send = GetStatus['body']
            SOAP_action = GetStatus['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return
        XML_send = XML_send % values
        self.send_status(XML_send, SOAP_action, WS_URL)

    def send_status(self, xml_send, soap_action, ws_url):
        xml_sign = self.sign_SOAP(xml_send, soap_action)
        headers = {'Accept': 'application/xml',
                   'Content-type': 'application/soap+xml;charset=UTF-8',
                   'Content-length': str(len(xml_sign.decode('UTF-8')))}
        response = requests.post(
            url=ws_url, data=xml_sign.decode('UTF-8'), headers=headers)
        self.xml_envio_ds = response.request.body
        xmldoc = minidom.parseString((response.text).encode('utf-8'))
        if response.ok:
            for line in self.bug_ds_ids:
                if line.type == 'response':
                    line.unlink()

            if self.company_id.connection_id.type == '2':
                xml_response = etree.fromstring(response.text)
                IsValid = xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName(
                    'b:IsValid')[0].firstChild.data == 'true'
                _logger.warning('Verifing error status_message ***********************', xmldoc.getElementsByTagName('b:StatusMessage'))
                StatusMessage = xmldoc.getElementsByTagName(
                    'b:StatusMessage') and xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.data
                StatusDescription = xmldoc.getElementsByTagName(
                    'b:StatusDescription') and xmldoc.getElementsByTagName('b:StatusDescription')[0].firstChild.data
                XmlDocumentKey = xmldoc.getElementsByTagName(
                    'b:XmlDocumentKey') and xmldoc.getElementsByTagName('b:XmlDocumentKey')[0].firstChild.data
                self.url_dian_bill = 'https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey=' + self.code_cufe

                if IsValid:
                    self.state_event = 'registered'
                    edocument_id = self.env['type.edocument'].search(
                        [('ecode', '=', '030')], order="id asc", limit=1)
                    self.event = edocument_id.id or False
                else:
                    self.dian_receipt = str(response.text)
                    self.state_event = 'error'

            if self.company_id.connection_id.type == '1':
                xml_response = etree.fromstring(response.text)
                #_logger.info('Verifing error status_message ***********************', xmldoc.getElementsByTagName('b:IsValid')[0])
                IsValid = xmldoc.getElementsByTagName('b:IsValid') and xmldoc.getElementsByTagName(
                    'b:IsValid')[0].firstChild.data == 'true'
                StatusMessage = xmldoc.getElementsByTagName('b:StatusMessage') and xmldoc.getElementsByTagName('b:StatusMessage')[0].firstChild.data
                #StatusDescription = xmldoc.getElementsByTagName('b:StatusDescription') and xmldoc.getElementsByTagName('b:StatusDescription')[0].firstChild.data
                #XmlDocumentKey = xmldoc.getElementsByTagName(
                #    'b:XmlDocumentKey') and xmldoc.getElementsByTagName('b:XmlDocumentKey')[0].firstChild.data
                self.url_dian_bill = 'https://catalogo-vpfe.dian.gov.co/document/searchqr?documentkey=' + self.code_cufe

                if IsValid:
                    self.state_event = 'registered'
                    edocument_id = self.env['type.edocument'].search(
                        [('ecode', '=', '030')], order="id asc", limit=1)
                    self.event = edocument_id.id or False
                else:
                    self.dian_receipt = str(response.text)
                    self.state_event = 'error'

    def send_get_status_event(self, dowload_xml=False):
        values = {}
        if self.company_id.connection_id.type == '1':
            XML_send = GetStatusEvent['body']
            SOAP_action = GetStatusEvent['action']
            WS_URL = self.company_id.connection_id.connection_url
        elif self.company_id.connection_id.type == '2':
            XML_send = GetStatusEvent['body']
            SOAP_action = GetStatusEvent['action']
            WS_URL = self.company_id.connection_id.connection_url
        else:
            return
        values['trackId'] = self.code_cufe
        XML_send = XML_send % values

        if dowload_xml:
            return self.send(XML_send, SOAP_action, WS_URL, dowload_xml)
        self.send(XML_send, SOAP_action, WS_URL, dowload_xml)

    def send(self, xml_send, soap_action, ws_url, dowload_xml=False):

        xml_sign = self.sign_SOAP(xml_send, soap_action)
        headers = {'Accept': 'application/xml',
                   'Content-type': 'application/soap+xml;charset=UTF-8',
                   'Content-length': str(len(xml_sign.decode('UTF-8')))}
        response = requests.post(
            url=ws_url, data=xml_sign.decode('UTF-8'), headers=headers)

        xmldoc = minidom.parseString((response.text).encode('utf-8'))
        statusCode = xmldoc.getElementsByTagName(
            'b:StatusCode')[0].firstChild.nodeValue

        if statusCode == '00':
            xmlBase64Bytes = xmldoc.getElementsByTagName(
                'b:XmlBase64Bytes')[0].firstChild.nodeValue
            data_bytes = base64.b64decode(xmlBase64Bytes)

            if dowload_xml:
                return xmlBase64Bytes
            xml_document = minidom.parseString(data_bytes)

            _logger.exception('Response Event %s ***********************', xml_document)
            document_response_ids = xml_document.getElementsByTagName(
                'cac:DocumentResponse')
            code = '0'
            for document in document_response_ids:
                code = max([code, document.getElementsByTagName(
                    'cbc:ResponseCode')[0].firstChild.nodeValue])

            self.code_event = code

        else:
            raise ValidationError(
                _('La factura no tiene eventos asociados en la DIAN'))

    def action_einvioce_dowload_code_event(self):
        xmlBase64Bytes = self.send_get_status_event(dowload_xml=True)
        base_url = self.env['ir.config_parameter'].get_param('web.base.url')
        attachment_id = self.env['ir.attachment'].create({
            'name': 'document_event.xml',
            'store_fname': 'document_event.xml',
            'datas': xmlBase64Bytes,
        })
        download_url = '/web/content/' + \
            str(attachment_id.id) + '?download=true'

        return {
            "type": "ir.actions.act_url",
            "url": str(base_url) + str(download_url),
            "target": "new",
        }

    def action_reverse(self):
        if self.code_event in ('033', '034'):
            raise ValidationError(_('El cliente ya acepto la Factura.'))
        action = self.env["ir.actions.actions"]._for_xml_id(
            "account.action_view_account_move_reversal")

        if self.is_invoice():
            action['name'] = _('Credit Note')

        return action


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    @api.onchange('currency_id', 'amount_currency')
    def _onchange_currency(self):
        """
        If the company currency is different from the line currency, and the
        invoice rate is not set, then the invoice rate is set to the invoice
        rate of the move and compute lines
        """
        invoice_rate = self._context.get('invoice_rate')
        for line in self:
            company = line.move_id.company_id
            if company.currency_id != line.currency_id and not invoice_rate:
                invoice_rate = line.move_id.invoice_rate

            if line.move_id.is_invoice(include_receipts=True) and hasattr(line, '_onchange_price_subtotal'):
                line._onchange_price_subtotal()
            elif invoice_rate:
                balance = line.amount_currency
                line.debit = balance * invoice_rate if balance > 0.0 else 0.0
                line.credit = -balance * invoice_rate if balance < 0.0 else 0.0
            elif not line.move_id.reversed_entry_id:
                balance = line.currency_id._convert(
                    line.amount_currency,
                    company.currency_id,
                    company,
                    line.move_id.date or fields.Date.context_today(line)
                )
                line.debit = balance if balance > 0.0 else 0.0
                line.credit = -balance if balance < 0.0 else 0.0
