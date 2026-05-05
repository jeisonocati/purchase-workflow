# -*- coding: utf-8 -*-

import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.osv import expression

REGEX = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
REGEX_VAT = "[^[a-zA-Z0-9]*]"


class ResPartner(models.Model):
    _inherit = "res.partner"

    employee = fields.Boolean("Employee", default=False)
    first_name = fields.Char("First Name")
    second_name = fields.Char("Second Name")
    surname = fields.Char("Surname")
    second_surname = fields.Char("Second Surname")
    type_company = fields.Selection(
        [("1", "Company"), ("2", "Natural")], string="Type Company"
    )
    business_name = fields.Char("Business Name")
    dv_code = fields.Integer(string="DV")
    vat_format = fields.Char(
        compute="_compute_vat_format",
        string="Vat format",
        default="/",
        readonly=True,
        store=True,
    )
    type_niff = fields.Selection(
        [("cc", "CC"), ("co", "CO")], string="Type NIF"
    )
    vat_niff = fields.Char(string="NIF Number", help="NIF Number")
    vat = fields.Char(tracking=True)
    l10n_latam_identification_type_id = fields.Many2one(tracking=True)
    identification_city_id = fields.Many2one("res.city", "Expedition place")
    ciiu_id = fields.Many2one("res.ciiu", "CIIU Main")
    ciiu_ids = fields.Many2many("res.ciiu", string="CIIU")
    bank_id = fields.Many2one("res.partner.bank", "Account Bank Main")
    street_dian = fields.Char("Street DIAN format")

    @api.model
    def name_search(self, name, args=None, operator="ilike", limit=100):
        args = list(args or [])
        if name and operator in ("=", "ilike", "=ilike", "like", "=like"):
            search_domain = expression.OR([
                [("name", operator, name)],
                [("display_name", operator, name)],
                [("vat", operator, name)],
                [("ref", operator, name)],
                [("email", operator, name)],
                [("phone", operator, name)],
                [("mobile", operator, name)],
            ])
            return self.search(
                expression.AND([args, search_domain]),
                limit=limit,
            ).complex_name_get()
        return self.search(args, limit=limit).complex_name_get()

    def complex_name_get(self):
        res = []
        for partner in self:
            name = partner.name or _("No name")
            if partner.vat:
                name = partner.vat + " - " + name

            res.append((partner.id, name))
        return res

    @api.constrains("vat", "l10n_latam_identification_type_id")
    def get_vat_unique(self):
        for partner in self:
            # if not partner.parent_id and not partner.vat:
            #    raise ValidationError(_('The NIF is null'))
            if partner.vat and partner.id and not partner.parent_id:
                partner_id = self.env["res.partner"].search(
                    [("vat", "=", partner.vat), ("id", "!=", partner.id)]
                )
                if partner_id:
                    raise ValidationError(
                        _(
                            "The partner already exists with the NIF  - %s"
                            % partner.vat
                        )
                    )
            if partner.vat and not partner.vat.isalnum():
                raise ValidationError(_("Invalid VAT " + " - " + partner.vat))

    @api.model
    def create(self, values):
        if values.get("first_name", False):
            values["first_name"] = (
                values.get("first_name", False).title() or False
            )
        if values.get("second_name", False):
            values["second_name"] = (
                values.get("second_name", False).title() or False
            )
        if values.get("surname", False):
            values["surname"] = values.get("surname", False).title() or False
        if values.get("second_surname", False):
            values["second_surname"] = (
                values.get("second_surname", False).title() or False
            )
        return super().create(values)

    def write(self, values):
        if values.get("first_name", False):
            values["first_name"] = (
                values.get("first_name", False).title() or False
            )
        if values.get("second_name", False):
            values["second_name"] = (
                values.get("second_name", False).title() or False
            )
        if values.get("surname", False):
            values["surname"] = values.get("surname", False).title() or False
        if values.get("second_surname", False):
            values["second_surname"] = (
                values.get("second_surname", False).title() or False
            )
        if values.get("vat", False) and not self.parent_id:
            if not self.env.user.has_group(
                "l10n_co_mc_partner_v18.group_change_vat_partner"
            ) and not self.env.user.has_group("base.group_portal"):
                raise ValidationError(
                    _(
                        "You are not authorized to change the identification "
                        "number, please contact"
                    )
                )
        if values.get("vat", False):
            move_ids = self.env["account.move.line"].search(
                [("partner_id", "=", self.id)]
            )
            if move_ids:
                raise ValidationError(
                    _(
                        "This partner already has accounting entries already "
                        "registered, which does not allow you to modify your "
                        "identification number"
                    )
                )
        return super().write(values)

    @api.onchange("first_name", "second_name", "surname", "second_surname")
    def onchange_name(self):
        for partner in self:
            if not partner.first_name:
                partner.first_name = ""
            if not partner.second_name:
                partner.second_name = ""
            if not partner.surname:
                partner.surname = ""
            if not partner.second_surname:
                partner.second_surname = ""

            name = [
                partner.first_name.strip(),
                partner.second_name.strip(),
                partner.surname.strip(),
                partner.second_surname.strip(),
            ]
            name_list = []
            for item in name:
                if item != "":
                    name_list.append(item)

            if self.env.context.get("company_id"):
                company = self.env["res.company"].browse(
                    self.env.context["company_id"]
                )
            else:
                company = self.env.company

            if company.title_type:
                partner.name = " ".join(name_list).title()
            else:
                partner.name = " ".join(name_list)

    @api.depends("vat", "dv_code", "type_company")
    def _compute_vat_format(self):
        multiplication_factors = [
            71,
            67,
            59,
            53,
            47,
            43,
            41,
            37,
            29,
            23,
            19,
            17,
            13,
            7,
            3,
        ]
        for partner in self.filtered(
            lambda p: p.vat and len(p.vat) <= len(multiplication_factors)
        ):
            number = 0
            padded_vat = partner.vat

            while len(padded_vat) < len(multiplication_factors):
                padded_vat = "0" + padded_vat

            # if there is a single non-integer in vat the
            # verification code should be False
            try:
                for index, vat_number in enumerate(padded_vat):
                    number += int(vat_number) * multiplication_factors[index]

                number %= 11

                if number < 2:
                    partner.dv_code = number
                else:
                    partner.dv_code = 11 - number
            except ValueError:
                partner.dv_code = False

            s = str(partner.vat)[::-1]
            new = ".".join(s[i : i + 3] for i in range(0, len(s), 3))
            new = new[::-1]
            if int(partner.dv_code) >= 0:
                partner.vat_format = f"{new}-{str(int(partner.dv_code))}"
                if partner.type_company == "1":
                    partner.vat_niff = (
                        f"CO{partner.vat}" f"{str(int(partner.dv_code))}"
                    )
                else:
                    partner.vat_niff = (
                        f"CC{partner.vat}" f"{str(int(partner.dv_code))}"
                    )
            else:
                partner.vat_format = new
                if partner.type_company == "1":
                    partner.vat_niff = f"CO{partner.vat}"
                else:
                    partner.vat_niff = f"CC{partner.vat}"

    @api.constrains("vat", "country_id")
    def check_vat(self):
        if self.env.context.get("company_id"):
            company = self.env["res.company"].browse(
                self.env.context["company_id"]
            )
        else:
            company = self.env.company
        eu_countries = self.env.ref("base.europe").country_ids
        for partner in self:
            if not partner.vat:
                continue

            if (
                company.vat_check_vies
                and partner.commercial_partner_id.country_id in eu_countries
            ):
                # force full VIES online check
                check_func = self.vies_vat_check
            else:
                # quick and partial off-line checksum validation
                check_func = self.simple_vat_check

            failed_check = False
            # check with country code as prefix of the TIN
            vat_country_code, vat_number = self._split_vat(partner.vat)
            vat_guessed_country = self.env["res.country"].search(
                [("code", "=", vat_country_code.upper())]
            )
            if vat_guessed_country:
                failed_check = not check_func(vat_country_code, vat_number)

            # if fails, check with country code from country
            partner_country_code = (
                partner.commercial_partner_id.country_id.code
            )
            if (
                not vat_guessed_country or failed_check
            ) and partner_country_code:
                failed_check = not check_func(
                    partner_country_code.lower(), partner.vat
                )

            # We allow any number if it doesn't start with a country code and
            # the partner has no country.
            # This is necessary to support an ORM limitation: setting vat and
            # country_id together on a company triggers two distinct write on
            # res.partner, one for each field, both triggering this constraint.
            # If vat is set before country_id, the constraint must not break.

            # if failed_check:
            #     country_code = partner_country_code or vat_country_code
            #     msg = partner._construct_constraint_msg(country_code.lower()
            #           if country_code else None)
            #     raise ValidationError(msg)

    @api.constrains("email")
    def get_email_format(self):
        for partner in self:
            if partner.email:
                for email in partner.email.split(","):
                    if email and not (re.search(REGEX, email)):
                        raise ValidationError(_(f"Invalid Email - {email}"))
