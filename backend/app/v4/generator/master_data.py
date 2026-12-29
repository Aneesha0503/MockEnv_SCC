"""Realistic multinational automotive master-data pools for SCC v4.

Provides authentic corporate legal entities, specialty-matched suppliers,
32 distinct automotive goods with unique HS codes, realistic services,
country holiday calendars (2025-2026), DoA approval tiers, EAM asset & PM
plan templates, defect codes, and statutory tax rules (including US direct
production material tax exemption).
"""

from __future__ import annotations

from decimal import Decimal

D = Decimal

BUYER_ENTITY_NAMES: dict[str, str] = {
    "US": "Apex Automotive North America Inc.",
    "MX": "Apex Automotive México S.A. de C.V.",
    "DE": "Apex Automotive GmbH",
    "JP": "Apex Automotive Japan K.K.",
    "IN": "Apex Automotive India Pvt. Ltd.",
    "CA": "Apex Automotive Canada ULC",
    "GB": "Apex Automotive UK Ltd.",
    "FR": "Apex Automotive France SAS",
    "ES": "Apex Automotive España S.L.",
    "IT": "Apex Automotive Italia S.p.A.",
    "PL": "Apex Automotive Poland Sp. z o.o.",
    "CZ": "Apex Automotive Czechia s.r.o.",
    "CN": "Apex Automotive China Co., Ltd.",
    "KR": "Apex Automotive Korea Ltd.",
    "BR": "Apex Automotive do Brasil Ltda.",
}

LOCAL_SUFFIXES: dict[str, str] = {
    "US": "LLC",
    "MX": "S.A. de C.V.",
    "DE": "GmbH",
    "JP": "K.K.",
    "IN": "Pvt. Ltd.",
    "CA": "Inc.",
    "GB": "Ltd.",
    "FR": "SAS",
    "ES": "S.L.",
    "IT": "S.p.A.",
    "PL": "Sp. z o.o.",
    "CZ": "s.r.o.",
    "CN": "Co., Ltd.",
    "KR": "Co., Ltd.",
    "BR": "Ltda.",
}

# Domestic VAT/GST/Sales tax rates (cross-border exports default to ZERO_EXPORT 0.00%).
# Note: US direct production materials use TAX_EXEMPT_MFG_RESALE (0.00%) per industrial exemption rule.
DOMESTIC_TAX_RATES: dict[str, tuple[str, D]] = {
    "US": ("SALES_TAX_MI", D("0.060000")),
    "MX": ("IVA_16", D("0.160000")),
    "DE": ("VAT_19", D("0.190000")),
    "JP": ("JCT_10", D("0.100000")),
    "IN": ("GST_18", D("0.180000")),
    "CA": ("HST_13", D("0.130000")),
    "GB": ("VAT_20", D("0.200000")),
    "FR": ("TVA_20", D("0.200000")),
    "ES": ("IVA_21", D("0.210000")),
    "IT": ("IVA_22", D("0.220000")),
    "PL": ("VAT_23", D("0.230000")),
    "CZ": ("DPH_21", D("0.210000")),
    "CN": ("VAT_13", D("0.130000")),
    "KR": ("VAT_10", D("0.100000")),
    "BR": ("ICMS_18", D("0.180000")),
}

BUYER_TAX_IDS: dict[str, str] = {
    "US": "EIN 38-4192840",
    "MX": "RFC AAM180422K91",
    "DE": "USt-IdNr DE294810372",
    "JP": "T4010001182940",
    "IN": "GSTIN 27AAECA4819F1Z2",
}

SUPPLIER_TAX_ID_PREFIX: dict[str, str] = {
    "US": "EIN",
    "MX": "RFC",
    "DE": "USt-IdNr",
    "JP": "T",
    "IN": "GSTIN",
}

