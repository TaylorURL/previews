"""One business's brand file, built from what was collected about it. The copy is the
business's own words; empty fields are left out, or the business is parked."""

import json
import os
import re
import urllib.parse

from ..websites import WebsiteService as collect
from ..images import ImageService as images

# Templates this file can fill. Any other is parked for a person or a session.
AUTOMATED = {"professional", "roofing", "hvac", "outdoor", "industrial", "health"}

# The brand file shape each template takes: outdoor and industrial use the hvac shape,
# health uses the professional one.
SHAPE = {"outdoor": "hvac", "industrial": "hvac", "health": "professional"}


def shape_of(template):
    return SHAPE.get(template, template)

# Trades a template draws beyond its own, each under a kind that sets its words, label
# and icons. The template comes from the prospect's industry.
KIND = {
    "insurance agency": "insurance",
    "accountant": "accounting",
    "title company": "title",
    "law firm": "legal",
    "dentist": "dental",
    "chiropractor": "chiropractic",
    "pool service": "pool",
    "landscaping": "landscaping",
    "painting contractor": "painting",
    "concrete contractor": "concrete",
    "pest control": "pest",
    "fencing contractor": "fencing",
    "tree service": "tree",
    "welding": "welding",
    "machine shop": "machining",
    "industrial contractor": "industrial",
    "marine services": "marine",
    "towing service": "towing",
    "storage": "storage",
}

# What the hvac template asks a visitor to do when the trade does not book visits: quoted
# work asks for a quote, storage for a reservation. Others book service.
ASK = {
    "landscaping": "quote",
    "painting": "quote",
    "concrete": "quote",
    "fencing": "quote",
    "tree": "quote",
    "welding": "quote",
    "machining": "quote",
    "industrial": "quote",
    "marine": "quote",
    "storage": "reserve",
}

# A business filed under storage that rents no units of its own - a mover with
# a warehouse - is asked for a quote rather than a reservation.
RENTS_UNITS = re.compile(r"\bunits?\b|climate|drive.?up|self.?storage|\brv\b|boat|vehicle|parking", re.I)


def ask_of(kind, services):
    ask = ASK.get(kind)
    if ask == "reserve" and not any(RENTS_UNITS.search(s["title"]) for s in services):
        return "quote"
    return ask

TRADE_LABEL = {
    "roofing": "Roofing",
    "hvac": "Heating and air",
    "insurance": "Insurance",
    "accounting": "Accounting and tax",
    "title": "Title and closing",
    "legal": "Legal services",
    "dental": "Dentistry",
    "chiropractic": "Chiropractic care",
    "pool": "Pool service",
    "landscaping": "Lawn and landscape",
    "painting": "Painting",
    "concrete": "Concrete work",
    "pest": "Pest control",
    "fencing": "Fencing",
    "tree": "Tree service",
    "welding": "Welding and fabrication",
    "machining": "Machining",
    "industrial": "Industrial services",
    "marine": "Marine services",
    "towing": "Towing",
    "storage": "Storage",
}

VOCAB = {
    "roofing": r"roof|shingle|metal|gutter|siding|storm|hail|leak|inspection|skylight|ventilat|flat|tile|commercial|residential|insurance claim|repair|replacement|coating|tpo",
    "hvac": r"air condition|\bac\b|a/c|heating|furnace|heat pump|duct|indoor air|air quality|thermostat|electrical|wiring|panel|generator|maintenance|installation|repair|refrigeration|commercial|residential|mini.?split|ventilation|cooling|plumbing",
    "insurance": r"insurance|auto|home|homeowner|life|business|commercial|flood|health|renters|umbrella|bond|workers|motorcycle|boat|landlord|liability|medicare|annuit",
    "accounting": r"tax|bookkeeping|payroll|audit|advisory|planning|accounting|irs|consult|quickbooks|cfo|estate|financial statement|business formation|compilation|review",
    # A bare "title" names every company in the trade, so only the services do.
    "title": r"title (?:insurance|search|polic|commitment|exam|transfer)|closing|escrow|refinanc|residential|commercial|1031|owner'?s polic|lender'?s polic|notary|curative",
    "legal": r"\blaw\b|legal|injury|accident|divorce|family|custody|child support|criminal|defense|\bdwi\b|\bdui\b|estate|probate|\bwills?\b|trusts?|immigration|bankruptcy|employment|litigation|wrongful|workers|contracts?|guardianship|adoption|mediation|appeals?|traffic|expunction|landlord|tenant|real estate|business",
    "dental": r"dent|teeth|tooth|cleaning|whitening|implant|crown|bridge|veneer|invisalign|aligner|braces|orthodont|root canal|extraction|filling|cosmetic|pediatric|emergency|periodont|\bgum|oral|sedation|exam|sealant|bonding|smile",
    "chiropractic": r"chiropract|adjust|spinal|spine|back pain|neck pain|sciatica|massage|decompression|rehab|physical therapy|therapy|injur|accident|headache|migraine|posture|sports|wellness|acupuncture|dry needling|alignment|whiplash|\bpain\b",
    "pool": r"pool|\bspa\b|hot tub|cleaning|maintenance|repair|resurfac|plaster|tile|pump|filter|heater|leak|equipment|opening|closing|chemical|acid wash|remodel|renovat|construction|automation|salt",
    "landscaping": r"landscap|lawn|mow|irrigation|sprinkler|\bsod\b|tree|shrub|hardscap|patio|retaining|drainage|mulch|garden|flower|outdoor lighting|trimming|pruning|maintenance|clean.?up|turf|xeriscap|pavers?|leaf|landscape design|installation",
    "painting": r"paint|interior|exterior|cabinet|stain|drywall|texture|wallpaper|pressure wash|power wash|epoxy|coating|commercial|residential|popcorn|trim",
    "concrete": r"concrete|driveway|patio|sidewalk|foundation|\bslab|stamped|decorative|flatwork|retaining|curb|parking|leveling|lifting|resurfac|epoxy|pavers?|demolition|excavat|\bsteps\b|commercial|residential",
    "pest": r"pest|termite|rodent|\bmice\b|\brats?\b|roach|\bants?\b|bed bug|mosquito|spider|flea|\bticks?\b|wildlife|\bbees?\b|wasp|scorpion|inspection|treatment|exterminat|fumigat|prevention|weed|commercial|residential",
    "fencing": r"fenc|\bgates?\b|cedar|vinyl|chain.?link|wrought iron|iron|aluminum|privacy|pipe|ranch|farm|staining|automatic|operator|access control|commercial|residential|repair",
    "tree": r"tree|trimming|pruning|removal|stump|grinding|land clearing|lot clearing|storm|emergency|arborist|cabling|bracing|brush|limb|crane|planting",
    "welding": r"weld|fabricat|steel|metal|aluminum|stainless|pipe|structural|mobile|portable|custom|\bgates?\b|railing|trailer|\btig\b|\bmig\b|plasma|cutting|ornamental|tanks?|repair",
    "machining": r"machin|\bcnc\b|turning|milling|lathe|grinding|fabricat|weld|manufactur|prototyp|production|precision|\bedm\b|boring|threading|assembly|reverse engineering|inspection|valves?|pumps?|shafts?|gears?|repair",
    "industrial": r"industrial|construction|maintenance|mechanical|electrical|instrument|piping|\bpipe|fabricat|weld|scaffold|insulation|coating|blasting|civil|excavat|demolition|turnaround|shutdown|millwright|rigging|crane|structural|steel|tanks?|valves?|environmental|hydro|vacuum|cleaning",
    "marine": r"marine|boat|yacht|vessel|outboard|inboard|engine|motor|detailing|storage|haul|launch|bottom paint|fiberglass|gelcoat|electrical|electronics|rigging|canvas|upholstery|\bdock|\blift|survey|winteriz|propeller|trailer|repair|maintenance",
    "towing": r"\btow|wrecker|roadside|jump start|lockout|tire change|fuel delivery|winch|recovery|flatbed|heavy duty|light duty|medium duty|accident|transport|motorcycle|impound|private property|junk car|car removal|equipment",
    "storage": r"storage|\bunits?\b|climate|drive.?up|\brv\b|boat|vehicle|parking|indoor|outdoor|covered|wine|records|moving|boxes|packing|truck rental|\blocks?\b",
}

ICONS = {
    "roofing": {},
    # The hvac template's keys, for the trades drawn on it. The last pattern of
    # each list is the one every other service takes.
    "pool": [("droplets", r"leak|water|chemi|acid"), ("filter", r"filter|pump"), ("thermometer", r"heat"),
             ("settings", r"equipment|automation"), ("waves", r".")],
    "landscaping": [("droplets", r"irrigat|sprinkler|drain"), ("lightbulb", r"light"),
                    ("home", r"patio|hardscap|paver|retaining"), ("leaf", r".")],
    "painting": [("building", r"commercial"), ("droplets", r"pressure|power wash"), ("shield", r"coating|epoxy|stain|seal"),
                 ("home", r".")],
    "concrete": [("building", r"commercial|parking|foundation|slab"), ("shield", r"seal|epoxy|coating|resurfac"),
                 ("home", r"driveway|patio|sidewalk|residential|steps"), ("settings", r".")],
    "pest": [("building", r"commercial"), ("leaf", r"lawn|weed|mosquito"), ("home", r"termite|inspection|residential"),
             ("shield", r".")],
    "fencing": [("building", r"commercial|industrial"), ("settings", r"gate|operator|automatic|access"),
                ("home", r"wood|cedar|privacy|vinyl|residential"), ("shield", r".")],
    "tree": [("zap", r"storm|emergency"), ("leaf", r".")],
    "welding": [("zap", r"plasma|cutting"), ("building", r"structural|steel"), ("car", r"trailer"),
                ("flame", r"weld|tig|mig"), ("settings", r".")],
    "machining": [("gauge", r"precision|inspection"), ("flame", r"weld|fabricat"), ("settings", r"cnc|machin|mill|turn|lathe"),
                  ("wrench", r".")],
    "industrial": [("flame", r"weld|fabricat"), ("zap", r"electric|instrument"), ("shield", r"safety|environment|coating|insulation"),
                   ("building", r"construction|civil|structural|steel"), ("chart", r"model|optimi|simulat|stud(y|ies)|analys"),
                   ("compass", r"design|drafting|\bfeed\b|engineer"), ("clipboard", r"project manag|planning|documentation|permit"),
                   ("settings", r".")],
    "marine": [("settings", r"engine|motor|outboard|inboard|propeller"), ("zap", r"electr"), ("car", r"trailer"), ("waves", r".")],
    "towing": [("battery", r"jump"), ("timer", r"roadside|emergency|24"), ("car", r".")],
    "storage": [("thermometer", r"climate"), ("car", r"\brv\b|boat|vehicle|parking"), ("shield", r"secur|lock"),
                ("building", r".")],
    # The professional template's keys, for the practices drawn on it.
    "legal": [("users", r"family|divorce|custody|adoption|child"), ("house", r"real estate|landlord|tenant|estate|probate|wills?|trust"),
              ("plane", r"aviation|plane|aircraft|helicopter"), ("anchor", r"maritime|offshore|jones act|boat|vessel"),
              ("truck", r"truck|18.?wheeler|commercial vehicle"), ("motorbike", r"motorcycle"), ("footprints", r"pedestrian"),
              ("hard-hat", r"workplace|construction|oilfield|industrial|workers"), ("briefcase", r"business|employment|contract"),
              ("heart", r"wrongful"), ("car", r"\bauto|accident|injury"), ("scale", r".")],
    "dental": [("users", r"family|pediatric|children|kids"), ("shield", r"emergency"), ("stethoscope", r"exam|periodont|gum|oral|sedation"),
               ("smile", r".")],
    "chiropractic": [("car", r"\bauto|accident|whiplash"), ("heart", r"wellness|massage"), ("stethoscope", r"therapy|rehab|acupuncture|needling"),
                     ("bone", r".")],
    "hvac": [("snowflake", r"cool|air cond|\bac\b|a/c"), ("flame", r"heat|furnace"), ("zap", r"electric|panel|wiring|generator"),
             ("wind", r"duct|air quality|ventilat|indoor"), ("wrench", r".")],
    "professional": [("car", r"\bauto|vehicle|\bcars?\b"),("house", r"home|homeowner|residential|renters|landlord"),
                     ("heart", r"life|health|medicare"), ("briefcase", r"business|commercial|liability|workers"),
                     ("calculator", r"tax|bookkeeping|payroll|accounting|audit"), ("file", r"title|closing|escrow")],
}

