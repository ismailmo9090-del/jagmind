"""Build JagMind's book-knowledge corpus from open sources.

Owner order: preload real knowledge (coding / programming / ethical
hacking / cybersecurity / IT / business first, real life and how
people think alongside) instead of making the mind learn every word
from scratch. Honest engineering: no fabricated crore of junk --
two real, licensed sources, filtered hard, sized to what the free
tier can actually carry (see corpus.py for the runtime side).

Sources (verified 2026-12-24):
  * ConceptNet 5.7 assertions -- CC BY-SA 4.0 (some CC BY 4.0).
    https://github.com/commonsense/conceptnet5/wiki/Downloads
    Attribution + share-alike apply to the shipped corpus artifact.
  * Princeton WordNet 3.0 -- permissive licence, copyright notice
    must ship with copies (see corpus/NOTICE in the artifact meta).
    WordNet 3.0 Copyright 2006 by Princeton University.

Usage (build machine only; NOT a runtime dependency):
  python corpus_build.py --conceptnet corpus_src/conceptnet.csv.gz \
      --wordnet corpus_src/WNdb-3.0.tar.gz --out corpus.json.gz \
      [--nodes 76000] [--edges 220000] [--relations 160000]

Deterministic: same inputs -> same artifact (sorted, seeded ties).
Concepts are single tokens (hyphenated compounds allowed); phrases
the task tokenizer can never light are dropped, however numerous.
"""
import argparse, functools, gzip, json, math, re, sys, tarfile
from collections import Counter, defaultdict

sys.path.insert(0, ".")
from meaning import is_concept, is_meta, NON_CONCEPT, FIELD_LEXICON

