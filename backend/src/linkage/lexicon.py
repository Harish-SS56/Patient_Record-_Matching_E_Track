"""Hand-written name and address tables used by the normaliser.

Written independently of the synthetic-data generator. They only fire for names they list, which
is a known limit (see docs/limitations.md); extending them is a safe, self-contained task.
"""
from __future__ import annotations

# canonical name -> short forms and spelling variants. Where a short form is ambiguous (sam, chris,
# pat, kate, alex, al, sandy, ted, frank, terry, harry, jon) it appears under several canonical
# names and CANON_SETS keeps all of them; given_canon uses the first listed.
_GROUPS: dict[str, list[str]] = {
    # --- common English ---
    "robert": ["bob", "rob", "bobby", "robbie", "robby", "bert"],
    "william": ["will", "bill", "billy", "willy", "willie", "liam"],
    "richard": ["rick", "dick", "rich", "richie", "ricky", "rickey"],
    "james": ["jim", "jimmy", "jamie", "jimmie"],
    "john": ["jack", "johnny", "jon", "johnnie", "jonny"],
    "joseph": ["joe", "joey"],
    "thomas": ["tom", "tommy"],
    "charles": ["charlie", "chuck", "chas", "chaz"],
    "christopher": ["chris", "topher", "kit"],
    "daniel": ["dan", "danny"],
    "matthew": ["matt", "matty"],
    "anthony": ["tony", "antony"],
    "mark": ["marc"],
    "donald": ["don", "donnie"],
    "steven": ["steve", "stevie", "stephen"],
    "paul": [],
    "andrew": ["andy", "drew"],
    "joshua": ["josh"],
    "kenneth": ["ken", "kenny"],
    "kevin": ["kev"],
    "brian": ["bryan", "bryant"],
    "george": ["georgie"],
    "edward": ["ed", "eddie", "ted", "teddy", "ned", "eddy"],
    "ronald": ["ron", "ronnie"],
    "timothy": ["tim", "timmy"],
    "jason": ["jay"],
    "jeffrey": ["jeff", "geoffrey"],
    "ryan": ["ry"],
    "jacob": ["jake", "jakob"],
    "gary": ["gar"],
    "nicholas": ["nick", "nicky", "nico", "nicolas"],
    "eric": ["erik", "rick"],
    "jonathan": ["jon", "jonny", "nathan"],
    "stephanie": ["steph", "stephie"],
    "larry": [],
    "lawrence": ["larry", "laurence", "lars"],
    "justin": [],
    "scott": ["scotty"],
    "brandon": ["brandy"],
    "benjamin": ["ben", "benny", "benji", "benjy"],
    "samuel": ["sam", "sammy"],
    "gregory": ["greg", "gregg"],
    "alexander": ["alex", "al", "xander", "sandy", "alec"],
    "frank": ["frankie"],
    "francis": ["frank", "frankie", "fran"],
    "franklin": ["frank", "frankie"],
    "patrick": ["pat", "paddy", "patty"],
    "raymond": ["ray"],
    "jack": ["jackie"],
    "dennis": ["denny", "denis"],
    "jerry": ["jerome", "gerald", "gerry"],
    "gerald": ["gerry", "jerry", "gerard"],
    "tyler": ["ty"],
    "aaron": ["aron"],
    "henry": ["hank", "harry", "henri"],
    "harold": ["harry", "hal"],
    "douglas": ["doug"],
    "peter": ["pete"],
    "philip": ["phil", "phillip"],
    "randall": ["randy"],
    "russell": ["russ", "rusty"],
    "stanley": ["stan"],
    "terrence": ["terry", "terence"],
    "arthur": ["art", "artie"],
    "walter": ["walt", "wally"],
    "albert": ["al", "bert", "bertie"],
    "frederick": ["fred", "freddie", "freddy", "fredrick"],
    "theodore": ["theo", "ted", "teddy"],
    "vincent": ["vince", "vinny", "vin"],
    "leonard": ["leo", "len", "lenny", "leonardo"],
    "eugene": ["gene"],
    "nathaniel": ["nate", "nathan", "nat"],
    "zachary": ["zach", "zack", "zac", "zachery"],
    "elijah": ["eli"],
    "michael": ["mike", "mick", "mikey", "mickey", "micheal"],
    "david": ["dave", "davey", "davy"],
    # --- women ---
    "elizabeth": ["liz", "beth", "betty", "lizzie", "eliza", "libby", "betsy", "liza", "elisabeth"],
    "margaret": ["maggie", "peggy", "meg", "marge", "greta", "peg", "margret"],
    "katherine": ["kate", "kathy", "katie", "kat", "kitty", "cathy", "catherine", "kathryn", "katharine",
                  "catharine", "cathrine", "kathrine"],
    "kathleen": ["kathy", "kate", "katie", "cathleen"],
    "jennifer": ["jen", "jenny", "jenn", "jennie"],
    "patricia": ["pat", "patty", "trish", "tricia", "patsy"],
    "barbara": ["barb", "barbie", "babs", "barbra"],
    "susan": ["sue", "susie", "suzy", "suzanne", "susanne"],
    "deborah": ["deb", "debbie", "debra", "debby"],
    "pamela": ["pam", "pammy"],
    "christine": ["chris", "christy", "tina", "kristine", "christina", "kristina", "cristina"],
    "kimberly": ["kim", "kimmy", "kimberley"],
    "amanda": ["mandy", "manda"],
    "jessica": ["jess", "jessie", "jessy"],
    "melissa": ["mel", "missy", "lissa", "melisa"],
    "dorothy": ["dot", "dottie", "dolly", "dorothea"],
    "sandra": ["sandy", "sandi", "alexandra"],
    "cynthia": ["cindy", "cyndi", "cynthya"],
    "abigail": ["abby", "abbie", "abbey"],
    "rebecca": ["becky", "becca", "rebekah", "rebeka"],
    "victoria": ["vicky", "vicki", "tori", "vickie"],
    "samantha": ["sam", "sammy", "sammie"],
    "angela": ["angie", "angelina"],
    "carolyn": ["carol", "carrie", "caroline", "carolin"],
    "jacqueline": ["jackie", "jacquie", "jacklyn"],
    "judith": ["judy", "judi", "judie"],
    "nancy": ["nan", "nanci"],
    "teresa": ["terry", "tess", "tessa", "theresa", "terese"],
    "virginia": ["ginny", "ginger", "jinny"],
    "isabella": ["bella", "izzy", "isabel", "isabelle", "isabela"],
    "madeline": ["maddie", "madeleine", "madelyn", "madelynn", "maddy"],
    "natalie": ["nat", "nattie", "nathalie", "natalia"],
    "olivia": ["liv", "livvy", "olive"],
    "sophia": ["sophie", "sofia"],
    "emily": ["em", "emmy", "emilie"],
    "hannah": ["hanna", "hana"],
    "anna": ["annie", "anne", "ann", "anne", "hannah"],
    "mary": ["molly", "polly", "mae", "maria", "marie", "mari"],
    "helen": ["nell", "nellie", "ellen", "helena"],
    "rosemary": ["rose", "rosie"],
    "gabrielle": ["gabby", "gabi", "gabriela", "gabriella"],
    "stacy": ["stacey", "stacie"],
    "michelle": ["shelly", "mickey", "michele"],
    "lauren": ["laurie", "lori", "laurel"],
    "jenna": ["jen", "jenny"],
    "megan": ["meg", "meghan", "meaghan"],
    "heather": [],
    "brittany": ["britt", "brittney", "britney"],
    "alexis": ["lexi", "lexie"],
    "danielle": ["dani", "danni", "daniela"],
    "andrea": ["andi", "andie"],
    "diane": ["dianne", "diana", "di"],
    "donna": ["dona"],
    "linda": ["lynda", "lindy"],
    "sharon": ["sharron"],
    "shirley": ["shirl"],
    "betty": ["bettie"],
    "marilyn": ["marilynn", "marylin"],
    "beverly": ["bev", "beverley"],
    "stephanie": ["stefanie", "stefany"],
    # --- Indian given names: common short forms and transliteration variants ---
    "muhammad": ["mohammed", "mohammad", "mohamed", "mohd", "md", "muhammed", "mohmmed"],
    "abdul": ["abdel", "abdhul"],
    "venkatesh": ["venky", "venkatesan", "venkat"],
    "srinivasan": ["srini", "srinivas", "sreenivasan", "sreenivas"],
    "subramanian": ["subbu", "subra", "subramaniam", "subramanyam", "subrahmanyam"],
    "balakrishnan": ["bala", "balu", "balakrishna"],
    "chandrasekhar": ["chandru", "shekhar", "sekhar", "chandrasekar", "chandrashekhar"],
    "ramakrishnan": ["ramki", "ramakrishna"],
    "venkataraman": ["raman", "venkat"],
    "krishnamurthy": ["krishna", "murthy", "krishnamoorthy"],
    "narendra": ["naren", "narendar"],
    "rajesh": ["raj", "rajeshwar"],
    "suresh": ["suri", "sures"],
    "ramesh": ["ram", "ramesha"],
    "mahesh": ["mahi", "maheshwar"],
    "priyanka": ["priya", "priyanca"],
    "deepika": ["deepa", "deepica"],
    "aishwarya": ["aish", "aishwariya", "aiswarya"],
    "lakshmi": ["laxmi", "lakshmy", "laksmi", "lakshmee"],
    "sunita": ["sunitha", "suneeta", "sunitta"],
    "anita": ["anitha", "anitta"],
    "kavita": ["kavitha", "kavitta"],
    "vijay": ["vijaya", "vijai"],
    "sanjay": ["sanjai", "sanjeev"],
    "amit": ["amith", "amitabh"],
    "rahul": ["rahull"],
    "ravi": ["ravindra", "ravinder", "ravindran"],
    "arun": ["arunkumar"],
    "ajay": ["ajai"],
    "vikram": ["vicky", "vikrant"],
    "pooja": ["puja", "poojah"],
    "shreya": ["shriya", "sreya"],
    "ananya": ["anannya"],
    "mohan": ["mohin"],
    "kiran": ["kirin"],
    "rakesh": ["rakhesh"],
    "dinesh": ["dineshkumar"],
    "ganesh": ["ganeshan", "ganesan"],
    "manoj": ["manoz"],
    "nikhil": ["nikhill", "nikhilesh"],
    "prakash": ["prakasam"],
    "sachin": ["sachine"],
    "sandeep": ["sandip", "sundeep"],
    "satish": ["sathish", "satheesh", "sateesh"],
    "shyam": ["syam", "shyamal"],
    "sunil": ["suneel"],
    "swati": ["swathi", "swaty"],
    "usha": ["ushaa"],
    "vandana": ["vandhana"],
    "yogesh": ["yogeshwar"],
}