# The roofing template's menu columns. A service that names none goes under General.
# Multi-family buildings count as commercial, not houses.
ROOF_GROUPS = [("commercial", r"commercial|industrial|multi[- ]?family|apartment|condo"), ("storm", r"storm|hail|insurance|claim|emergency"),
               ("residential", r"residential|\bhomes?\b|\bhouses?\b")]

# The words each trade uses for itself. A paragraph that sells another trade and never
# names its own is leftover theme copy, not the business's.
TRADE_WORDS = {
    "roofing": r"\broof",
    "hvac": r"\bhvac\b|air condition|heating|furnace|cooling|mechanical|plumb|electric",
    "insurance": r"insur",
    "accounting": r"account|\btax|bookkeep|\bcpas?\b",
    "title": r"\btitle\b|escrow|closing",
    "legal": r"\blaw\b|lawyer|attorney|legal",
    "dental": r"\bdent",
    "chiropractic": r"chiropract",
    "pool": r"\bpools?\b|\bspas?\b|hot tub",
    "landscaping": r"landscap|\blawn|irrigat|\btrees?\b",
    "painting": r"\bpaint",
    "concrete": r"concrete",
    "pest": r"\bpest|extermin|termite",
    "fencing": r"\bfenc",
    "tree": r"\btrees?\b|arborist|landscap",
    "welding": r"\bweld|fabricat|machin",
    "machining": r"machin|\bcnc\b|weld|fabricat",
    "industrial": r"industrial|weld|fabricat|machin|electric|instrument|piping|mechanical",
    "marine": r"marine|\bboats?\b|yacht",
    "towing": r"\btow|wrecker",
    "storage": r"storage",
    "plumbing": r"plumb",
}
TRADE_SOLD = re.compile(rf"\b(?:{'|'.join(TRADE_WORDS.values())})\w*\s+(?:services?|professionals?|solutions?|compan(?:y|ies)|contractors?|experts?|specialists?)\b", re.I)


def other_trade(text, trade):
    """True when the words sell another trade's services and never name this one."""
    own = TRADE_WORDS.get(trade)
    return bool(own) and not re.search(own, text, re.I) and bool(TRADE_SOLD.search(text))


STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}

# Countries a page names among the places it serves, which are no town or port.
COUNTRY = re.compile(r"(?:the\s+)?(?:United States|USA|U\.S\.A?\.?|America|Americas|Canada|Mexico|Guatemala|Belize|Honduras|El Salvador|Nicaragua|Costa Rica|Panama|"
                     r"Cuba|Jamaica|Haiti|Dominican Republic|Puerto Rico|Bahamas|Trinidad(?: and Tobago)?|Barbados|Aruba|Curacao|Curaçao|Colombia|Venezuela|Ecuador|Peru|"
                     r"Bolivia|Chile|Argentina|Uruguay|Paraguay|Brazil|Guyana|Suriname|Caribbean|Latin America|Central America|South America|North America|"
                     r"Europe|Asia|Africa|Middle East|United Kingdom|UK|Norway|Netherlands|Germany|France|Spain|Italy|Greece|Nigeria|Angola|Saudi Arabia|"
                     r"United Arab Emirates|UAE|Qatar|Kuwait|China|Japan|Korea|South Korea|Singapore|India|Australia|Worldwide|International)", re.I)
# Nor are the regions it names ("Gulf Coast", "Upper Gulf Coast", "Greater
# Houston", "Southeast Texas", "the Houston area"), nor a state on its own.
REGION = re.compile(r"(?:the\s+)?(?:(?:[\w.'’-]+\s+){0,3}(?:Coast|Coastal Bend|Coastline|Region|Area|Metroplex|Metro|Hill Country|Panhandle|Piney Woods)|"
                    r"Greater\s+[\w .'’-]+|(?:Upper|Lower|North|South|East|West|Northeast|Northwest|Southeast|Southwest|Central)(?:ern)?\s+(?:" + "|".join(STATES.values()) + r")|"
                    + "|".join(STATES.values()) + r")", re.I)


def placed_elsewhere(text, town=None, state=None, towns=()):
    """True when the words place the business in another state and never in its own town or
    state: copy written for another place, or a theme's demo text."""
    if not state or state not in STATES:
        return False
    # A town near them, even one named for another state ("Missouri City"), sets them here.
    if any(re.search(rf"\b{re.escape(t)}\b", text) for t in [town, *towns] if t):
        return False
    if re.search(rf"\b{re.escape(STATES[state])}\b|,\s*{state}\b", text):
        return False
    # Washington is as often a street's name as a state's.
    others = [n for c, n in STATES.items() if c not in (state, "WA")]
    codes = [c for c in STATES if c != state]
    return bool(re.search(rf"\b(?:{'|'.join(others)})\b|,\s*(?:{'|'.join(codes)})\b", text))


# Spam on a hacked page sells medicine. Only health and insurance trades have reason to
# mention it.
MEDICINE = re.compile(r"\b(?:medications?|medicines?|prescriptions?|pharmac(?:y|ies|ists?)|pills?|dosages?|hypertension|blood pressure|viagra|cialis|levitra|tramadol|xanax|clonidine)\b", re.I)
HEALTH_KINDS = {"dental", "chiropractic", "insurance"}


def sells_medicine(text, trade):
    """True when the words speak of medicine for a trade that has nothing to do with it."""
    return trade not in HEALTH_KINDS and bool(MEDICINE.search(text))


# A year can follow its word with "in" ("Established in 2014").
SINCE = re.compile(r"\b(?:since|established|founded|est\.?|serving [^.]{0,40} since)\s+(?:in\s+)?((?:19|20)\d\d)\b", re.I)
# How long they say they have been at it ("over 16 years of experience").
YEARS = re.compile(r"\b(\d{1,3})\+?\s+years?\s+(?:of\s+)?(?:experience|in business|serving|in the (?:industry|business))", re.I)
LICENSE = re.compile(r"\b((?:TDLR|TACLA|TECL|TDI|NPN|License|Lic\.)\s*(?:No\.?|#|Number)\s*:?\s*[A-Z]{0,6}-?\d[\w-]{3,})", re.I)
NOT_A_SERVICE = re.compile(r"\b(guide|tips?|season|vs\.?|versus|how|why|patient education|what|when|where|your|schedule|consult|consultation|request|quotes?|checklist|estimator|calculator|quiz(?:zes)?|types of|signs (?:of|that|you)|causes? of|(?:needed|required) for|(?:benefits?|advantages|importance) of|our|blog|news|faqs?|frequently asked|questions?|costs?|prices?|pricing|understanding|near me|reviews?|testimonials?|careers?|financing|coupons?|specials?|offer|% off|\$|free|contact|call|about|portal|login|pay|apply|learn|read|welcome|meet|experts?|areas?|locations?|view|more|projects?|types?|gallery|portfolio|resources?|(?<!chain[- ])links?|trusted|best|top|leading|most|#1|number one|award|privacy|terms|glossary|forms|payments?|order|explore|steps|chart|options|by the numbers|excellence|one-stop|you can|solutions?|division|team|crews?|staff|professionals?|pros|painters?|technicians?|office|branch|powered|serving|products|vice president|vp|agents?|assistants?|hygienists?|dentists?|orthodontists?|periodontists?|endodontists?|prosthodontists?|surgeons?|physicians?|providers?|receptionists?|coordinators?|managers?|industry|page|apps?|directory|companies|contractors?|finance a|overview|info|dangers?)\b", re.I)
# A heading aimed at the reader (a question form, a library, deadlines, a warning) is a
# page of the site, not a service.
FOR_THE_READER = re.compile(r"^(?:ask|already on|new to|don['’]t|do not)\b|\blibrary\b|\benrol(?:l)?ment periods?\b", re.I)
# A heading that is only an agency or title ("IRS"), names the kind of firm, or heads the
# list of industries served is not a service.
WHO_NOT_WHAT = re.compile(r"^(?:IRS|CPAs?|CFO|LLC)$|\b(?:firm|agency)$|^(?:industries|markets|sectors|clients|customers)\s+(?:we\s+)?serve[ds]?$", re.I)
# Names that keep their capitals inside a sentence ("Medicare supplements").
PROPER = ("Medicare Advantage", "Medicare", "Medicaid")
ACRONYMS = {"IRS", "CFO", "CPA", "CPAS", "HVAC", "AC", "A/C", "TPO", "LLC", "QB", "EPDM", "UV", "HOA", "1031", "S-CORP",
            "NDE", "NDT", "CNC", "OEM", "ASME", "AWS", "MIG", "TIG", "CWI", "PLC", "QA", "QC"}
# A business's own name, or anything carrying a corporate suffix, is never
# one of its services.
CORPORATE = re.compile(r"\b(llc|l\.l\.c|inc|incorporated|corp|corporation|ltd|pllc|co|company)\b", re.I)
# Numbered steps, emoji, trademark signs, town pages, one-word product names and people's
# names with initials are headings, not services.
NOT_A_SERVICE_SHAPE = re.compile(r"^\d+\.\s|[^\w\s&'\u2019,./()\-\u2013+]|,\s*[A-Za-z]{2}$|\b(?i:tx|texas)$|\bin [A-Z][a-z]|^[A-Z][a-z]+[A-Z]\w*$|^[A-Z][a-z]+ [A-Z]\. [A-Z][a-z]+(?:,|$)")
# The state's cities outside the area the builder draws its towns from.
CITIES = ["Austin", "Dallas", "San Antonio", "Fort Worth", "El Paso", "Corpus Christi", "Arlington", "Plano", "Lubbock",
          "Laredo", "Irving", "Frisco", "McKinney", "Amarillo", "Brownsville", "McAllen", "Killeen", "Waco", "College Station"]
NAME_FILLER = {"the", "llc", "inc", "co", "company", "corp", "ltd", "pllc", "agency", "group"}


def bare_name(text):
    words = re.sub(r"[^a-z0-9 ]", " ", (text or "").lower()).split()
    return " ".join(w for w in words if w not in NAME_FILLER)