# Domain seed lexicons: generic field vocabulary used to (a) tag
# fields and (b) boost selection near the owner's priority fields.
# These are field markers, not answers and not owner examples.
SEEDS = {
 "tech": """python javascript java programming code coding software
  algorithm algorithms data database databases server servers api
  apis function functions variable variables loop loops array arrays
  list lists dictionary string strings integer boolean class classes
  object objects method methods compiler interpreter runtime debug
  debugging error errors exception exceptions syntax library libraries
  framework frameworks frontend backend fullstack developer developers
  engineer engineers computer computers laptop laptops internet web
  website websites application applications app apps mobile android
  linux windows git github repository repositories commit commits
  branch branches merge deployment deploy docker container containers
  cloud hosting domain domains hosting cache caching queue queues
  thread threads process processes memory cpu gpu network networks
  protocol protocols http https tcp dns ip address addresses port
  ports socket sockets json xml sql query queries table tables
  index indexes schema schemas migration migrations testing tests
  unittest automation script scripts terminal command commands
  shell bash keyboard monitor monitors screen screens battery
  charger chargers device devices smartphone smartphones tablet
  tablets camera cameras video videos audio image images file files
  folder folders download downloads upload uploads storage backup
  backups sync account accounts login logins password passwords
  user users username usernames email emails message messages chat
  chats notification notifications settings profile profiles search
  searches browser browsers tab tabs window windows button buttons
  design designs interface interfaces experience ux ui prototype
  prototypes wireframe layout layouts color colors font fonts
  responsive accessibility performance optimization latency bandwidth
  throughput scalability reliability availability monitoring logging
  logs metrics analytics dashboard dashboards report reports chart
  charts graph graphs visualization machine-learning artificial-
  intelligence neural-network deep-learning model models training
  dataset datasets prediction predictions classification regression
  clustering embedding embeddings token tokens prompt prompts llm
  chatbot chatbots agent agents automation robotics sensor sensors
  iot embedded firmware hardware circuit circuits voltage current
  signal signals frequency frequencies antenna antennas satellite
  satellites gps bluetooth wifi ethernet router routers modem
  modems printer printers scanner scanners projector projectors
  programmer parser motherboard microcode groupware fileserver
  data-structure search-engine operating-system computer-science
  virtual-reality blockchain cryptocurrency user-interface recursion
  iteration constant constants subroutine subroutines instance instances
  inheritance polymorphism encapsulation abstraction abstractions module
  modules runtimes compilers interpreters profiler profilers linker
  linkers loader loaders assembler assemblers bytecode opcode opcodes
  register registers stack stacks heap heaps pointer tuple tuples
  dictionaries deque deques vertex vertices hashtable hashtables
  traversal traversals recursions memoization caches buffer buffers
  stream streams packet datagram switches hubs fiber optics receiver
  receivers transmitter transmitters actuator actuators microcontroller
  microcontrollers processor processors motherboards bios kernel kernels
  bootloader bootloaders filesystem filesystems directory directories
  spreadsheet spreadsheets presentation presentations replication
  replications clusters subdomain subdomains ftp smtp imap udp url urls
  uri sdk cli gui devops pipeline pipelines deployments codebase
  codebases terminals shells macos ios desktop desktops keyboards
  microphone microphones headphone headphones earphone earphones
  batteries adapter adapters cable cables connector connectors usb nfc
  accelerometer gyroscope gyroscopes compass compasses barometer
  barometers thermometer thermometers hygrometer hygrometers serverless
  microservice kubernetes emulator emulators simulator simulators
  transpiler bundler bundlers minifier linter formatter tracer tracers
  logger loggers telemetry visualisation visualisations visualizations
  flowchart flowcharts wireframes mockup mockups storyboard storyboards
  usability accessibilities responsiveness latencies throughputs
  bandwidths availabilities durability""",
 "cyber": """cybersecurity security hacking hacker hackers ethical-
  hacking penetration pentesting vulnerability vulnerabilities
  exploit exploits malware virus viruses trojan ransomware spyware
  phishing scam scams fraud frauds otp password passwords
  authentication authorization encryption decryption cipher ciphers
  hash hashes hashing firewall firewalls antivirus vpn vpns proxy
  proxies anonymity privacy breach breaches leak leaks leaked
  attacker attackers attack attacks threat threats risk risks
  defense defenses detection intrusion intrusions forensics incident
  incidents response audit audits compliance policy policies access
  permissions privilege privileges escalation injection sql-injection
  xss csrf ssrf rce payload payloads shellcode backdoor backdoors
  rootkit rootkits keylogger keyloggers brute-force dictionary-
  attack rainbow-table salt salts bcrypt token tokens session
  sessions cookie cookies certificate certificates ssl tls https
  public-key private-key signature signatures verification verify
  identity identities biometric biometrics fingerprint fingerprints
  face-recognition two-factor multifactor recovery lock locks
  unlock sim-swap social-engineering pretexting baiting tailgating
  shoulder-surfing dumpster-diving reconnaissance scanning nmap
  wireshark metasploit burp kali linux terminal ports services
  banner fingerprinting enumeration exploitation post-exploitation
  persistence lateral-movement exfiltration command-and-control
  botnet botnets ddos dos flooding spoofing sniffing man-in-the-
  middle mitm arp dns-poisoning cache-poisoning session-hijacking
  clickjacking tabnabbing typosquatting homograph unicode unicode-
  attack supply-chain dependency dependencies package packages
  typosquat malicious code-review static-analysis dynamic-analysis
  fuzzing fuzzers sandbox sandboxes virtualization container-
  escape privilege-separation least-privilege zero-trust defense-
  in-depth hardening patch patches patching update updates
  vulnerability-scanner siem soc analyst analysts alert alerts
  log logs monitoring threat-intelligence indicators ioc iocs
  malware-analysis reverse-engineering disassembly debugger
  debuggers assembly binary binaries executable executables
  cryptovirus scareware bootkit access-code back-door adware
  cyberattack cybercrime identity-theft antimalware tokenization
  passcode passphrase credential credentials keypair keystore leakage
  infiltration interception fraudster fraudsters scammer scammers
  spammer spammers zombie beacon beacons header headers injections
  deadlock deserialization serialization jailbreak hypervisor
  hypervisors containerization microsegmentation endpoint endpoints
  workstation workstations obfuscation steganography watermark
  watermarks honeypot honeypots honeynet decoy decoys adversary
  adversaries defender defenders responder responders triage
  containment eradication remediation mitigation mitigations dropper
  droppers stager stagers implant implants trojans worm worms mule
  mules perimeter perimeters segmentation""",
 "business": """business businesses shop shops store stores market
  markets customer customers client clients sale sales selling
  sold buy buying buyer buyers seller sellers price prices pricing
  cost costs profit profits loss losses revenue revenues income
  incomes expense expenses budget budgets money cash credit credits
  debit debits loan loans bank banks banking account accounts
  savings saving investment investments investor investors stock
  stocks share shares equity equities dividend dividends interest
  rates rate tax taxes gst invoice invoices bill bills payment
  payments salary salaries wage wages job jobs career careers
  work working worker workers employee employees employer employers
  company companies startup startups founder founders entrepreneur
  entrepreneurs venture ventures funding fundings capital capitals
  pitch pitches product products service services brand brands
  branding marketing advertisement advertisements advertising ad
  ads campaign campaigns promotion promotions discount discounts
  offer offers deal deals negotiation negotiations contract
  contracts agreement agreements partnership partnerships supplier
  suppliers inventory inventories stock-out delivery deliveries
  shipping logistics warehouse warehouses retail wholesale
  distributor distributors franchise franchises rent rents lease
  leases property properties land lands building buildings office
  offices location locations footfall traffic conversion
  conversions retention churn acquisition referral referrals
  review reviews rating ratings feedback feedbacks complaint
  complaints support supports warranty warranties return returns
  refund refunds exchange exchanges quality qualities quantity
  quantities demand demands supply supplies competition competitors
  competitor monopoly monopolies niche niches segment segments
  audience audiences demographics psychographics positioning
  differentiation value values proposition propositions strategy
  strategies planning plans goal goals target targets growth
  scaling scale scales expansion expansions diversification
  risk risks insurance insurances premium premiums claim claims
  policy policies nominee nominees protection protections security
  securities retirement pensions pension health-insurance term-
  insurance life-insurance mutual-fund mutual-funds sip sips
  portfolio portfolios asset assets liability liabilities balance-
  sheet cash-flow cashflow profit-margin margins markup markups
  breakeven break-even turnover turnovers valuation valuations
  acquisition acquisitions merger mergers ipo ipos listing
  listings shareholder shareholders board boards director directors
  manager managers management managements leadership leaders team
  teams hiring hires recruitment recruitments interview interviews
  training trainings onboarding culture cultures productivity
  performance performances appraisal appraisals incentive
  incentives bonus bonuses commission commissions upi fintech
  commerce shopping earnings bargain purchase resale payout
  taxation payroll procurement wholesaler retailer marketplace
  market-research margin rebate rebates coupon coupons voucher
  vouchers loyalty loyalties affiliate affiliates royalty royalties
  licence licences license licenses franchisor franchisors franchisee
  franchisees wholesalers retailers manufacturer manufacturers producer
  producers consumer consumers prospect leads funnel funnels retentions
  churns payrolls allowance allowances reimbursement reimbursements
  receipt receipts billings ledger ledgers journal journals accountancy
  bookkeeper bookkeepers vat excise tariff tariffs subsidy grant grants
  mortgage mortgages overdraft overdrafts deposit deposits withdrawal
  withdrawals stakeholder stakeholders bond bonds fund funds cofounder
  cofounders executive executives chairman treasurer treasurers
  committee agenda agendas tender tenders bid bids quotation quotations
  estimate estimates forecast forecasts projection projections tactic
  tactics stockroom stockrooms shipment shipments dispatch trademark
  trademarks patent patents copyright copyrights publicity sponsorship
  sponsorships endorsement endorsements influencer influencers oligopoly
  oligopolies cartel cartels takeover takeovers buyout buyouts
  divestiture spin-off joint-venture alliance alliances collaboration
  collaborations clause clauses guarantee guarantees annuity annuities
  retirements gratuity gratuities reorganization liquidation bankruptcy
  insolvency solvency liquidity profitability competitiveness depreciation
  amortisation amortization accrual accruals payable payables freight
  freights cargo cargoes brokerage brokerages reinsurance reinsurances
  underwriter underwriters actuary actuaries collateral collaterals
  guarantor guarantors debtor debtors creditor creditors borrower
  borrowers lender lenders depositor depositors bondholder bondholders
  debenture debentures prospectus prospectuses redemption redemptions
  dilution dilutions warrant warrants swaps hedges arbitrage speculation
  speculations diversifications allocation benchmark""",
 "people": """people person persons human humans man men woman women
  boy boys girl girls child children baby babies parent parents
  mother mothers father fathers family families friend friends
  friendship friendships relationship relationships marriage
  marriages husband husbands wife wives brother brothers sister
  sisters neighbour neighbours community communities society
  societies crowd crowds group groups leader leaders follower
  followers teacher teachers student students doctor doctors
  patient patients farmer farmers worker workers shopkeeper
  shopkeepers customer customers stranger strangers guest guests
  host hosts visitor visitors audience audiences public publics
  citizen citizens voter voters politician politicians police
  judge judges lawyer lawyers engineer engineers artist artists
  writer writers singer singers actor actors player players
  coach coaches mentor mentors guide guides expert experts
  beginner beginners professional professionals amateur amateurs
  adult adults teenager teenagers youth youths elder elders
  senior seniors junior juniors boss bosses colleague colleagues
  partner partners teammate teammates opponent opponents rival
  rivals enemy enemies hero heroes villain villains victim victims
  witness witnesses survivor survivors volunteer volunteers
  donor donors recipient recipients beneficiary beneficiaries
  owner owners tenant tenants landlord landlords driver drivers
  rider riders passenger passengers pedestrian pedestrians
  traveller travellers tourist tourists pilgrim pilgrims devotee
  devotees believer believers skeptic skeptics thinker thinkers
  dreamer dreamers creator creators maker makers builder builders
  seller sellers buyer buyers trader traders merchant merchants
  artisan artisans craftsman craftsmen labourer labourers
  servant servants master masters king kings queen queens prince
  princes princess princesses soldier soldiers officer officers
  guard guards watchman watchmen cleaner cleaners cook cooks
  waiter waiters barber barbers tailor tailors plumber plumbers
  electrician electricians mechanic mechanics carpenter carpenters
  painter painters mason masons vendor vendors hawker hawkers""",
 "mind": """mind minds brain brains thought thoughts thinking think
  thinks idea ideas imagination imaginations imagine imagines
  memory memories remember remembers forgetting forget forgets
  attention attentions focus focuses concentration concentrations
  distraction distractions awareness consciousness subconscious
  unconscious dream dreams dreaming sleep sleeps insomnia
  curiosity curiosities wonder wonders question questions answer
  answers doubt doubts certainty certainties belief beliefs
  opinion opinions judgment judgments decision decisions choice
  choices intention intentions motivation motivations desire
  desires wish wishes hope hopes fear fears anxiety anxieties
  anger angers sadness happiness joy joys love loves hate hates
  jealousy jealousies envy envies pride prides shame shames guilt
  guilts regret regrets gratitude gratitudes compassion
  compassions empathy empathies sympathy sympathies kindness
  kindnesses cruelty cruelties honesty dishonesty trust trusts
  distrust suspicion suspicions confidence confidences insecurity
  insecurities self-esteem esteem respect respects disrespect
  admiration admirations contempt contempts disgust disgusts
  boredom boredoms excitement excitements calm calms peace
  peaces stress stresses tension tensions relaxation relaxations
  habit habits routine routines discipline disciplines willpower
  patience patiences impatience impulsiveness impulsivity
  creativity creativities originality insight insights intuition
  intuitions logic logics reasoning reasonings argument arguments
  evidence evidences proof proofs truth truths lie lies lying
  deception deceptions manipulation manipulations persuasion
  persuasions influence influences bias biases prejudice
  prejudices stereotype stereotypes assumption assumptions
  expectation expectations prediction predictions anticipation
  anticipations surprise surprises shock shocks confusion
  confusions clarity clarities understanding understandings
  knowledge knowledges wisdom wisdoms ignorance ignorances
  learning learnings teaching teachings education educations
  intelligence intelligences genius geniuses talent talents
  skill skills ability abilities capability capabilities
  potential potentials growth growths development developments
  maturity maturities childhood adulthood adolescence senescence
  personality personalities character characters temperament
  temperaments mood moods emotion emotions feeling feelings
  sentiment sentiments attitude attitudes behaviour behaviours
  behavior behaviors psychology psychologies psychiatry therapy
  therapies counselling counseling meditation meditations yoga
  mindfulness mindful breathing breathings exercise exercises
  health healths wellness fitness diet diets nutrition nutritions
  addiction addictions recovery recoveries trauma traumas grief
  griefs loneliness lonelinesses belonging belongings acceptance
  acceptances rejection rejections approval approvals validation
  validations recognition recognitions fame fames reputation
  reputations status statuses power powers authority authorities
  freedom freedoms independence independences dependence
  dependencies responsibility responsibilities duty duties right
  rights justice justices fairness unfairness equality
  inequalities liberty liberties dignity dignities honour honors
  shame honour""",
 "life": """life lives living live lives home homes house houses
  room rooms kitchen kitchens bedroom bedrooms bathroom bathrooms
  door doors window windows wall walls roof roofs floor floors
  street streets road roads lane lanes village villages town
  towns city cities district districts state states country
  countries world worlds earth earths sky skies sun suns moon
  moons star stars rain rains cloud clouds wind winds storm
  storms flood floods drought droughts heat heats cold colds
  winter winters summer summers monsoon monsoons season seasons
  morning mornings evening evenings night nights day days week
  weeks month months year years time times hour hours minute
  minutes second seconds today tomorrow yesterday future futures
  past pasts present presents food foods rice wheat bread breads
  milk milks tea teas coffee coffees water waters fruit fruits
  vegetable vegetables meat meats egg eggs fish fishes sweet
  sweets salt salts sugar sugars oil oils spice spices meal
  meals breakfast breakfasts lunch lunches dinner dinners hunger
  hungers thirst thirsts appetite appetites taste tastes smell
  smells sound sounds voice voices language languages word words
  sentence sentences story stories song songs music musics film
  films book books newspaper newspapers letter letters photo
  photos picture pictures cloth clothes shirt shirts pant pants
  shoe shoes dress dresses cap caps bag bags watch watches
  phone phones cycle cycles bike bikes car cars bus buses train
  trains auto autos rickshaw rickshaws boat boats aeroplane
  aeroplanes journey journeys travel travels trip trips holiday
  holidays festival festivals wedding weddings birthday birthdays
  funeral funerals prayer prayers temple temples mosque mosques
  church churches gurudwara gurudwaras god gods religion
  religions faith faiths ritual rituals custom customs tradition
  traditions culture cultures festival celebrations celebration
  market markets bazaar bazaars fair fairs mela melas shop shops
  school schools college colleges hospital hospitals clinic
  clinics pharmacy pharmacies bank banks post-office station
  stations airport airports park parks garden gardens field
  fields farm farms crop crops seed seeds soil soils irrigation
  irrigations harvest harvests animal animals cow cows buffalo
  buffaloes goat goats dog dogs cat cats bird birds fish fishes
  tree trees plant plants flower flowers grass grasses leaf
  leaves root roots branch branches""",
}
SEED_FIELD = {}
for _f in ("cyber", "business", "tech", "people", "mind", "life"):
    for _w in re.sub(r"-\s*\n\s*", "-", SEEDS[_f]).split():
        SEED_FIELD.setdefault(_w, _f)
