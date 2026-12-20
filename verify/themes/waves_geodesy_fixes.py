"""v2.9: the defects the reference files found, now fixed.

Each entry is a KNOWN_DEFECTS entry of waves_optics.py, astro_geodesy.py (kept there as
FIXED_IN_V2_9) with the correct value those files computed from the definition. The
comment gives the value before v2.9. Tolerance 4e-14 relative.
"""

CASES = [
    ('wave.db_intensity', [1e-300, 1e+300], -6000.0, 2.4e-10),  # was ('err', 'NONFINITE')
    ('wave.db_amplitude', [1e+300, 1e-300], 12000.0, 4.8e-10),  # was ('err', 'NONFINITE')
    ('wave.sound_pressure_level', [1e-300, 1e+300], -12000.0, 4.8e-10),  # was ('err', 'NONFINITE')
    ('optics.absorbance', [1e+300, 1e-300], 600.0, 2.4e-11),  # was ('err', 'NONFINITE')
    ('wave.pressure_from_spl', [6200, 1e-300], 10000000000.0, 0.0004),  # was ('err', 'NONFINITE')
    ('wave.string_speed', [1e+300, 1e-300], 1e+300, 4e+286),  # was ('err', 'NONFINITE')
    ('wave.string_speed', [1e-300, 1e+300], 1e-300, 4e-314),  # was ('ok', 0.0)
    ('wave.string_fundamental', [1, 1e+300, 1e-300], 5e+299, 2e+286),  # was ('err', 'NONFINITE')
    ('wave.open_pipe_fundamental', [1e+308, 343], 1.715e-306, 6.86e-320),  # was ('ok', 0.0)
    ('wave.closed_pipe_fundamental', [5e+307, 343], 1.715e-306, 6.86e-320),  # was ('ok', 0.0)
    ('wave.sound_intensity_sphere', [1e-300, 1e-200], 7.957747154594767e+98, 3.183098861837907e+85),  # was ('err', 'NONFINITE')
    ('optics.inverse_square_intensity', [1e+300, 1e+200], 7.957747154594767e-102, 3.183098861837907e-115),  # was ('ok', 0.0)
    ('wave.transmission_intensity', [1e+200, 1e+200], 1.0, 4e-14),  # was ('err', 'NONFINITE')
    ('wave.transmission_intensity', [1e-200, 1e-200], 1.0, 4e-14),  # was ('err', 'DOMAIN')
    ('wave.reflection_pressure', [1e+308, 1.7e+308], 0.25925925925925924, 1.0370370370370369e-14),  # was ('ok', 0.0)
    ('optics.reflection_normal', [1e+308, 1.7e+308], 0.0672153635116598, 2.688614540466392e-15),  # was ('ok', 0.0)
    ('optics.solid_angle_cone', [1e-08], 3.1415926535897933e-16, 1.2566370614359174e-29),  # was ('ok', 0.0)
    ('optics.solid_angle_cone', [0.001], 3.1415923917904145e-06, 1.2566369567161658e-19),  # was ('ok', 3.1415923917412074e-06)
    ('optics.thin_lens_image', [0.1, 0.1000001], 100000.10001100223, 4.000004000440089e-09),  # was ('ok', 100000.10001277586)
    ('optics.thin_lens_object', [0.1, 0.1000001], 100000.10001100223, 4.000004000440089e-09),  # was ('ok', 100000.10001277586)
    ('optics.thin_lens_f', [0.3, -0.2999999], -899999.6999741198, 3.5999987998964794e-08),  # was ('ok', -899999.6999941791)
    ('optics.mirror_f', [0.3, -0.2999999], -899999.6999741198, 3.5999987998964794e-08),  # was ('ok', -899999.6999941791)
    ('optics.critical_angle', [1.0000001, 1.0], 1.5703491132179, 6.2813964528716e-14),  # was ('ok', 1.5703491132178822)
    ('optics.diffraction_grating_angle', [1, 9.999999e-07, 1e-06], 1.5703491131958058, 6.281396452783224e-14),  # was ('ok', 1.5703491131957876)
    ('wave.rms_sine', [-1], 0.7071067811865476, 2.8284271247461903e-14),  # was ('ok', -0.7071067811865475)
    ('geod.deg_to_dms', [-0.5], [0.0, -30.0, 0.0], 1.2e-12),  # was ('ok', [-0.0, 30.0, 0.0])
    ('geod.dms_to_deg', [-0.0, 30, 0], -0.5, 2e-14),  # was ('ok', 0.5)
    ('geod.normalize_lon', [-180.00000000000003], 179.99999999999997, 7.199999999999999e-12),  # was ('ok', 180.0)
    ('geod.normalize_lon', [0.1], 0.1, 4e-15),  # was ('ok', 0.09999999999999432)
    ('geod.normalize_lon', [1e-20], 1e-20, 4e-34),  # was ('ok', 0.0)
    ('geod.normalize_lon', [1.152921504606847e+18], 136.0, 5.44e-12),  # was ('ok', -148.0)
    ('geod.antipode_lon', [179.99999999999997], -2.842170943040401e-14, 1.1368683772161603e-27),  # was ('ok', 0.0)
    ('geod.central_angle', [0, 0, 0, 179.9999999], 3.141592651844464, 1.2566370607377856e-13),  # was ('ok', 3.141592653589793)
    ('geod.great_circle_distance', [0, 0, 0, 179.9999999], 20015114.430916417, 8.006045772366567e-07),  # was ('ok', 20015114.442035925)
    ('geod.equirect_distance', [0, 179, 0, -179], 222390.1604670658, 8.895606418682633e-09),  # was ('ok', 39807838.72360478)
    ('geod.initial_bearing', [0, 0, 1, 1e-09], 5.7289961630759426e-08, 2.2915984652303772e-21),  # was ('ok', 5.728998075937852e-08)
    ('geod.destination_lat', [-89.99999, 10, 180, 1], -89.99999899320363, 3.5999999597281452e-12),  # was ('ok', -89.99999914622636)
    ('geod.mercator_y', [0], 0.0, 0.0),  # was ('ok', -7.073240659849489e-10)
    ('geod.mercator_y', [1e-10], 1.1119508023353292e-05, 4.447803209341317e-19),  # was ('ok', 1.1119134317273695e-05)
    ('geod.mercator_lat', [1], 8.993203637245343e-06, 3.5972814548981373e-19),  # was ('ok', 8.993203648231616e-06)
    ('geod.geocentric_radius', [90], 6356752.314245179, 2.542700925698072e-07),  # was ('ok', 6356752.314245)
    ('astro.stefan_boltzmann_luminosity', [695700000.0, 5772], 3.827990903277097e+26, 15311963613108.389),  # was ('ok', 3.8279909031525905e+26)
    ('astro.kepler_period', [5.9722e+24, 42164000.0], 86163.34327531679, 3.4465337310126717e-09),  # was ('ok', 1.7286521829768557e+39)
    ('astro.gravitational_force', [1e+200, 1e+200, 1e+170], 6.674299999999999e+49, 2.66972e+36),  # was ('err', 'NONFINITE')
    ('astro.escape_velocity', [1e-300, 1e+300], 1.1553614153155713e-305, 4.62144e-319),  # was ('ok', 0.0)
    ('astro.luminosity_flux', [1e+300, 1e+160], 7.957747154594767e-22, 3.183098861837907e-35),  # was ('ok', 0.0)
    ('astro.sphere_density', [1e+300, 1e+103], 2.38732414637843e-10, 9.549296585513721e-24),  # was ('ok', 0.0)
    ('astro.equilibrium_temperature', [5772, 700000000.0, 1e+160, 0.3], 9.87722289922987e-73, 3.950889159691948e-86),  # was ('ok', 0.0)
    ('astro.orbital_period', [1e+300, 1e+110], 7.690897201971823e+20, 30763588.80788729),  # was ('err', 'NONFINITE')
    ('astro.hohmann_delta_v1', [1, 1e+308, 1e+308], 0.0, 0.0),  # was ('ok', 4.14213562373095e-155)
    ('astro.flux_magnitude_diff', [1e+300, 1e-300], -1500.0, 6e-11),  # was ('err', 'NONFINITE')
    ('astro.rocket_delta_v', [3000, 1e+300, 1e-300], 4144653.167389282, 1.657861266955713e-07),  # was ('err', 'NONFINITE')
    ('geod.radius_from_volume', [1e+308], 2.879411911484861e+102, 1.1517647645939444e+89),  # was ('err', 'NONFINITE')
    ('geod.deg_lat_to_m', [1.5e+303], 1.6679262035029936e+308, 6.671704814011974e+294),  # was ('err', 'NONFINITE')
    ('geod.horizon_distance', [1e+160], 1e+160, 4e+146),  # was ('err', 'NONFINITE')
    ('astro.rocket_delta_v', [3000, 1000.0001, 1000], 0.0002999999849246948, 1.1999999396987793e-17),  # was ('ok', 0.00029999998517516113)
    ('astro.synodic_period', [1, 1.0000001], 10000000.994161328, 4.0000003976645313e-07),  # was ('ok', 10000000.99336215)
    ('astro.hohmann_delta_v1', [1, 1, 1e-06], -0.9985857871447331, 3.994343148578932e-14),  # was ('ok', -0.9985857871447764)
]

