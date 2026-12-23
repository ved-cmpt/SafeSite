"""Fictional demo content. Every organization, site and person here is invented.

Dates are expressed as days before the seed date, so a fresh workspace always looks current.
"""

from __future__ import annotations

from dataclasses import dataclass, field

WORKSPACE_NAME = "Northwind Builders (fictional)"

SITES = [
    ("RSO", "Riverstone Office Build", "Riverstone Business Park, Lot 14 (fictional)", "active"),
    ("NPW", "Northpoint Warehouse", "Northpoint Industrial Area (fictional)", "active"),
    ("CJR", "Cedar Junction Renovation", "Cedar Junction, Block C (fictional)", "active"),
    ("HLF", "Harbour Lane Fit-out", "Harbour Lane (fictional, completed project)", "archived"),
]

# key, name, job title, role, site codes
USERS = [
    ("hse1", "Priya Raman", "HSE coordinator", "hse_coordinator", ["RSO", "NPW", "CJR", "HLF"]),
    ("hse2", "Marcus Hale", "HSE advisor", "hse_coordinator", ["RSO", "NPW"]),
    ("sup1", "Elena Sorensen", "Site supervisor", "supervisor", ["RSO", "HLF"]),
    ("sup2", "Tomas Varga", "Site supervisor", "supervisor", ["NPW", "CJR"]),
    ("wrk1", "Jamie Okafor", "Carpenter", "worker", ["RSO"]),
    ("wrk2", "Lee Moreau", "Electrician", "worker", ["NPW"]),
    ("wrk3", "Sam Kowalski", "Equipment operator", "worker", ["CJR", "NPW"]),
    ("admin", "Dana Whitlock", "Demo administrator", "admin", []),
]
DEFAULT_PERSONA = "hse1"

# References of the guided walkthrough inspections (built after the six above).
WALKTHROUGH_EXAMPLE_REF = "INS-0007"
WALKTHROUGH_START_REF = "INS-0008"

TEMPLATES = {
    "general": (
        "General site safety",
        "Walk-through of access, fall protection, electrical, fire and emergency readiness.",
        [
            ("Access and egress routes are clear", "Access", True),
            ("Edge protection and guardrails are in place", "Fall protection", True),
            ("Floor openings are covered, secured and marked", "Fall protection", True),
            ("Scaffold inspection tags are current", "Scaffolding", True),
            ("PPE is worn as required for the task", "PPE", True),
            ("Temporary electrical panels are closed and labelled", "Electrical", True),
            ("Fire extinguishers are accessible and inspected", "Fire", True),
            ("First aid kit is stocked", "Emergency", False),
        ],
    ),
    "housekeeping": (
        "Housekeeping",
        "Daily tidiness, storage and spill readiness check.",
        [
            ("Walkways are free of debris and trip hazards", "Walkways", True),
            ("Materials are stacked and secured", "Storage", True),
            ("Waste bins are not overflowing", "Waste", True),
            ("Spill kit is available and stocked", "Environmental", True),
            ("Cords and hoses are routed off walkways", "Walkways", True),
            ("Lighting is adequate in work areas", "Lighting", False),
        ],
    ),
    "equipment": (
        "Equipment pre-use observation",
        "Observation of mobile plant before use. Does not replace the operator's own checks.",
        [
            ("Operator pre-use checklist is completed", "Records", True),
            ("Guards and safety devices are in place", "Guarding", True),
            ("No fluid leaks are visible", "Condition", True),
            ("Horn and reverse alarm are working", "Warning devices", True),
            ("Operator certification has been sighted", "Competency", True),
            ("Exclusion zone is established", "Traffic", True),
            ("Fire extinguisher is fitted to the unit", "Fire", False),
        ],
    ),
}
GENERAL_V2_EXTRA = ("Emergency assembly point signage is visible", "Emergency", True)
GENERAL_V2_NOTE = "Added assembly point signage check after a drill review."


@dataclass
class Assess:
    likelihood: int
    severity: int
    assessor: str
    reviewed_by: str | None
    control: str = "engineering"
    rationale: str = ""
    kind: str = "initial"


@dataclass
class ActionSeed:
    key: str
    title: str
    owner: str
    status: str
    due: int  # days from seed date (negative = past)
    control: str = "engineering"
    priority: str = "medium"
    created_days_ago: int = 0
    completed_by: str | None = None
    verifier: str | None = None
    cancel: str | None = None  # "replaced:<key>" or "hse"
    note: str = ""
    evidence: str = ""
    rework: Rework | None = None  # a returned submission before the final one


@dataclass
class Rework:
    """A completion that was returned by an HSE coordinator and then corrected."""

    first_note: str
    first_evidence: str
    rejected_by: str
    reason: str


