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
    REQUIRE_AFTER_PHOTO_PARAMETER,
    REQUIRE_BEFORE_PHOTO_PARAMETER,
    get_boolean_parameter,
    get_measurement_system,
)

class DroneSprayingJob(models.Model):
    _name = 'drone.spraying.job'
    _description = 'Drone Spraying Job'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(string="Job Number", readonly=True, default='/', copy=False)
    request_id = fields.Many2one('drone.spraying.request', string="Service Request", ondelete='set null')
    farmer_id = fields.Many2one('drone.farmer', string="Farmer", required=True, tracking=True)
    field_id = fields.Many2one('drone.field', string="Field", required=True, domain="[('farmer_id', '=', farmer_id)]", tracking=True)
    service_id = fields.Many2one('drone.spraying.service', string="Service", required=True, tracking=True)
    village = fields.Char(related="farmer_id.village", string="Village", readonly=True)
    
    crop = fields.Char(string="Crop", tracking=True)
    planned_area = fields.Float(string="Planned Area", tracking=True)
    actual_area = fields.Float(string="Actual Area", tracking=True)
    
    drone_id = fields.Many2one('drone.spraying.drone', string="Drone", required=True, tracking=True)
    pilot_id = fields.Many2one('drone.spraying.pilot', string="Pilot", required=True, tracking=True)
    
    scheduled_date = fields.Datetime(string="Scheduled Date", required=True, default=fields.Datetime.now, tracking=True)
    start_time = fields.Datetime(string="Start Time", readonly=True, tracking=True)
    end_time = fields.Datetime(string="End Time", readonly=True, tracking=True)
    flight_hours = fields.Float(string="Flight Hours", compute="_compute_flight_hours", store=True, readonly=False, tracking=True)

    @api.depends('start_time', 'end_time')
    def _compute_flight_hours(self):
        for rec in self:
            if rec.start_time and rec.end_time:
                duration = rec.end_time - rec.start_time
                rec.flight_hours = round(duration.total_seconds() / 3600.0, 2)
            else:
                rec.flight_hours = rec.flight_hours or 0.0
    
    spray_qty = fields.Float(string="Spray Quantity", tracking=True)
    qty_unit = fields.Selection(
        selection='_selection_qty_unit',
        string="Quantity Unit",
        default=lambda self: 'liter' if get_measurement_system(self.env) == 'metric' else 'gallon',
    )
    
    weather = fields.Char(string="Weather Condition", tracking=True)
    temperature = fields.Float(string="Temperature")
    wind_speed = fields.Float(string="Wind Speed")
    measurement_system = fields.Selection(
        [('metric', 'Metric'), ('imperial', 'Imperial')],
        compute="_compute_measurement_units",
    )
    area_unit_label = fields.Char(string="Area Unit", compute="_compute_measurement_units")
    rate_unit_label = fields.Char(string="Rate Unit", compute="_compute_measurement_units")
    temperature_unit_label = fields.Char(string="Temperature Unit", compute="_compute_measurement_units")
    wind_speed_unit_label = fields.Char(string="Wind Speed Unit", compute="_compute_measurement_units")
    remarks = fields.Text(string="Remarks")
    
    photo_before = fields.Binary(string="Before Photo")
    photo_after = fields.Binary(string="After Photo")
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('scheduled', 'Scheduled'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ], string="State", default='draft', tracking=True, readonly=True)

    # Pricing & Invoicing
    rate = fields.Float(string="Rate", required=True, tracking=True)
    service_amount = fields.Monetary(string="Service Amount", compute="_compute_pricing", store=True)
    extra_charges = fields.Monetary(string="Extra Charges", default=0.0, tracking=True)
    discount = fields.Monetary(string="Discount", default=0.0, tracking=True)
    tax_id = fields.Many2one('account.tax', string="Tax")
    tax_amount = fields.Monetary(string="Tax Amount", compute="_compute_pricing", store=True)
    total_amount = fields.Monetary(string="Total Amount", compute="_compute_pricing", store=True)
    currency_id = fields.Many2one('res.currency', string="Currency", default=lambda self: self.env.company.currency_id)
    
    invoice_id = fields.Many2one('account.move', string="Invoice", readonly=True, copy=False)
    sale_order_id = fields.Many2one('sale.order', string="Customer Order", readonly=True, copy=False)
    sale_order_line_id = fields.Many2one('sale.order.line', string="Quoted Service Line", readonly=True, copy=False)
    invoice_count = fields.Integer(string="Invoice Count", compute="_compute_invoice_count")
    manager_approved = fields.Boolean(string="Manager Approved", default=False, copy=False, tracking=True)

    @api.depends('service_id.price_unit')
    def _compute_measurement_units(self):
        system = get_measurement_system(self.env)
        for rec in self:
            rec.measurement_system = system
            rec.area_unit_label = 'ha' if system == 'metric' else 'ac'
            rec.rate_unit_label = '' if rec.service_id.price_unit == 'fixed' else rec.area_unit_label
            rec.temperature_unit_label = '°C' if system == 'metric' else '°F'
            rec.wind_speed_unit_label = 'km/h' if system == 'metric' else 'mph'

    @api.model
    def _selection_qty_unit(self):
        if get_measurement_system(self.env) == 'metric':
            return [('liter', 'Liters'), ('kg', 'Kilograms')]
        return [('gallon', 'US Gallons'), ('lb', 'Pounds')]

    @api.depends('rate', 'actual_area', 'planned_area', 'extra_charges', 'discount', 'tax_id', 'service_id.price_unit')
    def _compute_pricing(self):
        for rec in self:
            area = rec.actual_area or rec.planned_area or 0.0
            if rec.service_id and rec.service_id.price_unit == 'fixed':
                service_amount = rec.rate
            else:
                service_amount = rec.rate * area
            
            rec.service_amount = service_amount
            
            tax_amount = 0.0
            if rec.tax_id:
                tax_amount = (service_amount + rec.extra_charges - rec.discount) * (rec.tax_id.amount / 100.0)
            
            rec.tax_amount = tax_amount
            rec.total_amount = service_amount + rec.extra_charges - rec.discount + tax_amount

    def _compute_invoice_count(self):
        for rec in self:
            rec.invoice_count = 1 if rec.invoice_id else 0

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

    @api.onchange('service_id')
    def _onchange_service_id(self):
        if self.service_id:
            self.rate = self.service_id.price

    @api.onchange('pilot_id')
    def _onchange_pilot_id(self):
        if not self.pilot_id:
            return

        pilot = self.pilot_id

        # Priority 1: Pilot is on Leave
        if pilot.status == 'leave':
            return {
                'warning': {
                    'title': _("Pilot on Leave"),
                    'message': _("The assigned pilot '%s' is currently on Leave and may not be available for this job. Please confirm availability before scheduling.") % pilot.name
                }
            }

        # Priority 2: Pilot is Inactive
        if pilot.status == 'inactive':
            return {
                'warning': {
                    'title': _("Pilot Inactive"),
                    'message': _("The assigned pilot '%s' is marked as Inactive. Please reactivate the pilot before assigning them to a job.") % pilot.name
                }
            }

        # Priority 3: Certification expired or expiring soon
        if pilot.certification_status in ['expired', 'expiring_soon']:
            expiry_str = pilot.certification_expiry.strftime('%Y-%m-%d') if pilot.certification_expiry else 'N/A'
            return {
                'warning': {
                    'title': _("Pilot Certification Warning"),
                    'message': _("The assigned pilot '%s' has an %s certification (Expiry: %s). Please verify before scheduling.") % (
                        pilot.name,
                        pilot.certification_status.upper(),
                        expiry_str
                    )
                }
            }

    @api.constrains('actual_area', 'field_id', 'manager_approved')
    def _check_actual_area(self):
        for rec in self:
            if rec.actual_area and rec.field_id and rec.actual_area > rec.field_id.area:
                if not rec.manager_approved:
                    if self.env.user.has_group('dev_drone_spraying_management.group_drone_manager'):
                        rec.manager_approved = True
                    else:
                        raise ValidationError(_("Actual area (%s) cannot exceed the field area (%s) without Manager Approval.") % (rec.actual_area, rec.field_id.area))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                vals['name'] = self.env['ir.sequence'].next_by_code('drone.spraying.job') or '/'
            
            # Check overlap on creation
            if vals.get('drone_id') and vals.get('pilot_id') and vals.get('scheduled_date'):
                sched_date = fields.Datetime.to_datetime(vals.get('scheduled_date'))
                self._check_overlap(vals.get('drone_id'), vals.get('pilot_id'), sched_date)
                
        return super(DroneSprayingJob, self).create(vals_list)

    def write(self, vals):
        for rec in self:
            drone_id = vals.get('drone_id', rec.drone_id.id)
            pilot_id = vals.get('pilot_id', rec.pilot_id.id)
            sched_date = fields.Datetime.to_datetime(vals.get('scheduled_date', rec.scheduled_date))
            
            if 'drone_id' in vals or 'pilot_id' in vals or 'scheduled_date' in vals:
                self._check_overlap(drone_id, pilot_id, sched_date, ignore_job_id=rec.id)
                
        return super(DroneSprayingJob, self).write(vals)

    @api.model
    def _check_overlap(self, drone_id, pilot_id, scheduled_date, ignore_job_id=None):
        if not scheduled_date:
            return
        
        # Check if another job for same drone or pilot is within +/- 2 hours
        start_window = scheduled_date - datetime.timedelta(hours=2)
        end_window = scheduled_date + datetime.timedelta(hours=2)
        
        domain_drone = [
            ('drone_id', '=', drone_id),
            ('scheduled_date', '>=', start_window),
            ('scheduled_date', '<=', end_window),
            ('state', 'in', ['scheduled', 'in_progress', 'completed']),
        ]
        domain_pilot = [
            ('pilot_id', '=', pilot_id),
            ('scheduled_date', '>=', start_window),
            ('scheduled_date', '<=', end_window),
            ('state', 'in', ['scheduled', 'in_progress', 'completed']),
        ]
        if ignore_job_id:
            domain_drone.append(('id', '!=', ignore_job_id))
            domain_pilot.append(('id', '!=', ignore_job_id))
            
        overlapping_drone = self.search(domain_drone, limit=1)
        if overlapping_drone:
            raise ValidationError(_("Overlapping conflict: The drone '%s' is already assigned to Job '%s' scheduled at %s.") % (
                overlapping_drone.drone_id.name,
                overlapping_drone.name,
                fields.Datetime.context_timestamp(self, overlapping_drone.scheduled_date).strftime('%Y-%m-%d %H:%M:%S')
            ))
            
        overlapping_pilot = self.search(domain_pilot, limit=1)
        if overlapping_pilot:
            raise ValidationError(_("Overlapping conflict: The pilot '%s' is already assigned to Job '%s' scheduled at %s.") % (
                overlapping_pilot.pilot_id.name,
                overlapping_pilot.name,
                fields.Datetime.context_timestamp(self, overlapping_pilot.scheduled_date).strftime('%Y-%m-%d %H:%M:%S')
            ))

    def action_confirm(self):
        for rec in self:
            # Block: Drone not available
            if rec.drone_id.status in ['maintenance', 'out_of_service']:
                raise ValidationError(_("Drone '%s' is in status '%s' and cannot be scheduled.") % (rec.drone_id.name, rec.drone_id.status))
            # Block: Pilot on Leave
            if rec.pilot_id.status == 'leave':
                raise ValidationError(_("Cannot confirm job '%s': Pilot '%s' is currently on Leave. Please assign an available pilot.") % (rec.name, rec.pilot_id.name))
            # Block: Pilot Inactive
            if rec.pilot_id.status == 'inactive':
                raise ValidationError(_("Cannot confirm job '%s': Pilot '%s' is Inactive. Please reactivate the pilot or assign another.") % (rec.name, rec.pilot_id.name))
            rec.state = 'scheduled'
            rec.drone_id.status = 'scheduled'
            rec.pilot_id.status = 'scheduled'

    def action_start(self):
        require_before_photo = get_boolean_parameter(
            self.env, REQUIRE_BEFORE_PHOTO_PARAMETER
        )
        for rec in self:
            if require_before_photo and not rec.photo_before:
                raise ValidationError(_("Please upload the 'Before Photo' before starting the job '%s'.") % rec.name)
            rec.state = 'in_progress'
            rec.start_time = fields.Datetime.now()
            rec.drone_id.status = 'in_operation'
            rec.pilot_id.status = 'on_duty'

    def action_complete(self):
        require_after_photo = get_boolean_parameter(
            self.env, REQUIRE_AFTER_PHOTO_PARAMETER
        )
        for rec in self:
            if not rec.actual_area or rec.actual_area <= 0.0:
                raise ValidationError(_("Actual Area must be entered and greater than 0 before completing the job."))
            if require_after_photo and not rec.photo_after:
                raise ValidationError(_("Please upload the 'After Photo' before completing the job '%s'.") % rec.name)
            rec.state = 'completed'
            rec.end_time = fields.Datetime.now()
            rec.drone_id.status = 'available'
            rec.pilot_id.status = 'available'
            
            # Sync with Request state
            if rec.request_id:
                rec.request_id.state = 'completed'

    def action_cancel(self):
        for rec in self:
            rec.state = 'cancelled'
            rec.drone_id.status = 'available'
            rec.pilot_id.status = 'available'
            
            # Sync with Request state
            if rec.request_id:
                rec.request_id.state = 'cancelled'

    def action_create_invoice(self):
        self._check_invoice_creation()
        return gate_decision_action(self, 'invoice')

    def _check_invoice_creation(self):
        self.ensure_one()
        if self.state != 'completed':
            raise ValidationError(_("Invoices can only be created for completed spraying jobs."))
        if self.invoice_id:
            raise ValidationError(_("An invoice has already been created for this job."))

        if not self.sale_order_id or self.sale_order_id.state != 'sale':
            raise ValidationError(_("An accepted customer quotation is required to create the invoice."))
        if not self.sale_order_line_id:
            raise ValidationError(_("The accepted quotation is missing its spraying service line."))

    def _create_invoice_with_gate(self, card):
        self._check_invoice_creation()
        if card and (card.farmer_id != self.farmer_id or not card._is_usable()):
            raise ValidationError(_("The GATE card is not verified and current for this farmer."))
        service_line = self.sale_order_line_id
        quantity = 1.0 if self.service_id.price_unit == 'fixed' else self.actual_area
        service_line_values = {'product_uom_qty': quantity}
        if self.request_id:
            service_line_values['name'] = (
                self.request_id._get_quote_line_description()
            )
            if self.service_id.price_unit != 'fixed':
                self.rate = self.service_id.get_pricing_rate(
                    self.actual_area,
                    self.request_id.requested_application_rate,
                )
                service_line_values['price_unit'] = self.rate
        if service_line.qty_delivered_method == 'manual':
            service_line_values['qty_delivered'] = quantity
        service_line.write(service_line_values)

        adjustment_lines = []
        if self.extra_charges:
            adjustment_lines.append({
                'name': _("Extra charges - Job Ref: %s") % self.name,
                'price_unit': self.extra_charges,
            })
        if self.discount:
            adjustment_lines.append({
                'name': _("Discount - Job Ref: %s") % self.name,
                'price_unit': -self.discount,
            })
        created_adjustments = self.env['sale.order.line']
        for line_vals in adjustment_lines:
            adjustment_line = self.env['sale.order.line'].create({
                'order_id': self.sale_order_id.id,
                'name': line_vals['name'],
                'product_id': service_line.product_id.id,
                'product_uom_id': service_line.product_uom_id.id,
                'product_uom_qty': 1.0,
                'price_unit': line_vals['price_unit'],
                'tax_ids': [(6, 0, service_line.tax_ids.ids)],
            })
            if adjustment_line.qty_delivered_method == 'manual':
                adjustment_line.write({'qty_delivered': 1.0})
            created_adjustments |= adjustment_line

        invoices = self.sale_order_id._create_invoices()
        if not invoices:
            raise ValidationError(_("Odoo did not create an invoice for the accepted quotation."))
        invoice = invoices[:1]
        if card:
            invoice.invoice_line_ids.write({'tax_ids': [(5, 0, 0)]})
            invoice.gate_card_id = card
        elif self.sale_order_id.gate_card_id:
            invoice_lines = (service_line | created_adjustments).invoice_lines.filtered(
                lambda line: line.move_id == invoice
            )
            invoice_lines.write({
                'tax_ids': [(6, 0, self.sale_order_id.gate_original_tax_ids.ids)],
            })
        if self.request_id:
            service_invoice_lines = service_line.invoice_lines.filtered(
                lambda line: line.move_id == invoice
            )
            service_invoice_lines.write({
                'name': self.request_id._get_quote_line_description(),
            })
        self.invoice_id = invoice.id
        return {
            'name': 'Customer Invoice',
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': invoice.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_view_invoice(self):
        self.ensure_one()
        if not self.invoice_id:
            return {}
        return {
            'name': 'Invoice',
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'res_id': self.invoice_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
