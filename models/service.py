# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

from decimal import Decimal

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from .measurement_units import (
    application_rate_unit_for_system,
    area_unit_for_system,
    get_measurement_system,
)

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
    price = fields.Float(
        string="Base Price",
        required=True,
        default=0.0,
        help="Starting per-area price before area breaks and application-rate increases.",
    )
    product_id = fields.Many2one(
        'product.product', string="Sales Product",
        domain="[('sale_ok', '=', True)]",
        help="Product used on customer quotations and invoices for this service.",
    )
    minimum_line_total = fields.Float(
        string="Minimum Line Total",
        default=0.0,
        help="Lowest untaxed service-line total, regardless of the area sprayed.",
    )
    application_rate_threshold = fields.Float(
        string="Application Rate Threshold",
        default=0.0,
        help="No application-rate surcharge applies below this rate.",
    )
    application_rate_interval = fields.Float(
        string="Application Rate Interval",
        default=1.0,
        help="Each completed interval above the threshold adds one price increase.",
    )
    application_rate_price_jump = fields.Float(
        string="Per-Area Increase per Interval",
        default=0.0,
        help="Added to the per-area price for each completed application-rate interval.",
    )
    price_break_ids = fields.One2many(
        'drone.spraying.service.price.break', 'service_id',
        string="Area Price Breaks",
    )
    price_unit = fields.Selection(
        selection='_selection_price_unit',
        string="Price Unit",
        required=True,
        default=lambda self: area_unit_for_system(get_measurement_system(self.env)),
    )
    active = fields.Boolean(string="Active", default=True)
    area_unit_label = fields.Char(compute='_compute_unit_labels')
    application_rate_unit_label = fields.Char(compute='_compute_unit_labels')

    @api.depends()
    def _compute_unit_labels(self):
        system = get_measurement_system(self.env)
        area_unit = area_unit_for_system(system)
        for service in self:
            service.area_unit_label = 'ha' if area_unit == 'hectare' else 'ac'
            service.application_rate_unit_label = (
                'L/ha' if system == 'metric' else 'US gal/ac'
            )

    @api.constrains(
        'minimum_line_total', 'application_rate_threshold',
        'application_rate_interval', 'application_rate_price_jump',
    )
    def _check_application_rate_pricing(self):
        for service in self:
            if service.minimum_line_total < 0:
                raise ValidationError(_("The minimum line total cannot be negative."))
            if service.application_rate_threshold < 0:
                raise ValidationError(_("The application rate threshold cannot be negative."))
            if service.application_rate_interval <= 0:
                raise ValidationError(_("The application rate interval must be greater than zero."))
            if service.application_rate_price_jump < 0:
                raise ValidationError(_("The price increase per interval cannot be negative."))

    def get_pricing_rate(self, area, application_rate):
        self.ensure_one()
        if self.price_unit == 'fixed':
            return self.price

        rate = self.price
        matching_breaks = self.price_break_ids.filtered(
            lambda price_break: price_break.minimum_area <= area
        ).sorted('minimum_area', reverse=True)
        if matching_breaks:
            rate = matching_breaks[0].price

        if application_rate > self.application_rate_threshold:
            intervals = int(
                (
                    Decimal(str(application_rate))
                    - Decimal(str(self.application_rate_threshold))
                ) // Decimal(str(self.application_rate_interval))
            )
            rate += intervals * self.application_rate_price_jump
        return max(rate, self.minimum_line_total / area) if area > 0 else rate

    @api.model
    def _selection_price_unit(self):
        area_unit = area_unit_for_system(get_measurement_system(self.env))
        unit_label = 'Per Hectare' if area_unit == 'hectare' else 'Per Acre'
        return [(area_unit, unit_label), ('fixed', 'Fixed Price')]


class DroneSprayingServicePriceBreak(models.Model):
    _name = 'drone.spraying.service.price.break'
    _description = 'Spraying Service Area Price Break'
    _order = 'minimum_area'

    service_id = fields.Many2one(
        'drone.spraying.service', required=True, ondelete='cascade',
    )
    minimum_area = fields.Float(string="Minimum Area", required=True)
    price = fields.Float(string="Price per Area", required=True)

    _minimum_area_unique = models.Constraint(
        'unique(service_id, minimum_area)',
        "Each service can only have one price break for a given minimum area.",
    )

    @api.constrains('minimum_area', 'price')
    def _check_price_break_values(self):
        for price_break in self:
            if price_break.minimum_area <= 0:
                raise ValidationError(_("A price-break area must be greater than zero."))
            if price_break.price < 0:
                raise ValidationError(_("A price-break rate cannot be negative."))

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