@dataclass
class HazardSeed:
    site: str
    reporter: str
    category: str
    title: str
    location: str
    days_ago: int
    hour: int
    status: str
    description: str
    controls: str = ""
    follow_up: str = ""
    assessments: list[Assess] = field(default_factory=list)
    actions: list[ActionSeed] = field(default_factory=list)
    reason: str = ""


@dataclass
class IncidentSeed:
    site: str
    reporter: str
    kind: str
    title: str
    location: str
    days_ago: int
    hour: int
    status: str
    summary: str
    response: str
    consequence: str
    factors: str = ""
    investigation: str = ""
    no_action: str = ""
    assessments: list[Assess] = field(default_factory=list)
    actions: list[ActionSeed] = field(default_factory=list)


@dataclass
class AnswerSeed:
    position: int
    result: str
    notes: str = ""
    disposition: str = ""
    action: ActionSeed | None = None


@dataclass
class InspectionSeed:
    site: str
    template: str
    version: int
    inspector: str
    area: str
    scheduled_days: int  # negative = past
    status: str
    answers: list[AnswerSeed]  # unlisted items are "pass" when the inspection is submitted


A = ActionSeed
R = Assess

HAZARDS: list[HazardSeed] = [
    HazardSeed(
        "RSO",
        "wrk1",
        "fall",
        "Unguarded floor opening near stair core",
        "Level 3, east stair core",
        2,
        9,
        "under_review",
        "Plywood cover removed from a 600 mm floor opening next to the stair core. No barricade or marking in place while trades were passing.",
        "Placed two trestles and tape around the opening and told the crew nearby.",
        "Replace the cover and fix it down; add a 'Hole' marking.",
        [
            R(
                4,
                5,
                "sup1",
                None,
                "engineering",
                "Open floor edge on a busy route; a fall would very likely be fatal.",
            )
        ],
    ),
    HazardSeed(
        "RSO",
        "wrk1",
        "fall",
        "Missing toe boards on level 4 scaffold",
        "Scaffold bay 4B, north elevation",
        12,
        10,
        "action_required",
        "Two bays of the level 4 scaffold have no toe boards. Fixings and offcuts were sitting on the deck edge above the pedestrian walkway.",
        "Cleared loose material from the deck edge.",
        "Scaffolder to install toe boards and re-tag the bays.",
        [
            R(
                3,
                4,
                "sup1",
                "hse1",
                "engineering",
                "Dropped objects onto the walkway below could cause serious injury.",
            )
        ],
        [
            A(
                "h2a",
                "Install toe boards on bays 4B and 4C",
                "sup1",
                "open",
                -3,
                "engineering",
                "high",
                11,
            ),
            A(
                "h2b",
                "Re-route pedestrian walkway under scaffold",
                "wrk1",
                "submitted",
                2,
                "administrative",
                "medium",
                11,
                completed_by="wrk1",
                note="Barriers moved and signage installed; walkway now runs 4 m from the scaffold face.",
            ),
        ],
    ),
    HazardSeed(
        "RSO",
        "wrk1",
        "electrical",
        "Damaged extension cord in tenant fit-out area",
        "Level 2, tenant area A",
        20,
        14,
        "closed",
        "Extension cord with split outer sheath in use for a chop saw. Inner conductors visible.",
        "Unplugged the cord and tagged it out of service.",
        "",
        [
            R(3, 3, "sup1", "hse1", "substitution", "Exposed conductors in a wet-weather area."),
            R(
                1,
                3,
                "hse1",
                "hse1",
                "substitution",
                "Cord replaced and test tagging scheduled.",
                "residual",
            ),
        ],
        [
            A(
                "h3a",
                "Replace cord and add to monthly test-and-tag list",
                "wrk1",
                "verified",
                -14,
                "substitution",
                "medium",
                19,
                completed_by="wrk1",
                verifier="hse1",
                note="New cord in service; added to the test-and-tag register.",
            )
        ],
    ),
    HazardSeed(
        "RSO",
        "sup1",
        "struck_by",
        "Materials stacked unsecured at roof edge",
        "Roof, south parapet",
        6,
        8,
        "action_required",
        "Insulation boards stacked loosely within 1 m of the roof edge on a windy afternoon.",
        "Moved the top layer of boards back from the edge.",
        "Set up a material laydown zone away from the edge.",
        [
            R(
                3,
                4,
                "sup1",
                "hse2",
                "administrative",
                "Boards could be blown off the roof onto the laneway.",
            )
        ],
        [
            A(
                "h4a",
                "Mark roof laydown zone and brief the roofing crew",
                "wrk1",
                "in_progress",
                2,
                "administrative",
                "high",
                5,
            )
        ],
    ),
    HazardSeed(
        "RSO",
        "wrk1",
        "ergonomics",
        "Repetitive overhead drilling without a platform",
        "Level 1, corridor ceilings",
        9,
        11,
        "monitored",
        "Anchors being drilled overhead from step ladders for most of the shift.",
        "Rotating tasks every hour.",
        "Consider a mobile platform for the remaining corridors.",
        [
            R(
                3,
                2,
                "sup1",
                None,
                "administrative",
                "Strain risk is moderate with task rotation in place.",
            )
        ],
        reason="Task rotation agreed; remaining work is two days. Monitoring until complete.",
    ),
    HazardSeed(
        "RSO",
        "wrk1",
        "other",
        "Cluttered egress route on level 2",
        "Level 2, west stair landing",
        1,
        15,
        "submitted",
        "Packaging and offcuts piled on the stair landing, narrowing the egress route to about half its width.",
    ),
    HazardSeed(
        "RSO",
        "sup1",
        "equipment",
        "Scissor lift pre-use checks not recorded",
        "Level 1 lobby",
        15,
        7,
        "ready_for_review",
        "Scissor lift in use with no pre-use check recorded for three days.",
        "Lift taken out of use until checked.",
        "",
        [R(2, 4, "sup1", None, "administrative", "Checks were done verbally; record keeping gap.")],
        [
            A(
                "h7a",
                "Brief operators on recording pre-use checks",
                "sup1",
                "verified",
                -8,
                "administrative",
                "medium",
                14,
                completed_by="sup1",
                verifier="hse2",
                note="Toolbox talk delivered; checklist holder fitted to the lift.",
            )
        ],
    ),
    HazardSeed(
        "RSO",
        "wrk1",
        "environmental",
        "Concrete washout draining toward storm drain",
        "North gate, wash bay",
        30,
        13,
        "closed",
        "Slurry from truck washout flowing along the gutter toward the storm drain inlet.",
        "Placed sandbags across the gutter.",
        "Set up a lined washout pit.",
        [
            R(3, 3, "sup1", "hse1", "engineering", "Pollution of the storm drain system."),
            R(
                1,
                2,
                "hse1",
                "hse1",
                "engineering",
                "Lined washout pit installed and in use.",
                "residual",
            ),
        ],
        [
            A(
                "h8a",
                "Install lined washout pit at north gate",
                "sup1",
                "verified",
                -24,
                "engineering",
                "high",
                29,
                completed_by="sup1",
                verifier="hse1",
                note="Pit installed and signed; drivers briefed at the gate.",
            )
        ],
    ),
    HazardSeed(
        "NPW",
        "wrk2",
        "electrical",
        "Temporary panel door left open",
        "Grid line C4, temporary board TB-2",
        3,
        10,
        "under_review",
        "Distribution board door left open with live terminals exposed. Area is used as a walkway.",
        "Closed the door; latch is broken.",
        "Replace latch and add a lock.",
        [R(3, 4, "sup2", None, "engineering", "Exposed live parts at a walkway.")],
    ),
    HazardSeed(
        "NPW",
        "wrk2",
        "fall",
        "Ladder used on uneven slab",
        "Loading dock, bay 3",
        8,
        9,
        "action_required",
        "Extension ladder footed on a broken slab edge with one leg packed on timber offcuts.",
        "Stopped the task.",
        "",
        [R(3, 3, "sup2", None, "substitution", "Unstable ladder footing; moderate fall height.")],
        [
            A(
                "h10a",
                "Supply a podium step for dock bay work",
                "wrk2",
                "open",
                -5,
                "substitution",
                "medium",
                7,
            ),
            A(
                "h10b",
                "Repair the slab edge at bay 3",
                "sup2",
                "canceled",
                10,
                "engineering",
                "low",
                7,
                cancel="replaced:h10c",
                note="Slab repair is in the next contract package; replaced by temporary ramp.",
            ),
            A(
                "h10c",
                "Install temporary ramp over the broken slab edge",
                "sup2",
                "in_progress",
                7,
                "engineering",
                "medium",
                6,
            ),
        ],
    ),
    HazardSeed(
        "NPW",
        "wrk3",
        "struck_by",
        "Forklift reversing without a spotter in loading bay",
        "Loading bay",
        5,
        7,
        "action_required",
        "Forklift reversed across the pedestrian line during unloading. No spotter and the reverse alarm was quiet.",
        "Paused unloading until a spotter was assigned.",
        "Separate pedestrians and plant in the bay.",
        [
            R(
                4,
                4,
                "sup2",
                "hse1",
                "engineering",
                "Pedestrian and plant interaction during peak deliveries.",
            )
        ],
        [
            A(
                "h11a",
                "Paint pedestrian walkway and install barriers in loading bay",
                "hse2",
                "submitted",
                1,
                "engineering",
                "high",
                4,
                completed_by="hse2",
                note="Walkway painted and barriers installed along grid line A.",
            ),
            A(
                "h11b",
                "Repair reverse alarm on forklift FL-1",
                "wrk3",
                "open",
                5,
                "engineering",
                "urgent",
                4,
            ),
        ],
    ),
    HazardSeed(
        "NPW",
        "wrk2",
        "equipment",
        "Grinder guard removed",
        "Workshop bench",
        25,
        15,
        "closed",
        "Angle grinder in use with its guard removed to fit a larger disc.",
        "Grinder taken out of service.",
        "",
        [
            R(3, 4, "sup2", "hse1", "engineering", "Disc failure could cause serious injury."),
            R(
                1,
                4,
                "hse1",
                "hse1",
                "engineering",
                "Correct discs supplied and guard refitted.",
                "residual",
            ),
        ],
        [
            A(
                "h12a",
                "Refit guard and quarantine oversize discs",
                "wrk2",
                "verified",
                -20,
                "engineering",
                "high",
                24,
                completed_by="wrk2",
                verifier="hse1",
                note="Guard refitted; oversize discs removed from the store.",
            ),
            A(
                "h12b",
                "Toolbox talk on grinder disc selection",
                "sup2",
                "verified",
                -18,
                "administrative",
                "medium",
                24,
                completed_by="sup2",
                verifier="hse2",
                note="Talk delivered to 9 workers; attendance on file.",
            ),
        ],
    ),
    HazardSeed(
        "NPW",
        "sup2",
        "environmental",
        "Diesel drip tray overflowing",
        "Generator compound",
        4,
        16,
        "submitted",
        "Drip tray under the site generator is full after rain; sheen visible on the gravel.",
    ),
    HazardSeed(
        "NPW",
        "wrk3",
        "ergonomics",
        "Manual handling of heavy rebar bundles",
        "Rebar laydown",
        18,
        10,
        "monitored",
        "Rebar bundles being carried by two workers over 30 m from laydown to the pour area.",
        "",
        "Use the telehandler for bundles over 25 kg.",
        [R(2, 3, "sup2", None, "administrative", "Short-term task; lifting aid available.")],
        reason="Telehandler now used for most lifts; monitoring until the pour is complete.",
    ),
    HazardSeed(
        "NPW",
        "wrk2",
        "other",
        "Poor lighting in stairwell B",
        "Stairwell B",
        10,
        17,
        "ready_for_review",
        "Two temporary lights failed in stairwell B; stairs are dark after 4 pm.",
        "Reported to the electrician on shift.",
        "",
        [R(3, 2, "sup2", None, "engineering", "Trip risk on stairs in low light.")],
        [
            A(
                "h15a",
                "Replace temporary lighting in stairwell B",
                "wrk2",
                "verified",
                -6,
                "engineering",
                "medium",
                9,
                completed_by="wrk2",
                verifier="hse2",
                note="Lights replaced and tested; added to weekly check.",
            )
        ],
    ),
    HazardSeed(
        "NPW",
        "wrk2",
        "fall",
        "Guardrail gap at mezzanine edge",
        "Mezzanine, grid E",
        40,
        9,
        "closed",
        "A 1.5 m section of guardrail removed for a delivery and not reinstated.",
        "Taped off the area.",
        "",
        [
            R(4, 4, "sup2", "hse1", "engineering", "Fall from 4 m onto concrete."),
            R(
                1,
                4,
                "hse1",
                "hse1",
                "engineering",
                "Gate-style rail installed for deliveries.",
                "residual",
            ),
        ],
        [
            A(
                "h16a",
                "Install self-closing gate in mezzanine guardrail",
                "sup2",
                "verified",
                -33,
                "engineering",
                "urgent",
                39,
                completed_by="sup2",
                verifier="hse1",
                note="Gate installed and inspected.",
            )
        ],
    ),
    HazardSeed(
        "CJR",
        "wrk3",
        "struck_by",
        "Overhead demolition debris near walkway",
        "Ground floor, east corridor",
        2,
        13,
        "under_review",
        "Ceiling demolition above the corridor while it remained open to other trades.",
        "Asked the demolition crew to pause.",
        "",
        [R(3, 3, "sup2", None, "administrative", "Falling debris onto a corridor in use.")],
    ),
    HazardSeed(
        "CJR",
        "wrk3",
        "environmental",
        "Dust from cutting without extraction",
        "Level 1, former retail unit",
        7,
        11,
        "action_required",
        "Masonry cutting without water suppression or extraction; dust drifting into the occupied neighbouring unit.",
        "Stopped cutting.",
        "",
        [R(4, 3, "sup2", "hse1", "engineering", "Dust exposure for workers and neighbours.")],
        [
            A(
                "h18a",
                "Provide on-tool extraction for masonry saws",
                "sup2",
                "in_progress",
                -2,
                "engineering",
                "high",
                6,
            ),
            A(
                "h18b",
                "Hire a portable air scrubber",
                "sup2",
                "canceled",
                3,
                "engineering",
                "low",
                6,
                cancel="hse",
                note="On-tool extraction controls the source; scrubber not needed.",
            ),
        ],
    ),
    HazardSeed(
        "CJR",
        "sup2",
        "equipment",
        "Excavator operating near unmarked services",
        "Rear yard",
        14,
        8,
        "action_required",
        "Excavation started before underground services were located and marked.",
        "Work stopped and the area fenced.",
        "",
        [R(3, 5, "sup2", "hse1", "administrative", "Service strike could be fatal.")],
        [
            A(
                "h19a",
                "Locate and mark services before resuming excavation",
                "wrk3",
                "submitted",
                0,
                "administrative",
                "urgent",
                13,
                completed_by="wrk3",
                note="Locator report received; services marked with paint and pegs.",
            )
        ],
    ),
    HazardSeed(
        "CJR",
        "wrk3",
        "electrical",
        "Exposed wiring in existing ceiling void",
        "Level 1, ceiling void",
        21,
        10,
        "closed",
        "Old wiring found exposed when ceiling tiles were removed. Unknown whether it is live.",
        "Area barricaded.",
        "",
        [
            R(2, 5, "sup2", "hse1", "elimination", "Possibly live conductors within reach."),
            R(
                1,
                5,
                "hse1",
                "hse1",
                "elimination",
                "Circuits isolated and removed by electrician.",
                "residual",
            ),
        ],
        [
            A(
                "h20a",
                "Isolate and remove redundant circuits",
                "wrk3",
                "verified",
                -15,
                "elimination",
                "urgent",
                20,
                completed_by="wrk3",
                verifier="hse1",
                note="Electrician isolated and removed the redundant circuits.",
            )
        ],
    ),
    HazardSeed(
        "CJR",
        "wrk3",
        "other",
        "Side gate sign-in sheet missing",
        "Side gate",
        0,
        7,
        "submitted",
        "The sign-in sheet at the side gate is missing, so visitors entering there are not being recorded.",
    ),
    HazardSeed(
        "CJR",
        "wrk3",
        "fall",
        "Roof hatch left open",
        "Roof access hatch",
        11,
        14,
        "voided",
        "Roof hatch propped open with no guardrail around it.",
        "",
        "",
        reason="Duplicate report: the same hatch was already logged and fixed the same morning.",
    ),
    HazardSeed(
        "HLF",
        "hse1",
        "struck_by",
        "Glass panels stored unsecured",
        "Storage room 2",
        70,
        10,
        "closed",
        "Glass panels leaning against a wall without an A-frame or restraint.",
        "Panels laid flat.",
        "",
        [R(3, 4, "hse1", "hse1", "engineering", "Panels could topple onto workers.")],
        [
            A(
                "h23a",
                "Supply A-frame racks for glass storage",
                "sup1",
                "verified",
                -60,
                "engineering",
                "high",
                69,
                completed_by="sup1",
                verifier="hse1",
                note="A-frames delivered and panels restrained.",
            )
        ],
    ),
    HazardSeed(
        "RSO",
        "wrk1",
        "fall",
        "Loose handrail on temporary stair",
        "Temporary stair T1",
        0,
        8,
        "draft",
        "Handrail moves when leaned on.",
    ),
]