# Realistic 2025-2026 statutory plant holidays per country
COUNTRY_HOLIDAYS: dict[str, list[dict[str, str]]] = {
    "US": [
        {"date": "2025-01-01", "name": "New Year's Day"},
        {"date": "2025-05-26", "name": "Memorial Day"},
        {"date": "2025-07-04", "name": "Independence Day"},
        {"date": "2025-09-01", "name": "Labor Day"},
        {"date": "2025-11-27", "name": "Thanksgiving Day"},
        {"date": "2025-12-25", "name": "Christmas Day"},
        {"date": "2026-01-01", "name": "New Year's Day"},
        {"date": "2026-05-25", "name": "Memorial Day"},
        {"date": "2026-07-03", "name": "Independence Day (Observed)"},
        {"date": "2026-09-07", "name": "Labor Day"},
        {"date": "2026-11-26", "name": "Thanksgiving Day"},
        {"date": "2026-12-25", "name": "Christmas Day"},
    ],
    "MX": [
        {"date": "2025-01-01", "name": "Año Nuevo"},
        {"date": "2025-02-03", "name": "Día de la Constitución"},
        {"date": "2025-03-17", "name": "Natalicio de Benito Juárez"},
        {"date": "2025-05-01", "name": "Día del Trabajo"},
        {"date": "2025-09-16", "name": "Día de la Independencia"},
        {"date": "2025-11-17", "name": "Día de la Revolución"},
        {"date": "2025-12-25", "name": "Navidad"},
        {"date": "2026-01-01", "name": "Año Nuevo"},
        {"date": "2026-02-02", "name": "Día de la Constitución"},
        {"date": "2026-03-16", "name": "Natalicio de Benito Juárez"},
        {"date": "2026-05-01", "name": "Día del Trabajo"},
        {"date": "2026-09-16", "name": "Día de la Independencia"},
        {"date": "2026-11-16", "name": "Día de la Revolución"},
        {"date": "2026-12-25", "name": "Navidad"},
    ],
    "DE": [
        {"date": "2025-01-01", "name": "Neujahrstag"},
        {"date": "2025-04-18", "name": "Karfreitag"},
        {"date": "2025-04-21", "name": "Ostermontag"},
        {"date": "2025-05-01", "name": "Tag der Arbeit"},
        {"date": "2025-05-29", "name": "Christi Himmelfahrt"},
        {"date": "2025-10-03", "name": "Tag der Deutschen Einheit"},
        {"date": "2025-12-25", "name": "Erster Weihnachtstag"},
        {"date": "2026-01-01", "name": "Neujahrstag"},
        {"date": "2026-04-03", "name": "Karfreitag"},
        {"date": "2026-04-06", "name": "Ostermontag"},
        {"date": "2026-05-01", "name": "Tag der Arbeit"},
        {"date": "2026-05-14", "name": "Christi Himmelfahrt"},
        {"date": "2026-10-03", "name": "Tag der Deutschen Einheit"},
        {"date": "2026-12-25", "name": "Erster Weihnachtstag"},
    ],
    "JP": [
        {"date": "2025-01-01", "name": "Shōgatsu (New Year's Day)"},
        {"date": "2025-01-13", "name": "Coming of Age Day"},
        {"date": "2025-02-11", "name": "National Foundation Day"},
        {"date": "2025-04-29", "name": "Shōwa Day"},
        {"date": "2025-05-03", "name": "Constitution Memorial Day"},
        {"date": "2025-05-05", "name": "Children's Day"},
        {"date": "2025-11-03", "name": "Culture Day"},
        {"date": "2026-01-01", "name": "Shōgatsu (New Year's Day)"},
        {"date": "2026-01-12", "name": "Coming of Age Day"},
        {"date": "2026-02-11", "name": "National Foundation Day"},
        {"date": "2026-04-29", "name": "Shōwa Day"},
        {"date": "2026-05-04", "name": "Greenery Day"},
        {"date": "2026-05-05", "name": "Children's Day"},
        {"date": "2026-11-23", "name": "Labor Thanksgiving Day"},
    ],
    "IN": [
        {"date": "2025-01-26", "name": "Republic Day"},
        {"date": "2025-03-14", "name": "Holi"},
        {"date": "2025-05-01", "name": "Maharashtra Day / Labour Day"},
        {"date": "2025-08-15", "name": "Independence Day"},
        {"date": "2025-10-02", "name": "Gandhi Jayanti"},
        {"date": "2025-10-20", "name": "Diwali"},
        {"date": "2025-12-25", "name": "Christmas Day"},
        {"date": "2026-01-26", "name": "Republic Day"},
        {"date": "2026-03-04", "name": "Holi"},
        {"date": "2026-05-01", "name": "Maharashtra Day / Labour Day"},
        {"date": "2026-08-15", "name": "Independence Day"},
        {"date": "2026-10-02", "name": "Gandhi Jayanti"},
        {"date": "2026-11-08", "name": "Diwali"},
        {"date": "2026-12-25", "name": "Christmas Day"},
    ],
}

