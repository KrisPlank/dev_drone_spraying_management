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
from werkzeug.exceptions import NotFound
from odoo import http, fields, _
from odoo.http import request

from ..models.measurement_units import (
    PUBLIC_FORMS_PARAMETER,
    area_unit_for_system,
    get_boolean_parameter,
    get_measurement_system,
)

class DroneSprayingDashboardController(http.Controller):

    def _check_public_forms_enabled(self):
        if not get_boolean_parameter(request.env, PUBLIC_FORMS_PARAMETER):
            raise NotFound()

    @http.route('/drone_spraying/dashboard_stats', type='json', auth='user')
    def get_dashboard_stats(self, filters=None):
        domain_job = []
        domain_request = []
        
        job_invoice_ids = request.env['drone.spraying.job'].search([('invoice_id', '!=', False)]).mapped('invoice_id.id')
        domain_invoice = [('move_type', '=', 'out_invoice'), ('id', 'in', job_invoice_ids or [-1])]
        
        if filters:
            # 1. Date filter
            date_preset = filters.get('date_preset')
            date_start = filters.get('date_start')
            date_end = filters.get('date_end')
            
            today_date = fields.Date.today()
            start_dt = None
            end_dt = None
            
            if date_preset == 'today':
                start_dt = datetime.datetime.combine(today_date, datetime.time.min)
                end_dt = datetime.datetime.combine(today_date, datetime.time.max)
            elif date_preset == 'this_week':
                start_of_week = today_date - datetime.timedelta(days=today_date.weekday())
                end_of_week = start_of_week + datetime.timedelta(days=6)
                start_dt = datetime.datetime.combine(start_of_week, datetime.time.min)
                end_dt = datetime.datetime.combine(end_of_week, datetime.time.max)
            elif date_preset == 'this_month':
                start_of_month = today_date.replace(day=1)
                # Next month start minus 1 day
                next_month = today_date.replace(day=28) + datetime.timedelta(days=4)
                end_of_month = next_month - datetime.timedelta(days=next_month.day)
                start_dt = datetime.datetime.combine(start_of_month, datetime.time.min)
                end_dt = datetime.datetime.combine(end_of_month, datetime.time.max)
            elif date_preset == 'custom' or (date_start or date_end):
                if date_start:
                    start_dt = datetime.datetime.combine(fields.Date.from_string(date_start), datetime.time.min)
                if date_end:
                    end_dt = datetime.datetime.combine(fields.Date.from_string(date_end), datetime.time.max)
            
            if start_dt:
                domain_job.append(('scheduled_date', '>=', start_dt))
                domain_request.append(('preferred_date', '>=', start_dt.date()))
                domain_invoice.append(('invoice_date', '>=', start_dt.date()))
            if end_dt:
                domain_job.append(('scheduled_date', '<=', end_dt))
                domain_request.append(('preferred_date', '<=', end_dt.date()))
                domain_invoice.append(('invoice_date', '<=', end_dt.date()))
                
            # 2. Client / Farmer filter
            farmer_id = filters.get('farmer_id')
            if farmer_id and farmer_id != 'all':
                farmer_id_int = int(farmer_id)
                domain_job.append(('farmer_id', '=', farmer_id_int))
                domain_request.append(('farmer_id', '=', farmer_id_int))
                
                # Fetch res.partner linked to farmer
                farmer = request.env['drone.farmer'].browse(farmer_id_int)
                if farmer and farmer.partner_id:
                    domain_invoice.append(('partner_id', '=', farmer.partner_id.id))
                else:
                    domain_invoice.append(('id', '=', 0)) # No invoices if no partner
                    
        # Service Requests by state
        req_states = ['draft', 'submitted', 'confirmed', 'scheduled', 'completed', 'cancelled']
        request_stats = {}
        for state in req_states:
            request_stats[state] = request.env['drone.spraying.request'].search_count(domain_request + [('state', '=', state)])
        request_stats['rejected'] = request_stats['cancelled']
        request_stats['total'] = request.env['drone.spraying.request'].search_count(domain_request)
        
        # Spraying Jobs by state
        job_states = ['draft', 'scheduled', 'in_progress', 'completed', 'cancelled']
        job_stats = {}
        for state in job_states:
            job_stats[state] = request.env['drone.spraying.job'].search_count(domain_job + [('state', '=', state)])
        job_stats['total'] = sum(job_stats.values())
        
        # Invoices by state
        invoice_states = ['draft', 'posted', 'cancel']
        invoice_stats = {}
        for state in invoice_states:
            invoice_stats[state] = request.env['account.move'].search_count(domain_invoice + [('state', '=', state)])
            
        invoice_stats['paid'] = request.env['account.move'].search_count(domain_invoice + [
            ('state', '=', 'posted'),
            ('payment_state', 'in', ['paid', 'in_payment'])
        ])
        invoice_stats['total_count'] = sum(invoice_stats.values()) - invoice_stats['paid']
        
        # Total Invoiced Amount
        invoices = request.env['account.move'].search(domain_invoice + [('state', '=', 'posted')])
        total_amount = sum(invoices.mapped('amount_total_signed'))
        invoice_stats['total_amount'] = total_amount
        invoice_stats['currency'] = request.env.company.currency_id.name
        
        # Farmers list for filter
        farmers = request.env['drone.farmer'].search([])
        farmer_list = [{'id': f.id, 'name': f.name} for f in farmers]
        
        # Recent Service Requests
        recent_requests = []
        recent_req_records = request.env['drone.spraying.request'].search(domain_request, limit=5, order='id desc')
        for req in recent_req_records:
            recent_requests.append({
                'id': req.id,
                'name': req.name or f"REQ-{req.id}",
                'farmer': req.farmer_id.name,
                'field': req.field_id.name if req.field_id else 'Not Set',
                'service': req.service_id.name,
                'date': req.preferred_date.strftime('%Y-%m-%d') if req.preferred_date else 'Not Set',
                'state': req.state
            })
            
        # Recent Spraying Jobs
        recent_jobs = []
        recent_job_records = request.env['drone.spraying.job'].search(domain_job, limit=5, order='id desc')
        for job in recent_job_records:
            recent_jobs.append({
                'id': job.id,
                'name': job.name,
                'farmer': job.farmer_id.name,
                'field': job.field_id.name,
                'service': job.service_id.name,
                'date': job.scheduled_date.strftime('%Y-%m-%d %H:%M') if job.scheduled_date else 'Not Set',
                'state': job.state
            })
            
        # Recent Invoices
        recent_invoices = []
        recent_inv_records = request.env['account.move'].search(domain_invoice, limit=5, order='id desc')
        for inv in recent_inv_records:
            recent_invoices.append({
                'id': inv.id,
                'name': inv.name if inv.name and inv.name != '/' else f"Draft-{inv.id}",
                'partner': inv.partner_id.name,
                'date': inv.invoice_date.strftime('%Y-%m-%d') if inv.invoice_date else 'Not Set',
                'amount': inv.amount_total,
                'currency': inv.currency_id.name,
                'state': inv.state,
                'payment_state': inv.payment_state or 'not_paid'
            })
            
        return {
            'request_stats': request_stats,
            'job_stats': job_stats,
            'invoice_stats': invoice_stats,
            'farmers': farmer_list,
            'recent_requests': recent_requests,
            'recent_jobs': recent_jobs,
            'recent_invoices': recent_invoices,
            'invoice_ids': job_invoice_ids or [-1]
        }

    # ──────────────────────────────────────────────────────────────────────────
    # WEBSITE PORTAL CONTROLLER ROUTES
    # ──────────────────────────────────────────────────────────────────────────

    @http.route(['/drone_spraying', '/drone_spraying/home'], type='http', auth='public', website=True)
    def drone_spraying_portal_home(self, **kwargs):
        self._check_public_forms_enabled()
        measurement_system = get_measurement_system(request.env)
        area_unit = area_unit_for_system(measurement_system)
        area_unit_label = 'Hectares' if measurement_system == 'metric' else 'Acres'
        # Fetch active spraying services
        services = request.env['drone.spraying.service'].sudo().search([('active', '=', True)])
        
        # Fetch farmers and fields to let users test booking easily in demo/simulation
        farmers = request.env['drone.farmer'].sudo().search([('active', '=', True)])
        drones_count = request.env['drone.spraying.drone'].sudo().search_count([('status', '=', 'available')])
        pilots_count = request.env['drone.spraying.pilot'].sudo().search_count([('status', '=', 'available')])
        
        # Statistics for the animated home
        jobs_count = request.env['drone.spraying.job'].sudo().search_count([('state', '=', 'completed')])
        area_count = sum(request.env['drone.spraying.job'].sudo().search([('state', '=', 'completed')]).mapped('actual_area'))

        selected_farmer_id = int(kwargs.get('farmer_id', 0))
        selected_field_id = int(kwargs.get('field_id', 0))
        
        preselected_fields = []
        if selected_farmer_id:
            preselected_fields = request.env['drone.field'].sudo().search([
                ('farmer_id', '=', selected_farmer_id), ('active', '=', True)
            ])

        values = {
            'services': services,
            'farmers': farmers,
            'drones_count': drones_count,
            'pilots_count': pilots_count,
            'jobs_count': jobs_count,
            'area_count': area_count,
            'selected_farmer_id': selected_farmer_id,
            'selected_field_id': selected_field_id,
            'preselected_fields': preselected_fields,
            'area_unit_label': area_unit_label,
            'success_msg': kwargs.get('success_msg'),
            'error_msg': kwargs.get('error_msg')
        }
        return request.render('dev_drone_spraying_management.drone_portal_homepage', values)

    @http.route('/drone_spraying/register_farmer', type='http', auth='public', methods=['POST'], website=True)
    def register_farmer(self, **post):
        self._check_public_forms_enabled()
        try:
            name = post.get('farmer_name')
            mobile = post.get('farmer_mobile')
            email = post.get('farmer_email')
            village = post.get('farmer_village')
            
            field_name = post.get('field_name')
            field_area = float(post.get('field_area', 1.0))
            crop = post.get('crop')

            if not (name and mobile and village and field_name and field_area):
                return request.redirect('/drone_spraying?error_msg=Missing+required+profile+fields')

            # Create Farmer
            farmer_vals = {
                'name': name,
                'mobile': mobile,
                'email': email,
                'village': village,
            }
            new_farmer = request.env['drone.farmer'].sudo().create(farmer_vals)

            # Create Field linked to Farmer
            measurement_system = get_measurement_system(request.env)
            field_vals = {
                'name': field_name,
                'farmer_id': new_farmer.id,
                'area': field_area,
                'area_unit': area_unit_for_system(measurement_system),
                'crop': crop,
                'village': village
            }
            new_field = request.env['drone.field'].sudo().create(field_vals)

            return request.redirect(f'/drone_spraying?farmer_id={new_farmer.id}&field_id={new_field.id}&success_msg=Farmer+Profile+and+Field+registered+successfully!')

        except Exception as e:
            return request.redirect(f'/drone_spraying?error_msg={str(e)}')

    @http.route('/drone_spraying/fields_json', type='json', auth='public')
    def get_fields_by_farmer(self, farmer_id):
        self._check_public_forms_enabled()
        fields_records = request.env['drone.field'].sudo().search([('farmer_id', '=', int(farmer_id)), ('active', '=', True)])
        return [
            {
                'id': f.id,
                'name': f.name,
                'area': f.area,
                'area_unit': f.area_unit_label,
                'crop': f.crop or '',
            }
            for f in fields_records
        ]

    @http.route('/drone_spraying/book/submit', type='http', auth='public', methods=['POST'], website=True)
    def submit_drone_booking(self, **post):
        self._check_public_forms_enabled()
        try:
            farmer_id = int(post.get('farmer_id', 0))
            field_id = int(post.get('field_id', 0))
            service_id = int(post.get('service_id', 0))
            preferred_date = post.get('preferred_date')
            preferred_time = post.get('preferred_time', 'morning')
            notes = post.get('notes', '')

            if not (farmer_id and field_id and service_id and preferred_date):
                return request.redirect('/drone_spraying?error_msg=Missing+required+fields')

            selected_field = request.env['drone.field'].sudo().search([
                ('id', '=', field_id),
                ('farmer_id', '=', farmer_id),
                ('active', '=', True),
            ], limit=1)
            if not selected_field:
                return request.redirect('/drone_spraying?error_msg=Select+a+valid+field+for+the+farmer')

            # Parse date
            pref_date = datetime.datetime.strptime(preferred_date, '%Y-%m-%d').date()

            # Create request in Odoo
            req_vals = {
                'farmer_id': farmer_id,
                'field_id': field_id,
                'service_id': service_id,
                'planned_area': selected_field.area,
                'crop': selected_field.crop,
                'preferred_date': pref_date,
                'preferred_time': preferred_time,
                'notes': notes,
                'state': 'submitted'  # Submits instantly to the team
            }
            new_request = request.env['drone.spraying.request'].sudo().create(req_vals)
            
            # Post activity message
            new_request.sudo().message_post(body=_("New service booking submitted via farmer portal website."))

            return request.redirect(f'/drone_spraying/success?req_no={new_request.name}')
            
        except Exception as e:
            return request.redirect(f'/drone_spraying?error_msg={str(e)}')



    @http.route('/drone_spraying/success', type='http', auth='public', website=True)
    def booking_success_page(self, req_no):
        self._check_public_forms_enabled()
        req_rec = request.env['drone.spraying.request'].sudo().search([('name', '=', req_no)], limit=1)
        if not req_rec:
            return request.redirect('/drone_spraying')
        return request.render('dev_drone_spraying_management.drone_booking_success', {'drone_request': req_rec})

    @http.route(['/drone_spraying/verify', '/drone_spraying/track'], type='http', auth='public', website=True)
    def track_service_request(self, req_no=None, **kwargs):
        self._check_public_forms_enabled()
        req_rec = None
        error_msg = None
        jobs = []
        
        if req_no:
            req_rec = request.env['drone.spraying.request'].sudo().search([('name', '=', req_no)], limit=1)
            if not req_rec:
                error_msg = _("Service Request code '%s' not found. Please double check and try again.") % req_no
            else:
                jobs = request.env['drone.spraying.job'].sudo().search([('request_id', '=', req_rec.id)])

        values = {
            'req_no': req_no,
            'drone_request': req_rec,
            'error_msg': error_msg,
            'jobs': jobs
        }
        return request.render('dev_drone_spraying_management.drone_tracking_portal', values)

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4: