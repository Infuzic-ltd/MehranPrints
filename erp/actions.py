"""Staff quick actions shown as big tiles on the kiosk.

`stages` = the job stages in which this action makes sense; the kiosk only
offers jobs in those stages, so staff can never pick the wrong job.
The action key doubles as the access feature key (see access.py).
"""
QUICK_ACTIONS = [
    {"key": "new_order", "label": "New Order", "urdu": "نیا آرڈر", "icon": "new-order",
     "hint": "Artwork arrived from customer", "stages": [], "tone": "blue"},
    {"key": "design_done", "label": "Design Ready", "urdu": "ڈیزائن تیار", "icon": "design",
     "hint": "Separation / design finished", "stages": ["design"], "tone": "violet"},
    {"key": "screens_made", "label": "Screens Made", "urdu": "اسکرین تیار", "icon": "screens",
     "hint": "Screens exposed & on rack", "stages": ["screens"], "tone": "sky"},
    {"key": "fabric_in", "label": "Sample Fabric In", "urdu": "سیمپل کپڑا آگیا", "icon": "fabric",
     "hint": "Customer sent sampling fabric", "stages": ["wait_fabric"], "tone": "pink"},
    {"key": "sample_done", "label": "Sample Printed", "urdu": "سیمپل پرنٹ ہوگیا", "icon": "tshirt",
     "hint": "Printed on manual press", "stages": ["sampling"], "tone": "green"},
    {"key": "sample_dispatch", "label": "Send Samples", "urdu": "سیمپل بھیجیں", "icon": "sample-send",
     "hint": "Dispatch + print sample challan", "stages": ["sample_dispatch"], "tone": "amber"},
    {"key": "sample_result", "label": "Approval / Comments", "urdu": "منظوری / کمنٹس", "icon": "approved",
     "hint": "Customer approved or asked changes", "stages": ["wait_approval"], "tone": "green"},
    {"key": "stock_in", "label": "Bulk Stock In", "urdu": "بلک اسٹاک آگیا", "icon": "stock",
     "hint": "Production lot received", "stages": ["wait_bulk", "production"], "tone": "amber"},
    {"key": "production", "label": "Log Production", "urdu": "پروڈکشن درج کریں", "icon": "production",
     "hint": "Pieces printed on a machine", "stages": ["production"], "tone": "orange"},
    {"key": "qc", "label": "Quality Check", "urdu": "کوالٹی چیک", "icon": "qc",
     "hint": "Wash · Crack · Durability · Feel", "stages": ["qc", "production"], "tone": "sky"},
    {"key": "deliver", "label": "Deliver Bulk", "urdu": "بلک ڈلیوری", "icon": "delivery",
     "hint": "Dispatch + print delivery challan", "stages": ["ready", "qc", "production"], "tone": "blue"},
    {"key": "issue_material", "label": "Issue Colour / Material", "urdu": "رنگ / مال جاری کریں", "icon": "test-tube",
     "hint": "Colour, chemicals taken from store", "stages": ["design", "screens", "sampling", "wait_bulk", "production", "qc"],
     "tone": "violet"},
    {"key": "machine_status", "label": "Machine Status", "urdu": "مشین کی حالت", "icon": "machine",
     "hint": "Running · Setup · Idle · Repair", "stages": [], "tone": "slate"},
    {"key": "find", "label": "Find a Job", "urdu": "جاب تلاش کریں", "icon": "label",
     "hint": "Search by job no. or design", "stages": [], "tone": "violet"},
]
ACTIONS = {a["key"]: a for a in QUICK_ACTIONS}