# Authentic supplier base names paired with specialty family
SUPPLIER_PROFILES: list[tuple[str, str]] = [
    ("BremTech Precision", "direct"),
    ("Kestrel Stamping", "direct"),
    ("Nordic Freight Systems", "logistics"),
    ("MagnaCore Castings", "direct"),
    ("Vanguard Industrial Maintenance", "maintenance"),
    ("Titan Hydraulics", "direct"),
    ("Orion EV Electronics", "direct"),
    ("Helios Thermal", "direct"),
    ("Solstice Coatings", "direct"),
    ("Atlas Fastener Group", "direct"),
    ("Pinnacle Tooling", "direct"),
    ("Summit Powertrain", "direct"),
    ("Vertex Controls", "direct"),
    ("Horizon Chassis", "direct"),
    ("Stratos Logistics", "logistics"),
    ("Alder Forgings", "direct"),
    ("Brampton Plastics", "direct"),
    ("Cascadia Alloys", "direct"),
    ("Delta Drivetrain", "direct"),
    ("Echelon Composites", "direct"),
    ("Falkon Robotics Service", "maintenance"),
    ("Garrison Bearings", "direct"),
    ("Hartford Wire Harness", "direct"),
    ("Ironworks Die Cast", "direct"),
    ("Juniper Polymers", "direct"),
    ("Krono Automation", "maintenance"),
    ("Lumen Optics Auto", "direct"),
    ("Monarch Exhaust", "direct"),
    ("Nautilus Sealing", "direct"),
    ("Osprey Suspension", "direct"),
    ("Paladin Braking", "direct"),
    ("Quartz Semiconductors", "direct"),
    ("Ridgeway Rubber", "direct"),
    ("Sovereign Steel", "direct"),
    ("Trident Injection", "direct"),
    ("Unity Freight Lines", "logistics"),
    ("Valiant Gearworks", "direct"),
    ("Waverly Machining", "direct"),
    ("Zenith Battery Modules", "direct"),
    ("Aegis Surface Treatment", "direct"),
    ("Beacon Sensors", "direct"),
    ("Caliber Metrology", "maintenance"),
    ("Dovetail Packaging", "logistics"),
    ("Ember Thermal Pads", "direct"),
    ("Frontier Aluminum", "direct"),
    ("Granite Stamping", "direct"),
    ("Harborview Supply Chain", "logistics"),
    ("Keystone Actuators", "direct"),
    ("Lakeview Plant Services", "maintenance"),
    ("Meridian Axles", "direct"),
]