INCIDENTS: list[IncidentSeed] = [
    IncidentSeed(
        "RSO",
        "wrk1",
        "near_miss",
        "Hammer dropped from level 5 into exclusion zone",
        "Level 5 slab edge",
        4,
        10,
        "under_review",
        "A framing hammer slipped off the slab edge and landed inside the exclusion zone below. No one was in the zone.",
        "Stopped work at the edge and checked the exclusion zone barriers.",
        "Serious head injury if someone had been below.",
        "No tool lanyard; toe boards missing on that edge.",
        assessments=[
            R(
                3,
                4,
                "sup1",
                None,
                "engineering",
                "Dropped objects at height above a public-facing laneway.",
            )
        ],
    ),
    IncidentSeed(
        "RSO",
        "sup1",
        "near_miss",
        "Crane load swung close to workers in wind gust",
        "Tower crane, south lift zone",
        16,
        14,
        "closed",
        "A bundle of formwork swung toward the deck crew during a gust. Crew stepped back; no contact.",
        "Lift lowered and crane operations paused for wind.",
        "Crush or struck-by injury.",
        "Wind speed close to the lift limit; tag line not used.",
        "Lift plan did not require tag lines for formwork bundles. Wind monitoring relied on the operator's gauge only.",
        assessments=[R(2, 5, "sup1", "hse1", "administrative", "Low frequency, severe outcome.")],
        actions=[
            A(
                "i2a",
                "Add tag line and wind-check step to lift plan",
                "sup1",
                "verified",
                -9,
                "administrative",
                "high",
                15,
                completed_by="sup1",
                verifier="hse1",
                note="Lift plan revised and briefed to riggers.",
            )
        ],
    ),
    IncidentSeed(
        "RSO",
        "wrk1",
        "injury_illness",
        "Hand laceration while handling sheet metal (first aid only)",
        "Level 2, ductwork staging",
        9,
        11,
        "action_required",
        "Worker cut the back of a hand on a sheet metal edge while unloading duct sections. First aid given on site; returned to work.",
        "First aid applied; area cleared of loose sections.",
        "Deeper laceration requiring medical treatment.",
        "Cut-resistant gloves not available in the right size.",
        "Glove stock check found no size L cut-resistant gloves for two weeks.",
        assessments=[R(2, 2, "sup1", None, "ppe", "Minor injury, controls straightforward.")],
        actions=[
            A(
                "i3a",
                "Stock cut-resistant gloves in all sizes",
                "sup1",
                "in_progress",
                4,
                "ppe",
                "medium",
                8,
            )
        ],
    ),
    IncidentSeed(
        "NPW",
        "wrk2",
        "near_miss",
        "Pallet fell from racking during unloading",
        "Racking aisle 2",
        6,
        15,
        "investigation",
        "A pallet of fixings slid off the second rack level while a neighbouring pallet was being removed.",
        "Aisle closed and racking inspected.",
        "Crush injury to the picker.",
        "Pallet overhanging the beam.",
        "Initial review: pallet overhang of about 150 mm; beam locks present.",
        assessments=[R(3, 4, "sup2", "hse1", "engineering", "Falling loads in a busy aisle.")],
    ),
    IncidentSeed(
        "NPW",
        "wrk3",
        "property_damage",
        "Forklift struck door frame",
        "Roller door 2",
        13,
        9,
        "verification",
        "Forklift mast clipped the roller door frame while entering with a raised load.",
        "Door taken out of use and inspected.",
        "Door collapse onto the forklift.",
        "Load carried too high when entering.",
        "Operator raised forks early to clear a pallet; no height marker at the door.",
        assessments=[R(2, 3, "sup2", None, "engineering", "Property damage with possible injury.")],
        actions=[
            A(
                "i5a",
                "Fit height-warning marker at roller door 2",
                "sup2",
                "verified",
                -3,
                "engineering",
                "medium",
                12,
                completed_by="sup2",
                verifier="hse1",
                note="Hanging height bar installed.",
            )
        ],
    ),
    IncidentSeed(
        "NPW",
        "wrk2",
        "environmental",
        "Hydraulic oil spill contained on slab",
        "Yard, plant parking",
        22,
        13,
        "closed",
        "About 5 litres of hydraulic oil leaked from a burst hose on the telehandler. Contained on the slab with a spill kit.",
        "Spill kit used; absorbent bagged.",
        "Oil reaching the storm drain.",
        "Hose past its replacement interval.",
        "Hose replacement schedule had not been followed for the rental unit.",
        assessments=[R(3, 3, "sup2", "hse1", "engineering", "Environmental release risk.")],
        actions=[
            A(
                "i6a",
                "Add hose condition check to plant pre-start",
                "sup2",
                "verified",
                -15,
                "administrative",
                "medium",
                21,
                completed_by="sup2",
                verifier="hse2",
                note="Pre-start checklist updated with the rental company.",
            )
        ],
    ),
    IncidentSeed(
        "NPW",
        "wrk2",
        "near_miss",
        "Worker stepped near unprotected floor edge",
        "Mezzanine, grid F",
        2,
        9,
        "submitted",
        "Worker carrying conduit stepped within a metre of a temporarily removed guardrail section.",
        "Barrier tape installed.",
        "Fall of about 4 m.",
    ),
    IncidentSeed(
        "CJR",
        "wrk3",
        "near_miss",
        "Partition wall section shifted during demolition",
        "Ground floor, unit 3",
        3,
        14,
        "submitted",
        "A section of block partition moved about 50 mm when the adjoining wall was removed.",
        "Area evacuated and propped.",
        "Collapse onto the demolition crew.",
    ),
    IncidentSeed(
        "CJR",
        "wrk3",
        "injury_illness",
        "Back strain after lifting debris bags (no lost time)",
        "Rear yard skip",
        11,
        15,
        "action_required",
        "Worker reported back discomfort after lifting full debris bags into the skip. No lost time.",
        "Worker moved to lighter duties for the day.",
        "Longer-term strain injury.",
        "Bags over-filled; skip side too high.",
        "Bags were being filled to around 35 kg; skip side height about 1.5 m with no ramp.",
        assessments=[R(3, 2, "sup2", None, "engineering", "Repeated manual handling.")],
        actions=[
            A(
                "i9a",
                "Use a skip with a drop-down door and limit bag weight",
                "sup2",
                "open",
                6,
                "engineering",
                "medium",
                10,
            )
        ],
    ),
    IncidentSeed(
        "CJR",
        "wrk3",
        "property_damage",
        "Skid steer scraped temporary fence",
        "Front fence line",
        28,
        10,
        "closed",
        "Skid steer scraped a temporary fence panel while turning. Panel straightened and re-clamped.",
        "Panel re-clamped and checked.",
        "Fence panel falling into the footpath.",
        "Tight turning space.",
        "Single event in a tight area; the work there was finished the same day.",
        no_action="One-off contact while finishing work in that area; the area is no longer used for plant movement, so no further action is needed.",
        assessments=[
            R(
                1,
                2,
                "sup2",
                None,
                "administrative",
                "Low likelihood now that work in the area is complete.",
            )
        ],
    ),
    IncidentSeed(
        "CJR",
        "sup2",
        "environmental",
        "Dust plume crossed property line",
        "Level 1, east wall",
        8,
        12,
        "under_review",
        "Visible dust drifted over the neighbouring car park during masonry cutting.",
        "Cutting stopped; car park swept.",
        "Complaint from neighbours and exposure.",
    ),
    IncidentSeed(
        "RSO",
        "wrk1",
        "other",
        "Visitor entered site without induction",
        "Main gate",
        35,
        11,
        "closed",
        "A delivery driver walked onto the deck to find the supervisor without signing in or being inducted.",
        "Driver escorted back to the gate.",
        "Untrained person exposed to site hazards.",
        "Gate unattended during the lunch break.",
        "Gate coverage gap between 12:00 and 12:30.",
        assessments=[R(3, 2, "sup1", None, "administrative", "Access control gap.")],
        actions=[
            A(
                "i12a",
                "Roster gate cover over the lunch break",
                "sup1",
                "verified",
                -27,
                "administrative",
                "medium",
                34,
                completed_by="sup1",
                verifier="hse2",
                note="Lunch roster updated; gate bell installed.",
            )
        ],
    ),
]