for _w, _f in FIELD_LEXICON.items():
    SEED_FIELD.setdefault(_w, _f)
DOMAIN_BOOST = {"tech": 2.2, "cyber": 2.6, "business": 2.0,
                "people": 1.6, "mind": 1.6, "life": 1.3}

CN_REL = {
    "IsA": "isa", "PartOf": "part", "HasA": "has",
    "HasProperty": "property", "Causes": "cause",
    "Antonym": "opposite", "Synonym": "similar",
    "SimilarTo": "similar", "RelatedTo": "related",
    "UsedFor": "used-for", "CapableOf": "capable",
    "AtLocation": "location", "HasSubevent": "subevent",
    "HasPrerequisite": "requires", "MotivatedByGoal": "goal",
    "ObstructedBy": "blocked-by", "Desires": "desires",
    "CreatedBy": "created-by", "DefinedAs": "similar",
    "SymbolOf": "symbol", "MannerOf": "manner",
    "LocatedNear": "near", "ReceivesAction": "receives",
    "CausesDesire": "causes-desire", "HasContext": "context",
}
WN_LEX = {  # WordNet lexicographer file number -> field
    3: "nature", 4: "tech", 5: "mind", 6: "health", 7: "mind",
    8: "mind", 9: "life", 10: "feelings", 11: "life",
    12: "people", 13: "life", 14: "mind", 15: "general",
    16: "people", 17: "science", 18: "nature", 19: "business",
    20: "general", 21: "science", 22: "mind", 23: "general",
    24: "feelings", 25: "nature", 26: "life", 27: "health",
    28: "general", 29: "mind", 30: "people", 31: "sport",
    32: "life", 33: "life", 34: "art", 35: "feelings",
    36: "life", 37: "mind", 38: "business", 39: "people",
    40: "general", 41: "nature", 42: "general", 43: "general",
    44: "general",
}
WN_PTR = {"@": "isa", "@i": "isa", "~": "kind", "~i": "kind",
          "#m": "part", "#s": "part", "#p": "part",
          "%m": "has-part", "%s": "has-part", "%p": "has-part",
          "!": "opposite", "&": "similar", "=": "property",
          "+": "derived", ">": "cause", "*": "entails",
          "^": "related", ";c": "context", "-c": "context"}