# 32 distinct realistic automotive goods catalog items with distinct HS codes
GOODS_CATALOG: list[tuple[str, str, str, str, str]] = [
    ("Hydraulic Brake Caliper Assembly", "EA", "68.00", "142.00", "8708.30.5090"),
    ("EV Battery Thermal Cold Plate", "EA", "185.00", "390.00", "8419.50.5000"),
    ("Stator Core Lamination Stack", "EA", "95.00", "240.00", "8503.00.9520"),
    ("Cold-Rolled Steel Coil (DC04)", "MT", "780.00", "1120.00", "7209.16.0091"),
    ("Polypropylene Bumper Resin", "KG", "1.65", "2.85", "3902.10.0000"),
    ("M10 Flanged Hex Bolt (Class 10.9)", "EA", "0.35", "1.20", "7318.15.8065"),
    ("E-Coat Corrosion Primer", "LTR", "8.50", "19.00", "3208.90.0000"),
    ("Dual-Clutch Input Shaft", "EA", "124.00", "265.00", "8708.40.7570"),
    ("Front MacPherson Strut Module", "EA", "88.00", "176.00", "8708.80.6590"),
    ("Aluminum Steering Knuckle", "EA", "54.00", "118.00", "8708.50.8500"),
    ("High-Voltage Inverter Housing", "EA", "145.00", "310.00", "8504.40.9540"),
    ("EPDM Door Weatherstrip Seal", "EA", "9.20", "22.50", "4016.93.5050"),
    ("Precision Wheel Hub Bearing", "EA", "32.00", "74.00", "8482.10.5048"),
    ("ADAS Radar Bracket Assembly", "EA", "18.50", "44.00", "8708.29.5160"),
    ("Ceramic Brake Pad Set (Front)", "SET", "26.00", "62.00", "8708.30.5030"),
    ("Copper Busbar Connector Kit", "SET", "41.00", "96.00", "8536.90.4000"),
    ("Electric Power Steering Rack", "EA", "220.00", "410.00", "8708.94.7550"),
    ("Stamped A-Pillar Reinforcement", "EA", "29.00", "64.00", "8708.29.5060"),
    ("Rear Axle Differential Carrier", "EA", "175.00", "340.00", "8708.50.6500"),
    ("Lithium-Ion Cell Interconnect", "EA", "14.00", "32.00", "8507.90.8000"),
    ("LED Matrix Headlamp Optical Lens", "EA", "48.00", "105.00", "8512.20.2040"),
    ("High-Voltage Cable Harness (HV)", "EA", "130.00", "285.00", "8544.30.0000"),
    ("Heat Pump Compressor Scroll Set", "SET", "158.00", "320.00", "8414.80.1685"),
    ("Turbocharger Wastegate Actuator", "EA", "62.00", "128.00", "8414.90.4190"),
    ("Cast Aluminum Subframe Crossmember", "EA", "240.00", "480.00", "8708.99.8180"),
    ("Nylon 66 Cooling Manifold", "EA", "21.00", "49.00", "3926.90.9985"),
    ("Active Grille Shutter Module", "EA", "38.00", "82.00", "8708.10.3050"),
    ("Side-Impact Airbag Inflator", "EA", "72.00", "145.00", "8708.95.2000"),
    ("Wheel Speed Hall-Effect Sensor", "EA", "7.80", "18.50", "9031.80.8085"),
    ("Automotive Grade Aluminum Sheet", "MT", "2450.00", "3350.00", "7606.12.3090"),
    ("Acoustic Cabin Dash Insulator", "EA", "24.00", "52.00", "5602.90.9000"),
    ("Coolant Expansion Tank Assembly", "EA", "16.50", "36.00", "8708.91.7550"),
]

SERVICE_CATALOG: list[tuple[str, str, str, str, str]] = [
    ("CNC Spindle Preventive Maintenance", "maintenance", "HR", "95.00", "165.00"),
    ("Monthly Plant Facility Care", "maintenance", "MON", "18000.00", "38000.00"),
    ("PLC Calibration & Commissioning", "engineering", "LOT", "12500.00", "28000.00"),
    ("Inbound Cross-Dock Logistics", "logistics", "LOT", "6400.00", "16800.00"),
    ("NVH & Reliability Test Engineering", "engineering", "HR", "125.00", "220.00"),
    ("6-Axis Robotic Arm PM Service", "maintenance", "HR", "135.00", "210.00"),
    ("Line-Side Sequencing & Kitting", "logistics", "MON", "22000.00", "48000.00"),
    ("Supplier Quality Containment Audit", "quality", "LOT", "6200.00", "14800.00"),
    ("MES/ERP Cloud Subscription (Plant Seat)", "it_saas", "MON", "12000.00", "29000.00"),
    ("Stamping Press Hydraulic Overhaul", "construction_capex", "LOT", "45000.00", "120000.00"),
    ("Dedicated Regional Line-Haul Freight", "logistics", "LOT", "8500.00", "22000.00"),
    ("Paint Booth HVAC Filter & PM Service", "maintenance", "MON", "14500.00", "27000.00"),
]

