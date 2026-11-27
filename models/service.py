# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

from odoo import models, fields, api

from .measurement_units import area_unit_for_system, get_measurement_system

class DroneSprayingService(models.Model):
    _name = 'drone.spraying.service'
    _description = 'Drone Spraying Service'

    name = fields.Char(string="Service Name", required=True)
    service_type = fields.Selection([
        ('pesticide', 'Pesticide Spraying'),
        ('fertilizer', 'Fertilizer Spraying'),
        ('fungicide', 'Fungicide Spraying'),
        ('herbicide', 'Herbicide Spraying'),
        ('crop_protection', 'Crop Protection'),
        ('seeding', 'Spreading Seed'),
        ('dry spreading', 'Dry Spreading'),
        ('other', 'Other')
    ], string="Service Type", required=True, default='pesticide')
    description = fields.Text(string="Description")
    price = fields.Float(string="Price", required=True, default=0.0)
    product_id = fields.Many2one(
        'product.product', string="Sales Product",
        domain="[('sale_ok', '=', True)]",
        help="Product used on customer quotations and invoices for this service.",
    )
    price_unit = fields.Selection(
        selection='_selection_price_unit',
        string="Price Unit",
        required=True,
        default=lambda self: area_unit_for_system(get_measurement_system(self.env)),
    )
    active = fields.Boolean(string="Active", default=True)

    @api.model
    def _selection_price_unit(self):
        area_unit = area_unit_for_system(get_measurement_system(self.env))
        unit_label = 'Per Hectare' if area_unit == 'hectare' else 'Per Acre'
        return [(area_unit, unit_label), ('fixed', 'Fixed Price')]

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