INSPECTIONS: list[InspectionSeed] = [
    InspectionSeed(
        "RSO",
        "general",
        1,
        "sup1",
        "Levels 1–3",
        -28,
        "closed",
        [
            AnswerSeed(
                2,
                "fail",
                "Guardrail missing at the level 3 riser shaft.",
                action=A(
                    "n1a",
                    "Reinstate guardrail at level 3 riser",
                    "sup1",
                    "verified",
                    -24,
                    "engineering",
                    "high",
                    28,
                    completed_by="sup1",
                    verifier="hse1",
                    note="Guardrail reinstated and checked.",
                ),
            ),
            AnswerSeed(8, "na", "First aid kit is in the site office, outside the inspected area."),
        ],
    ),
    InspectionSeed(
        "NPW",
        "housekeeping",
        1,
        "sup2",
        "Loading bay",
        -10,
        "reviewed",
        [
            AnswerSeed(
                2,
                "fail",
                "Pallets of plasterboard stacked three high without restraint.",
                action=A(
                    "n2a",
                    "Restrain plasterboard stacks in loading bay",
                    "wrk2",
                    "in_progress",
                    -1,
                    "engineering",
                    "medium",
                    10,
                ),
            ),
            AnswerSeed(6, "na", "Inspection done in daylight with the roller doors open."),
        ],
    ),
    InspectionSeed(
        "CJR",
        "equipment",
        1,
        "sup2",
        "Excavator EX-2",
        -2,
        "submitted",
        [
            AnswerSeed(
                3,
                "fail",
                "Hydraulic weep at the boom cylinder seal.",
                action=A(
                    "n3a",
                    "Repair boom cylinder seal on EX-2",
                    "wrk3",
                    "open",
                    2,
                    "engineering",
                    "high",
                    2,
                ),
            ),
            AnswerSeed(4, "fail", "Reverse alarm is faint and hard to hear over the generator."),
            AnswerSeed(7, "na", "Extinguisher is kept in the plant compound, not on this unit."),
        ],
    ),
    InspectionSeed(
        "RSO",
        "general",
        2,
        "sup1",
        "Level 4",
        0,
        "in_progress",
        [
            AnswerSeed(1, "pass"),
            AnswerSeed(2, "pass"),
            AnswerSeed(3, "pass"),
            AnswerSeed(4, "fail", "Bay 4B scaffold tag expired yesterday."),
        ],
    ),
    InspectionSeed("NPW", "general", 2, "hse2", "Warehouse floor", 3, "scheduled", []),
    InspectionSeed(
        "CJR",
        "housekeeping",
        1,
        "hse1",
        "Ground floor",
        -18,
        "closed",
        [
            AnswerSeed(
                1,
                "fail",
                "Offcuts in the east corridor.",
                disposition="Cleared during the inspection and confirmed by the inspector; no further action needed.",
            ),
            AnswerSeed(
                3,
                "fail",
                "Skip overflowing onto the walkway.",
                action=A(
                    "n6a",
                    "Increase skip collection to twice weekly",
                    "sup2",
                    "verified",
                    -12,
                    "administrative",
                    "medium",
                    18,
                    completed_by="sup2",
                    verifier="hse1",
                    note="Collection schedule changed with the waste contractor.",
                ),
            ),
            AnswerSeed(6, "na", "Area is lit by daylight; no work after dark."),
        ],
    ),
    # ---- Guided walkthrough (separate from the records above).
    # A worked example: failed item -> action -> evidence -> returned -> corrected -> verified.
    InspectionSeed(
        "NPW",
        "general",
        2,
        "sup2",
        "Mezzanine (worked example)",
        -21,
        "closed",
        [
            AnswerSeed(
                6,
                "fail",
                "Temporary panel TP-3 door left open and the panel is not labelled.",
                action=A(
                    "w1a",
                    "Close and label temporary panel TP-3",
                    "wrk2",
                    "verified",
                    -14,
                    "engineering",
                    "high",
                    20,
                    verifier="hse1",
                    note="Door latch replaced, panel locked and labelled with circuit schedule "
                    "and contact. Photo taken after relabelling.",
                    evidence="Photo TP-3-after-relabel (fictional)",
                    rework=Rework(
                        first_note="Panel door closed.",
                        first_evidence="Photo TP-3-closed (fictional)",
                        rejected_by="hse2",
                        reason="The photo shows the door closed but the latch is broken and the "
                        "panel is still unlabelled. Fix the latch and add the label.",
                    ),
                ),
            ),
        ],
    ),
    # The starting record a visitor progresses through the guided path.
    InspectionSeed(
        "RSO",
        "general",
        2,
        "sup1",
        "Level 2 east (guided walkthrough)",
        -2,
        "reviewed",
        [
            AnswerSeed(
                3,
                "fail",
                "Floor opening cover near grid E4 is loose and not marked.",
                action=A(
                    "w2a",
                    "Secure and mark the floor opening cover at grid E4",
                    "wrk1",
                    "open",
                    3,
                    "engineering",
                    "high",
                    2,
                    note="Fix the cover to the deck and mark it 'Hole - do not remove'.",
                ),
            ),
        ],
    ),
]