# Higher realistic automotive production quantities (keeps ticket sizes in $10K–$300K USD eq.!)
UOM_QUANTITIES: dict[str, list[str]] = {
    "EA": ["120", "180", "240", "360", "480", "600", "750", "960", "1200"],
    "SET": ["80", "120", "180", "240", "360"],
    "HR": ["40", "64", "80", "120", "160", "200"],
    "MT": ["14", "20", "28", "40", "55"],
    "KG": ["1200", "2400", "4800", "7500"],
    "LTR": ["400", "600", "1000", "1600"],
    "MON": ["1", "2", "3"],
    "LOT": ["1", "2"],
}

REALISTIC_CITY_BY_COUNTRY: dict[str, list[str]] = {
    "US": ["Detroit, MI", "Auburn Hills, MI", "Toledo, OH", "Spartanburg, SC", "Chattanooga, TN"],
    "MX": ["Monterrey, NL", "Saltillo, COAH", "Silao, GTO", "Puebla, PUE"],
    "DE": ["Stuttgart", "Munich", "Wolfsburg", "Ingolstadt"],
    "JP": ["Nagoya", "Toyota City", "Osaka", "Yokohama"],
    "IN": ["Pune", "Chennai", "Gurugram", "Bengaluru"],
    "CA": ["Windsor, ON", "Oakville, ON", "Cambridge, ON"],
    "GB": ["Birmingham", "Coventry", "Sunderland"],
    "FR": ["Lyon", "Toulouse", "Mulhouse"],
    "ES": ["Zaragoza", "Valencia", "Barcelona"],
    "IT": ["Turin", "Modena", "Bologna"],
}

CONTRACT_FAMILY_TITLES: dict[str, str] = {
    "master_supply": "Master Supply Agreement",
    "framework": "Global Framework Agreement",
    "msa_sow": "Master Services Agreement & SOW",
    "maintenance": "Preventive Maintenance Agreement",
    "logistics": "Logistics & Freight Services Agreement",
    "it_saas": "Enterprise Software & SaaS Agreement",
    "construction_capex": "Capital Tooling & Facilities Agreement",
}

ASSET_TEMPLATES: list[tuple[str, str, str, list[str]]] = [
    ("STAMPING_PRESS", "800T Progressive Stamping Press", "critical", [
        "Verify hydraulic cushion pressure & seal integrity",
        "Inspect bolster plate parallelism & die-clamp bolts",
        "Sample lubrication oil for metallic wear particles",
        "Test light-curtain & dual-palm E-stop interlocks",
    ]),
    ("ROBOT_WELD_CELL", "6-Axis Robotic Weld Cell", "critical", [
        "Check harmonic drive backlash & axis torque logs",
        "Inspect MIG torch liner, diffuser & cable dress pack",
        "Calibrate weld current sensor & fixture datum pins",
        "Verify cell safety interlock gate & fume extraction",
    ]),
    ("CNC_LINE", "5-Axis CNC Machining Center", "high", [
        "Measure spindle runout & bearing vibration spectrum",
        "Clean coolant tank filtration & check concentration",
        "Inspect linear guideway wipers & ballscrew lube",
        "Verify automatic tool changer arm alignment",
    ]),
    ("PAINT_BOOTH", "E-Coat & Topcoat Paint Booth", "high", [
        "Replace intake arrestor & exhaust bag filters",
        "Verify booth airflow velocity & pressure differential",
        "Inspect atomizer bell cups & HV cascade ground",
        "Test fire suppression nozzles & solvent LEL sensors",
    ]),
    ("COMPRESSOR", "Rotary Screw Air Compressor", "medium", [
        "Replace air/oil separator & intake element",
        "Inspect cooler fins & condensate auto-drain valve",
        "Verify discharge pressure & dew point dryer",
    ]),
    ("AGV_FLEET", "Autonomous Guided Vehicle (AGV) Fleet", "medium", [
        "Inspect LiDAR scanner optics & bumper sensors",
        "Load-test traction batteries & charging contacts",
        "Calibrate floor QR/magnetic navigation tracking",
    ]),
]

