from odoo import fields, models

from .measurement_units import (
    APPLICATION_RATE_FACTORS,
    AREA_FACTORS,
    MASS_FACTORS,
    MEASUREMENT_SYSTEM_PARAMETER,
    PUBLIC_FORMS_PARAMETER,
    REQUIRE_AFTER_PHOTO_PARAMETER,
    REQUIRE_BEFORE_PHOTO_PARAMETER,
    SPEED_FACTORS,
    VOLUME_FACTORS,
    application_rate_unit_for_system,
    area_unit_for_system,
    convert_area,
    convert_temperature,
    get_boolean_parameter,
    get_measurement_system,
)


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    measurement_system = fields.Selection(
        [('metric', 'Metric'), ('imperial', 'Imperial')],
        string="Measurement System",
        default='metric',
        config_parameter=MEASUREMENT_SYSTEM_PARAMETER,
    )
    require_before_photo = fields.Boolean(
        string="Require Before Photo",
        default=True,
    )
    require_after_photo = fields.Boolean(
        string="Require After Photo",
        default=True,
    )
    public_forms_enabled = fields.Boolean(
        string="Public Spraying Forms",
        default=True,
    )

    def get_values(self):
        values = super().get_values()
        values.update({
            'require_before_photo': get_boolean_parameter(
                self.env, REQUIRE_BEFORE_PHOTO_PARAMETER
            ),
            'require_after_photo': get_boolean_parameter(
                self.env, REQUIRE_AFTER_PHOTO_PARAMETER
            ),
            'public_forms_enabled': get_boolean_parameter(
                self.env, PUBLIC_FORMS_PARAMETER
            ),
        })
        return values

    def set_values(self):
        self.ensure_one()
        old_system = get_measurement_system(self.env)
        old_public_forms_enabled = get_boolean_parameter(self.env, PUBLIC_FORMS_PARAMETER)
        super().set_values()
        parameters = self.env['ir.config_parameter'].sudo()
        parameters.set_param(
            REQUIRE_BEFORE_PHOTO_PARAMETER, str(self.require_before_photo)
        )
        parameters.set_param(
            REQUIRE_AFTER_PHOTO_PARAMETER, str(self.require_after_photo)
        )
        parameters.set_param(PUBLIC_FORMS_PARAMETER, str(self.public_forms_enabled))
        self.env['website.menu'].invalidate_model(['is_visible'])
        if old_public_forms_enabled != self.public_forms_enabled:
            self.env.registry.clear_cache('templates')
        if old_system != self.measurement_system:
            self._convert_measurements(old_system, self.measurement_system)

    def _convert_measurements(self, old_system, new_system):
        old_area_unit = area_unit_for_system(old_system)
        new_area_unit = area_unit_for_system(new_system)
        area_factor = AREA_FACTORS[(old_area_unit, new_area_unit)]
        old_rate_unit = application_rate_unit_for_system(old_system)
        new_rate_unit = application_rate_unit_for_system(new_system)
        application_rate_factor = APPLICATION_RATE_FACTORS[
            (old_rate_unit, new_rate_unit)
        ]
        context = {'tracking_disable': True}

        fields_to_convert = self.env['drone.field'].sudo().with_context(
            active_test=False, **context
        ).search([])
        for field_record in fields_to_convert:
            if field_record.area_unit != new_area_unit:
                field_record.write({
                    'area': convert_area(field_record.area, field_record.area_unit, new_area_unit),
                    'area_unit': new_area_unit,
                })

        requests = self.env['drone.spraying.request'].sudo().with_context(
            **context
        ).search([])
        for request_record in requests:
            request_record.write({
                'planned_area': request_record.planned_area * area_factor,
                'requested_application_rate':
                    request_record.requested_application_rate * application_rate_factor,
            })

        jobs = self.env['drone.spraying.job'].sudo().with_context(
            **context
        ).search([])
        for job in jobs:
            values = {
                'planned_area': job.planned_area * area_factor,
                'actual_area': job.actual_area * area_factor,
            }
            if job.service_id.price_unit != 'fixed':
                values['rate'] = job.rate * convert_area(
                    1.0, new_area_unit, old_area_unit
                )
            job.write(values)

        for job_id, temperature in self._stored_values('drone_spraying_job', 'temperature'):
            self.env.cr.execute(
                'UPDATE drone_spraying_job SET temperature = %s WHERE id = %s',
                (convert_temperature(temperature, old_system, new_system), job_id),
            )
        for job_id, wind_speed in self._stored_values('drone_spraying_job', 'wind_speed'):
            source_unit = 'km/h' if old_system == 'metric' else 'mph'
            target_unit = 'mph' if new_system == 'imperial' else 'km/h'
            self.env.cr.execute(
                'UPDATE drone_spraying_job SET wind_speed = %s WHERE id = %s',
                (wind_speed * SPEED_FACTORS[(source_unit, target_unit)], job_id),
            )
        if new_system == 'imperial':
            self.env.cr.execute(
                """
                UPDATE drone_spraying_job
                   SET spray_qty = CASE
                       WHEN qty_unit = 'liter' THEN spray_qty * %s
                       WHEN qty_unit = 'kg' THEN spray_qty * %s
                       ELSE spray_qty
                   END,
                       qty_unit = CASE
                       WHEN qty_unit = 'liter' THEN 'gallon'
                       WHEN qty_unit = 'kg' THEN 'lb'
                       ELSE qty_unit
                   END
                 WHERE spray_qty IS NOT NULL
                """,
                (VOLUME_FACTORS[('liter', 'gallon')], MASS_FACTORS[('kg', 'lb')]),
            )
            self.env.cr.execute(
                """
                UPDATE drone_spraying_job
                   SET qty_unit = CASE
                       WHEN qty_unit = 'liter' THEN 'gallon'
                       WHEN qty_unit = 'kg' THEN 'lb'
                       ELSE qty_unit
                   END
                 WHERE spray_qty IS NULL
                """
            )
        else:
            self.env.cr.execute(
                """
                UPDATE drone_spraying_job
                   SET spray_qty = CASE
                       WHEN qty_unit = 'gallon' THEN spray_qty * %s
                       WHEN qty_unit = 'lb' THEN spray_qty * %s
                       ELSE spray_qty
                   END,
                       qty_unit = CASE
                       WHEN qty_unit = 'gallon' THEN 'liter'
                       WHEN qty_unit = 'lb' THEN 'kg'
                       ELSE qty_unit
                   END
                 WHERE spray_qty IS NOT NULL
                """,
                (VOLUME_FACTORS[('gallon', 'liter')], MASS_FACTORS[('lb', 'kg')]),
            )
            self.env.cr.execute(
                """
                UPDATE drone_spraying_job
                   SET qty_unit = CASE
                       WHEN qty_unit = 'gallon' THEN 'liter'
                       WHEN qty_unit = 'lb' THEN 'kg'
                       ELSE qty_unit
                   END
                 WHERE spray_qty IS NULL
                """
            )
        for drone_id, tank_capacity in self._stored_values('drone_spraying_drone', 'tank_capacity'):
            factor = VOLUME_FACTORS[
                ('liter', 'gallon') if new_system == 'imperial' else ('gallon', 'liter')
            ]
            self.env.cr.execute(
                'UPDATE drone_spraying_drone SET tank_capacity = %s WHERE id = %s',
                (tank_capacity * factor, drone_id),
            )

        self._convert_open_quotation_lines(old_area_unit, new_area_unit)
        self._convert_service_rates(
            old_area_unit, new_area_unit, application_rate_factor
        )

    def _convert_service_rates(
        self, old_area_unit, new_area_unit, application_rate_factor
    ):
        area_factor = AREA_FACTORS[(old_area_unit, new_area_unit)]
        price_factor = convert_area(1.0, new_area_unit, old_area_unit)
        services = self.env['drone.spraying.service'].sudo().with_context(
            active_test=False, tracking_disable=True
        ).search([('price_unit', '!=', 'fixed')])
        for service in services:
            service.write({
                'price': service.price * price_factor,
                'application_rate_threshold':
                    service.application_rate_threshold * application_rate_factor,
                'application_rate_interval':
                    service.application_rate_interval * application_rate_factor,
                'application_rate_price_jump':
                    service.application_rate_price_jump * price_factor,
                'price_unit': new_area_unit,
            })

        price_breaks = self.env[
            'drone.spraying.service.price.break'
        ].sudo().search([])
        for price_break in price_breaks:
            price_break.write({
                'minimum_area': price_break.minimum_area * area_factor,
                'price': price_break.price * price_factor,
            })

    def _convert_open_quotation_lines(self, old_area_unit, new_area_unit):
        linked_lines = {}
        for model_name in ('drone.spraying.request', 'drone.spraying.job'):
            records = self.env[model_name].sudo().search([])
            for record in records:
                line = record.sale_order_line_id
                if line and record.service_id.price_unit != 'fixed':
                    linked_lines[line.id] = line

        for line in linked_lines.values():
            if line.qty_invoiced:
                continue
            line_values = {
                'product_uom_qty': convert_area(
                    line.product_uom_qty, old_area_unit, new_area_unit
                ),
                'price_unit': line.price_unit * convert_area(
                    1.0, new_area_unit, old_area_unit
                ),
            }
            if line.qty_delivered_method == 'manual':
                line_values['qty_delivered'] = convert_area(
                    line.qty_delivered, old_area_unit, new_area_unit
                )
            line.sudo().with_context(tracking_disable=True).write(line_values)

    def _stored_values(self, table, column):
        self.env.cr.execute(
            f'SELECT id, {column} FROM {table} WHERE {column} IS NOT NULL'
        )
        return self.env.cr.fetchall()


class WebsiteMenu(models.Model):
    _inherit = 'website.menu'

    def _compute_visible(self):
        super()._compute_visible()
        if not get_boolean_parameter(self.env, PUBLIC_FORMS_PARAMETER):
            menu = self.env.ref(
                'dev_drone_spraying_management.menu_drone_spraying',
                raise_if_not_found=False,
            )
            for item in self:
                if item == menu or item.url in ('/drone_spraying', '/drone_spraying/home'):
                    item.is_visible = False

