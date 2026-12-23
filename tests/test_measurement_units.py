from unittest.mock import patch

from odoo.tests import TransactionCase
from odoo.exceptions import ValidationError
from werkzeug.exceptions import NotFound

from ..controllers import main as drone_controller
from ..models.measurement_units import (
    APPLICATION_RATE_FACTORS,
    REQUIRE_AFTER_PHOTO_PARAMETER,
    MEASUREMENT_SYSTEM_PARAMETER,
    PUBLIC_FORMS_PARAMETER,
    REQUIRE_BEFORE_PHOTO_PARAMETER,
)


class TestMeasurementUnits(TransactionCase):
    def setUp(self):
        super().setUp()
        self.parameters = self.env['ir.config_parameter'].sudo()
        self.parameters.set_param(MEASUREMENT_SYSTEM_PARAMETER, 'metric')
        self.parameters.set_param(REQUIRE_BEFORE_PHOTO_PARAMETER, 'True')
        self.parameters.set_param(REQUIRE_AFTER_PHOTO_PARAMETER, 'True')

        farmer = self.env['drone.farmer'].create({'name': 'Unit Test Farmer'})
        self.field = self.env['drone.field'].create({
            'name': 'Unit Test Field',
            'farmer_id': farmer.id,
            'area': 1.0,
            'area_unit': 'hectare',
        })
        self.service = self.env['drone.spraying.service'].create({
            'name': 'Unit Test Service',
            'service_type': 'pesticide',
            'price': 100.0,
            'price_unit': 'hectare',
            'application_rate_threshold': 20.0,
            'application_rate_interval': 10.0,
            'application_rate_price_jump': 5.0,
        })
        self.price_break = self.env[
            'drone.spraying.service.price.break'
        ].create({
            'service_id': self.service.id,
            'minimum_area': 2.0,
            'price': 80.0,
        })
        self.request = self.env['drone.spraying.request'].create({
            'farmer_id': farmer.id,
            'field_id': self.field.id,
            'service_id': self.service.id,
            'planned_area': 1.0,
            'requested_application_rate': 10.0,
        })
        drone = self.env['drone.spraying.drone'].create({
            'name': 'Unit Test Drone',
            'code': 'UNIT-TEST-DRONE',
            'tank_capacity': 10.0,
        })
        pilot = self.env['drone.spraying.pilot'].create({'name': 'Unit Test Pilot'})
        self.job = self.env['drone.spraying.job'].create({
            'farmer_id': farmer.id,
            'field_id': self.field.id,
            'service_id': self.service.id,
            'drone_id': drone.id,
            'pilot_id': pilot.id,
            'planned_area': 1.0,
            'actual_area': 1.0,
            'rate': 100.0,
            'spray_qty': 10.0,
            'qty_unit': 'liter',
            'temperature': 20.0,
            'wind_speed': 10.0,
        })
        self.drone = drone
        self.settings = self.env['res.config.settings'].create({
            'measurement_system': 'imperial',
        })

    def test_public_forms_setting_can_be_disabled_and_enabled(self):
        self.parameters.set_param(PUBLIC_FORMS_PARAMETER, False)
        self.assertTrue(self.env['res.config.settings'].get_values()['public_forms_enabled'])
        menu = self.env.ref('dev_drone_spraying_management.menu_drone_spraying').with_user(
            self.env.ref('base.public_user')
        )
        website = self.env['website'].search([], limit=1)
        website_menus = website.menu_id.child_id.filtered(
            lambda item: item.url == '/drone_spraying'
        ).with_user(self.env.ref('base.public_user'))
        self.assertTrue(website_menus, "The website should have its own spraying menu")
        alternate_menu = self.env['website.menu'].create({
            'name': 'Spraying home',
            'url': '/drone_spraying/home',
            'website_id': website.id,
            'parent_id': website.menu_id.id,
        }).with_user(self.env.ref('base.public_user'))
        other_menu = self.env['website.menu'].create({
            'name': 'Other menu',
            'url': '/another_page',
            'website_id': website.id,
            'parent_id': website.menu_id.id,
        }).with_user(self.env.ref('base.public_user'))
        settings = self.env['res.config.settings'].create({'public_forms_enabled': False})
        settings.set_values()
        self.assertEqual(self.parameters.get_param(PUBLIC_FORMS_PARAMETER), 'False')
        self.assertFalse(self.env['res.config.settings'].get_values()['public_forms_enabled'])
        self.assertFalse(menu.is_visible)
        self.assertFalse(any(website_menus.mapped('is_visible')))
        self.assertFalse(alternate_menu.is_visible)
        self.assertTrue(other_menu.is_visible)
        settings.public_forms_enabled = True
        settings.set_values()
        self.assertTrue(self.env['res.config.settings'].get_values()['public_forms_enabled'])
        self.assertTrue(menu.is_visible)
        self.assertTrue(all(website_menus.mapped('is_visible')))
        self.assertTrue(alternate_menu.is_visible)

    def test_public_forms_routes_are_blocked_when_disabled(self):
        self.parameters.set_param(PUBLIC_FORMS_PARAMETER, 'False')
        controller = drone_controller.DroneSprayingDashboardController()
        routes = (
            (controller.drone_spraying_portal_home, {}),
            (controller.register_farmer, {}),
            (controller.get_fields_by_farmer, {'farmer_id': self.request.farmer_id.id}),
            (controller.submit_drone_booking, {}),
            (controller.booking_success_page, {'req_no': self.request.name}),
            (controller.track_service_request, {'req_no': self.request.name}),
        )
        with patch.object(drone_controller, 'request') as mocked_request:
            mocked_request.env = self.env
            for route, arguments in routes:
                with self.subTest(route=route.__name__), self.assertRaises(NotFound):
                    route(**arguments)
            self.parameters.set_param(PUBLIC_FORMS_PARAMETER, 'True')
            controller._check_public_forms_enabled()

    def test_switching_units_converts_saved_values_and_rates(self):
        self.settings.set_values()

        self.field.invalidate_recordset()
        self.request.invalidate_recordset()
        self.service.invalidate_recordset()
        self.job.invalidate_recordset()
        self.drone.invalidate_recordset()

        self.assertAlmostEqual(self.field.area, 2.47105381467)
        self.assertEqual(self.field.area_unit, 'acre')
        self.assertAlmostEqual(self.request.planned_area, 2.47105381467)
        self.assertAlmostEqual(self.job.actual_area, 2.47105381467)
        self.assertAlmostEqual(self.job.rate, 40.468564224)
        self.assertAlmostEqual(self.job.service_amount, 100.0)
        self.assertAlmostEqual(self.service.price, 40.468564224)
        self.assertEqual(self.service.price_unit, 'acre')
        application_rate_factor = APPLICATION_RATE_FACTORS[
            ('liter_per_hectare', 'gallon_per_acre')
        ]
        price_factor = 0.40468564224
        self.assertAlmostEqual(
            self.request.requested_application_rate,
            10.0 * application_rate_factor,
        )
        self.assertAlmostEqual(
            self.service.application_rate_threshold,
            20.0 * application_rate_factor,
        )
        self.assertAlmostEqual(
            self.service.application_rate_interval,
            10.0 * application_rate_factor,
        )
        self.assertAlmostEqual(
            self.service.application_rate_price_jump,
            5.0 * price_factor,
        )
        self.assertAlmostEqual(self.price_break.minimum_area, 2.0 * 2.47105381467)
        self.assertAlmostEqual(self.price_break.price, 80.0 * price_factor)
        self.assertAlmostEqual(self.job.spray_qty, 2.641720524)
        self.assertEqual(self.job.qty_unit, 'gallon')
        self.assertAlmostEqual(self.job.temperature, 68.0)
        self.assertAlmostEqual(self.job.wind_speed, 6.21371192237)
        self.assertAlmostEqual(self.drone.tank_capacity, 2.641720524)

        self.settings.measurement_system = 'metric'
        self.settings.set_values()
        self.field.invalidate_recordset()
        self.request.invalidate_recordset()
        self.service.invalidate_recordset()
        self.job.invalidate_recordset()
        self.drone.invalidate_recordset()

        self.assertAlmostEqual(self.field.area, 1.0)
        self.assertAlmostEqual(self.request.planned_area, 1.0)
        self.assertAlmostEqual(self.job.actual_area, 1.0)
        self.assertAlmostEqual(self.job.rate, 100.0)
        self.assertAlmostEqual(self.job.service_amount, 100.0)
        self.assertAlmostEqual(self.service.price, 100.0)
        self.assertAlmostEqual(self.request.requested_application_rate, 10.0)
        self.assertAlmostEqual(self.service.application_rate_threshold, 20.0)
        self.assertAlmostEqual(self.service.application_rate_interval, 10.0)
        self.assertAlmostEqual(self.service.application_rate_price_jump, 5.0)
        self.assertAlmostEqual(self.price_break.minimum_area, 2.0)
        self.assertAlmostEqual(self.price_break.price, 80.0)
        self.assertEqual(self.job.qty_unit, 'liter')
        self.assertAlmostEqual(self.job.spray_qty, 10.0)
        self.assertAlmostEqual(self.job.temperature, 20.0)
        self.assertAlmostEqual(self.job.wind_speed, 10.0)
        self.assertAlmostEqual(self.drone.tank_capacity, 10.0)

    def test_photo_requirements_can_be_disabled_independently(self):
        self.job.state = 'scheduled'
        with self.assertRaises(ValidationError):
            self.job.action_start()

        settings = self.env['res.config.settings'].create({
            'require_before_photo': False,
            'require_after_photo': True,
        })
        settings.set_values()
        self.assertEqual(
            self.parameters.get_param(REQUIRE_BEFORE_PHOTO_PARAMETER), 'False'
        )
        self.assertEqual(
            self.parameters.get_param(REQUIRE_AFTER_PHOTO_PARAMETER), 'True'
        )

        fresh_settings = self.env['res.config.settings'].create({})
        self.assertFalse(fresh_settings.require_before_photo)
        self.assertTrue(fresh_settings.require_after_photo)

        self.job.action_start()
        self.assertEqual(self.job.state, 'in_progress')

        with self.assertRaises(ValidationError):
            self.job.action_complete()

        settings = self.env['res.config.settings'].create({
            'require_before_photo': False,
            'require_after_photo': False,
        })
        settings.set_values()
        self.assertEqual(
            self.parameters.get_param(REQUIRE_AFTER_PHOTO_PARAMETER), 'False'
        )
        fresh_settings = self.env['res.config.settings'].create({})
        self.assertFalse(fresh_settings.require_after_photo)

        self.job.action_complete()
        self.assertEqual(self.job.state, 'completed')

    def test_quote_uses_area_break_gpa_steps_and_minimum_line_total(self):
        product_template = self.env['product.template'].create({
            'name': 'Unit Test Spraying Product',
            'type': 'service',
            'sale_ok': True,
        })
        product = product_template.product_variant_id
        self.service.product_id = product
        self.service.minimum_line_total = 250.0
        self.request.write({
            'state': 'submitted',
            'planned_area': 2.0,
            'requested_application_rate': 40.0,
        })

        self.assertEqual(self.service.get_pricing_rate(2.0, 39.0), 85.0)
        self.assertEqual(self.service.get_pricing_rate(2.0, 40.0), 125.0)

        action = self.request.action_create_quote()
        self.env['drone.gate.decision'].browse(action['res_id']).action_continue_without()
        line = self.request.sale_order_line_id
        self.assertEqual(line.product_id, product)
        self.assertAlmostEqual(line.product_uom_qty, 2.0)
        self.assertAlmostEqual(line.price_unit, 125.0)
        self.assertAlmostEqual(line.price_subtotal, 250.0)
        self.assertEqual(
            line.name,
            'Unit Test Service - Unit Test Field - @40l/ha',
        )