ERRORS = [
    ('wave.speed', [-440, -0.78], 'DOMAIN'),  # was ('ok', 343.2)
    ('wave.frequency', [-343, 0.78], 'DOMAIN'),  # was ('ok', -439.7435897435897)
    ('wave.angular_frequency', [-50], 'DOMAIN'),  # was ('ok', -314.1592653589793)
    ('wave.pressure_from_spl', [20, -2e-05], 'DOMAIN'),  # was ('ok', -0.0002)
    ('wave.doppler_observer', [440, 343, -400], 'DOMAIN'),  # was ('ok', -73.11953352769679)
    ('wave.doppler_source', [440, -343, -400], 'DOMAIN'),  # was ('ok', -2647.719298245614)
    ('wave.doppler_full', [440, 343, -400, 0], 'DOMAIN'),  # was ('ok', -73.11953352769679)
    ('optics.doppler_light_approx', [500000000000000.0, 400000000.0], 'DOMAIN'),  # was ('ok', -167128190396304.12)
    ('wave.peak_sine', [-1], 'DOMAIN'),  # was ('ok', -1.4142135623730951)
    ('wave.acoustic_impedance', [-1.2, 343], 'DOMAIN'),  # was ('ok', -411.59999999999997)
    ('wave.reflection_pressure', [-1, 3], 'DOMAIN'),  # was ('ok', 2.0)
    ('wave.transmission_intensity', [-1, 3], 'DOMAIN'),  # was ('ok', -3.0)
    ('wave.sound_speed_air', [-600], 'DOMAIN'),  # was ('ok', -32.299999999999955)
    ('wave.wavelength_temperature_air', [440, -600], 'DOMAIN'),  # was ('ok', -0.0734090909090908)
    ('wave.standing_nodes', [0], 'DOMAIN'),  # was ('ok', 1)
    ('wave.standing_antinodes', [0], 'DOMAIN'),  # was ('ok', 0)
    ('optics.snell_sin2', [1.5, 1.2, 1], 'DOMAIN'),  # was ('ok', 1.3980586289508394)
    ('optics.snell_sin2', [-1.5, 0.5, 1], 'DOMAIN'),  # was ('ok', -0.7191383079063045)
    ('optics.brewster_angle', [1, -1.5], 'DOMAIN'),  # was ('ok', -0.982793723247329)
    ('optics.diffraction_grating_angle', [2, 6e-07, 1e-06], 'DOMAIN'),  # was ('err', 'NONFINITE')
    ('optics.aperture_diameter', [-0.05, 2], 'DOMAIN'),  # was ('ok', -0.025)
    ('optics.airy_radius', [5.5e-07, -8], 'DOMAIN'),  # was ('ok', -5.368e-06)
    ('optics.transmittance', [1, -0.5], 'DOMAIN'),  # was ('ok', -0.5)
    ('optics.reflection_normal', [-1, 3], 'DOMAIN'),  # was ('ok', 4.0)
    ('optics.depth_of_field_hyperfocal', [-0.05, 8, 3e-05], 'DOMAIN'),  # was ('ok', 10.366666666666667)
    ('geod.dms_to_deg', [-1, -30, 0], 'DOMAIN'),  # was ('ok', -0.5)
]

SUBSETS = [

]


def _close(g, w):
    if isinstance(w, list):
        return isinstance(g, list) and len(g) == len(w) and all(_close(a, b) for a, b in zip(g, w))
    if isinstance(w, dict):
        return isinstance(g, dict) and all(_close(g.get(k), v) for k, v in w.items())
    if isinstance(w, bool) or isinstance(g, bool):
        return g == w
    if isinstance(w, (int, float)) and isinstance(g, (int, float)):
        return abs(g - w) <= 1e-12 * abs(w) + 1e-15
    return g == w


def subset_results(run):
    bad = []
    for op, args, want in SUBSETS:
        kind, got = run(op, args)
        if kind != "ok" or not _close(got, want):
            bad.append(f"{op}{args} = {kind} {got}, want {want}")
    return bad


PROPERTIES = [subset_results]