# Fictional evidence metadata (no files are stored).
EVIDENCE: list[tuple[str, int | str, str, str, int, str]] = [
    (
        "hazard",
        1,
        "seed/hazards/haz-0002-scaffold-bay-4b.jpg",
        "image/jpeg",
        182344,
        "Photo: scaffold bay 4B without toe boards",
    ),
    (
        "hazard",
        10,
        "seed/hazards/haz-0011-loading-bay.jpg",
        "image/jpeg",
        204512,
        "Photo: forklift route crossing the pedestrian line",
    ),
    (
        "hazard",
        17,
        "seed/hazards/haz-0018-cutting-dust.jpg",
        "image/jpeg",
        166020,
        "Photo: dust from masonry cutting",
    ),
    (
        "incident",
        5,
        "seed/incidents/inc-0006-spill-kit.jpg",
        "image/jpeg",
        150877,
        "Photo: contained oil spill and spill kit",
    ),
    (
        "action",
        "h19a",
        "seed/actions/act-locator-report.pdf",
        "application/pdf",
        88211,
        "Service locator report (fictional)",
    ),
    (
        "action",
        "h12b",
        "seed/actions/act-toolbox-attendance.pdf",
        "application/pdf",
        40210,
        "Toolbox talk attendance sheet (fictional)",
    ),
]
