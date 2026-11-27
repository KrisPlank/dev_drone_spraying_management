# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

from odoo import models, fields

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
    price_unit = fields.Selection([
        ('acre', 'Per Acre'),
        ('hectare', 'Per Hectare'),
        ('fixed', 'Fixed Price')
    ], string="Price Unit", required=True, default='acre')
    active = fields.Boolean(string="Active", default=True)

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
