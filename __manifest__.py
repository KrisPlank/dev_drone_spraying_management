# -*- coding: utf-8 -*-
##############################################################################
#
#    OpenERP, Open Source Management Solution
#    Copyright (C) 2015 DevIntelle Consulting Service Pvt.Ltd (<http://www.devintellecs.com>).
#
#    For Module Support : devintelle@gmail.com  or Skype : devintelle
#
##############################################################################

{
    'name': 'Drone Spraying Service Management for Odoo | Agriculture Drone Fleet and Pilot Scheduling',
    'version': '19.0.1.5.0',
    'sequence': 1,
    'category': 'Services',
    'summary': 'Drone Spraying Service Management Drone Spraying Management Agriculture Drone Spraying Agricultural Drone Service Management Drone Spraying Software Crop Spraying Management Pesticide Spraying Service Drone Service Booking Drone Fleet Management Drone Pilot Management Spraying Job Scheduling Farm Spraying Service Crop Protection Service Management Drone Maintenance Log Farmer and Field Management Spray Job Invoicing Drone Booking Portal UAV Spraying Management Precision Agriculture Drone Agri Drone Operations',
    'description': """
Drone spraying runs on tight windows, and a double booked pilot costs you the day. This app runs an agricultural spraying business end to end, from the booking a farmer makes online to the invoice for the sprayed field.

Drone spraying requests land in your pipeline the moment a farmer picks a field, a service and a slot online. Your team confirms one, assigns a drone and a pilot, then turns it into a scheduled job. The pilot records the area covered, the spray used, the weather and a picture before and after.

Key features:
Take bookings on your site, with new farmers registering and adding their first field.
Let farmers follow a request by its number and see the stage, the assigned drone and pilot.
Keep farmer records with village and address, and a contact created for invoicing.
Record each field with its area, crop, growth stage and map coordinates.
Set a base service rate, per-area price breaks, application-rate increases and a minimum line total; fixed-price services remain available.
Choose metric or imperial measurements in Settings; existing operational measurements and area-based rates convert with the selection.
Hold each drone with its model, serial, tank capacity and paperwork expiry dates.
Count flying hours and show how many remain before the next service.
Flag a pilot certificate as valid, expiring soon or expired, and stand down lapsed pilots.
Refuse a drone or pilot booked twice inside a two hour window.
Choose whether before and after photos are required when starting and completing jobs, then invoice the farmer once the job is done.

Set up your services and rates, add the drones and pilots, then open the booking page. A new farmer registers online, picks a field and asks for a morning or afternoon slot.

Confirm the request and one button creates the scheduled job, carrying the farmer, field, service, rate and assignment across. The slot the farmer asked for becomes a real time on the calendar, read by day, week or month and narrowed by drone or pilot.

On the day the pilot logs weather, wind and spray quantity, then the area covered. Spraying more than the registered field area needs a manager to sign off. The charge follows your pricing basis with extras, discount and tax, and the job prints as a signed service sheet.

Create and send a Sales quotation from a submitted request. Once the customer accepts it, confirm the request and schedule the job. Completing the job updates the accepted order with the actual area and final charges, then creates the customer invoice.

Drone spraying contractors, agri-service companies and crop protection providers use this, with the schedulers and pilots who run the fleet.

Benefits:
Avoid wasted trips, since a clashing drone or pilot is refused at booking.
Bill accurately, because the charge follows the area actually sprayed.
Answer farmer calls less often, as they track the request themselves.
Keep drones airworthy, with flying hours and paperwork expiry in view.

Works with Odoo 19 Community and Enterprise, alongside the Invoicing, Website and Employees apps.

Install it to run drone spraying from the booking page through to the invoice.
""",
    'depends': [
        'base',
        'mail',
        'account',
        'sale',
        'payment',
        'account_payment',
        'hr',
        'portal',
        'website',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'data/gate_card_cron.xml',
        'data/website_menu.xml',
        'views/gate_card_views.xml',
        'views/farmer_views.xml',
        'views/field_views.xml',
        'views/service_views.xml',
        'views/account_move_views.xml',
        'views/drone_views.xml',
        'views/pilot_views.xml',
        'views/request_views.xml',
        'views/job_views.xml',
        'views/maintenance_views.xml',
        'views/dashboard_views.xml',
        'views/report_views.xml',
        'views/menus.xml',
        'views/res_config_settings_views.xml',
        'views/mail_followers_views.xml',
        'views/website_templates.xml',
        'report/job_report_templates.xml',
        'report/reports.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'dev_drone_spraying_management/static/src/css/dashboard.css',
            'dev_drone_spraying_management/static/src/js/dashboard.js',
            'dev_drone_spraying_management/static/src/xml/dashboard.xml',
        ],
        'web.assets_frontend': [
            'dev_drone_spraying_management/static/src/css/website_portal.css',
        ],
    },
    'demo': [
        'demo/demo_data.xml',
    ],
    'test': [],
    'css': [],
    'qweb': [],
    'js': [],
    'images': ['images/main_screenshot.gif'],
    'installable': True,
    'application': True,
    'auto_install': False,
    
    #author and support Details
    'author': 'DevIntelle Consulting Service Pvt.Ltd',
    'website': 'https://www.devintellecs.com',    
    'maintainer': 'DevIntelle Consulting Service Pvt.Ltd', 
    'support': 'devintelle@gmail.com',
    'price':69.0,
    'currency':'EUR',
    #'live_test_url':'https://youtu.be/A5kEBboAh_k',
    'license': 'LGPL-3',
}

# vim:expandtab:smartindent:tabstop=4:softtabstop=4:shiftwidth=4:
