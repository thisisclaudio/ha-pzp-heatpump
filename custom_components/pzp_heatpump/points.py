"""Register map of the PZP / Kermi heat pump controller (Modbus TCP protocol 3.x).

This table is the single source for entities AND translations. After editing it run
`python tools/build_translations.py`.

`need` tells whether the function is fitted. An entity whose need is not met is still
created, but disabled by default.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

REG = "reg"
COIL = "coil"

type Values = dict[tuple[str, int], int]
type Need = Callable[[Values], bool] | None


def coil(address: int) -> Need:
    """Fitted when this coil is set."""
    return lambda v: bool(v.get((COIL, address)))


COOLING = coil(176)
POOL = coil(175)
FAN = coil(162)
BIG_BUFFER = coil(177)
MIX1, MIX2 = coil(552), coil(562)
E_HEATER, E1, E2 = coil(400), coil(401), coil(402)
EXT_HEAT = coil(801)
ROOM = {n: coil(740 + 10 * n) for n in range(1, 5)}


@dataclass(frozen=True, slots=True)
class Point:
    """One readable value."""

    platform: str
    kind: str
    address: int
    key: str
    en: str
    de: str
    scale: int = 1
    unit: str | None = None
    device_class: str | None = None
    enabled: bool = True
    need: Need = None
    diagnostic: bool = False
    options: tuple[tuple[str, str, str], ...] = ()  # (key, en, de), index = raw value


def _temp(address, key, en, de, need=None, enabled=True):
    return Point("sensor", REG, address, key, en, de, 10, "°C", "temperature", enabled, need)


def _raw(address, key, en, de, scale=1, enabled=False):
    return Point("sensor", REG, address, key, en, de, scale, enabled=enabled, diagnostic=True)


def _bin(address, key, en, de, device_class=None, need=None, enabled=True, diagnostic=False):
    return Point(
        "binary_sensor", COIL, address, key, en, de, 1, None, device_class, enabled, need, diagnostic
    )


def _off(address, key, en, de, device_class=None):
    """Secondary status: available, but disabled by default."""
    return _bin(address, key, en, de, device_class, None, False, True)


def _fault(address, key, en, de, need=None):
    return _bin(
        address, f"fault_{key}", f"Fault: {en}", f"Störung: {de}", "problem", need, True, True
    )


SENSORS: list[Point] = [
    _temp(100, "heat_pump_return", "Return (B01)", "Rücklauf (B01)", coil(160)),
    _temp(101, "heat_pump_flow", "Flow (B02)", "Vorlauf (B02)", coil(161)),
    _temp(102, "evaporator_ambient", "Evaporator ambient (B03)", "Verdampferumgebung (B03)", coil(162)),
    _temp(103, "evaporator_surface", "Evaporator surface (B04)", "Verdampferoberfläche (B04)", coil(163)),
    _temp(104, "buffer_temperature", "Buffer tank (B11)", "Pufferspeicher (B11)", coil(164)),
    _temp(105, "dhw_temperature", "Hot water tank (B12)", "Warmwasserspeicher (B12)", coil(165)),
    _temp(106, "mixer_1_temperature", "Flow after mixer 1 (B13)", "Vorlauf nach Mischer 1 (B13)", coil(166)),
    _temp(107, "mixer_2_temperature", "Flow after mixer 2 (B14)", "Vorlauf nach Mischer 2 (B14)", coil(167)),
    _temp(108, "outdoor_temperature", "Outdoor (B17)", "Außentemperatur (B17)", coil(168)),
    *(
        _temp(108 + n, f"room_{n}_temperature", f"Room manager {n}", f"Roommanager {n}", coil(168 + n))
        for n in range(1, 5)
    ),
    _temp(113, "brine_in", "Brine from ground (B07)", "Sole vom Erdreich (B07)", coil(173)),
    _temp(114, "brine_out", "Brine to ground (B08)", "Sole zum Erdreich (B08)", coil(174)),
    _temp(115, "pool_temperature", "Pool (B16)", "Schwimmbad (B16)", coil(175)),
    _temp(116, "cooling_return", "Cooling return (B10)", "Kühlung Rücklauf (B10)", coil(176)),
    _temp(117, "heating_flow", "Flow to heating system (B19)", "Vorlauf Heizsystem (B19)", coil(177)),
    _temp(118, "dhw_info_temperature", "Hot water, information (B18)", "Warmwasser Information (B18)", coil(180)),
    _temp(130, "outdoor_average_season", "Outdoor average for season", "Außentemperatur Mittel Saison", coil(178)),
    _temp(131, "outdoor_average_control", "Outdoor average for control", "Außentemperatur Mittel Regelung", coil(179)),
    # The document gives no unit for these two, so none is claimed here.
    _raw(132, "compressor_available_power", "Power available for compressor", "Verfügbare Leistung Verdichter", 10),
    _raw(133, "max_power_input", "Maximum heat pump power input", "Maximale Leistungsaufnahme WP", 100),
    Point(
        "sensor", REG, 134, "season", "Season", "Saison", device_class="enum",
        options=(("winter", "Winter", "Winter"), ("summer", "Summer", "Sommer")),
    ),
    _temp(135, "mixer_1_target", "Mixer 1 target", "Mischer 1 Sollwert", MIX1),
    _temp(136, "mixer_2_target", "Mixer 2 target", "Mischer 2 Sollwert", MIX2),
    _temp(137, "dhw_target", "Hot water target, active", "Warmwasser Sollwert aktiv"),
    Point("sensor", REG, 138, "dhw_hysteresis", "Hot water hysteresis, active", "Warmwasser Hysterese aktiv", 10, "K"),
    _raw(139, "screed_progress", "Screed heating progress", "Funktionsheizen Fortschritt", 1000),
    _temp(140, "screed_target", "Screed heating temperature", "Funktionsheizen Temperatur", None, False),
    _temp(141, "heating_target", "Heating setpoint", "Heizung Sollwert Regelung", None, False),
    Point("sensor", REG, 142, "buffer_hysteresis", "Buffer hysteresis, active", "Puffer Hysterese aktiv", 10, "K"),
    _temp(143, "dhw_preheat_target", "Hot water preheating setpoint", "Warmwasservorerwärmung Sollwert", None, False),
    _temp(144, "buffer_target", "Buffer target, active", "Puffer Sollwert aktiv"),
    _temp(145, "buffer_control_temperature", "Heating return used by control", "Heizungsrücklauf Regelwert", None, False),
    _temp(146, "mixer_1_cooling_target", "Mixer 1 cooling target", "Mischer 1 Sollwert Kühlung", COOLING),
    _temp(147, "mixer_2_cooling_target", "Mixer 2 cooling target", "Mischer 2 Sollwert Kühlung", COOLING),
    _temp(148, "cooling_target", "Cooling target, active", "Kühlung Sollwert aktiv", COOLING),
    _raw(149, "bivalence_heating", "Bivalence state heating", "Bivalenzstatus Heizen"),
    _raw(150, "bivalence_dhw", "Bivalence state hot water", "Bivalenzstatus Warmwasser"),
    _raw(151, "circuit_count", "Heating circuits", "Anzahl Heizkreise"),
    _raw(152, "mixer_count", "Mixing valves", "Anzahl Mischer"),
    _raw(5000, "heating_curve", "Heating curve", "Heizkurve", 1, True),
    _raw(5001, "heating_curve_mixer_1", "Heating curve mixer 1", "Heizkurve Mischer 1", 1, True),
    _raw(5002, "heating_curve_mixer_2", "Heating curve mixer 2", "Heizkurve Mischer 2"),
    _raw(5003, "state_word", "State word", "Statuswort"),
    *(_raw(20 + n, f"plc_ai{n}", f"PLC analog input {n}", f"SPS Analogeingang {n}", 100) for n in range(6)),
    _raw(50, "cib1_ai1", "CIB 1 analog input 1", "CIB 1 Analogeingang 1", 100),
    _raw(51, "cib1_ai2", "CIB 1 analog input 2", "CIB 1 Analogeingang 2", 100),
    _raw(52, "cib6_ai1", "CIB 6 analog input 1", "CIB 6 Analogeingang 1", 100),
    *(
        _raw(52 + n, f"cib{n}_itherm", f"CIB {n} room manager input", f"CIB {n} Roommanager-Eingang", 100)
        for n in range(2, 6)
    ),
    _raw(58, "cib7_ai1", "CIB 7 analog input 1", "CIB 7 Analogeingang 1", 100),
    _raw(60, "cib8_ai1", "CIB 8 analog input 1", "CIB 8 Analogeingang 1", 100),
]

BINARY_SENSORS: list[Point] = [
    # --- operation -------------------------------------------------------------------
    _bin(300, "compressor", "Compressor", "Verdichter", "running"),
    _bin(301, "compressor_request", "Compressor request", "Verdichter Anforderung"),
    _bin(303, "compressor_blocked", "Compressor blocked", "Verdichter blockiert", diagnostic=True),
    _bin(306, "heat_pump_circulation", "Circulation pump", "Umwälzpumpe", "running"),
    _bin(314, "brine_pump", "Brine pump", "Solepumpe", "running"),
    _bin(322, "compressor_ready", "Compressor ready", "Verdichter betriebsbereit", diagnostic=True),
    _bin(308, "compressor_on_delay", "Anti-short-cycle, start delay", "Taktschutz Einschaltsperre", diagnostic=True),
    _bin(309, "compressor_off_delay", "Anti-short-cycle, stop delay", "Taktschutz Abschaltsperre", diagnostic=True),
    _bin(601, "valve_dhw", "3-way valve on hot water", "3-Wege-Ventil auf Warmwasser"),
    _bin(600, "dhw_request", "Hot water request", "Warmwasser Anforderung"),
    _bin(634, "dhw_heating", "Hot water heating", "Warmwassererwärmung", "running"),
    _bin(700, "heating_request", "Operation request", "Anforderung an Betrieb"),
    _bin(701, "heating_active", "Heating active", "Heizung läuft", "running"),
    _bin(550, "mixer_1_closing", "Mixer 1 closing", "Mischer 1 schließt", need=MIX1),
    _bin(551, "mixer_1_opening", "Mixer 1 opening", "Mischer 1 öffnet", need=MIX1),
    _bin(560, "mixer_2_closing", "Mixer 2 closing", "Mischer 2 schließt", need=MIX2),
    _bin(561, "mixer_2_opening", "Mixer 2 opening", "Mischer 2 öffnet", need=MIX2),
    # Circuits 2-4 are off by default: controllers report circuits that are not installed.
    # The card draws circuit 2 as soon as its pump entity is enabled.
    _bin(60, "circuit_1_pump", "Circuit 1 pump", "Pumpe Heizkreis 1", "running"),
    _bin(61, "circuit_2_pump", "Circuit 2 pump", "Pumpe Heizkreis 2", "running", enabled=False),
    _bin(81, "circuit_3_pump", "Circuit 3 pump", "Pumpe Heizkreis 3", "running", enabled=False),
    _bin(92, "circuit_4_pump", "Circuit 4 pump", "Pumpe Heizkreis 4", "running", enabled=False),
    *(
        _bin(651 + n, f"circuit_{n}", f"Heating circuit {n}", f"Heizkreis {n}", "running", enabled=n == 1)
        for n in range(1, 5)
    ),
    _bin(403, "electric_heater", "Electric heater", "Elektroheizstab", "running", E_HEATER),
    _bin(404, "electric_heater_1", "Electric heater stage 1", "Elektroheizstab Stufe 1", "running", E1),
    _bin(405, "electric_heater_2", "Electric heater stage 2", "Elektroheizstab Stufe 2", "running", E2),
    _bin(630, "dhw_direct_reheat", "Hot water direct reheating", "Warmwasser direkte Nacherwärmung", "running"),
    _bin(632, "dhw_indirect_reheat", "Hot water indirect reheating", "Warmwasser indirekte Nacherwärmung", "running"),
    _bin(606, "legionella", "Legionella protection request", "Legionellenschutz Anforderung"),
    _bin(800, "external_heat", "External heat source", "Externe Wärmequelle", "running", EXT_HEAT),
    _bin(355, "defrost", "Defrosting", "Abtauung", "running", FAN),
    _bin(659, "pool_heating", "Pool heating", "Schwimmbeckenheizung", "running", POOL),
    _bin(660, "pool_filter", "Pool filter", "Schwimmbeckenfiltration", "running", POOL),
    _bin(107, "cooling_output", "Cooling output", "Schaltausgang Kühlen", "running", COOLING),
    _bin(1000, "utility_lock", "Utility lock", "EVU-Sperre"),
    _bin(1004, "summer_mode", "Summer operation", "Sommerbetrieb"),
    _bin(50000, "external_control", "External control active", "Übergeordnete Steuerung aktiv", diagnostic=True),
    # --- alarms ----------------------------------------------------------------------
    _bin(1007, "fault", "Fault", "Störung", "problem"),
    _bin(450, "service_due", "Service warning", "Service-Warnung", "problem"),
    _fault(200, "b01", "sensor B01", "Fühler B01", coil(160)),
    _fault(201, "b02", "sensor B02", "Fühler B02", coil(161)),
    _fault(202, "b03", "sensor B03", "Fühler B03", coil(162)),
    _fault(203, "b04", "sensor B04", "Fühler B04", coil(163)),
    _fault(204, "b11", "sensor B11", "Fühler B11", coil(164)),
    _fault(205, "b12", "sensor B12", "Fühler B12", coil(165)),
    _fault(206, "b13", "sensor B13", "Fühler B13", coil(166)),
    _fault(207, "b14", "sensor B14", "Fühler B14", coil(167)),
    _fault(208, "b17", "sensor B17", "Fühler B17", coil(168)),
    _fault(209, "mix_module_1", "mixer module 1 communication", "Kommunikation Mischermodul 1", MIX1),
    _fault(210, "mix_module_2", "mixer module 2 communication", "Kommunikation Mischermodul 2", MIX2),
    _fault(211, "phase", "phase sequence", "Phasenfolge"),
    _fault(212, "high_pressure", "compressor high pressure", "Hochdruck Verdichter"),
    _fault(213, "low_pressure", "compressor low pressure", "Niederdruck Verdichter"),
    _fault(214, "compressor_overload", "compressor thermal overload", "Thermische Überlastung Verdichter"),
    _fault(215, "fan", "fan", "Ventilator", FAN),
    _fault(216, "dhw_reheat", "hot water direct reheating", "Direkte Warmwassernacherwärmung"),
    _fault(217, "heating_too_hot", "heating system too hot", "Heizanlage zu heiß"),
    _fault(218, "heating_too_cold", "heating system too cold", "Heizanlage zu kalt"),
    _fault(219, "secondary_flow", "low flow in secondary circuit", "Zu wenig Durchfluss Sekundärkreis"),
    _fault(220, "electric_heater", "electric heater", "Elektroheizstab", E_HEATER),
    _fault(221, "b07", "sensor B07", "Fühler B07", coil(173)),
    _fault(222, "b08", "sensor B08", "Fühler B08", coil(174)),
    _fault(223, "primary_flow", "flow in brine circuit", "Durchfluss Solekreis"),
    _fault(224, "pool_module", "pool module communication", "Kommunikation Schwimmbadmodul", POOL),
    _fault(225, "b16", "sensor B16", "Fühler B16", POOL),
    _fault(226, "eev_communication", "expansion valve communication", "Kommunikation EEV-Steuerung"),
    _fault(227, "eev_eeprom", "expansion valve EEPROM", "EEPROM EEV-Steuerung"),
    _fault(228, "eev_s1", "expansion valve probe S1", "EEV Sonde S1"),
    _fault(229, "eev_s2", "expansion valve probe S2", "EEV Sonde S2"),
    _fault(230, "eev_motor", "expansion valve motor", "EEV Motor"),
    _fault(231, "ec_fan", "EC fan communication", "Kommunikation EC-Ventilator", FAN),
    _fault(233, "b10", "sensor B10", "Fühler B10", COOLING),
    _fault(234, "cooling_module", "cooling module communication", "Kommunikation Kühlmodul", COOLING),
    _fault(235, "b19", "sensor B19", "Fühler B19", BIG_BUFFER),
    _fault(236, "buffer_module", "large buffer module communication", "Kommunikation Großpuffermodul", BIG_BUFFER),
    _fault(237, "b18", "sensor B18", "Fühler B18", coil(180)),
    _fault(238, "compressor_low_power", "low compressor output", "Niedrige Verdichterleistung"),
    # --- secondary status, disabled by default ---------------------------------------
    *(_off(1 + n, f"plc_di{n}", f"PLC digital input {n}", f"SPS Digitaleingang {n}") for n in range(10)),
    *(_off(11 + n, f"plc_do{n}", f"PLC relay output {n}", f"SPS Relaisausgang {n}") for n in range(11)),
    _off(30, "input_circuit_1", "Input: circuit 1 request", "Eingang: Anforderung Heizkreis 1"),
    _off(31, "input_circuit_2", "Input: circuit 2 request", "Eingang: Anforderung Heizkreis 2"),
    _off(32, "input_universal", "Input: universal", "Eingang: Universal"),
    _off(33, "input_utility", "Input: utility lock 230 V", "Eingang: EVU 230 V"),
    _off(34, "input_phase", "Input: phase sequence", "Eingang: Phasenfolge"),
    _off(35, "input_high_pressure", "Input: high pressure", "Eingang: Hochdruck"),
    _off(36, "input_low_pressure", "Input: low pressure", "Eingang: Niederdruck"),
    _off(37, "input_overload", "Input: compressor overload", "Eingang: Verdichter Überlast"),
    _off(38, "input_fan", "Input: fan fault", "Eingang: Ventilatorstörung"),
    _off(39, "input_dhw_reheat", "Input: hot water reheating fault", "Eingang: Störung WW-Nacherwärmung"),
    _off(40, "input_electric_heater", "Input: electric heater fault", "Eingang: Störung Elektroheizstab"),
    _off(41, "input_circuit_3", "Input: circuit 3 request", "Eingang: Anforderung Heizkreis 3"),
    _off(42, "input_dhw_block", "Input: block hot water", "Eingang: Warmwasser blockieren"),
    _off(43, "input_block", "Input: block heat pump", "Eingang: Wärmepumpe sperren"),
    _off(44, "input_continuous", "Input: continuous heating", "Eingang: Heizung Dauerbetrieb"),
    _off(45, "input_primary_flow", "Input: brine flow", "Eingang: Durchfluss Solekreis"),
    _off(46, "input_smart_grid", "Input: smart grid 2", "Eingang: Smart Grid 2"),
    _off(47, "input_pool", "Input: pool request", "Eingang: Anforderung Schwimmbad"),
    _off(62, "relay_circulation", "Relay: circulation pump", "Relais: Umwälzpumpe"),
    _off(63, "relay_fan", "Relay: fan", "Relais: Ventilator"),
    _off(64, "relay_evaporator_fan", "Relay: evaporator fan", "Relais: Verdampferlüfter"),
    _off(65, "relay_defrost", "Relay: defrost valve", "Relais: Abtauventil"),
    _off(66, "relay_drip_tray", "Relay: drip tray", "Relais: Tropfschale"),
    _off(67, "relay_dhw_valve", "Relay: hot water valve", "Relais: Warmwasserventil"),
    _off(68, "relay_dhw_reheat", "Relay: hot water reheating", "Relais: Warmwassernacherwärmung"),
    _off(69, "relay_universal_1", "Relay: universal output 1", "Relais: Universalausgang 1"),
    _off(70, "relay_universal_2", "Relay: universal output 2", "Relais: Universalausgang 2"),
    _off(71, "relay_brine_pump", "Relay: brine pump", "Relais: Solepumpe"),
    _off(72, "relay_cooling_mv1", "Relay: cooling solenoid MV1", "Relais: Kühl-Magnetventil MV1"),
    _off(80, "universal_1_heater", "Universal output 1: heater 1", "Universalausgang 1: E-Stab 1"),
    _off(82, "universal_1_alarm", "Universal output 1: alarm", "Universalausgang 1: Störmeldung"),
    _off(83, "universal_1_schedule", "Universal output 1: schedule", "Universalausgang 1: Zeitprogramm"),
    _off(84, "universal_1_outdoor", "Universal output 1: outdoor", "Universalausgang 1: Außentemperatur"),
    _off(90, "universal_2_heater", "Universal output 2: heater 2", "Universalausgang 2: E-Stab 2"),
    _off(91, "universal_2_external", "Universal output 2: external heat", "Universalausgang 2: Externe Wärme"),
    _off(93, "universal_2_alarm", "Universal output 2: alarm", "Universalausgang 2: Störmeldung"),
    _off(94, "universal_2_schedule", "Universal output 2: schedule", "Universalausgang 2: Zeitprogramm"),
    _off(95, "universal_2_outdoor", "Universal output 2: outdoor", "Universalausgang 2: Außentemperatur"),
    _off(100, "relay_mixer_1_close", "Relay: mixer 1 close", "Relais: Mischer 1 zu"),
    _off(101, "relay_mixer_1_open", "Relay: mixer 1 open", "Relais: Mischer 1 auf"),
    _off(102, "relay_mixer_2_close", "Relay: mixer 2 close", "Relais: Mischer 2 zu"),
    _off(103, "relay_mixer_2_open", "Relay: mixer 2 open", "Relais: Mischer 2 auf"),
    _off(104, "relay_pool_pump", "Relay: pool pump", "Relais: Schwimmbadpumpe"),
    _off(105, "relay_pool_filter", "Relay: pool filter", "Relais: Schwimmbadfilter"),
    _off(106, "relay_cooling_valve", "Relay: cooling valve", "Relais: Kühlventil"),
    _off(302, "insufficient_power", "Output insufficient", "Leistung unzureichend"),
    _off(304, "blocked_fault", "Blocked by fault", "Blockiert durch Störung"),
    _off(305, "blocked_state", "Blocked by operating state", "Blockiert durch Betriebszustand"),
    _off(307, "circuit_too_hot", "Heat pump circuit too hot", "WP-Kreis zu heiß"),
    _off(310, "source_too_cold", "Source too cold, heating", "Quelle zu kalt (Heizen)"),
    _off(311, "source_too_hot", "Source too hot, heating", "Quelle zu warm (Heizen)"),
    _off(312, "circuit_too_cold", "Heat pump circuit too cold", "WP-Kreis zu kalt"),
    _off(313, "circuit_too_cold_defrost", "Circuit too cold to defrost", "WP-Kreis zu kalt für Abtauung"),
    _off(315, "brine_too_cold", "Brine too cold", "Sole zu kalt"),
    _off(316, "brine_too_hot", "Brine too hot", "Sole zu warm"),
    _off(317, "source_too_cold_cooling", "Source too cold, cooling", "Quelle zu kalt (Kühlen)"),
    _off(318, "source_too_hot_cooling", "Source too hot, cooling", "Quelle zu warm (Kühlen)"),
    _off(319, "circuit_too_cold_cooling", "Circuit too cold, cooling", "WP-Kreis zu kalt (Kühlen)"),
    _off(320, "circuit_too_hot_cooling", "Circuit too hot, cooling", "WP-Kreis zu heiß (Kühlen)"),
    _off(321, "blocked_bivalent", "Blocked, bivalent alternative", "Blockiert, bivalent alternativ"),
    _off(350, "defrost_fan_overrun", "Defrost by fan overrun", "Abtauung durch Ventilatornachlauf"),
    _off(351, "fan_running", "Fan running", "Ventilatorbetrieb"),
    _off(352, "defrost_fan_request", "Fan defrost request", "Anforderung Ventilatorabtauung"),
    _off(353, "defrost_reverse_request", "Reverse defrost request", "Anforderung Abtauung Reversierung"),
    _off(354, "defrost_reverse", "Reverse defrost running", "Abtauung Reversierung läuft"),
    _off(500, "return_limit", "Maximum return temperature", "Höchsttemperatur WP-Rücklauf"),
    _off(602, "dhw_comfort_request", "Hot water comfort request", "Warmwasser Komfort-Anforderung"),
    _off(603, "dhw_comfort_blocked", "Hot water comfort reheating blocked by schedule", "Komfort-Nacherwärmung durch Zeitprogramm blockiert"),
    _off(604, "dhw_blocked_external", "Hot water blocked externally", "Warmwasser extern blockiert"),
    _off(605, "dhw_setback_request", "Hot water setback request", "Warmwasser Absenk-Anforderung"),
    _off(631, "dhw_direct_request", "Direct reheating request", "Anforderung direkte Nacherwärmung"),
    _off(633, "dhw_indirect_request", "Indirect reheating request", "Anforderung indirekte Nacherwärmung"),
    _off(650, "heating_general_request", "General heating request", "Allgemeine Heizanforderung"),
    _off(651, "circuits_running", "Heating circuits running", "Heizkreise in Betrieb"),
    _off(656, "screed_buffer", "Screed program, buffer", "Funktionsheizen Speicher"),
    _off(657, "screed_mixer_1", "Screed program, mixer 1", "Funktionsheizen Mischer 1"),
    _off(658, "screed_mixer_2", "Screed program, mixer 2", "Funktionsheizen Mischer 2"),
    _off(661, "pool_request", "Pool heating request", "Anforderung Schwimmbeckenheizung"),
    _off(702, "dhw_preheating", "Hot water preheating", "Warmwasservorerwärmung läuft"),
    _off(703, "continuous_operation", "Continuous operation, external", "Dauerbetrieb extern"),
    _off(704, "target_from_mixer_1", "Heating target set by mixer 1", "Heizsollwert durch Mischer 1"),
    _off(705, "target_from_mixer_2", "Heating target set by mixer 2", "Heizsollwert durch Mischer 2"),
    *(
        point
        for n in range(1, 5)
        for point in (
            _off(740 + 10 * n, f"room_{n}_online", f"Room manager {n} online", f"Roommanager {n} online", "connectivity"),
            _bin(741 + 10 * n, f"room_{n}_heating", f"Room manager {n} heating request", f"Roommanager {n} Heizanforderung", need=ROOM[n]),
            _bin(742 + 10 * n, f"room_{n}_cooling", f"Room manager {n} cooling request", f"Roommanager {n} Kühlanforderung", need=ROOM[n]),
        )
    ),
    _off(802, "external_heat_delay", "External heat source anti-cycling", "Abschaltschutz externe Wärmequelle"),
    _off(850, "gsm_modem", "GSM modem connected", "GSM-Modem angeschlossen", "connectivity"),
    _off(851, "gsm_sim", "GSM SIM inserted", "GSM SIM-Karte eingelegt"),
    _off(852, "gsm_signal", "GSM signal", "GSM-Signal"),
    _off(1001, "demo_mode", "Demo mode", "Demo-Modus"),
    _off(1002, "test_mode", "Test mode", "Testmodus"),
    _off(1003, "service_mode", "Service mode", "Service-Modus"),
    _off(1005, "pin_warning", "PIN activation warning", "Warnung PIN-Aktivierung"),
    _off(1006, "pin_alarm", "PIN service alarm", "Service-Alarm PIN"),
    _off(60000, "home_server_mode", "Kermi home server active", "Kermi Home-Server aktiv"),
]


@dataclass(frozen=True, slots=True)
class Override:
    """A value the superordinate controller may impose while its release bit is set."""

    key: str
    en: str
    de: str
    kind: str  # REG: number + switch, COIL: switch only
    address: int
    release: int
    bit: int
    minimum: float = 0
    maximum: float = 0
    unit: str = "°C"
    enabled: bool = False
    # Register with the value the heat pump uses right now. Until the user enters a value
    # this is the start value, so that switching an override on changes nothing by itself.
    active: int | None = None


def _value(key, en, de, address, release, bit, low, high, unit="°C", active=None, enabled=False):
    return Override(key, en, de, REG, address, release, bit, low, high, unit, enabled, active)


def _command(key, en, de, address, release, bit):
    return Override(key, en, de, COIL, address, release, bit)


# Direct actuator control (compressor, pumps, mixer motor, heater coils), switching off
# the anti-short-cycle protection and the service operating mode are left out on purpose.
OVERRIDES: list[Override] = [
    _value("buffer_setpoint", "Buffer setpoint", "Puffer Sollwert", 50100, 50005, 2, 20, 50, active=144, enabled=True),
    _value("buffer_hysteresis_set", "Buffer hysteresis", "Puffer Hysterese", 50101, 50005, 3, 1, 20, "K", 142),
    _value("dhw_setpoint", "Hot water setpoint", "Warmwasser Sollwert", 50108, 50015, 0, 30, 55, active=137, enabled=True),
    _value("dhw_hysteresis_set", "Hot water hysteresis", "Warmwasser Hysterese", 50109, 50015, 1, 1, 20, "K", 138),
    _value("mixer_1_setpoint", "Mixer 1 setpoint", "Mischer 1 Sollwert", 50104, 50010, 0, 20, 50, active=135),
    _value("mixer_2_setpoint", "Mixer 2 setpoint", "Mischer 2 Sollwert", 50106, 50010, 4, 20, 50, active=136),
    _value("cooling_setpoint", "Cooling setpoint", "Kühlung Sollwert", 50102, 50005, 4, 12, 25),
    _value("cooling_hysteresis_set", "Cooling hysteresis", "Kühlung Hysterese", 50103, 50005, 5, 1, 20, "K"),
    _value("mixer_1_cooling_setpoint", "Mixer 1 cooling setpoint", "Mischer 1 Kühl-Sollwert", 50105, 50010, 1, 14, 25),
    _value("mixer_2_cooling_setpoint", "Mixer 2 cooling setpoint", "Mischer 2 Kühl-Sollwert", 50107, 50010, 5, 14, 25),
    _value("pool_setpoint", "Pool setpoint", "Schwimmbad Sollwert", 50110, 50025, 3, 12, 40),
    _value("pool_hysteresis_set", "Pool hysteresis", "Schwimmbad Hysterese", 50111, 50025, 4, 0.5, 20, "K"),
    _value("pool_flow_setpoint", "Pool heating water setpoint", "Schwimmbad Heizwasser Sollwert", 50112, 50025, 5, 25, 50),
    _command("request_operation", "Request operation", "Betrieb anfordern", 50003, 50005, 1),
    _command("utility_lock_set", "Set utility lock", "EVU-Sperre setzen", 50033, 50005, 7),
    _command("block_dhw", "Block hot water", "Warmwasser blockieren", 50010, 50015, 2),
    _command("block_dhw_reheat", "Block electric hot water heating", "Elektrische WW-Bereitung blockieren", 50011, 50015, 3),
    _command("block_compressor", "Block compressor", "Verdichter blockieren", 50024, 50050, 1),
    _command("block_electric_heater", "Block electric heater", "Elektroheizstab blockieren", 50029, 50055, 2),
    _command("block_external_heat", "Block external heat source", "Externe Wärmequelle blockieren", 50031, 50060, 1),
    *(
        _command(f"circuit_{n}_request", f"Request circuit {n}", f"Heizkreis {n} anfordern", 50011 + 2 * n, 50020, 2 * n - 1)
        for n in range(1, 5)
    ),
    _command("pool_request_set", "Request pool heating", "Schwimmbeckenheizung anfordern", 50020, 50025, 0),
    _command("pool_block", "Block pool heating", "Schwimmbeckenheizung blockieren", 50021, 50025, 1),
]
RELEASE_REGISTERS = (50000, 50005, 50010, 50015, 50020, 50025, 50050, 50055, 50060)
HEARTBEAT_COIL = 50001
EXTERNAL_CONTROL_COIL = 50000


@dataclass(frozen=True, slots=True)
class Setting:
    """A permanent user setting stored in the controller (coil 2000 ff.)."""

    address: int
    key: str
    en: str
    de: str


# 2003 is the fault reset button. 2024-2028 (LAN, mail) are left out on purpose: changing
# them can cut the Modbus connection.
SETTINGS: list[Setting] = [
    Setting(2000, "setting_compressor_off", "Setting: compressor off", "Einstellung: Verdichter Abschaltung"),
    Setting(2001, "setting_heater_off", "Setting: electric heater off", "Einstellung: Elektroheizstab aus"),
    Setting(2002, "setting_extra_heat", "Setting: allow additional heat source", "Einstellung: Zusatzwärmequelle erlauben"),
    Setting(2004, "setting_operate_on_fault", "Setting: standard operation on fault", "Einstellung: Standardbetrieb bei Störung"),
    Setting(2005, "setting_show_faults", "Setting: show faults", "Einstellung: Störungsanzeige"),
    Setting(2006, "setting_manual_mixer_1", "Setting: manual mixer 1 setpoint", "Einstellung: Mischer 1 manueller Sollwert"),
    Setting(2007, "setting_manual_mixer_2", "Setting: manual mixer 2 setpoint", "Einstellung: Mischer 2 manueller Sollwert"),
    Setting(2008, "setting_dhw", "Setting: hot water heating", "Einstellung: Trinkwassererwärmung"),
    Setting(2009, "setting_curve_or_constant", "Setting: weather curve / constant", "Einstellung: Witterungsgeführt / konstant"),
    Setting(2010, "setting_dhw_release", "Setting: release hot water heating", "Einstellung: WW-Erwärmung freigeben"),
    *(
        setting
        for n in range(1, 5)
        for setting in (
            Setting(2008 + 3 * n, f"setting_room_{n}_thermostat", f"Setting: room manager {n} thermostat", f"Einstellung: Roommanager {n} Thermostat"),
            Setting(2009 + 3 * n, f"setting_room_{n}_party", f"Setting: room manager {n} party mode", f"Einstellung: Roommanager {n} Partymodus"),
            Setting(2010 + 3 * n, f"setting_room_{n}_lock", f"Setting: room manager {n} child lock", f"Einstellung: Roommanager {n} Kindersicherung"),
        )
    ),
    Setting(2023, "setting_standby", "Setting: standby", "Einstellung: Bereitschaftsmodus"),
    Setting(2029, "setting_external_heat_off", "Setting: external heat source off", "Einstellung: Externe Wärmequelle aus"),
    Setting(2030, "setting_summer_heating", "Setting: heating in summer", "Einstellung: Heizung im Sommer"),
    Setting(2031, "setting_pool", "Setting: pool heating", "Einstellung: Schwimmbeckenheizung"),
    Setting(2032, "setting_winter_cooling", "Setting: cooling in winter", "Einstellung: Kühlung im Winter"),
]
FAULT_RESET_COIL = 2003

# Derived from the status coils, most important first (see coordinator.operating_state).
OPERATING_STATES = (
    ("fault", "Fault", "Störung"),
    ("utility_lock", "Utility lock", "EVU-Sperre"),
    ("defrost", "Defrosting", "Abtauung"),
    ("hot_water", "Charging hot water", "Warmwasser laden"),
    ("buffer", "Charging buffer", "Puffer laden"),
    ("standby", "Standby", "Bereitschaft"),
    ("idle", "Compressor idle", "Verdichter aus"),
)