def names_the_business(title, own):
    """True when a heading is or contains the business's own name. For a two-part name (an
    insurer and its agent), the later part counts too if it names a person or firm."""
    if CORPORATE.search(title):
        return True
    for i, part in enumerate(re.split(r"\s+[-–—|]\s+", own or "")):
        words = bare_name(part).split()
        if not words:
            continue
        lead = " ".join(words[:2])
        if i and (len(words) < 2 or re.search("|".join(TRADE_WORDS.values()), lead, re.I)):
            continue
        if f" {lead} " in f" {bare_name(title)} " and (len(words) > 1 or len(lead) >= 4):
            return True
    return False


# An address at one of these is a person's own, not another business's.
FREE_MAIL = re.compile(r"@(gmail|yahoo|hotmail|outlook|live|msn|aol|icloud|me|att|sbcglobal|comcast|bellsouth|ymail|protonmail)\.", re.I)
MAILTO = re.compile(r"^mailto:([^?\s]+@[^?\s]+)", re.I)
# Addresses for investors, the press, jobs or the website are not for customers, however
# prefixed. legal@ is kept: a law firm's clients write to it.
NOT_FOR_CUSTOMERS = re.compile(r"^(ir|investors?|investor[._-]?relations|shareholders?|media|press|pr|careers?|jobs|recruiting|hr|privacy|compliance|ethics|webmaster|no-?reply|do-?not-?reply"
                               r"|[^@]*(human[._-]?resources|recruit(ing|ment|er)?|careers|hiring|payroll)[^@]*)@", re.I)
# A site theme's stand-in address, left in with their domain after it
# ('yourdesign@', 'yourname@', 'name@', 'john.doe@'), is no one's mailbox.
STAND_IN_MAIL = re.compile(r"^(your[._-]?(name|e?mail|design|company|business|site|website|domain)?|you|name|email|e-?mail[._-]?address|user(name)?|someone|test|john[._-]?doe|jane[._-]?doe)@", re.I)
# A testimonial signed with a theme's stand-in rather than a person ('Happy
# Customer', 'Satisfied Client', 'Anonymous') carries no author's name.
STAND_IN_AUTHOR = re.compile(r"^(an?\s+)?((happy|satisfied|valued|loyal|verified|repeat|real|actual|thankful|grateful|pleased)\s+)?"
                             r"(customer|client|homeowner|owner|buyer|patient|user|reviewer|guest)s?$|^(anonymous|anon|name|your name|john doe|jane doe)$", re.I)


# A line a business keeps for job seekers, its staff or a fax machine is not the
# one a customer calls ("Hiring Office: 281-837-3644").
NOT_A_CUSTOMER_LINE = re.compile(r"hir(e|ing)|careers?|\bjobs?\b|employ|recruit|applicants?|applications?|human resources|\bhr\b|fax", re.I)


def email_of(stored, pages, business):
    """The contact email: the listing's if it is on the site's domain or a free mail service,
    else the first on the site's domain. Never another firm's or a press or jobs address."""
    host = collect.site_host(pages[0].url)
    listed = [m.group(1).lower() for page in pages for href, _ in page.links if (m := MAILTO.match(href.strip()))]
    if isinstance(business.get("email"), str):
        listed.append(business["email"].lower().removeprefix("mailto:"))
    listed = [e for e in listed if not NOT_FOR_CUSTOMERS.match(e) and not STAND_IN_MAIL.match(e)]
    own = lambda e: e.rsplit("@", 1)[-1] == host
    # A listing that stores the link ("mailto:info@...") stores the address in it.
    stored = plain(stored).lower().removeprefix("mailto:")
    if NOT_FOR_CUSTOMERS.match(stored) or STAND_IN_MAIL.match(stored):
        stored = ""
    if stored and (own(stored) or FREE_MAIL.search(stored) or stored in listed):
        return stored
    return next((e for e in listed if own(e)), None)


GENERIC_NAV = re.compile(r"^(home|about( us)?|contact( us)?|services|our services|blog|faq|reviews|gallery|careers|menu|get a quote|request a quote|free estimate|call now|learn more|read more|more|portal|login|pay online|resources|team|our team|testimonials)$", re.I)

FONTS = [
    "Montserrat", "Open Sans", "Roboto", "Lato", "Poppins", "Raleway", "Oswald", "Source Sans 3", "Nunito", "Nunito Sans",
    "Merriweather", "Playfair Display", "PT Sans", "Work Sans", "Rubik", "Inter", "Barlow", "Barlow Condensed", "Libre Baskerville",
    "Lora", "Mulish", "Quicksand", "Josefin Sans", "Archivo", "Bebas Neue", "Anton", "DM Sans", "Manrope", "Karla", "Cabin",
    "Fira Sans", "Heebo", "IBM Plex Sans", "Noto Sans", "Hind", "Titillium Web", "Exo 2", "Kanit", "Teko", "Source Serif 4",
    "Cormorant Garamond", "EB Garamond", "Crimson Text", "Arimo", "Outfit", "Plus Jakarta Sans", "Red Hat Display", "Urbanist",
]


# A control character in page text has no glyph and draws as a box; it becomes a space,
# and a zero-width or byte-order mark becomes nothing.
UNDRAWN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
ZERO_WIDTH = re.compile(r"[​⁠﻿]")
# A space their markup leaves after an apostrophe ("Immaculate’ s Waterpark
# Maintenance Division") parts a possessive from its s; it is no word.
APOSTROPHE_S = re.compile(r"(?<=\w['’])\s+(?=s\b)")
# A list item's bullet set in its text ("◦ Audits of entities...") is their
# page's markup, not their words.
BULLET = re.compile(r"^[•◦▪▫‣⁃●○■□]\s*")
# An emoji in a quote has no glyph in the site's fonts and draws as a box, so it is
# removed along with its joiners and selectors.
EMOJI = re.compile("[\U0001F000-\U0001FAFF⌀-⏿☀-➿⬀-⯿‍︎️⃣]")


def plain(text):
    return APOSTROPHE_S.sub("", BULLET.sub("", " ".join(UNDRAWN.sub(" ", ZERO_WIDTH.sub("", str(text or ""))).split())))


def unemoji(text):
    """A quote without its emoji, its words and stops kept as they were."""
    return re.sub(r"\s+([,.;:!?])", r"\1", " ".join(EMOJI.sub(" ", str(text or "")).split()))


def us_phone(text):
    """A US number written the way the Google listing writes it, "(832) 339-5799". Numbers
    stored as "+18323395799" are converted; any other form is left alone."""
    number = plain(text)
    bare = re.fullmatch(r"\+?1?(\d{10})", re.sub(r"[\s.-]", "", number))
    if not bare:
        return number
    d = bare.group(1)
    return f"({d[:3]}) {d[3:6]}-{d[6:]}"


def sentences(text):
    out = []
    for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", plain(text)):
        s = s.strip()
        if not s:
            continue
        # A stop after a shortening ("Dr. Revel, and Dr. Lowery") or an
        # initial ("G.B. Industry") ends no sentence.
        if out and (last := re.search(r"\b([A-Za-z]+)\.$", out[-1])) and (last.group(1).lower() in SHORTENED or len(last.group(1)) == 1):
            out[-1] += " " + s
        else:
            out.append(s)
    return out


# A sentence that opens on a word like "as" or "because" and never reaches a comma is a
# leading clause whose point is in the next sentence.
FRAGMENT = re.compile(r"(?:as|because|although|though|whereas|while|unless|whether)\b[^,;:–—]*$", re.I)

# A clause that opens on one of these leads into a sentence rather than being one.
LEADING = re.compile(r"(?:at|in|on|for|with|from|by|through|throughout|since|after|before|during|when|whenever|if|once|as|because|although|though|whereas|while|unless|whether|to|whatever)\b", re.I)

# A sentence that announces a list ("three major aspects") has its point in the
# sentences after it.
ANNOUNCES = re.compile(r"\b(?:two|three|four|five|six|seven|several|a few|the following)\s+(?:\w+\s+)?(?:aspects|things|reasons|ways|steps|principles|values|pillars|parts|goals|points|qualities)[.:]?$", re.I)

# A sentence that sets up a case ("Suppose you have a cracked tooth.") has its
# point in the sentence after it.
SUPPOSES = re.compile(r"(?:suppose|supposing|imagine|picture this|let's say|let us say)\b", re.I)

# A paragraph that runs its block's headline into its first sentence without a stop has
# the headline cut where a capitalised run meets a lowercase word.
RUN_IN = re.compile(r"^(?:(?:[A-Z][\w'’-]*,?|a|an|the|and|or|of|on|in|for|to|with|at|by|&)\s+){3,}[A-Z][\w'’-]*\s+(?=(?:Your|Our|We|You|At|When|If|This|It|Whether|With)\s+[a-z])")

# Misspellings their page makes of a common word, put right.
MISSPELT = {r"\bverity of\b": "variety of", r"\bVerity of\b": "Variety of", r"\blazer\b": "laser", r"\bLazer\b": "Laser", r"\bvist\b": "visit", r"\bVist\b": "Visit",
            r"\b(began|begun|started|start|launched) (their|his|her|our|my) carriers\b": r"\1 \2 careers",
            r"\bamble (savings|time|room|space|parking)\b": r"ample \1", r"\bfinancially responsibility\b": "financially responsibly",
            r"\bbuisness": "business", r"\bBuisness": "Business",
            r"\b([Ss])oluiton": r"\1olution", r"\b([Cc])onstructio\b": r"\1onstruction",
            r"\b([Cc])ommerical": r"\1ommercial",
            # A verb set where its noun goes, and a promise said as a permission
            # ("a quick respond to your inquiries is granted").
            r"\b(quick|fast|prompt|rapid|timely) respond\b": r"\1 response",
            r"\b(respon(?:se|d)s? to [\w\s]{1,40}?) (is|are) granted\b": r"\1 \2 guaranteed",
            # A shortening of speech ("workman's comp") reads as a word cut off.
            r"\bwork(?:man|men|er|ers)['’]?s?['’]? comp\b(?!\w)": "workers’ compensation",
            # A verb their page dropped ("If you a special project that requires...").
            r"\b([Ii]f|[Ww]hen) you (an?) ": r"\1 you have \2 ",
            # A comma their page left between a describing word and the noun it
            # describes ("a methodical, approach to each project").
            r"\b([Aa]n?|[Tt]he|[Oo]ur) (\w+(?:al|ful|ous|ive|ic|ed|ough)), (approach|process|method|way|plan|system|finish|job|look|result)\b": r"\1 \2 \3"}

# Three or more words in capitals that the sentence goes on from in lowercase.
SHOUTED = re.compile(r"\b[A-Z]{2,}(?:\s+[A-Z]{2,}){2,}\b(?=\s+[a-z])")


SHORTENED = {"etc", "vs", "approx", "incl", "est", "ft", "sq", "no", "st", "dr", "mr", "mrs", "ms", "jr", "sr", "inc", "co", "ltd", "llc", "ave", "rd", "blvd", "hwy", "ste"}


