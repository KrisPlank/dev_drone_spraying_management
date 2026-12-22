MEASUREMENT_SYSTEM_PARAMETER = 'dev_drone_spraying_management.measurement_system'
REQUIRE_BEFORE_PHOTO_PARAMETER = 'dev_drone_spraying_management.require_before_photo'
REQUIRE_AFTER_PHOTO_PARAMETER = 'dev_drone_spraying_management.require_after_photo'
PUBLIC_FORMS_PARAMETER = 'dev_drone_spraying_management.public_forms_enabled'

AREA_UNITS = {
    'metric': 'hectare',
    'imperial': 'acre',
}

AREA_FACTORS = {
    ('acre', 'hectare'): 0.40468564224,
    ('hectare', 'acre'): 2.47105381467,
}

VOLUME_FACTORS = {
    ('liter', 'gallon'): 0.2641720524,
    ('gallon', 'liter'): 3.785411784,
}

MASS_FACTORS = {
    ('kg', 'lb'): 2.20462262185,
    ('lb', 'kg'): 0.45359237,
}

SPEED_FACTORS = {
    ('km/h', 'mph'): 0.621371192237,
    ('mph', 'km/h'): 1.609344,
}

APPLICATION_RATE_FACTORS = {
    ('liter_per_hectare', 'gallon_per_acre'):
        VOLUME_FACTORS[('liter', 'gallon')] / AREA_FACTORS[('hectare', 'acre')],
    ('gallon_per_acre', 'liter_per_hectare'):
        VOLUME_FACTORS[('gallon', 'liter')] / AREA_FACTORS[('acre', 'hectare')],
}


def get_measurement_system(env):
    return env['ir.config_parameter'].sudo().get_param(
        MEASUREMENT_SYSTEM_PARAMETER, 'metric'
    )


def get_boolean_parameter(env, key, default=True):
    value = env['ir.config_parameter'].sudo().get_param(key, str(default))
    return str(value).strip().lower() not in ('false', '0', 'no', 'off', '')


def area_unit_for_system(system):
    return AREA_UNITS[system]


def application_rate_unit_for_system(system):
    return 'liter_per_hectare' if system == 'metric' else 'gallon_per_acre'


def application_rate_unit_label_for_system(system):
    return 'L/ha' if system == 'metric' else 'GPA'


def area_unit_selection(env):
    unit = area_unit_for_system(get_measurement_system(env))
    return [(unit, 'Hectares' if unit == 'hectare' else 'Acres')]


def convert_area(value, from_unit, to_unit):
    if from_unit == to_unit:
        return value
    return value * AREA_FACTORS[(from_unit, to_unit)]


def convert_temperature(value, from_system, to_system):
    if from_system == to_system:
        return value
    if from_system == 'metric':
        return value * 9.0 / 5.0 + 32.0
    return (value - 32.0) * 5.0 / 9.0

