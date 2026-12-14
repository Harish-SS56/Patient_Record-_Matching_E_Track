"""Hand-written lookup tables used by the noise engine.

Nickname and phonetic tables are deliberately small and readable; extend them freely.
"""

# official name -> common short forms (applied only in that direction)
NICKNAMES_US = {
    "Alexander": ["Alex", "Xander"], "Alexandra": ["Alex", "Lexi"], "Andrew": ["Andy", "Drew"],
    "Anthony": ["Tony"], "Barbara": ["Barb", "Barbie"], "Benjamin": ["Ben", "Benny"],
    "Catherine": ["Cathy", "Kate", "Katie"], "Charles": ["Charlie", "Chuck"],
    "Christopher": ["Chris"], "Christine": ["Chris", "Christy"], "Daniel": ["Dan", "Danny"],
    "David": ["Dave", "Davey"], "Deborah": ["Debbie", "Deb"], "Dorothy": ["Dot", "Dottie"],
    "Edward": ["Ed", "Eddie", "Ted"], "Elizabeth": ["Liz", "Beth", "Betty", "Lizzie"],
    "Frances": ["Fran", "Frankie"], "Francis": ["Frank"], "Gregory": ["Greg"],
    "Henry": ["Hank"], "James": ["Jim", "Jimmy", "Jamie"], "Jennifer": ["Jen", "Jenny"],
    "Jessica": ["Jess", "Jessie"], "John": ["Jack", "Johnny"], "Jonathan": ["Jon", "Jonny"],
    "Joseph": ["Joe", "Joey"], "Joshua": ["Josh"], "Kathleen": ["Kathy", "Kate"],
    "Katherine": ["Kate", "Katie", "Kathy"], "Kathryn": ["Kate", "Katie", "Kathy"],
    "Kenneth": ["Ken", "Kenny"], "Lawrence": ["Larry"], "Margaret": ["Maggie", "Peggy", "Meg"],
    "Matthew": ["Matt"], "Michael": ["Mike", "Mikey"], "Michelle": ["Shelly", "Mich"],
    "Nicholas": ["Nick"], "Patricia": ["Pat", "Patty", "Trish"], "Patrick": ["Pat"],
    "Rebecca": ["Becky", "Becca"], "Richard": ["Rick", "Rich", "Dick"], "Robert": ["Bob", "Rob", "Bobby"],
    "Ronald": ["Ron", "Ronnie"], "Samantha": ["Sam"], "Samuel": ["Sam"], "Stephanie": ["Steph"],
    "Stephen": ["Steve"], "Steven": ["Steve"], "Susan": ["Sue", "Susie"], "Theodore": ["Ted", "Theo"],
    "Thomas": ["Tom", "Tommy"], "Timothy": ["Tim"], "Victoria": ["Vicky", "Tori"],
    "Virginia": ["Ginny"], "William": ["Will", "Bill", "Billy"], "Zachary": ["Zach"],
    "Abigail": ["Abby"], "Amanda": ["Mandy"], "Jacqueline": ["Jackie"], "Jeffrey": ["Jeff"],
    "Joanne": ["Jo"], "Madison": ["Maddy"], "Nathaniel": ["Nate"], "Pamela": ["Pam"],
    "Sandra": ["Sandy"], "Sarah": ["Sally"], "Teresa": ["Terri"], "Walter": ["Walt"],
}