def trim(text, limit):
    """The text cut at a sentence end, never mid-sentence. Spacing around commas and stops is
    fixed, and a last sentence left unfinished or leading nowhere is dropped."""
    text = re.sub(r"\s+([,.;:!?])", r"\1", plain(text))
    # A web address ("pools.com") and a figure ("1,200") keep theirs: a stop
    # opens up only before a capital, and either only after a word.
    text = re.sub(r"(?<=[a-z]{2})(,|:|[.!?](?=[A-Z][a-z]))(?=[A-Za-z])", r"\1 ", text)
    # A year their page set apart runs into the next word ("in 2019and is").
    text = re.sub(r"\b((?:19|20)\d\d)(?=[a-z]{2,})", r"\1 ", text)
    # A name their page sets as a label before its own verb ("Dingwall
    # Painting: is a full-service...") is the sentence's subject, not a heading.
    text = re.sub(r"(?<=\w): (?=(?:is|are|was|were|has|have)\b)", " ", text)
    # A sentence their page opens in lowercase ("for over 30 years. call
    # Rainforest Dental") takes its capital, unless the stop ends a shortening.
    text = re.sub(r"\b([A-Za-z]{2,})([.!?] )([a-z])",
                  lambda m: m.group(0) if m.group(1).lower() in SHORTENED else m.group(1) + m.group(2) + m.group(3).upper(), text)
    # Two sentences run together without a stop get one where a lowercase word meets a
    # capitalised contraction like "It's".
    text = re.sub(r"\b([a-z]{2,})(?= (?:It|We|They|You|He|She|There)['’](?:s|re|ve|ll|d)\b)", r"\1.", text)
    for wrong, right in MISSPELT.items():
        text = re.sub(wrong, right, text)
    # Three or more words in capitals before the sentence goes on in lowercase are put in
    # sentence case; initialisms keep their capitals.
    def hush(m):
        said = " ".join(w if w in ACRONYMS else w.lower() for w in m.group(0).split())
        opens = not m.start() or re.search(r"[.!?]\s$", text[:m.start()])
        return said[:1].upper() + said[1:] if opens else said
    text = SHOUTED.sub(hush, text)
    # A word after a helping verb opens no name ("will Optimize the space").
    text = re.sub(r"\b(will|can|could|would|should|may|might|must) ([A-Z])([a-z]+)\b", lambda m: f"{m.group(1)} {m.group(2).lower()}{m.group(3)}", text)
    # A sentence that runs on after a comma with a capital "If" or "When" gets a stop,
    # unless the clause before only leads into it.
    text = re.sub(r"(^|(?<=[.!?] ))([^.!?]*?[a-z]), (If|When) (?=you\b|your\b)",
                  lambda m: m.group(0) if LEADING.match(m.group(2)) else f"{m.group(1)}{m.group(2)}. {m.group(3)} ", text)
    # A name that ends in a plural ("Aloha Swimming Pools's expert services")
    # takes the apostrophe alone; one that ends in a double s ("Bass's") keeps it.
    text = re.sub(r"\b([A-Z][a-z]*[^\Ws]s)(['’])s\b", r"\1\2", text)
    out = []
    for sentence in sentences(text):
        if len(" ".join(out + [sentence])) > limit:
            break
        out.append(sentence)
    while out and (re.search(r"[,;:–—-]$", out[-1]) or (len(out) > 1 and (FRAGMENT.match(out[-1]) or ANNOUNCES.search(out[-1]) or SUPPOSES.match(out[-1])))):
        out.pop()
    return " ".join(out)


def gist(text, limit):
    """trim() for a card's line. When the first sentence is too long, its opening clause is used
    if it stands alone; a cut inside a list or pair runs on to the next stop."""
    cut = trim(text, limit)
    if cut or not sentences(text):
        return cut
    parts = re.split(r"([,;:–—]\s)", sentences(text)[0])
    # A town's state ("The staff in Mont Belvieu, TX, always has time") is
    # part of the town's name; the commas either side of it part no clause.
    for i in range(len(parts) - 1, 1, -2):
        if parts[i - 1].startswith(",") and parts[i].rstrip(".!? ") in set(STATES) | set(STATES.values()):
            end = i + 3 if i + 1 < len(parts) and parts[i + 1].startswith(",") else i + 1
            parts[i - 2:end] = ["".join(parts[i - 2:end])]
    if LEADING.match(parts[0]):
        return ""
    listed = False
    for i in range(0, len(parts), 2):
        head = "".join(parts[:i + 1]).rstrip(".!? ")
        rest = "".join(parts[i + 2:])
        listed = bool(re.match(r"(?:[\w'’-]+,?\s+){1,3}(?:and|or)\s", rest) or (listed and re.match(r"(?:and|or)\s", rest))
                      or re.match(r"(?:and|or)\s(?!(?:we|you|they|it|he|she|our|their|then|so)\b)", rest, re.I))
        if not listed:
            break
    # A clause with "not only" has its point in the half after "but".
    if re.search(r"\bnot only\b", head, re.I) and not re.search(r"\bbut\b", head, re.I):
        return ""
    return head + "." if len(head.split()) >= 4 and len(head) < limit else ""


# A sentence that opens on an answer ("If so, ...", "If not, ...", "Yes, ...")
# reads only after the question before it.
ANSWERS = re.compile(r"(?:if (?:so|not|yes|you do|that's the case)\b|(?:yes|no)[,.!])", re.I)


def card_line(text, limit):
    """gist() for a service card, after the description's opening hook. A short first sentence
    with no comma is skipped, unless the next one answers it."""
    said = sentences(text)
    while len(said) > 1 and len(said[0].split()) <= 9 and not re.search(r"[,;:–—]", said[0]) and not ANSWERS.match(said[1]):
        said = said[1:]
    rest = " ".join(said)
    return trim(rest, limit) or gist(rest, limit)


def slugify(text):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", text.lower())).strip("-")[:40]


def title_case(text):
    small = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "with"}
    out = []
    shouted = plain(text).isupper()
    for i, w in enumerate(plain(text).split(" ")):
        if w.upper() in ACRONYMS:
            out.append("CPAs" if w.upper() == "CPAS" else w.upper())
            continue
        # A form's code ("SR-22", "W-2", "1099-NEC") keeps its capitals; only
        # a word set in capitals for the heading ("ROOF REPAIR") is put right.
        if w.isupper() and re.search(r"\d", w):
            out.append(w)
            continue
        # So does a name's initials in brackets ("Client Accounting Services (CAS)").
        if re.fullmatch(r"\([A-Z]{2,6}\)", w):
            out.append(w)
            continue
        # So does a short acronym in a heading not set wholly in capitals
        # ("WDI Inspection Reports", "IPM Programs"): their page wrote it so.
        if not shouted and re.fullmatch(r"[A-Z]{2,3}", w):
            out.append(w)
            continue
        if w.isupper():
            w = w.lower()
        # A capital held one letter too long ("INterior") is put right.
        if re.fullmatch(r"[A-Z]{2}[a-z]{2,}", w):
            w = w[0] + w[1:].lower()
        out.append(w.lower() if i and w.lower() in small else w[:1].upper() + w[1:])
    # A heading their page misspells ("Commerical Plumbing") is put right as
    # trim puts a description right, so no service is named with the slip.
    said = " ".join(out)
    for wrong, right in MISSPELT.items():
        said = re.sub(wrong, right, said)
    return said


def short_name(name):
    # "& Co." is part of the name ("JAG CPA & Co."), not a suffix after it.
    cut = re.sub(r",?\s+\b(LLC|L\.L\.C\.|Inc\.?|(?<!&\s)(?<!\band\s)Co\.?|Corp\.?|PLLC|PC|P\.C\.|LP|Ltd\.?)$", "", plain(name), flags=re.I)
    cut = re.sub(r"\s+-\s+.*$", "", cut)
    return cut.strip() or plain(name)


def address_parts(prospect):
    """Street, town, state and zip from the address stored off the Google
    listing: "2323 S Voss Rd Ste 510, Houston, TX 77057, USA"."""
    parts = [p.strip() for p in plain(prospect.get("address")).split(",") if p.strip()]
    if parts and parts[-1].upper() in ("USA", "US", "UNITED STATES"):
        parts = parts[:-1]
    state, zip_ = "TX", None
    at = next((i for i, p in enumerate(parts) if re.fullmatch(r"[A-Z]{2}(\s+\d{5}(-\d{4})?)?", p)), None)
    if at is None or at < 2:
        return None, prospect.get("town"), state, None
    m = re.fullmatch(r"([A-Z]{2})(?:\s+(\d{5}))?(?:-\d{4})?", parts[at])
    state, zip_ = m.group(1), m.group(2)
    town = parts[at - 1]
    street = ", ".join(parts[:at - 1])
    return street, town or prospect.get("town"), state, zip_


# With fewer reviews than this the rating means little, so it is not shown. It only
# affects what is shown; a business with no reviews still gets a preview.
RATING_SHOWN_FROM = 5


def listing_rating(prospect):
    """The rating and review count stored off the Google listing, or nothing
    when there is none or too few to show."""
    try:
        rating = round(float(prospect.get("rating")), 1)
        count = int(prospect.get("rating_count"))
    except (TypeError, ValueError):
        return None, None
    if rating <= 0 or count < RATING_SHOWN_FROM:
        return None, None
    return (int(rating) if rating == int(rating) else rating), count


DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DAY_CODES = {"mo": 0, "tu": 1, "we": 2, "th": 3, "fr": 4, "sa": 5, "su": 6, "monday": 0, "tuesday": 1, "wednesday": 2,
             "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
WHOLE_DAY = {"12 AM – 11:59 PM", "12 AM – 12 AM"}


def _clock(text):
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", text.strip())
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if h > 24 or mi > 59:
        return None
    suffix = "AM" if h < 12 or h == 24 else "PM"
    h12 = h % 12 or 12
    return f"{h12}:{mi:02d} {suffix}" if mi else f"{h12} {suffix}"


def hours_of(business):
    """Opening hours from the business's schema.org data, or nothing. Hours written in prose
    are not guessed at."""
    week = {}
    for spec in business.get("openingHoursSpecification") or []:
        if not isinstance(spec, dict):
            continue
        days = spec.get("dayOfWeek")
        days = days if isinstance(days, list) else [days]
        opens, closes = _clock(str(spec.get("opens", ""))), _clock(str(spec.get("closes", "")))
        if not (opens and closes):
            return []
        for d in days:
            key = str(d or "").rsplit("/", 1)[-1].lower()
            if key not in DAY_CODES:
                return []
            week[DAY_CODES[key]] = f"{opens} – {closes}"
    raw = business.get("openingHours")
    for line in ([raw] if isinstance(raw, str) else raw or []):
        m = re.fullmatch(r"\s*([A-Za-z]{2})(?:\s*-\s*([A-Za-z]{2}))?\s+(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})\s*", str(line))
        if not m or m.group(1).lower() not in DAY_CODES:
            return []
        first = DAY_CODES[m.group(1).lower()]
        last = DAY_CODES.get((m.group(2) or m.group(1)).lower(), first)
        opens, closes = _clock(m.group(3)), _clock(m.group(4))
        if not (opens and closes) or last < first:
            return []
        for d in range(first, last + 1):
            week[d] = f"{opens} – {closes}"
    # Midnight to midnight on every day is a site builder's default, not hours
    # anyone keeps ("12 AM – 11:59 PM").
    if not week or all(t in WHOLE_DAY for t in week.values()):
        return []
    # Opening and closing at the same moment is schema.org's way of saying a
    # day is closed ("12 AM – 12 AM"), and the templates say "Closed".
    for d, t in week.items():
        opens, _, closes = t.partition(" – ")
        if opens == closes:
            week[d] = "Closed"
    # Only the days their data names: a day it leaves out is not called closed.
    rows = []
    for d in sorted(week):
        time = week[d]
        if rows and rows[-1][2] == time and rows[-1][1] == d - 1:
            rows[-1][1] = d
        else:
            rows.append([d, d, time])
    return [[DAYS[a] if a == b else f"{DAYS[a]} – {DAYS[b]}", t] for a, b, t in rows]


CONTACT_LINE = re.compile(r"[\w.+-]+@[\w-]+\.\w|\bwww\.[\w-]+\.\w", re.I)


def page_text(pages):
    return "\n".join(t for p in pages for _, t, _ in p.blocks)


def services_of(pages, vocab, own=None, town=None, described_first=False, towns=()):
    """The business's own service names, with its own descriptions where the site gives them.
    Templates that need descriptions get the described ones first."""
    pattern = re.compile(vocab, re.I)
    # Headings that pair a town with a service are search pages; the service is listed on its
    # own. Town names that are also words (Spring) are left as words.
    near = [t for t in [town, *towns, *CITIES] if t and t not in ("Spring", "Liberty", "Highlands", "Humble", "Cove")]
    local = re.compile(rf"\b(?:{'|'.join(re.escape(t) for t in near)})\b", re.I) if near else None
    # A description sentence that places the work in another town was written for that
    # town's page and is left out. A town that opens a sentence is a word.
    others = [t for t in towns if t != town]
    elsewhere = re.compile(rf"(?<=\s)(?:{'|'.join(re.escape(t) for t in others)})\b") if others else None
    # So is a sentence that points to a link, button or form below, or to a list that
    # follows, since the preview has none of them.
    pointer = re.compile(r"\bclick\b|\b(?:link|button|form)s? (?:below|above)\b|\bthe following\b(?!\s+(?:day|week|month|year|morning)s?\b)|\b(?:listed|shown) below\b", re.I)
    # A pointer tacked on after a dash ("...and tax projection services –
    # click to learn more.") is cut away, and the sentence before it kept.
    tacked = re.compile(r"\s*[–—-]\s*(?:click|tap)\b[^.!?]*(?=[.!?]$)", re.I)
    # A sentence that opens on an offer ("10% off") or names a coupon is a deal, not the
    # work.
    offer = re.compile(r"^(?:take |get |save )?(?:\d+\s?%|\$\d[\d,]*) off\b|\bcoupons?\b", re.I)
    # A short sentence that only promises to bring the reader's vision to life
    # ("AJ's will bring you vision to life.") is a slogan that names no work.
    slogan = re.compile(r"^(?:\S+\s){0,5}brings? (?:your?|the) (?:visions?|dreams?|ideas?) to life\b[^.!?]{0,20}[.!?]$", re.I)
    # A sentence under a label ("Color: brown with black") is a fact sheet line, not a
    # description of the work.
    label = re.compile(r"^[A-Z][a-z]+(?: [a-z]+)?:\s?")
    # A sentence that credits the work to a named company was copied from that company's
    # site, unless the name is the business's own.
    credit = re.compile(r"^(?i:with|at|call|choose|trust)\s+((?:[A-Z][\w'’&]*\s?){1,5}),\s*(?:you|we)\b")
    stranger = lambda s: bool(own) and bool(credit.match(s)) and not names_the_business(credit.match(s).group(1), own)
    found = {}
    order = []

    def add(name, text=None):
        name = plain(name).strip(" -|:")
        # "Exterior Painting Across North Houston" is the service with the
        # area it covers tacked on; the area is already theirs to list.
        name = re.sub(r"\s+(?:across|throughout)\s+.*$", "", name, flags=re.I)
        # "Finishing the Job with Stump Grinding" is a line about the work
        # with the service at its end; the service is what it is done with.
        name = re.sub(r"^\w+ing (?:the|your|our|a|an|every) .+? (?:with|by|through) ", "", name, flags=re.I)
        # A heading that opens with a first-person verb ("... Do Seamless Gutters") is cut to
        # the service itself.
        name = re.sub(r"^we (?:also )?(?:do|offer|provide|install|specialize in) (?=\w)", "", name, flags=re.I)
        # "Ductwork Is Not an Afterthought" is a sentence about the service
        # it opens on; the service is what it is said of.
        name = re.sub(r"\s+(?:is|are|isn['’]t|aren['’]t)\s+.*$", "", name, flags=re.I)
        # "DRYWALL Drywall Installation & Repair" is a card's label run into
        # its heading; the word is said once.
        name = re.sub(r"\b(\w+)\s+(?=\1\b)", "", name, flags=re.I)
        if not (3 <= len(name) <= 42) or len(name.split()) > 6 or GENERIC_NAV.match(name):
            return
        if not pattern.search(name) or re.search(r"[?!@]|\d{3}", name) or NOT_A_SERVICE.search(name) or FOR_THE_READER.search(name) or WHO_NOT_WHAT.search(name) or re.match(r"(on|for|with|to|in|at|from|and|i|my|we)\b", name, re.I):
            return
        # A heading that opens on a call to action ("Find Storage", "Compare AC Equipment") or
        # names a warranty or a listing filter is not a service.
        if re.match(r"(find|rent|reserve|book|get|browse|shop|keep|let|stay|click|tap|compare|explore|discover|view|take|prevent|avoid)\b|(select|choose) (a|an|the|your)\b|upgrade (to|your)\b|(filter|sort|search) (units?|results|listings|sizes|by)\b", name, re.I):
            return
        # One that ends on a full stop ("Click shingles to compare roof
        # colors.") is a sentence of their page, not the name of a service.
        if re.search(r"[a-z]{2}\.$", name, re.I):
            return
        # One that ends on a joining word ("Roof Repair &") is a name cut off
        # where their page broke the line, not the name of a service.
        if re.search(r"(?:\s|^)(?:&|\+|/|and|or|with|of|for)$", name, re.I):
            return
        # A heading that opens on a step or phase ("Phase 2: Design") is a stage of the job,
        # not a service.
        if re.match(r"(?:step|phase|stage)\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b", name, re.I):
            return
        if re.search(r"\b(warrant(y|ies)|guarantees?) (on|for)\b", name, re.I):
            return
        # A heading that opens on a claim ("Fits All Vehicles") or a benefit ("Saving Money")
        # is a selling point, not a service.
        if re.match(r"(fits|keeps|suits|offers|provides|protects|helps|makes|saves|saving|gives|delivers|lets)\b", name, re.I):
            return
        # So is one that praises what they work with ("High-Quality Materials
        # and Equipment", "Quality Parts and Equipment"); it sells the job.
        if re.match(r"(?:(?:high|top|premium|best)[- ]?quality|quality|premium|durable|reliable) (?:materials?|parts|equipment|tools|supplies|products)\b", name, re.I):
            return
        # A heading that praises the trade as a whole ("Reliable Roofing Solutions") is a
        # slogan over the services.
        if re.match(r"(?:(?:high|top|best)[- ]?quality|quality|premium|reliable|trusted|dependable|affordable|consistent)\s", name, re.I) and re.search(r"\b(?:services?|solutions)$", name, re.I):
            return
        # So is one that opens on praise of the work ("Exceptional Roofing"), whatever it ends
        # on.
        if re.match(r"(?:extraordinary|exceptional|outstanding|unmatched|unparalleled|unbeatable|superb|amazing|incredible|remarkable|world[- ]class|first[- ]class|state[- ]of[- ]the[- ]art|cutting[- ]edge)\s", name, re.I):
            return
        # So is one about feelings for the work ("Passion for Trees"); it describes the business,
        # not a service.
        if re.match(r"(?:passion|love|commitment|dedication|devotion|pride|respect)\s+(?:for|of|to|in)\s", name, re.I):
            return
        # One that gathers the rest ("All Accounting Services", "Other Tax
        # Services") is their menu's link to the services page, not a service.
        if re.match(r"(?:all|other)\s.*\bservices$", name, re.I):
            return
        # One that ends on how a job came out ("Insurance Claim Approved",
        # "Roof Replaced") is news of a job done, not a service.
        if re.search(r"\b(?:approved|denied|accepted|replaced|completed|finished|done)$", name, re.I):
            return
        # One that says how the work is done ("Roofs Serviced with Precision",
        # "Built with Care") is a slogan about it, not a service.
        if re.search(r"\b\w+(?:ed|t) (?:with|by) (?:precision|care|pride|integrity|quality|skill|expertise|excellence|confidence|experts?|professionals?)$", name, re.I):
            return
        # A heading that opens on an article, a comparison or "every", tells history, or sells
        # the fit or improvement of the work is a slogan, not a service.
        if re.match(r"(a|an|the|every|everything|each|better|smarter|faster)\s", name, re.I) or re.search(r"\b(traditions?|legacy|decisions?|tailored|than ever|for (?:every|each)|under one roof)\b|\w+er than\b", name, re.I):
            return
        # So is one that says how things should be, sets one thing against another (", Not"),
        # or says how or without what the work comes ("Quality Work, Guaranteed").
        if re.search(r"\b(should|must|ought|deserves?|without)\b|,\s*not\b|,\s*(?:standard|included|guaranteed|built[- ]in|\w+ed)$", name, re.I):
            return
        # A heading in the first person ("Paints ... Use") heads a page about how the business
        # works, not a service.
        if re.search(r"\b(we|us)\b", name, re.I):
            return
        # One that says where the trouble is seen ("Termite Swarms Near
        # Bathrooms or Doorways") is a sign to look for, not a service.
        if re.search(r"\bnear\b", name, re.I):
            return
        # One named only for the trade ("Insurance Services", "Roofing
        # Solutions") is the heading over their services, not one of them.
        if GENERIC_SERVICE.match(name) and re.search(r"\b(?:services|solutions)$", name, re.I):
            return
        # A heading that ends on the people who do the work, a job title or a rank is not a
        # service; one aimed at them ("Support for Contractors") is.
        if re.search(r"\b(?:electricians|technicians|installers|contractors|plumbers|roofers|painters|builders|remodelers|specialists|experts|professionals|pros|mechanics|welders|landscapers|exterminators|inspectors|engineers|machinists|fabricators|consultants?|advis[eo]rs?|accountants?|bookkeepers?|preparers?|managers?|directors?|supervisors?|coordinators?|assistants?|clerks?)$", name, re.I) and not re.search(r"\b(?:for|to|with)\b", name, re.I):
            return
        # A Spanish heading links to a service already listed in English, and the preview is in
        # English.
        if re.search(r"(?:^|\s)(?:de|del|los|las|y|para|con)(?=\s)|\b(?:abogad[oa]s?|accidentes|lesiones|peatonal(?:es)?)\b", name, re.I):
            return
        # Words under it that describe an opening on their team ("This
        # position is responsible for...") make it a job, not a service.
        if text and re.search(r"\b(?:this|the) (?:position|role|job) (?:is|will|requires)\b|\bideal candidate\b|\bminimal supervision\b", text, re.I):
            return
        if NOT_A_SERVICE_SHAPE.search(name) or (own and names_the_business(name, own)) or (local and local.search(name)):
            return

        # "Marine Equipment & Sales" is "Marine Equipment Sales" said again.
        key = " ".join(w for w in re.sub(r"[^a-z0-9 ]", " ", name.lower()).split() if w != "and")
        # "IRS Bank Levies" is "IRS Bank Levy" said again: a plural in -ies
        # is its word in -y.
        stem = lambda k: re.sub(r"s\b", "", re.sub(r"ies\b", "y", k))
        # Filler words ("for Homes", "General", "Services") name no work, so headings that
        # differ only by them are the same service.
        core = lambda k: re.sub(r"\bdental$", "dentistry", re.sub(r"^general |(?: (?:services?|solutions))?(?: for (?:homes?|homeowners|your home|residences?))?$", "", k))
        # "Willis & Probate" is "Wills & Probate" misspelt: one word of five
        # letters or more with a letter slipped in or dropped, the rest alike.
        slip = lambda a, b: len(a) + 1 == len(b) and len(a) >= 5 and any(b[:i] + b[i + 1:] == a for i in range(len(b)))
        typo = lambda j, k: len(j.split()) == len(k.split()) and sum(x != y for x, y in zip(j.split(), k.split())) == 1 and any(slip(x, y) or slip(y, x) for x, y in zip(j.split(), k.split()) if x != y)
        same = next((k for k in found if k != key and (stem(key).startswith(stem(k)) or stem(k).startswith(stem(key)) or core(k) == core(key) or typo(k, key))), None)
        if same:
            # The words under the name said again describe the one kept.
            if text and not found[same]["text"]:
                found[same]["text"] = text
            return
        # A one-word heading that ends another ("Repair" of "Roof Repair") is
        # that service with the trade left off; the full name is kept.
        if " " not in key and any(stem(k).endswith(" " + stem(key)) for k in found):
            return
        for k in [k for k in order if " " not in k and stem(key).endswith(" " + stem(k))]:
            text = text or found[k]["text"]
            del found[k]
            order.remove(k)
        if key not in found:
            found[key] = {"title": title_case(name), "text": None}
            order.append(key)
        if text and not found[key]["text"]:
            found[key]["text"] = text

    for page in pages[:1]:
        for href, text in page.links:
            if "service" in href.lower() or pattern.search(href):
                add(text)
    for page in pages:
        blocks = list(page.blocks)
        # A heading split over two lines ("Roof Repair &" over "Replacement") is one name,
        # read whole.
        joiner = re.compile(r"(?:\s|^)(?:&|\+|/|and|or)\s*$|,\s*$", re.I)
        i = 0
        while i + 1 < len(blocks):
            tag, text, header = blocks[i]
            nxt_tag, nxt, nxt_header = blocks[i + 1]
            if tag in ("h2", "h3", "h4") and nxt_tag in ("h2", "h3", "h4") and joiner.search(plain(text)) and nxt.strip():
                blocks[i:i + 2] = [(tag, plain(text).rstrip() + " " + plain(nxt).strip(), header)]
                continue
            i += 1
        for i, (tag, text, header) in enumerate(blocks):
            if tag in ("h2", "h3", "h4") and not header:
                desc = None
                for nxt_tag, nxt, _ in blocks[i + 1:i + 3]:
                    # A contact line under the heading is who to call, not what
                    # the service is.
                    if nxt_tag == "p" and CONTACT_LINE.search(nxt):
                        continue
                    # A customer review under the heading tells of a visit, not
                    # what the service is.
                    if nxt_tag == "p" and (re.match(r"[\"“]", nxt) or re.search(r"\b[1-5]\s*stars?\b|★", nxt, re.I)):
                        continue
                    if nxt_tag == "p" and 60 <= len(nxt) <= 700:
                        desc = trim(" ".join(
                            s for s in (tacked.sub("", s) for s in sentences(RUN_IN.sub("", plain(nxt))))
                            if not (elsewhere and elsewhere.search(s)) and not pointer.search(s) and not offer.search(s) and not slogan.match(s) and not label.match(s) and not stranger(s) and FINISHED.search(s)
                        ), 360)
                        break
                    if nxt_tag.startswith("h"):
                        break
                add(text, desc)
        for href, text in page.links:
            if "service" in href.lower() or pattern.search(href):
                add(text)
    # One paragraph under several headings is site filler and describes none of them.
    texts = [found[k]["text"] for k in order if found[k]["text"]]
    for k in order:
        if texts.count(found[k]["text"]) > 1:
            found[k]["text"] = None
    # Text under an emergency heading that says nothing about speed describes another kind
    # of visit, not the emergency work.
    haste = re.compile(r"emergenc|urgent|immediate|right away|as soon as|same[- ]day|24|around the clock|round[- ]the[- ]clock|day or night|after hours|quick|fast|rapid|sudden|pain|injur|broken|knocked|swell|burst|leak|storm|can(?:no|')t wait|don't wait", re.I)
    for k in order:
        if found[k]["text"] and re.search(r"\b(?:emergenc|urgent)", found[k]["title"], re.I) and not haste.search(found[k]["text"]):
            found[k]["text"] = None
    # Some pages give a heading the next card's text. Text that names another service and
    # not its own heading's goes to that service, unless it only mentions it in passing.
    stems = lambda t: {w[:5] for w in re.findall(r"[a-z]{4,}", t.lower())} - {"servi", "repai", "contr"}
    named = {k: stems(found[k]["title"]) for k in order}
    # Text that names its heading's service only as what comes before it ("right after
    # extractions") describes the next card's work, not its own.
    after = re.compile(r"\b(?:after|before|following)\s+(?:(?:the|your|an?|any)\s+)?[\w-]+", re.I)
    for k in order:
        text = found[k]["text"]
        if text and named[k] & stems(text) and not named[k] & stems(after.sub("", text)):
            found[k]["text"] = None
    moved = {}
    # Text that names another service in full, and not its own heading, goes to the service
    # it names most fully.
    for k in order:
        text = found[k]["text"]
        if text and not named[k] & stems(text):
            opening = stems(" ".join(text.split()[:6]))
            whole = [o for o in order if o != k and len(named[o]) >= 2 and named[o] <= stems(text)]
            other = max(whole, key=lambda o: len(named[o]), default=None) or next((o for o in order if o != k and named[o] & opening), None)
            if other:
                moved.setdefault(other, text)
                found[k]["text"] = None
    for k, text in moved.items():
        if not (found[k]["text"] and named[k] & stems(found[k]["text"])):
            found[k]["text"] = text
    services = said_shorter([found[k] for k in order])
    if described_first:
        services.sort(key=lambda s: s["text"] is None)
    return services[:8]


def said_shorter(services):
    """The services, minus any name-only one whose name ends a described one's ("Generator
    Installation" inside "Back Up Generator Installation"), so none is offered twice."""
    stem = lambda t: re.sub(r"s\b", "", re.sub(r"ies\b", "y", " ".join(w for w in re.sub(r"[^a-z0-9 ]", " ", t.lower()).split() if w != "and")))
    described = [stem(s["title"]) for s in services if s["text"]]
    return [s for s in services if s["text"] or " " not in stem(s["title"])
            or not any(d != stem(s["title"]) and d.endswith(" " + stem(s["title"])) for d in described)]


def about_of(pages, name, trade=None, services=(), town=None, state=None, towns=()):
    """Their own about text: the about page first, then the home page's own paragraphs about them."""
    chosen = []
    # A service's own text says what that service is, not what the business is. Its opening
    # is read to at least six words so one that opens on a short question is still known.
    def opening(text):
        said = set()
        for s in sentences(text):
            said |= set(re.findall(r"[a-z]+", s.lower()))
            if len(said) >= 6:
                break
        return said
    told_of = [opening(s["text"]) for s in services if s.get("text") and not GENERIC_SERVICE.match(s["title"])]
    ordered = sorted(pages, key=lambda p: 0 if re.search(r"about|story|who-we", p.url, re.I) else 1)
    short = short_name(name).lower().split(" ")[0]
    for page in ordered:
        is_about = bool(re.search(r"about|story|who-we", page.url, re.I))
        for tag, text, header in page.blocks:
            if tag != "p" or header or len(text) < 90:
                continue
            # A paragraph can run its small heading ("Mission", "Values") into its first sentence;
            # the heading is cut off.
            text = ABOUT_RUN_IN.sub("", text)
            # Nor is the site's notice about an old browser.
            if re.search(r"cookie|javascript|internet explorer|\bbrowsers?\b|copyright|all rights reserved|privacy|©|% off|\$\d|off any|coupon|call (us|now|today)|click here", text, re.I):
                continue
            # Nor are the contact form's instructions, what to put in it, its fine print, or how
            # to use a tool on the page.
            if re.search(r"\b(?:use|fill (?:out|in)|complete|submit) (?:the|our|this)(?: \w+)? form\b|\b(?:in|on|through|via|with) (?:the|our|this)(?: [\w-]+){0,2} form\b(?! of)|\bby submitting\b|\bdo not (?:upload|submit|send|include)\b", text, re.I) \
                    or re.match(r"(?:enter|type|input|put in) (?:the|your)(?: [\w-]+){0,2} (?:address|zip(?: code)?|postcode|details|information)\b", text, re.I):
                continue
            # Nor is a notice about phone or service trouble.
            if re.search(r"\bcurrently experiencing\b|\b(?:can(?:no|')t|unable to) reach us\b|\bphones? (?:lines? )?(?:are|is) (?:down|out)\b", text.replace("’", "'"), re.I):
                continue
            # Nor is a legal disclaimer or a note that the business is not linked to another
            # company.
            if re.search(r"\battorney advertising\b|\bgeneral information(?:al)? (?:only|purposes)\b|\bnot (?:be )?construed\b|\b(?:lawyer|attorney)[/-]client relationship\b|\bdoes not constitute\b|\bnot (?:in any way )?(?:affiliated|associated|endorsed)\b|\bofficially connected\b", text, re.I):
                continue
            # Nor are its fields scraped as a paragraph ("Full Name * Phone Number * ... If you are human, leave this field blank.").
            if re.search(r"\b(?:name|e-?mail|phone(?: number)?|message)\s*\*|\bleave this field (?:blank|empty)\b", text, re.I):
                continue
            # An article's byline ("Written by Roman Torres... Reviewed and published by... Last updated") says who wrote the page, not who they are.
            if re.search(r"\b(?:written|reviewed|published|posted) by\b|\blast updated\b", text, re.I):
                continue
            # A draft they never filled in ("backed by [warranty terms], in writing") is a template's words, not theirs.
            if re.search(r"\[[^\]]{2,40}\]", text):
                continue
            # A call for job seekers is a careers page, not the business's story.
            if re.search(r"\bopen positions\b|\bjob openings\b|\bnow hiring\b|\bjoin (?:a|our|the) (?:team|family)\b|\bapply to (?:be|join)\b", text, re.I):
                continue
            # Nor is the site's introduction to its own pages, which the preview does not have.
            if re.search(r"\b(?:the following|these|the next|our other) pages\b|\b(?:this|our) (?:web ?site|site) (?:should|will|lets?|is designed to)\b|\bwe hope you enjoy (?:them|it|our (?:web ?site|site|pages))\b", text, re.I):
                continue
            if not is_about and not re.search(rf"\b(we|our|{re.escape(short)})\b", text, re.I):
                continue
            # A paragraph that trails off ("...decisions. And when you do, here
            # are a few ..") lost its list; the sentences left lead into nothing.
            if not re.match(r"[A-Z0-9\"'\u201c]", text) or "\u2026" in text or re.search(r"\.\s?\.", text):
                continue
            # A numbered step or numbered service list item ("3.Siding & Trim") is a process or
            # list with its heading run in, not the business's story.
            if re.match(r"(?:step\s*)?\d{1,2}[.):](?:\s|[A-Z])", text, re.I):
                continue
            # A customer's review quoted on their page ("5 Stars - ...") is not their description of themselves.
            if re.fullmatch(r"[\"\u201c].*[\"\u201d]", text, re.S) or re.search(r"\b[1-5]\s*stars?\b|\u2605", text, re.I):
                continue
            # Or a review whose opening quote mark was lost and only the closing one is
            # left.
            if re.search(r"[.!?][\"\u201d]$", text) and text.count('"') == 1 and "\u201c" not in text:
                continue
            # Nor is a review pasted without quotes, written in the first person and
            # recommending the business.
            if re.search(r"\b(?:I|my|me)\b", text) and re.search(r"\brecommend(?:ed)? (?:them|him|her|this (?:place|company|business)|these guys)\b", text, re.I):
                continue
            # Or a review that talks about the business or its staff in the third person, tells of
            # a visit, or recommends or thanks them, with no first-person plural.
            if re.search(r"\b(?:I|my|me)\b", text) and not re.search(r"\b(?:we|our|us)\b", text, re.I) and (
                re.match(r"(?:they|these guys)\b", text, re.I)
                or re.search(r"\b(?:helped|showed|treated|fixed|taught|walked|took care of|got) me\b", text, re.I)
                or re.search(r"\bI (?:stopped by|dropped by|came in|walked in|was at [\w ]{0,30}office)\b|\bexplained (?:\w+ )?to me\b|\bmy experience (?:was|with)\b|\b(?:I(?:'d| would| will)?|would) (?:(?:highly|definitely|strongly) )?recommend\b|\bgive them a call\b|\byour (?:agent|staff|team) (?:was|were|is|are)\b", text.replace("’", "'"), re.I)
                or re.search(r"\b(?:thank you|thanks) (?-i:[A-Z][a-z]+)\b", text, re.I)
            ):
                continue
            # Or a review signed in the first-person plural, or about the owner in the third
            # person.
            if re.search(r"\bwe(?:'ve|’ve| have) (?:known|used|hired|trusted) [A-Z]", text) or (
                re.search(r"\b(?:he|she)\b", text, re.I)
                and re.search(r"\b(?:on|to|at) (?:our|my) (?:roof|home|house|property|yard|pool)\b|\bset (?:him|her|them) apart\b|\bgave (?:us|me) peace of mind\b", text, re.I)
            ):
                continue
            # Or a review that tells of the business doing work for the writer, or of finding
            # it.
            if re.search(r"\b(?:I|me|my|us)\b", text) and re.search(r"\b(?:they|them)\b", text, re.I) and (
                re.search(r"\b(?:they|these \w+)\b[^.!?]{0,40}\bfor (?:us|me)\b", text, re.I)
                or re.search(r"\bI found (?:them\b|[A-Z])", text)
            ):
                continue
            # Or a review that thanks the business directly.
            if re.search(r"\b(?:I|me|my)\b", text) and (re.match(r"(?:thank you|thanks)\b", text, re.I) or re.search(r"\byou and your (?:team|staff|crew|office)\b", text, re.I)):
                continue
            # Nor is the business's reply to a review (a greeting, or thanks for kind
            # words).
            if re.match(r"(?:hi|hello|hey|dear)\b", text, re.I) or re.search(r"\b(?:thank you|thanks)\b[^.!?]{0,40}\b(?:kind words|review|rating|feedback)\b|\brat(?:e|ing) us\b", text, re.I):
                continue
            if other_trade(text, trade):
                continue
            # Nor is one that sets them in another state ("a local roofing
            # company out of Kansas City, MO" for a roofer in Crosby, TX).
            if placed_elsewhere(text, town, state, towns):
                continue
            if sells_medicine(text, trade):
                continue
            said = set(re.findall(r"[a-z]+", text.lower()))
            if any(len(t) >= 6 and len(t & said) >= 0.8 * len(t) for t in told_of):
                continue
            # Left out: sentences built around a search phrase, sentences broken by a link or bold
            # text, one that leans on a missing sentence, and trade-plus-town search phrases.
            kept = [
                s for s in sentences(text)
                if not re.search(r"\bnear me\b", s, re.I) and FINISHED.search(s)
                and not re.search(r"\b(?i:company|contractors?|services?|repairs?)\s+[A-Z][a-z]+(?:\s[A-Z][a-z]+)?\.$", s)
                and not re.match(r"[^,]*\b(?i:services?|repairs?),(?:\s*(?:and\s+)?[A-Z][a-z]+(?:\s[A-Z][a-z]+)?,?)+\.$", s)
                and not (s.endswith("?") and re.match(rf"(?:we|our|i|{re.escape(short)})\b", s, re.I))
            ]
            while kept and re.match(r"\w+ also\b", kept[0], re.I):
                kept.pop(0)
            # A sentence that repeats an earlier one with a word or two changed is kept once.
            words = lambda t: set(re.findall(r"[a-z]+", t.lower()))
            told = [words(s) for c in chosen for s in sentences(c)]
            kept = [s for s in kept if not any(min(len(words(s)), len(t)) >= 8 and len(words(s) & t) >= 0.8 * min(len(words(s)), len(t)) for t in told)]
            # A lone sentence that starts a story it never tells is a teaser for a page the
            # preview does not have.
            if len(kept) == 1 and re.search(r"\b(?:was born (?:from|out of)|it all (?:started|began)|changed everything)\b", kept[0], re.I):
                continue
            text = " ".join(kept)
            cut = trim(text, 600)
            # The business name left alone after the paragraph is a caption run into it, not a
            # sentence.
            cut = " ".join(s for s in sentences(cut) if bare_name(s) not in (bare_name(name), bare_name(short_name(name))))
            # A paragraph the site repeats with a word or two changed is kept once.
            if cut and any(len(words(cut) & words(c)) >= 0.8 * min(len(words(cut)), len(words(c))) for c in chosen):
                continue
            if cut and cut not in chosen:
                chosen.append(cut)
            if len(chosen) == 3:
                return chosen
        if chosen and is_about:
            return chosen
    return chosen


# A description can run its heading ("Meet ...", "Welcome to ...") into its first
# sentence; the heading is cut off.
HEADING_RUN_IN = re.compile(r"^(?:Meet|Welcome to|About)\s[^.!?,:;]*?\s(?=(?:I|We|Our)\s)")
# An about paragraph's own heading ("Mission", "Story & Values") run into the
# sentence it heads, which opens on a capital.
ABOUT_RUN_IN = re.compile(r"^(?:Our|My)\s+(?:Mission|Vision|Values|Story|History|Philosophy|Approach|Commitment|Purpose|Promise)(?:\s+(?:and|&)\s+(?:Mission|Vision|Values|Story|History|Philosophy|Approach|Commitment|Purpose|Promise))?\s+(?=[A-Z])")
# A description without a full stop, or one that trails off, was cut off by the page or
# search snippet; it is a teaser for a page the preview does not have.
FINISHED = re.compile(r"(?<![.…])[.!?][\"'”)]?$")


def names_a_service(text, services):
    """True when the words name one of the services found, by the stem of any
    word of its title ("coatings" names "Surface Preparation and Coating")."""
    stems = {w[:5] for s in services for w in re.findall(r"[a-z]{4,}", s["title"].lower()) if w not in ("service", "services", "repair")}
    return any(w[:5] in stems for w in re.findall(r"[a-z]{4,}", text.lower()))


# A sentence that gives a number to call ("Call (832) 893-2847.") can give
# another office's; the page shows their own number beside the lead.
PHONE = re.compile(r"\(?\b\d{3}\)?[\s.-]*\d{3}[\s.-]\d{4}\b")


def unphoned(text):
    return " ".join(s for s in sentences(text) if not PHONE.search(s))


# A sentence that points at the website rather than the work ("Take a look at the Home
# page") is theme filler.
SITE_TALK = re.compile(r"(?:(?:take|have) a look at|look at|check out|browse|explore|visit|welcome to)\s+(?:our|this|the)\s+(?:[\w'’-]+\s+){0,2}(?:page|site|website|web site)\b[^.!?]*[.!?]$", re.I)
# So is the site maker's note on the page it built ("Hawkins Insurance
# homepage redesign for home, auto and life insurance."), left in its description.
SITE_NOTE = re.compile(r"\b(?:home ?page|web ?site|landing page)\s+(?:re-?design|mock-?up|prototype|template)\b", re.I)
# A credential note on how the site displays it (as a badge or a link) cannot be shown
# by the preview, which has no such badge or link.
SITE_SHOWN = re.compile(r"\b(?:shown|displayed|featured|pictured|seen)\b[^.!?]*\b(?:badges?|logos?|seals?|icons?|emblems?)\b|\b(?:on|from) (?:our|their|this|the) (?:home ?page|web ?site|site|page)\b", re.I)
# A person's line that only captions a video ("tells the story") says they speak, not
# what they said.
SPEAKS_ON = re.compile(r"\b(?:tells|told|shares|recounts) (?:the|his|her|their) (?:story|journey)\b|\bexplains the importance of\b|\btalks about\b", re.I)
# A team they sponsor ("Texas Tech Athletics – Corporate Partner") is a
# sponsorship, not a licence or certification held.
SPONSORSHIP = re.compile(r"\b(?:sponsors?|sponsorships?|sponsored|corporate partners?|official partners?|proud partners?)\b", re.I)
# Nor is the company that writes their bonds ("Granite Re, Inc. – Payment and
# performance bonds"), outside an agency that sells them.
BONDER = re.compile(r"\b(?:payment and performance bonds?|performance and payment bonds?|surety|bonding (?:company|capacity|provider))\b", re.I)
# Nor is a count of awards with none of them named ("10+ awards", "Over 20
# awards won"): it is a claim for the highlights, and names nothing held.
AWARD_COUNT = re.compile(r"^\s*(?:over |more than )?\d+\+?\s+(?:industry )?awards?(?:\s+won)?\s*$", re.I)
# Nor is where their materials come from ("Pool equipment comes from Jandy", "Tile supplied by
# Noble Tile"): a supplier is a brand they use, not a licence or certification held.
SUPPLIER = re.compile(r"\b(?:comes?|came|sourced|bought|purchased) from\b|\bsupplie[ds] by\b|\bsuppliers?\b|\bvendors?\b", re.I)


def unsited(text):
    return " ".join(s for s in sentences(text) if not SITE_TALK.match(s) and not SITE_NOTE.search(s))


def lead_of(pages, about, trade=None, services=(), town=None, state=None, towns=(), name=None):
    about = [unsited(unphoned(p)) for p in about]
    # A description that opens on a firm's name not theirs ("HLA Law Firm in
    # Houston offers..." for Husain Law) calls them what the preview does not.
    subject = re.compile(r"^((?:[A-Z][\w&'’.-]*\s+){0,4}(?:Law Firm|Law Group|Law Offices?|Firm|Group|Associates|Agency))\b(?:,?\s+in\s+[A-Z][\w ]*?)?,?\s+(?:is|are|offers?|provides?|helps?|serves?|specializ\w+|has|brings)\b")
    for page in pages[:1]:
        for key in ("og:description", "description"):
            text = trim(unsited(unphoned(HEADING_RUN_IN.sub("", plain(page.meta.get(key, ""))))), 220)
            if other_trade(text, trade) or sells_medicine(text, trade) or not FINISHED.search(text):
                continue
            # A description that places the business in another state was written for somewhere
            # else and would contradict its address.
            if placed_elsewhere(text, town, state, towns):
                continue
            if name and (m := subject.match(text)) and not names_the_business(m.group(1), name):
                continue
            # A description left from a theme or another company's site names none of the
            # services; the business's own about text is used instead.
            if services and not names_a_service(text, services):
                continue
            # A description filled from the contact form's labels ("Name(Required)") is not what
            # the business does.
            if CONTACT_LINE.search(text) or re.search(r"\(required\)", text, re.I):
                continue
            # A description whose list names the same place twice was assembled by site settings,
            # not written.
            if re.search(r"\b(\w+), and \1\b", text):
                continue
            # A description that opens on the page title chain ("A - B - C is") is directory copy,
            # like one split by "|".
            if re.search(r"\s-\s[^.!?]*\s-\s", text):
                continue
            if len(text) >= 60 and re.match(r"[A-Z]", text) and not re.search(r"cookie|javascript|internet explorer|\bbrowsers?\b|\||near me|call us|\u2026|\.\.", text, re.I):
                return text, f"{page.url} meta {key}"
    # A paragraph that opens on a sentence too long for the hero gives way to the next. One
    # that asks a question or is about one person is about the owner, not the business.
    told = [p for p in about if not re.search(r"\?|\b(?:He|She)\s", p) and not (re.search(r"\b(?:his|her)\b", p, re.I) and not re.search(r"\b(?:we|our|us)\b", p, re.I))]
    for paragraph in told:
        text = trim(paragraph, 220)
        if len(text) >= 60 and FINISHED.search(text):
            return text, "about text"
    # Failing those, a paragraph's sentences after its too-long opener, unless they are
    # about one person.
    for paragraph in about:
        text = trim(" ".join(sentences(paragraph)[1:]), 220)
        if len(text) >= 60 and FINISHED.search(text) and not re.search(r"\?|\b(?i:he|she|his|her)\b", text):
            return text, "about text"
    return None, None


def areas_of(text, town, towns):
    found = [town] if town else []
    for t in towns:
        # "Liberty" in "Liberty Hill" is the longer town's name, not a second town.
        rest = text
        for longer in [town, *towns]:
            if longer and longer != t and re.search(rf"\b{re.escape(t)}\b", longer):
                rest = re.sub(rf"\b{re.escape(longer)}\b", "", rest)
        if t != town and re.search(rf"\b{re.escape(t)}\b", rest):
            found.append(t)
    return found[:12]


def fonts_of(css):
    seen = []
    for family in re.findall(r"font-family\s*:\s*([^;}{]+)", css, re.I):
        for name in family.split(","):
            name = name.strip().strip("'\"")
            match = next((f for f in FONTS if f.lower() == name.lower()), None)
            if match and match not in seen:
                seen.append(match)
    for name in re.findall(r"family=([A-Za-z+]+)", css):
        name = name.replace("+", " ")
        match = next((f for f in FONTS if f.lower() == name.lower()), None)
        if match and match not in seen:
            seen.append(match)
    return seen


SERIF = {"Merriweather", "Playfair Display", "Libre Baskerville", "Lora", "Source Serif 4", "Cormorant Garamond",
         "EB Garamond", "Crimson Text"}
# Serif faces a site sets from its own files or the system, not Google's.
OTHER_SERIFS = r"georgia|times|garamond|baskerville|didot|bodoni|caslon|cambria|palatino|book antiqua|minion|" \
               r"playfair|lora|merriweather|cormorant|crimson|libre|serif display|domine|cardo|spectral|prata|marcellus|cinzel|" \
               r"dm serif|noto serif|pt serif|roboto slab|zilla|arvo|bitter|rockwell|trajan|instrument serif"


def heading_serif(css, found=()):
    """True when their site sets its headings in a serif: the first face it
    uses is one, or a rule for its h1 or h2 names one."""
    if found and found[0] in SERIF:
        return True
    for selector, body in re.findall(r"([^{}]{1,300})\{([^{}]*)\}", css or ""):
        if not re.search(r"(?<![\w-])h[12](?![\w-])", selector, re.I):
            continue
        family = re.search(r"font-family\s*:\s*([^;]+)", body, re.I)
        if not family:
            continue
        stack = family.group(1).lower()
        first = stack.split(",")[0].strip(" '\"")
        if re.search(OTHER_SERIFS, first) or first == "serif" or (re.search(r"(?<!sans-)\bserif\b", stack) and "sans" not in first):
            return True
    return False


def font_block(found, sample):
    """The site's own faces where they are Google fonts, else the template's own pair."""
    if not found:
        return {k: sample["brand"][k] for k in ("heading", "body", "fonts")}
    heading = found[0]
    body = found[1] if len(found) > 1 else found[0]
    serif = {"Merriweather", "Playfair Display", "Libre Baskerville", "Lora", "Source Serif 4", "Cormorant Garamond", "EB Garamond", "Crimson Text"}
    if body in serif and heading not in serif:
        # A serif paired with a sans sets the headings and the sans the text.
        heading, body = body, heading
    fams = [heading] if heading == body else [heading, body]
    query = "&".join(f"family={urllib.parse.quote_plus(f)}:wght@400;600;700" for f in fams)
    stack = lambda f: f"'{f}', {'Georgia, serif' if f in serif else 'system-ui, sans-serif'}"
    return {"heading": stack(heading), "body": stack(body), "fonts": f"https://fonts.googleapis.com/css2?{query}&display=swap"}


def colors_of(logo_inks, css, template):
    css_hex = [h for h in re.findall(r"#([0-9a-fA-F]{6})\b", css)]
    inks = list(logo_inks)
    if not inks:
        counts = {}
        for h in css_hex:
            rgb = images.rgbof(h)
            import colorsys
            hh, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
            if s > 0.3 and 0.15 < l < 0.8:
                counts[h.lower()] = counts.get(h.lower(), 0) + 1
        inks = [images.rgbof(h) for h, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:3]]
    if not inks:
        return None
    primary = images.until_readable(inks[0])
    accent = inks[1] if len(inks) > 1 else images.shade(inks[0], 1.25)
    deep = images.shade(primary, 0.7)
    ink = images.mix((22, 26, 32), primary, 0.08)
    # The accent is drawn on the dark charcoal grounds, so it is lightened
    # until it reads there.
    tries = 0
    while images.contrast(accent, ink) < 4 and tries < 40:
        accent = images.shade(accent, 1.12)
        tries += 1
    if shape_of(template) == "professional":
        # The professional template draws the accent as small labels on white, so it is
        # darkened until it reads there, while it still reads on dark grounds.
        while images.contrast(accent, (255, 255, 255)) < 4.5 and images.contrast(images.shade(accent, 0.92), ink) >= 3 and tries < 80:
            accent = images.shade(accent, 0.92)
            tries += 1
    surface = images.mix((255, 255, 255), inks[0], 0.06)
    out = {
        "primary": images.hexof(primary),
        "primaryDeep": images.hexof(deep),
        "accent": images.hexof(accent),
        "ink": images.hexof(ink),
        "surface": images.hexof(surface),
    }
    if shape_of(template) in ("professional", "hvac"):
        out["muted"] = "#5b6470"
        out["line"] = images.hexof(images.mix((255, 255, 255), ink, 0.14))
    if shape_of(template) == "professional":
        out["cream"] = images.hexof(images.mix((255, 252, 246), inks[0], 0.03))
    return out