def _build() -> tuple[dict[str, str], dict[str, frozenset[str]]]:
    canon: dict[str, str] = {}
    sets: dict[str, set[str]] = {}
    for c, forms in _GROUPS.items():
        canon.setdefault(c, c)
        sets.setdefault(c, set()).add(c)
        for f in forms:
            canon.setdefault(f, c)
            sets.setdefault(f, set()).add(c)
    return canon, {k: frozenset(v) for k, v in sets.items()}


CANON, CANON_SETS = _build()


def canonical_given(name: str | None) -> str | None:
    """Fold a nickname or spelling variant to one canonical form (first listed for ambiguous ones)."""
    if not name:
        return name
    first, _, rest = name.partition(" ")
    c = CANON.get(first, first)
    return f"{c} {rest}".strip() if rest else c


def canon_set(name: str | None) -> frozenset[str]:
    """All canonical forms a given name could stand for, including itself."""
    if not name:
        return frozenset()
    first = name.split(" ", 1)[0]
    return CANON_SETS.get(first, frozenset((first,)))


# Street words folded to one short form (USPS style) so "Street" and "St" compare equal.
STREET_CANON = {
    "street": "st", "str": "st", "avenue": "ave", "av": "ave", "road": "rd", "drive": "dr",
    "lane": "ln", "court": "ct", "circle": "cir", "terrace": "ter", "boulevard": "blvd",
    "parkway": "pkwy", "place": "pl", "trail": "trl", "square": "sq", "plaza": "plz",
    "highway": "hwy", "park": "pk", "path": "pth", "apartment": "apt", "suite": "ste",
    "unit": "unit", "floor": "fl", "north": "n", "south": "s", "east": "e", "west": "w",
}

NAME_PLACEHOLDERS = {"unknown", "unk", "na", "n a", "none", "null", "test", "baby", "infant", "patient",
                     "missing", "notgiven", "not given", "x", "xx", "xxx"}
ADDRESS_PLACEHOLDERS = {"unknown", "unk", "na", "n a", "none", "null", "homeless", "no address", "missing",
                        "not given", "notgiven"}
HONORIFICS = {"mr", "mrs", "ms", "miss", "dr", "prof", "shri", "smt", "sri"}