NICKNAMES_IN = {
    "Venkatesh": ["Venky"], "Venkata": ["Venky"], "Venkatesan": ["Venky"],
    "Subramanian": ["Subbu", "Subra"], "Subramaniam": ["Subbu", "Subra"],
    "Lakshmi": ["Laxmi"], "Lakshman": ["Laxman"], "Krishnan": ["Krishna", "Kittu"],
    "Raghavendra": ["Raghu"], "Ramachandran": ["Ramu", "Chandra"], "Srinivasan": ["Srini", "Seenu"],
    "Srinivas": ["Srini", "Seenu"], "Mohammed": ["Mohammad", "Muhammad", "Md"],
    "Mohammad": ["Mohammed", "Muhammad", "Md"], "Muhammad": ["Mohammed", "Mohammad", "Md"],
    "Sunita": ["Suneeta"], "Anitha": ["Anita"], "Priyanka": ["Priya"], "Deepika": ["Deepa"],
    "Vijaya": ["Vijay"], "Balasubramanian": ["Balu", "Bala"], "Siddharth": ["Sid"],
    "Aishwarya": ["Aishu"], "Narayanan": ["Narayan"], "Rajesh": ["Raju"], "Ramesh": ["Ramu"],
    "Suresh": ["Suri"], "Mahesh": ["Mahi"], "Harish": ["Hari"], "Sundaram": ["Sundar"],
    "Gopalakrishnan": ["Gopal", "Gopi"], "Jayalakshmi": ["Jaya"], "Rajeshwari": ["Raji"],
    "Abdul": ["Abdool"], "Sanjay": ["Sanju"], "Prasad": ["Prasath"], "Kumar": ["Kumaar"],
    "Ravichandran": ["Ravi"], "Chandrasekhar": ["Chandra", "Shekar"], "Meenakshi": ["Meena"],
    "Sivakumar": ["Siva"], "Arvind": ["Arvindh"], "Rajendra": ["Raju", "Raj"], "Rajkumar": ["Raj"],
    "Manjunath": ["Manju"], "Nagaraj": ["Nagu"], "Gurpreet": ["Guri"], "Harpreet": ["Harry"],
}

# (regex, replacement) pairs that produce a plausible alternate spelling of the same name
PHONETIC_US = [
    (r"ph", "f"), (r"ck", "k"), (r"ie$", "y"), (r"y$", "ie"), (r"ey$", "y"), (r"son$", "sen"),
    (r"sen$", "son"), (r"ll", "l"), (r"tt", "t"), (r"ss", "s"), (r"nn", "n"), (r"ae", "e"),
    (r"ei", "ie"), (r"ie", "ei"), (r"th", "t"), (r"ow$", "ou"), (r"ee", "ea"), (r"er$", "ar"),
    (r"ah$", "a"), (r"a$", "ah"), (r"^cath", "kath"), (r"^kath", "cath"), (r"^kat", "cat"),
    (r"^cr", "kr"), (r"^ste(?=v)", "ste"), (r"ev", "ef"), (r"mm", "m"), (r"ough", "ow"),
]
PHONETIC_IN = [
    (r"aa", "a"), (r"a$", "ah"), (r"th", "t"), (r"sh", "s"), (r"v", "w"), (r"w", "v"),
    (r"ee", "i"), (r"i$", "y"), (r"oo", "u"), (r"kh", "k"), (r"dh", "d"), (r"bh", "b"),
    (r"ph", "f"), (r"ya$", "a"), (r"^mohd?", "muhammad"), (r"nn", "n"), (r"ll", "l"),
    (r"ai", "ay"), (r"ou", "u"), (r"ar$", "ara"), (r"th", "tth"), (r"tt", "t"),
]

# Keyboard neighbours for plausible substitution typos
KEY_NEIGHBOURS = {
    "a": "sqwz", "b": "vghn", "c": "xdfv", "d": "serfcx", "e": "wsdr", "f": "drtgvc", "g": "ftyhbv",
    "h": "gyujnb", "i": "ujko", "j": "huikmn", "k": "jiolm", "l": "kop", "m": "njk", "n": "bhjm",
    "o": "iklp", "p": "ol", "q": "wa", "r": "edft", "s": "awedxz", "t": "rfgy", "u": "yhji",
    "v": "cfgb", "w": "qase", "x": "zsdc", "y": "tghu", "z": "asx",
}

# Street-suffix abbreviations used by the front-desk system
STREET_ABBR = {
    "Street": "St", "Avenue": "Ave", "Road": "Rd", "Drive": "Dr", "Lane": "Ln", "Court": "Ct",
    "Circle": "Cir", "Terrace": "Ter", "Boulevard": "Blvd", "Parkway": "Pkwy", "Place": "Pl",
    "Trail": "Trl", "Square": "Sq", "Plaza": "Plz", "Highway": "Hwy", "Way": "Way",
    "Park": "Pk", "Path": "Pth", "Nagar": "Ngr", "Apartment": "Apt",
}

# Fictional insurance payer prefixes
PAYERS = {
    "US": ["UHC", "BCB", "AET", "CIG", "HUM", "KAI", "MCR", "MCD", "ANT", "MOL"],
    "IN": ["STR", "NIV", "HDF", "ICI", "BAJ", "CAR", "NIA", "UIC"],
}