DEFECT_CODES: list[tuple[str, str, str]] = [
    ("DIM-TOL", "Dimensional out-of-tolerance", "major"),
    ("SURF-CORR", "Surface corrosion / coating void", "major"),
    ("MAT-HARD", "Material hardness below spec", "critical"),
    ("ELEC-OPEN", "Open circuit / continuity failure", "critical"),
    ("PKG-DMG", "Transit packaging damage", "minor"),
    ("TORQ-SPEC", "Fastener torque / thread defect", "major"),
    ("SEAL-LEAK", "Pressure / leak test failure", "critical"),
]

# Bilingual executive summary banners so documents marked with non-en languages are authentic
LOCALIZED_CONTRACT_LABELS: dict[str, dict[str, str]] = {
    "de": {
        "banner": "Zweisprachige Ausfertigung (DE / EN Maßgebend)",
        "parties": "Vertragsparteien & Eckdaten",
        "buyer": "Käufer (Rechtsträger)",
        "supplier": "Lieferant",
        "currency": "Abrechnungswährung",
    },
    "es": {
        "banner": "Versión Bilingüe (ES / Texto Rector EN)",
        "parties": "Partes y Resumen del Contrato",
        "buyer": "Entidad Compradora",
        "supplier": "Proveedor",
        "currency": "Moneda de Liquidación",
    },
    "ja": {
        "banner": "日英二言語契約書 (EN Governing Summary)",
        "parties": "契約当事者および基本条件",
        "buyer": "買主法人",
        "supplier": "供給者",
        "currency": "決済通貨",
    },
    "hi": {
        "banner": "Bilingual Commercial Edition (IN / EN Governing)",
        "parties": "Parties & Agreement Summary (IN Statutory Jurisdiction)",
        "buyer": "Buyer Entity (India GST Registered)",
        "supplier": "Supplier Legal Entity",
        "currency": "Settlement Currency",
    },
}

FIRST_NAMES = [
    "Sarah", "Kenji", "Marco", "Elena", "David", "Priya", "Lukas", "Sofia",
    "Hiroshi", "Claire", "Mateo", "Hannah", "Rajesh", "Anja", "Daniel", "Yuki",
]
LAST_NAMES = [
    "Jenkins", "Takahashi", "Bianchi", "Morales", "Weber", "Nair", "Keller", "Silva",
    "Sato", "Dupont", "Herrera", "Schmidt", "Patel", "Becker", "O'Connor", "Watanabe",
]


def doa_tier_for_amount_usd(amount_usd: D) -> tuple[str, str, str]:
    """Return (approval_stage, approver_scope, required_signatory_title) per DoA matrix."""
    if amount_usd < D("50000"):
        return ("tier1_plant", "plant_purchasing_manager", "Plant Purchasing Manager")
    if amount_usd < D("500000"):
        return ("tier2_director", "director_of_procurement", "Director of Procurement")
    if amount_usd < D("2000000"):
        return ("tier3_executive", "vp_procurement_and_legal", "VP Procurement & Legal Counsel")
    return ("tier4_board", "cfo_and_general_counsel", "CFO & General Counsel")


def tax_rule_for_invoice(buyer_country: str, supplier_country: str, line_type: str) -> tuple[str, D, str]:
    """Return (tax_code, tax_rate, exemption_note) honoring US industrial resale exemption."""
    if buyer_country != supplier_country:
        return ("ZERO_EXPORT", D("0.000000"), "Cross-border zero-rated export supply")
    if buyer_country == "US" and line_type in {"goods", "hybrid_deliverable"}:
        return ("TAX_EXEMPT_MFG_RESALE", D("0.000000"), "MI Industrial Processing Exemption Cert #MI-2025-88412")
    code, rate = DOMESTIC_TAX_RATES.get(buyer_country, ("VAT_STD", D("0.100000")))
    return (code, rate, f"Statutory domestic {code}")