# A service named only for the trade or firm ("Roofing Services", "... Contractors")
# says nothing a headline can use.
GENERIC_SERVICE = re.compile(
    r"^(?:(?:roofing|roof|hvac|heating and air|heating|air conditioning|electrical|insurance|accounting|tax|title|"
    r"bookkeeping|cpa|legal|law|dental|chiropractic|pool|landscaping|landscape|lawn|painting|concrete|pest control|pest|"
    r"fencing|fence|tree|welding|machining|machine shop|industrial|marine|towing|storage)\s+)?"
    r"(?:services?|contractors?|company|solutions|specialists?|experts?|care|work)$", re.I)
# The most words two services joined may take before the town.
HEADLINE_WORDS = 5


def hero_line(services, town, label, trade=None, name=""):
    """The headline under the name: the business's two leading services and its town ("Roof
    repair and roof replacement in Tomball"), or the trade and town."""
    named = [s["title"] for s in services if not GENERIC_SERVICE.match(s["title"])]
    # Services that name their own trade lead, so a roofer whose menu opens on
    # siding is not headlined "Residential siding install".
    words = TRADE_WORDS.get(trade)
    if words:
        named.sort(key=lambda t: not re.search(words, t, re.I))
    # Initials in brackets ("Client Accounting Services (CAS)") only lengthen a headline.
    named = [re.sub(r"\s*\([^)]*\)$", "", t) for t in named]
    # Each half of a slashed word ("Controller/CFO") keeps its own initials.
    low = lambda w: w if (w.isupper() and len(w) > 1) or w.upper() in ACRONYMS else "/".join(low(p) for p in w.split("/")) if "/" in w else w.lower()
    every = [" ".join(low(w) for w in t.split()) for t in named]
    every = [re.sub(rf"\b(?:{'|'.join(PROPER)})\b", lambda m: next(p for p in PROPER if p.lower() == m.group(0).lower()), t, flags=re.I)
             for t in every]
    lower = every[:2]
    phrase = lambda t: re.search(r"&|\b(?:and|or|for|of|with|to)\b", t, re.I)

    def joined(a, b):
        tail_a, tail_b = a.rsplit(" ", 1), b.rsplit(" ", 1)
        # "Auto insurance and home insurance" reads as "auto and home insurance".
        if len(tail_a) == 2 and len(tail_b) == 2 and tail_a[1].lower() == tail_b[1].lower():
            both = f"{tail_a[0]} and {b}"
        else:
            both = f"{a} and {b}"
        # Two long names joined would run the headline over five lines, so the first is used
        # alone.
        return both if len(both.split()) <= HEADLINE_WORDS else a
    # When a service name cannot join with "and", or the listing trade is wrong, or the name
    # already says the trade, the headline uses the trade or the next two services.
    if len(lower) == 2 and any(phrase(t) for t in lower):
        trade = label.lower().split()[0]
        pair = [t for t in every if not phrase(t)][:2]
        if re.search(rf"\b{re.escape(trade)}", name, re.I) and len(pair) == 2:
            what = joined(*pair)
        else:
            what = label.lower() if any(re.search(rf"\b{re.escape(trade)}", s["title"], re.I) for s in services) else lower[0]
    elif len(lower) == 2:
        what = joined(*lower)
    elif lower:
        what = lower[0]
    else:
        # A service named only for the trade ("Electrical Services") still names the real
        # trade when the template's label is another's.
        own = [t for t in (s["title"] for s in services) if len(t.split()) > 1][:1]
        what = " ".join(w if w.upper() in ACRONYMS else w.lower() for w in own[0].split()) if own else label.lower()
    return f"{what[:1].upper()}{what[1:]} in {town}"


def summary_line(groups, short, areas):
    """The line under the home services heading: services by their own names and the towns
    covered, so it never repeats the hero's lead."""
    named = [" ".join(w if (w.isupper() and len(w) > 1) or w.upper() in ACRONYMS or w in areas else w.lower() for w in g["title"].split()) for g in groups[:3]]
    # A name with its own "and" ("Repair and Upgrades") keeps the list apart with a comma.
    join = ", and " if any(re.search(r"\band\b|&", t) for t in named) else " and "
    what = join.join([", ".join(named[:-1]), named[-1]]) if len(named) > 1 else named[0]
    towns = areas[:3]
    where = f"across {', '.join(towns[:-1])} and {towns[-1]}" if len(towns) > 1 else f"in and around {towns[0]}"
    return f"{short} offers {what} {where}."