# ConceptNet repeats the same lemmas millions of times;
# caching clean() is output-identical and cuts build time
# several-fold (build machine only, never runtime).
@functools.lru_cache(maxsize=None)
def clean(word):
    w = word.strip().lower().replace("_", "-").replace("'", "")
    if not (3 <= len(w) <= 32):
        return None
    if not re.fullmatch(r"[a-z]+(?:-[a-z]+){0,2}", w):
        return None
    if is_meta(w) or w in NON_CONCEPT:
        return None
    if not is_concept(w) and w not in SEED_FIELD:
        return None
    return w

def parse_wordnet(path):
    """lemma -> {field votes, freq}; relations between lemmas."""
    fields, freq, rels = defaultdict(Counter), Counter(), []
    syn_lemmas = {}
    with tarfile.open(path) as tf:
        for name in ("dict/data.noun", "dict/data.verb",
                     "dict/data.adj"):
            raw = tf.extractfile(name).read().decode("utf-8", "ignore")
            for line in raw.splitlines():
                if line.startswith(" "):
                    continue
                head, _, _gloss = line.partition("|")
                p = head.split()
                if len(p) < 5:
                    continue
                offset, lex, pos, w_cnt = p[0], int(p[1]), p[2], int(p[3], 16)
                lemmas, i = [], 4
                for _ in range(w_cnt):
                    lemma, lex_id = p[i], p[i + 1]; i += 2
                    lemmas.append(lemma)
                p_cnt = int(p[i]); i += 1
                ptrs = []
                for _ in range(p_cnt):
                    sym, t_off, t_pos, srctgt = p[i:i + 4]; i += 4
                    ptrs.append((sym, t_off, t_pos, srctgt))
                cleaned = []
                for lemma in lemmas:
                    proper = lemma[:1].isupper()
                    w = clean(lemma)
                    if w and not (proper and w not in SEED_FIELD):
                        cleaned.append(w)
                        fields[w][WN_LEX.get(lex, "general")] += 1
                syn_lemmas[(pos, offset)] = cleaned
                # synonym clique (capped) + typed pointers resolved
                # in a second pass via syn_lemmas
                for a in cleaned[:4]:
                    for b in cleaned[:4]:
                        if a < b:
                            rels.append((a, "similar", b, 1.0, "wordnet"))
                for sym, t_off, t_pos, srctgt in ptrs:
                    rel = WN_PTR.get(sym)
                    if not rel:
                        continue
                    src = int(srctgt[:2], 16); tgt = int(srctgt[2:], 16)
                    rels.append(("__ptr__", rel, (pos, offset, src),
                                 (t_pos, t_off, tgt), "wordnet"))
        for name in ("dict/index.noun", "dict/index.verb",
                     "dict/index.adj"):
            raw = tf.extractfile(name).read().decode("utf-8", "ignore")
            for line in raw.splitlines():
                if line.startswith(" "):
                    continue
                p = line.split()
                if len(p) < 3:
                    continue
                w = clean(p[0])
                if w:
                    # sense count as a weak frequency proxy
                    freq[w] += int(p[2]) if p[2].isdigit() else 1
    out = []
    for a, rel, b, w, src in rels:
        if a == "__ptr__":
            _p, off, si = b; tp, toff, ti = w
            srcs = syn_lemmas.get((_p, off), [])
            tgts = syn_lemmas.get((tp, toff), [])
            a_list = [srcs[si - 1]] if 0 < si <= len(srcs) else srcs[:2]
            b_list = [tgts[ti - 1]] if 0 < ti <= len(tgts) else tgts[:2]
            for x in a_list:
                for y in b_list:
                    if x != y:
                        out.append((x, rel, y, 1.0, "wordnet"))
        else:
            out.append((a, rel, b, w, src))
    return fields, freq, out

