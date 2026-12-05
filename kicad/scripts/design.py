"""Single source of truth for the «Світлячок» board: parts, nets, schematic and PCB placement."""

PROJECT = 'svetlyachok'

# ref: (lib_id, value, footprint, lcsc, sch_xy, sch_rot, pin->net)
PARTS = {
    'U1': ('MCU_WCH_CH32V0:CH32V003JxMx', 'CH32V003J4M6', 'Package_SO:SOP-8_3.9x4.9mm_P1.27mm', 'C5346354',
           (101.6, 101.6), 0,
           {'1': 'LED3_DRV', '2': 'GND', '3': 'LED1_DRV', '4': 'VDD', '5': 'BTN', '6': 'LED2_DRV', '7': 'BUZ_G', '8': 'SWIO'}),
    'J1': ('Connector_Generic:Conn_01x02', 'BAT 3xAAA', 'Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal', '',
           (33.02, 45.72), 0, {'1': 'VBAT', '2': 'GND'}),
    'D1': ('Device:D_Schottky', 'SS14', 'Diode_SMD:D_SMA', '',
           (58.42, 43.18), 0, {'1': 'VDD', '2': 'VBAT'}),
    'C1': ('Device:C', '100n', 'Capacitor_SMD:C_0603_1608Metric', 'C14663',
           (83.82, 45.72), 0, {'1': 'VDD', '2': 'GND'}),
    'C2': ('Device:C', '10u', 'Capacitor_SMD:C_0603_1608Metric', 'C19702',
           (99.06, 45.72), 0, {'1': 'VDD', '2': 'GND'}),
    'TP1': ('Connector:TestPoint', 'SWIO', 'TestPoint:TestPoint_Pad_D1.5mm', '',
            (157.48, 45.72), 0, {'1': 'SWIO'}),
    'TP2': ('Connector:TestPoint', 'VDD', 'TestPoint:TestPoint_Pad_D1.5mm', '',
            (170.18, 45.72), 0, {'1': 'VDD'}),
    'TP3': ('Connector:TestPoint', 'GND', 'TestPoint:TestPoint_Pad_D1.5mm', '',
            (182.88, 45.72), 0, {'1': 'GND'}),
    'SW1': ('Switch:SW_Push', 'BTN', 'Button_Switch_SMD:SW_SPST_TL3342', '',
            (45.72, 101.6), 0, {'1': 'BTN', '2': 'GND'}),
    'R1': ('Device:R', '470', 'Resistor_SMD:R_0603_1608Metric', 'C23179',
           (172.72, 76.2), 0, {'1': 'LED1_DRV', '2': 'LED1_A'}),
    'R2': ('Device:R', '470', 'Resistor_SMD:R_0603_1608Metric', 'C23179',
           (172.72, 109.22), 0, {'1': 'LED2_DRV', '2': 'LED2_A'}),
    'R4': ('Device:R', '470', 'Resistor_SMD:R_0603_1608Metric', 'C23179',
           (172.72, 142.24), 0, {'1': 'LED3_DRV', '2': 'LED3_A'}),
    'LED1': ('Device:LED', 'Yellow', 'LED_SMD:LED_0805_2012Metric', '',
             (200.66, 76.2), 0, {'1': 'GND', '2': 'LED1_A'}),
    'LED2': ('Device:LED', 'Yellow', 'LED_SMD:LED_0805_2012Metric', '',
             (200.66, 109.22), 0, {'1': 'GND', '2': 'LED2_A'}),
    'LED3': ('Device:LED', 'Yellow', 'LED_SMD:LED_0805_2012Metric', '',
             (200.66, 142.24), 0, {'1': 'GND', '2': 'LED3_A'}),
    'Q1': ('Transistor_FET:2N7002', '2N7002', 'Package_TO_SOT_SMD:SOT-23', 'C8545',
           (83.82, 157.48), 0, {'1': 'BUZ_G', '2': 'GND', '3': 'BUZ_N'}),
    'R5': ('Device:R', '10k', 'Resistor_SMD:R_0603_1608Metric', '',
           (63.5, 162.56), 0, {'1': 'BUZ_G', '2': 'GND'}),
    'BZ1': ('Device:Buzzer', 'Piezo passive', 'Buzzer_Beeper:Buzzer_Murata_PKMCS0909E', '',
            (109.22, 142.24), 0, {'1': 'VDD', '2': 'BUZ_N'}),
    'R3': ('Device:R', '470', 'Resistor_SMD:R_0603_1608Metric', 'C23179',
           (129.54, 142.24), 0, {'1': 'VDD', '2': 'BUZ_N'}),
    'H1': ('Mechanical:MountingHole', 'M2', 'MountingHole:MountingHole_2.2mm_M2', '',
           (182.88, 160.02), 0, {}),
    'H2': ('Mechanical:MountingHole', 'M2', 'MountingHole:MountingHole_2.2mm_M2', '',
           (195.58, 160.02), 0, {}),
}

POWER_NETS = {'GND': 'power:GND', 'VDD': 'power:VDD'}

# PCB: board 30 x 30 mm, origin offset so coordinates are positive in pcbnew.
BOARD_W, BOARD_H = 30.0, 30.0
ORIGIN = (100.0, 100.0)

# ref: (x, y, rot) in board mm, all on F.Cu
PLACEMENT = {
    'LED1': (7.5, 3.5, 0), 'LED2': (15.0, 3.5, 0), 'LED3': (22.5, 3.5, 0),
    'R1': (7.5, 6.5, 0), 'R2': (15.0, 6.5, 0), 'R4': (22.5, 6.5, 0),
    'H1': (2.5, 2.5, 0), 'H2': (27.5, 2.5, 0),
    'U1': (11.0, 12.5, 0),
    'C1': (4.0, 11.0, 90), 'C2': (4.0, 14.0, 90),
    'J1': (24.6, 14.0, 90),
    'D1': (15.5, 18.0, 180),
    'BZ1': (6.5, 23.5, 0),
    'Q1': (14.0, 22.0, 0), 'R5': (17.0, 22.0, 90), 'R3': (14.0, 25.0, 0),
    'SW1': (24.5, 25.0, 0),
    'TP1': (12.5, 28.0, 0), 'TP2': (15.5, 28.0, 0), 'TP3': (18.5, 28.0, 0),
}


def nets():
    out = {}
    for ref, part in PARTS.items():
        for pin, net in part[6].items():
            out.setdefault(net, []).append((ref, pin))
    return out
