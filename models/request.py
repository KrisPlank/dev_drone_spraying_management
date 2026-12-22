# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

import datetime
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

from .gate_decision import gate_decision_action
from .measurement_units import (
    application_rate_unit_label_for_system,
    get_measurement_system,
)

class DroneSprayingRequest(models.Model):
    _name = 'drone.spraying.request'
    _description = 'Drone Spraying Request'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string="Request Number", readonly=True, default='/', copy=False)
    request_date = fields.Date(string="Request Date", default=fields.Date.today, required=True, tracking=True)
    farmer_id = fields.Many2one('drone.farmer', string="Farmer", required=True, tracking=True)
    field_id = fields.Many2one('drone.field', string="Field", required=True, domain="[('farmer_id', '=', farmer_id)]", tracking=True)
    service_id = fields.Many2one('drone.spraying.service', string="Service", required=True, tracking=True)
    tax_id = fields.Many2one(
        'account.tax', string="Sales Tax",
        domain="[('type_tax_use', '=', 'sale')]",
        tracking=True,
    )
    
    crop = fields.Char(string="Crop", tracking=True)
    planned_area = fields.Float(string="Planned Area", tracking=True)
    requested_application_rate = fields.Float(
        string="Requested GPA", tracking=True,
    )
    measurement_system = fields.Selection(
        [('metric', 'Metric'), ('imperial', 'Imperial')],
        compute="_compute_measurement_units",
    )
    area_unit_label = fields.Char(string="Area Unit", compute="_compute_measurement_units")
    application_rate_unit_label = fields.Char(
        string="Application Rate Unit", compute="_compute_measurement_units",
    )
    
    preferred_date = fields.Date(string="Preferred Date", required=True, default=fields.Date.today, tracking=True)
    preferred_time = fields.Selection([
        ('morning', 'Morning'),
        ('afternoon', 'Afternoon'),
        ('evening', 'Evening')
    ], string="Preferred Time", default='morning', required=True, tracking=True)
    priority = fields.Selection([
        ('0', 'Low'),
        ('1', 'Normal'),
        ('2', 'High'),
        ('3', 'Urgent')
    ], string="Priority", default='1', tracking=True)
    notes = fields.Text(string="Notes")
    
    pilot_id = fields.Many2one('drone.spraying.pilot', string="Assigned Pilot", tracking=True)
    drone_id = fields.Many2one('drone.spraying.drone', string="Assigned Drone", tracking=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('submitted', 'Submitted'),
        ('confirmed', 'Confirmed'),
        ('scheduled', 'Scheduled'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string="State", default='draft', tracking=True, readonly=True)

    job_count = fields.Integer(string="Jobs", compute="_compute_job_count")
    sale_order_id = fields.Many2one('sale.order', string="Quotation", readonly=True, copy=False)
    sale_order_line_id = fields.Many2one('sale.order.line', string="Quoted Service Line", readonly=True, copy=False)
    quote_count = fields.Integer(string="Quotation Count", compute="_compute_quote_count")

    def _compute_measurement_units(self):
        system = get_measurement_system(self.env)
        for rec in self:
            rec.measurement_system = system
            rec.area_unit_label = 'ha' if system == 'metric' else 'ac'
            rec.application_rate_unit_label = application_rate_unit_label_for_system(system)

    def _compute_quote_count(self):
        for rec in self:
            rec.quote_count = 1 if rec.sale_order_id else 0

    @api.onchange('farmer_id')
    def _onchange_farmer_id(self):
        if self.farmer_id:
            return {'domain': {'field_id': [('farmer_id', '=', self.farmer_id.id)]}}
        else:
            return {'domain': {'field_id': []}}

    @api.onchange('field_id')
    def _onchange_field_id(self):
        if self.field_id:
            self.crop = self.field_id.crop
            self.planned_area = self.field_id.area

    def _compute_job_count(self):
        for rec in self:
            rec.job_count = self.env['drone.spraying.job'].search_count([('request_id', '=', rec.id)])

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('drone.spraying.request') or '/'
        return super(DroneSprayingRequest, self).create(vals_list)

    def action_submit(self):
        self.state = 'submitted'

    def action_confirm(self):
        for rec in self:
            if not rec.sale_order_id or rec.sale_order_id.state != 'sale':
                raise ValidationError(_("Confirm the customer's accepted quotation before confirming this request."))
            rec.state = 'confirmed'

    def action_draft(self):
        self.state = 'draft'

    def action_cancel(self):
        self.state = 'cancelled'

    def action_create_job(self):
        self.ensure_one()
        if not self.sale_order_id or self.sale_order_id.state != 'sale':
            raise ValidationError(_("An accepted customer quotation is required before creating a spraying job."))
        if not self.drone_id or not self.pilot_id:
            raise ValidationError(_("Please assign a Drone and a Pilot before creating the Spraying Job."))
        
        if self.drone_id.status in ['maintenance', 'out_of_service']:
            raise ValidationError(_("The assigned drone '%s' is in status '%s' and cannot be scheduled.") % (self.drone_id.name, self.drone_id.status))
        if self.pilot_id.status in ['leave', 'inactive']:
            raise ValidationError(_("The assigned pilot '%s' is in status '%s' and cannot be scheduled.") % (self.pilot_id.name, self.pilot_id.status))
        
        # Determine hour based on preference
        hour = 9
        if self.preferred_time == 'afternoon':
            hour = 14
        elif self.preferred_time == 'evening':
            hour = 17
            
        scheduled_datetime = datetime.datetime.combine(self.preferred_date, datetime.time(hour, 0))
        
        # Check overlaps
        self.env['drone.spraying.job']._check_overlap(self.drone_id.id, self.pilot_id.id, scheduled_datetime)

        job_vals = {
            'request_id': self.id,
            'farmer_id': self.farmer_id.id,
            'field_id': self.field_id.id,
            'service_id': self.service_id.id,
            'crop': self.crop or self.field_id.crop,
            'planned_area': self.planned_area or self.field_id.area,
            'rate': self.sale_order_line_id.price_unit,
            'tax_id': (
                self.sale_order_line_id.tax_ids.id
                if len(self.sale_order_line_id.tax_ids) == 1 else False
            ),
            'sale_order_id': self.sale_order_id.id,
            'sale_order_line_id': self.sale_order_line_id.id,
            'drone_id': self.drone_id.id,
            'pilot_id': self.pilot_id.id,
            'scheduled_date': scheduled_datetime,
            'state': 'scheduled',
        }
        job = self.env['drone.spraying.job'].create(job_vals)
        self.state = 'scheduled'
        
        # Update drone and pilot status to scheduled
        self.drone_id.status = 'scheduled'
        self.pilot_id.status = 'scheduled'
        
        return {
            'name': 'Spraying Job',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.job',
            'res_id': job.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_create_quote(self):
        if not self._check_quote_creation():
            return self._get_quote_action()
        return gate_decision_action(self, 'quotation')

    def _check_quote_creation(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise ValidationError(_("A quotation can only be created for a submitted service request."))
        if self.sale_order_id and self.sale_order_id.state != 'cancel':
            return False
        if not self.farmer_id.partner_id:
            raise ValidationError(_("The selected farmer is not linked to an Odoo Contact (res.partner)."))
        if not self.service_id.product_id:
            raise ValidationError(_("Please configure a Sales Product on the selected spraying service."))
        if self.service_id.price_unit != 'fixed' and self.planned_area <= 0:
            raise ValidationError(_("Enter a planned area greater than zero before creating a quotation."))
        if (
            self.service_id.price_unit != 'fixed'
            and self.requested_application_rate <= 0
        ):
            raise ValidationError(
                _("Enter a requested application rate greater than zero before creating a quotation.")
            )
        return True

    def _create_quote_with_gate(self, card):
        if not self._check_quote_creation():
            return self._get_quote_action()
        if card and (card.farmer_id != self.farmer_id or not card._is_usable()):
            raise ValidationError(_("The GATE card is not verified and current for this farmer."))
        product = self.service_id.product_id
        quantity = 1.0 if self.service_id.price_unit == 'fixed' else self.planned_area
        unit_price = (
            self.service_id.price
            if self.service_id.price_unit == 'fixed'
            else self.service_id.get_pricing_rate(
                self.planned_area, self.requested_application_rate
            )
        )
        taxes = self.tax_id or product.taxes_id.filtered(
            lambda tax: tax.company_id == self.env.company
        )
        line_vals = {
            'name': self._get_quote_line_description(),
            'product_id': product.id,
            'product_uom_id': product.uom_id.id,
            'product_uom_qty': quantity,
            'price_unit': unit_price,
        }
        if taxes:
            line_vals['tax_ids'] = [(6, 0, taxes.ids)]

        order = self.env['sale.order'].create({
            'partner_id': self.farmer_id.partner_id.id,
            'origin': self.name,
            'order_line': [(0, 0, line_vals)],
        })
        if card:
            order.write({
                'gate_card_id': card.id,
                'gate_original_tax_ids': [(6, 0, order.order_line[:1].tax_ids.ids)],
            })
            order.order_line.write({'tax_ids': [(5, 0, 0)]})
        self.write({
            'sale_order_id': order.id,
            'sale_order_line_id': order.order_line[:1].id,
        })
        return self._get_quote_action()

    def _get_quote_line_description(self):
        self.ensure_one()
        description = _("%s - %s") % (self.service_id.name, self.field_id.name)
        if self.service_id.price_unit != 'fixed':
            rate = f"{self.requested_application_rate:g}"
            unit = self.application_rate_unit_label.lower().replace(' ', '')
            description = _("%s - @%s%s") % (description, rate, unit)
        return description

    def _get_quote_action(self):
        self.ensure_one()
        return {
            'name': _('Customer Quotation'),
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'res_id': self.sale_order_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_send_quote(self):
        self.ensure_one()
        if not self.sale_order_id or self.sale_order_id.state not in ('draft', 'sent'):
            raise ValidationError(_("Create a quotation before sending it to the customer."))
        return self.sale_order_id.action_quotation_send()

    def action_view_quote(self):
        self.ensure_one()
        if not self.sale_order_id:
            return {}
        return self._get_quote_action()

    def action_view_jobs(self):
        self.ensure_one()
        return {
            'name': 'Spraying Jobs',
            'type': 'ir.actions.act_window',
            'res_model': 'drone.spraying.job',
            'view_mode': 'list,form',
            'domain': [('request_id', '=', self.id)],
            'context': {'default_request_id': self.id},
            'target': 'current',
        }

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