def parse_conceptnet(path):
    rels, deg = [], Counter()
    kept = 0
    with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            _uri, rel_uri, start, end, meta = parts[:5]
            rel = CN_REL.get(rel_uri.rsplit("/", 1)[-1])
            if not rel:
                continue
            if not (start.startswith("/c/en/") and
                    end.startswith("/c/en/")):
                continue
            a = clean(start[6:].split("/")[0])
            b = clean(end[6:].split("/")[0])
            # ConceptNet hyphenated nodes are mostly verb phrases
            # (go-to-mall, have-money, forget-things), not concepts;
            # only curated compounds survive. WordNet hyphenated
            # lemmas are real compounds and stay.
            if a and "-" in a and a not in SEED_FIELD:
                a = None
            if b and "-" in b and b not in SEED_FIELD:
                b = None
            if not a or not b or a == b:
                continue
            try:
                w = float(json.loads(meta).get("weight", 1.0))
            except Exception:
                w = 1.0
            if w < 1.0:
                continue
            rels.append((a, rel, b, min(w, 4.0), "conceptnet"))
            deg[a] += 1; deg[b] += 1; kept += 1
    print(f"conceptnet kept {kept} assertions, "
          f"{len(deg)} concepts", flush=True)
    return rels, deg

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conceptnet", required=True)
    ap.add_argument("--wordnet", required=True)
    ap.add_argument("--out", default="corpus.json.gz")
    ap.add_argument("--nodes", type=int, default=76000)
    ap.add_argument("--edges", type=int, default=220000)
    ap.add_argument("--relations", type=int, default=160000)
    args = ap.parse_args()

    wn_fields, wn_freq, wn_rels = parse_wordnet(args.wordnet)
    print(f"wordnet: {len(wn_fields)} lemmas, "
          f"{len(wn_rels)} relations", flush=True)
    cn_rels, cn_deg = parse_conceptnet(args.conceptnet)

    # merged relation pool, strongest evidence per typed triple
    pool = {}
    for a, rel, b, w, src in wn_rels + cn_rels:
        key = (a, rel, b)
        cur = pool.get(key)
        if cur is None or w > cur[0]:
            pool[key] = (w, src)
    deg = Counter()
    for (a, _r, b) in pool:
        deg[a] += 1; deg[b] += 1
    print(f"merged pool: {len(pool)} typed relations, "
          f"{len(deg)} concepts", flush=True)

    # field per concept: seed lexicon > WordNet vote > neighbour vote
    field = {}
    for w in deg:
        if w in SEED_FIELD:
            field[w] = SEED_FIELD[w]
        elif wn_fields.get(w):
            field[w] = wn_fields[w].most_common(1)[0][0]
    votes = defaultdict(Counter)
    for (a, _r, b), (w, _s) in pool.items():
        if a in field and b not in field:
            votes[b][field[a]] += w
        if b in field and a not in field:
            votes[a][field[b]] += w
    for w, v in votes.items():
        top, score = v.most_common(1)[0]
        if score >= 2.0:
            field[w] = top
    # Priority-field neighbourhoods relabel weak tags: a word
    # keeping strong company with cyber/tech/business seeds is
    # that field, whatever a lexicographer file called it. Two
    # evidence rules, unioned: raw seed-neighbour weight, and
    # distinct-seed affinity with relation weights (isa/similar
    # speak louder than location/context). Naive multi-hop
    # propagation was measured and rejected -- it floods through
    # hubs (virus -> chemistry -> the world) and labelled-
    # neighbour expansion samples were taxonomy junk.
    dvotes = defaultdict(Counter)
    for (a, _r, b), (w, _s) in pool.items():
        fa, fb = SEED_FIELD.get(a), SEED_FIELD.get(b)
        if fa in DOMAIN_BOOST:
            dvotes[b][fa] += w
        if fb in DOMAIN_BOOST:
            dvotes[a][fb] += w
    for w, v in dvotes.items():
        if w in SEED_FIELD:
            continue
        top, score = v.most_common(1)[0]
        total = sum(v.values())
        if score >= 3.0 and score / total >= 0.5:
            field[w] = top
    rel_w = {"isa": 1.0, "similar": 1.0, "kind": 0.9, "part": 0.8,
             "has-part": 0.8, "has": 0.7, "used-for": 0.9,
             "capable": 0.8, "property": 0.6, "derived": 0.7,
             "cause": 0.6, "requires": 0.8, "goal": 0.7,
             "context": 0.4, "related": 0.5, "location": 0.3,
             "near": 0.3, "opposite": 0.4, "desires": 0.5,
             "blocked-by": 0.6, "subevent": 0.6, "manner": 0.5,
             "symbol": 0.5, "created-by": 0.6, "receives": 0.5,
             "entails": 0.7, "causes-desire": 0.5}
    best_seed_link = {}
    for (a, r, b), (w, _s) in pool.items():
        for x, y in ((a, b), (b, a)):
            f = SEED_FIELD.get(y)
            if f in DOMAIN_BOOST and x not in SEED_FIELD:
                k = (x, f, y)
                v = rel_w.get(r, 0.5) * min(w, 2.0)
                if v > best_seed_link.get(k, 0):
                    best_seed_link[k] = v
    affinity = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))
    for (x, f, _y), v in best_seed_link.items():
        e = affinity[x][f]
        e[0] += 1
        e[1] += v
    protected = {"tech", "cyber", "business"}
    for w, per_field in affinity.items():
        top, (n_seeds, score) = max(per_field.items(),
                                     key=lambda kv: kv[1][1])
        total = sum(v[1] for v in per_field.values())
        share = score / total if total else 0
        if not ((n_seeds >= 2 and score >= 1.4 and share >= 0.45)
                or (n_seeds >= 1 and score >= 2.4 and share >= 0.6)):
            continue
        cur = field.get(w, "general")
        if cur in protected and top not in protected:
            continue
        if cur in protected and top != cur and \
                not (n_seeds >= 3 or score >= 3.0):
            continue
        field[w] = top
    for w in deg:
        field.setdefault(w, "general")

    # domain proximity: distance from priority seeds in the graph
    adj = defaultdict(set)
    for (a, _r, b) in pool:
        adj[a].add(b); adj[b].add(a)
    prox = {}
    frontier = [w for w, f in SEED_FIELD.items()
                if f in DOMAIN_BOOST and w in deg]
    for w in frontier:
        prox[w] = 0
    for dist in (1, 2):
        nxt = []
        for w in frontier:
            for nb in adj[w]:
                if nb not in prox:
                    prox[nb] = dist; nxt.append(nb)
        frontier = nxt

    def score(w):
        s = math.log1p(deg[w]) * 2.0 + math.log1p(wn_freq[w])
        f = field[w]
        if w in SEED_FIELD:
            s += 6.0
        if f in DOMAIN_BOOST:
            s += DOMAIN_BOOST[f] * (3.0 if prox.get(w, 9) <= 1
                                    else 1.6 if prox.get(w, 9) == 2
                                    else 0.6)
        per_field = affinity.get(w)
        if per_field:
            top, (_n, aff) = max(per_field.items(),
                                  key=lambda kv: kv[1][1])
            share = aff / sum(v[1] for v in per_field.values())
            s += DOMAIN_BOOST[top] * min(1.6, aff / 2.5) * share
        if "-" in w:
            s -= 0.4
        if len(w) > 16:
            s -= 0.5
        return s

    ranked = sorted(deg, key=lambda w: (-score(w), w))
    keep = set()
    # Reserve room for the owner's priority fields first; degree
    # alone fills the corpus with everyday nouns and starves
    # coding/cyber vocabulary, which is sparser in both sources.
    quota = {"cyber": 3000, "tech": 13000, "business": 10000,
             "people": 7000, "mind": 8000}
    for f, q in quota.items():
        taken = 0
        for w in ranked:
            if taken >= q:
                break
            if field[w] == f and w not in keep:
                keep.add(w); taken += 1
    caps = {"mind": 12000, "life": 12000, "health": 7000,
            "general": 14000, "nature": 4000, "feelings": 3200,
            "science": 3200}
    kept_field = Counter(field[w] for w in keep)
    for w in ranked:
        if len(keep) >= args.nodes:
            break
        if w in keep or kept_field[field[w]] >= caps.get(field[w],
                                                         10 ** 9):
            continue
        keep.add(w); kept_field[field[w]] += 1
    for w in ranked:  # caps bind only while alternatives exist
        if len(keep) >= args.nodes:
            break
        keep.add(w)
    keep |= {w for w in SEED_FIELD if w in deg}
    # every kept concept needs at least one kept neighbour to be
    # reachable; drop isolates after edge selection below
    print(f"selected {len(keep)} concepts", flush=True)

    # typed relations among kept, strongest first
    def _prio(w):
        return field[w] in DOMAIN_BOOST or w in SEED_FIELD
    rel_ranked = sorted(
        ((w, a, r, b, s) for (a, r, b), (w, s) in pool.items()
         if a in keep and b in keep),
        key=lambda x: (-(x[0] + (0.6 if _prio(x[1]) or _prio(x[3])
                                 else 0)), x[1], x[2], x[3]))
    relations = rel_ranked[:args.relations]

    # undirected edges: best weight per pair, degree-capped greedy
    pair_w = {}
    for w, a, _r, b, _s in rel_ranked:
        key = (a, b) if a < b else (b, a)
        if w > pair_w.get(key, 0):
            pair_w[key] = w
    # priority endpoints win edge budget too: fewer priority
    # isolates dropped at the connected filter, denser domain
    # subgraph for retrieval, same total edge budget
    edge_ranked = sorted(
        pair_w.items(),
        key=lambda kv: (-(kv[1] + (0.5 if _prio(kv[0][0])
                                   or _prio(kv[0][1]) else 0)),
                        kv[0]))
    degree = Counter(); edges = []
    for (a, b), w in edge_ranked:
        if len(edges) >= args.edges:
            break
        cap_a = 34 if a in SEED_FIELD else 24 if _prio(a) else 16
        cap_b = 34 if b in SEED_FIELD else 24 if _prio(b) else 16
        if degree[a] >= cap_a or degree[b] >= cap_b:
            continue
        edges.append((a, b, round(0.35 + 0.35 * min(w, 3.5), 3)))
        degree[a] += 1; degree[b] += 1
    connected = {x for e in edges for x in e[:2]}
    nodes = sorted(connected | {w for w in SEED_FIELD if w in deg})
    idx = {w: i for i, w in enumerate(nodes)}
    src_of = {}
    for _w, a, _r, b, s in relations:
        src_of.setdefault(a, s); src_of.setdefault(b, s)

    artifact = {
        "version": 2,
        "sources": [
            "ConceptNet 5.7 (CC BY-SA 4.0; some assertions CC BY 4.0) "
            "https://conceptnet.io",
            "WordNet 3.0 Copyright 2006 by Princeton University. "
            "All rights reserved. (permissive licence, notice "
            "retained)"],
        "fields": sorted({field[w] for w in nodes}),
        "field_counts": dict(Counter(field[w] for w in nodes)),
        "nodes": [[w, field[w], src_of.get(w, "wordnet")]
                  for w in nodes],
        "edges": [[idx[a], idx[b], w] for a, b, w in edges],
        "relations": [[idx[a], r, idx[b],
                       round(0.35 + 0.18 * min(w, 3.0), 3), s]
                      for w, a, r, b, s in relations
                      if a in idx and b in idx],
    }
    with gzip.open(args.out, "wt", encoding="utf-8",
                   compresslevel=9) as f:
        json.dump(artifact, f, separators=(",", ":"))
    fc = Counter(field[w] for w in nodes)
    print(f"artifact: {len(nodes)} nodes, {len(edges)} edges, "
          f"{len(artifact['relations'])} relations")
    print("fields:", dict(fc.most_common()))

if __name__ == "__main__":
    main()
