# -*- coding: utf-8 -*-

from odoo import api, fields, models


class GenerateAddress(models.TransientModel):
    _name = "generate.address"
    _description = "Generate Address in DIAN format"

    partner_id = fields.Many2one("res.partner", "Partner")
    address_old = fields.Char("Old Address", related="partner_id.street")
    address_name = fields.Char("Address")
    address_dian = fields.Char("Address DIAN format")
    main_id = fields.Many2one(
        "res.partner.street",
        "Main street",
        domain="[('street_type', '=', 'main')]",
    )
    first_id = fields.Many2one(
        "res.partner.street",
        "First complement",
        domain="[('street_type', '=', 'first')]",
    )
    second_id = fields.Many2one(
        "res.partner.street",
        "Second complement",
        domain="[('street_type', '=', 'second')]",
    )
    main_number = fields.Char("Main number")
    address_number = fields.Char("Number")
    first_number = fields.Char("First number")
    second_number = fields.Char("Second number")

    def street_name(self, number, option):
        name_str = " "
        if not number:
            name_str = " "
        elif option and option == "code":
            name_str = " " + str(number.code) + " "
        elif option and option == "name":
            name_str = " " + str(number.name) + " "
        elif option and option == "#":
            name_str = " # " + str(number) + " "
        elif not option and number:
            name_str = " " + str(number) + " "

        return name_str

    @api.onchange(
        "main_id",
        "first_id",
        "second_id",
        "main_number",
        "address_number",
        "first_number",
        "second_number",
    )
    def get_address(self):
        main = self.street_name(self.main_id, "name")
        main_num = self.street_name(self.main_number, False)
        add_number = self.street_name(self.address_number, "#")
        first = self.street_name(self.first_id, "name")
        first_num = self.street_name(self.first_number, False)
        second = self.street_name(self.second_id, "name")
        second_num = self.street_name(self.second_number, False)

        address_name = f"{main} {main_num} {add_number} {first} {first_num}"
        address_name += f" {second} {second_num}"

        main = self.street_name(self.main_id, "code")
        main_num = self.street_name(self.main_number, False)
        add_number = self.street_name(self.address_number, False)
        first = self.street_name(self.first_id, "code")
        first_num = self.street_name(self.first_number, False)
        second = self.street_name(self.second_id, "code")
        second_num = self.street_name(self.second_number, False)

        address_dian = f"{main} {main_num} {add_number} {first} {first_num}"
        address_dian += f" {second} {second_num}"

        self.address_name = " ".join(address_name.split())
        self.address_dian = " ".join(address_dian.upper().split())

    def save_address(self):
        if self.partner_id and self.address_name and self.address_dian:
            self.partner_id.street = self.address_name
            self.partner_id.street_dian = self.address_dian
