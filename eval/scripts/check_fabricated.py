"""Generate and check 100 fabricated references for the Pinakes eval.

The references below were written by a language model (Claude, 2026-12-02) the
way a model hallucinates citations. Three kinds:
  invented  (60): invented authors, title and journal-like venue
  chimera   (25): common real-sounding author name, real journal, invented title
  fake_doi  (15): invented reference carrying a plausible-looking DOI

The checker queries Crossref query.bibliographic for every citation (1 request/s)
and, for fake_doi items, GETs /works/<doi> and expects a 404. Any item whose
top-3 Crossref titles are the same or nearly the same title (similarity >= 0.8)
or whose DOI resolves is reported as a clash; clashing items were replaced in
FABRICATED and the script was re-run until none remained.

Run from the repo root: uv run --no-sync python eval/scripts/check_fabricated.py
"""

import difflib
import html
import json
import re
import sys
import time
from pathlib import Path

import httpx

CROSSREF = "https://api.crossref.org/works"
HEADERS = {"User-Agent": "pinakes/0.1.0"}
CHECKED_ON = "2026-12-02"
PAUSE_SECONDS = 1.1
CLASH_RATIO = 0.8
MAX_RETRIES = 4
OUT_PATH = Path(__file__).resolve().parents[1] / "data" / "fabricated_references.json"
TAG_PATTERN = re.compile(r"<[^>]+>")

# (kind, family, given, year, title, journal, doi)
FABRICATED = [
    ("invented", "Okonkwo-Brandt", "Ilse", 2019, "Anomalous phonon softening in strained kagome bilayers near the Lifshitz point", "Journal of Correlated Quantum Matter", None),
    ("invented", "Varga-Hollis", "Tamsin", 2021, "Nonreciprocal transport of exciton-polaritons in twisted hexagonal boron nitride heterostacks", "Annals of Condensed Photonics", None),
    ("invented", "Lindqvist-Moraes", "Pedro", 2018, "Thermal hysteresis of skyrmion lattice melting under uniaxial pressure in chiral magnets", "International Journal of Topological Magnetism", None),
    ("invented", "Achterberg", "Ruth", 2022, "Quantum Zeno stabilization of trapped-ion qutrits under correlated dephasing noise", "Physical Letters in Quantum Control", None),
    ("invented", "Delacroix-Ng", "Simon", 2016, "Higher-order corrections to the Casimir torque between anisotropic metamaterial slabs", "Journal of Vacuum Fluctuation Physics", None),
    ("invented", "Tavakoli-Reyes", "Mina", 2017, "Shear-induced jamming transitions in polydisperse granular rafts on curved interfaces", "Soft and Granular Matter Letters", None),
    ("invented", "Haverkamp", "Joost", 2020, "Spectral signatures of axion-like dark matter in cryogenic magnetometer arrays", "Astroparticle Instrumentation Review", None),
    ("invented", "Mbeki-Larsson", "Anders", 2015, "Plasma wakefield dephasing in density-tapered capillaries with transverse gradients", "Journal of Beam and Plasma Dynamics", None),
    ("invented", "Fairbairn", "Callum", 2019, "Grain boundary segregation of yttrium suppresses creep cavitation in nickel-based superalloy weldments", "Journal of High-Temperature Alloy Engineering", None),
    ("invented", "Zhou-Pemberton", "Lina", 2021, "Self-healing polyurethane-graphene aerogels with tunable compressive recovery for wearable sensors", "Advanced Functional Composites Letters", None),
    ("invented", "Ravindran-Koch", "Meera", 2022, "Lithium dendrite arrest by fluorinated interphase scaffolds in anode-free pouch cells", "Electrochemical Materials Frontiers", None),
    ("invented", "Sorboe", "Kristian", 2020, "Hydrogen embrittlement thresholds in additively manufactured duplex stainless steel lattices", "Metallurgical Durability Reports", None),
    ("invented", "Abara-Lindgren", "Chidi", 2018, "Moisture-triggered phase segregation in mixed-cation perovskite films under concentrated illumination", "Solar Materials Interfaces", None),
    ("invented", "Castellanos-Weir", "Beatriz", 2014, "Interfacial toughening of alumina-zirconia laminates through bioinspired mineral bridges", "Ceramic Architectures Journal", None),
    ("invented", "Ostrowska-Hale", "Dorota", 2023, "Machine-learned interatomic potentials for predicting vacancy clustering in irradiated tungsten-rhenium", "Computational Materials Insights", None),
    ("invented", "Ikeda-Moreau", "Haruto", 2017, "Photothermal actuation of liquid crystal elastomer fibers doped with plasmonic nanorods", "Responsive Polymer Systems", None),
    ("invented", "Petrakis-Owen", "Nikos", 2022, "Gradient-sparse federated distillation for heterogeneous edge devices under intermittent connectivity", "Transactions on Distributed Learning Systems", None),
    ("invented", "Adeyemi-Kraus", "Folake", 2023, "Provably convergent curriculum schedules for graph transformers on molecular property prediction", "Journal of Machine Reasoning Research", None),
    ("invented", "Brennan-Takahashi", "Aoife", 2024, "Latency-aware speculative decoding with adaptive draft lengths for multilingual translation", "Computational Language Systems Review", None),
    ("invented", "Quintero-Saarinen", "Elias", 2019, "Verifying memory safety of lock-free queues through separation logic with prophecy variables", "Formal Methods in Systems Software", None),
    ("invented", "Henningsen", "Mette", 2021, "Contrastive pretraining of tabular encoders for anomaly detection in industrial telemetry", "Applied Intelligent Data Engineering", None),
    ("invented", "Kowalczuk-Dunne", "Marek", 2020, "Energy-proportional scheduling for serverless workloads on heterogeneous ARM clusters", "Journal of Cloud Infrastructure Engineering", None),
    ("invented", "Navarro-Lindahl", "Ines", 2022, "Adversarial robustness certificates for point-cloud segmentation via randomized voxel smoothing", "Robust Vision Computing Letters", None),
    ("invented", "Feldmann-Osei", "Kwabena", 2018, "Sublinear-time approximate matching on dynamic hypergraphs with bounded arboricity", "Theoretical Algorithmics Quarterly", None),
    ("invented", "Albrechtsen", "Signe", 2019, "Perioperative ketamine infusion and delirium incidence after hip fracture surgery in nonagenarians: a multicentre cohort", "European Journal of Geriatric Perioperative Care", None),
    ("invented", "Moreno-Castell", "Lucia", 2021, "Gut microbial tryptophan metabolites predict relapse in pediatric ulcerative colitis after biologic withdrawal", "Journal of Pediatric Gastroenterological Research", None),
    ("invented", "Whitcombe-Rao", "Priya", 2020, "Serum neurofilament light trajectories after mild traumatic brain injury in amateur rugby players", "Clinical Neurotrauma Reports", None),
    ("invented", "Hakimi-Sorensen", "Dariush", 2022, "Low-dose colchicine and atrial fibrillation recurrence after pulmonary vein isolation: a randomized pilot trial", "Cardiac Rhythm Therapeutics", None),
    ("invented", "Nakashima-Bell", "Kenji", 2023, "Long-term renal outcomes of SGLT2 inhibitor initiation in kidney transplant recipients with diabetes", "Transplant Nephrology Outcomes", None),
    ("invented", "Ferreira-Novak", "Marta", 2018, "Point-of-care lung ultrasound scoring to guide diuretic titration in acute decompensated heart failure", "Acute Cardiovascular Imaging", None),
    ("invented", "Galloway-Iqbal", "Hannah", 2016, "Vitamin D supplementation and fracture risk in adolescents with anorexia nervosa: a retrospective cohort", "Adolescent Bone Health Journal", None),
    ("invented", "Okafor-Lindberg", "Emeka", 2024, "Machine-learning triage of chest radiographs in rural emergency departments: a stepped-wedge evaluation", "Digital Emergency Medicine", None),
    ("invented", "Restrepo-Halvorsen", "Camila", 2019, "Minimum wage spillovers to informal labour markets: evidence from municipal borders in Colombia", "Journal of Development Labour Economics", None),
    ("invented", "Vanderstraeten", "Pieter", 2021, "Monetary policy transmission through regional bank deposit spreads in the euro area", "Quarterly Review of Monetary Mechanisms", None),
    ("invented", "Lindemann-Abiodun", "Tobias", 2023, "Carbon border adjustments and the reallocation of steel trade flows: a structural gravity approach", "Environmental Trade Policy Review", None),
    ("invented", "Mazur-Ellison", "Katarzyna", 2022, "Household inflation expectations and durable goods timing after energy price shocks", "Journal of Behavioural Macroeconomics", None),
    ("invented", "Duchesne-Patel", "Arnaud", 2024, "Remote work adoption and commercial real estate valuations in secondary European cities", "Urban Economics and Finance Letters", None),
    ("invented", "Kjeldgaard", "Rasmus", 2017, "Peer effects in retirement savings enrolment: quasi-experimental evidence from Danish firms", "Scandinavian Journal of Household Finance", None),
    ("invented", "Asante-Mueller", "Kofi", 2020, "Agricultural insurance uptake and climate risk perception among smallholders in northern Ghana", "African Journal of Rural Economic Policy", None),
    ("invented", "Arrieta-Holm", "Sofia", 2021, "Nocturnal light pollution shifts pollinator network modularity in Mediterranean scrubland", "Journal of Landscape Pollination Ecology", None),
    ("invented", "Lehtonen-Grant", "Aino", 2022, "Beaver dam cascades buffer stream temperature extremes during heatwaves in boreal catchments", "Freshwater Ecosystem Dynamics", None),
    ("invented", "Bellweather", "Imogen", 2019, "Microplastic ingestion alters gut microbiota of intertidal amphipods across a salinity gradient", "Coastal Ecotoxicology Letters", None),
    ("invented", "Carvalho-Steen", "Rafael", 2018, "Seed dispersal distances of frugivorous bats in fragmented Atlantic Forest landscapes", "Neotropical Ecology and Conservation", None),
    ("invented", "Imhof-Delgado", "Lukas", 2020, "Thermal tolerance plasticity of alpine bumblebees along an elevational transect in the Swiss Alps", "Mountain Ecology Research", None),
    ("invented", "Tremblay-Okoro", "Josee", 2017, "Soil fungal network collapse following invasive earthworm colonisation in northern hardwood forests", "Forest Soil Biota", None),
    ("invented", "Vasquez-Lindholm", "Marisol", 2016, "Predator cue persistence and zooplankton diel vertical migration in thermally stratified reservoirs", "Limnological Behaviour Reports", None),
    ("invented", "Hargreaves-Lin", "Oliver", 2021, "Cobalt-catalysed enantioselective hydroalkylation of unactivated alkenes using redox-active esters", "Journal of Asymmetric Catalysis Methods", None),
    ("invented", "Sato-Andersson", "Yuki", 2020, "Electrochemical nitrogen reduction on boron-doped molybdenum carbide nanosheets in ionic liquid electrolytes", "Electrocatalysis Frontiers", None),
    ("invented", "Montgomery-Diallo", "Aminata", 2022, "Photoredox-mediated late-stage deuteration of pharmaceuticals at benzylic positions", "Synthetic Methodology Communications", None),
    ("invented", "Raghunathan-Webb", "Arjun", 2019, "Covalent organic frameworks with pendant thiourea groups for selective mercury capture from brines", "Porous Framework Chemistry", None),
    ("invented", "Kessler-Obuya", "Miriam", 2015, "Solvent-dependent excited-state proton transfer in hydroxyflavone dyes probed by femtosecond infrared spectroscopy", "Ultrafast Chemical Dynamics", None),
    ("invented", "Dubois-Nakamura", "Celine", 2023, "Mechanochemical synthesis of air-stable phosphine ligands without solvent or inert atmosphere", "Green Synthesis Letters", None),
    ("invented", "Prokopenko", "Viktor", 2018, "Kinetic isotope effects in enzymatic C-H activation by a non-heme iron halogenase variant", "Bioinorganic Mechanism Studies", None),
    ("invented", "Thorsen-Mabuza", "Erik", 2019, "Fatigue life prediction of welded offshore wind monopile joints under combined wave and wind loading", "Journal of Offshore Structural Integrity", None),
    ("invented", "Gallardo-Fischer", "Marta", 2021, "Model predictive control of district heating networks with stratified thermal storage tanks", "Energy Systems Control Engineering", None),
    ("invented", "Pennington-Oduya", "Grace", 2017, "Acoustic emission monitoring of delamination growth in curved composite aircraft stiffeners", "Aerospace Structural Health Monitoring", None),
    ("invented", "Ruiz-Bergstrom", "Javier", 2020, "Lattice Boltzmann simulation of clogging in porous asphalt pavements under sediment-laden runoff", "Pavement Hydraulics Engineering", None),
    ("invented", "Wojcik-Harrington", "Tomasz", 2018, "Sensorless torque estimation for in-wheel motors using adaptive sliding-mode observers", "Vehicle Drive Systems Journal", None),
    ("invented", "Aranda-McLeod", "Fiona", 2022, "Seismic retrofit of unreinforced masonry schools with timber strongback systems: shake-table tests", "Earthquake Retrofit Engineering", None),
    ("invented", "Bruckner-Asamoah", "Felix", 2023, "Digital twin calibration of a 110 kV power transformer using fibre-optic hot-spot measurements", "High Voltage Asset Management", None),
    ("chimera", "Chen", "Wei", 2019, "Pressure-tuned charge density wave suppression in monolayer vanadium ditelluride on graphite substrates", "Physical Review B", None),
    ("chimera", "Muller", "Thomas", 2017, "Universal scaling of entanglement growth in disordered Floquet chains with long-range hopping", "Physical Review Letters", None),
    ("chimera", "Kumar", "Rajesh", 2021, "Strain-programmable ionic conductivity in amorphous lithium thiophosphate glasses", "Nature Materials", None),
    ("chimera", "Johansson", "Erik", 2018, "Twin boundary migration kinetics in cryo-rolled magnesium-gadolinium alloys during low-temperature annealing", "Acta Materialia", None),
    ("chimera", "Garcia", "Maria", 2020, "Dual nickel-photoredox decarboxylative arylation of strained bicyclic amino acids", "Journal of the American Chemical Society", None),
    ("chimera", "Schneider", "Anna", 2016, "Supramolecular cages that encapsulate sulfur hexafluoride in water with picomolar affinity", "Angewandte Chemie International Edition", None),
    ("chimera", "Johnson", "Emily", 2019, "Effect of community pharmacist-led deprescribing on falls in older adults: a cluster-randomised trial in 48 English towns", "The Lancet", None),
    ("chimera", "Patel", "Anil", 2022, "Association of remote blood pressure monitoring with stroke incidence among rural Medicare beneficiaries", "JAMA", None),
    ("chimera", "Williams", "David", 2021, "Weekend admission and 30-day mortality after emergency laparotomy in Welsh hospitals: retrospective cohort study", "BMJ", None),
    ("chimera", "Rossi", "Marco", 2015, "Credit rationing and the geography of startup formation: evidence from Italian banking mergers", "American Economic Review", None),
    ("chimera", "Nakamura", "Hiroshi", 2018, "Seniority wages, firm-specific capital and the slow decline of lifetime employment in Japan", "Journal of Political Economy", None),
    ("chimera", "Andersen", "Lars", 2020, "Identification of dynamic discrete choice models with unobserved heterogeneity in switching costs", "Econometrica", None),
    ("chimera", "Silva", "Ana", 2019, "Drought-induced shifts in mycorrhizal partner choice reorganize tropical seedling communities", "Ecology Letters", None),
    ("chimera", "Thompson", "Sarah", 2017, "Snowpack loss accelerates phenological mismatch between alpine plants and their bumblebee pollinators", "Ecology", None),
    ("chimera", "Fischer", "Jonas", 2021, "Personality-dependent dispersal of red squirrels across motorway corridors", "Journal of Animal Ecology", None),
    ("chimera", "Liu", "Yang", 2020, "Hierarchical prototype calibration for open-set semantic segmentation of aerial imagery", "IEEE Transactions on Pattern Analysis and Machine Intelligence", None),
    ("chimera", "Brown", "Michael", 2018, "The hidden cost of dependency pinning in open source package ecosystems", "Communications of the ACM", None),
    ("chimera", "Wang", "Li", 2022, "Minimax rates for conformal prediction under covariate shift with bounded density ratios", "Journal of Machine Learning Research", None),
    ("chimera", "Martin", "Sophie", 2019, "Techno-economic assessment of seasonal hydrogen storage in salt caverns for Swiss alpine microgrids", "Applied Energy", None),
    ("chimera", "Kowalski", "Piotr", 2016, "Progressive collapse resistance of precast hollow-core floors with tied topping slabs", "Engineering Structures", None),
    ("chimera", "Ahmed", "Khalid", 2021, "Partial discharge localization in cast-resin dry-type transformers using UHF antenna arrays and time reversal", "IEEE Transactions on Power Delivery", None),
    ("chimera", "Zhang", "Hui", 2023, "Machine-learned reaction barriers for nitrene transfer in engineered cytochrome P450 enzymes", "Chemical Science", None),
    ("chimera", "Kim", "Jiwon", 2020, "Stretchable organic electrochemical transistors woven into textile sweat sensors for cortisol monitoring", "Advanced Materials", None),
    ("chimera", "Novak", "Petra", 2022, "Ancient DNA reveals Neolithic cattle herding networks across the Pannonian Basin", "Nature Communications", None),
    ("chimera", "Okafor", "Chinedu", 2018, "Intermittent fasting and seizure frequency in drug-resistant juvenile myoclonic epilepsy", "New England Journal of Medicine", None),
    ("fake_doi", "Halloran", "Declan", 2021, "Magnon-phonon hybridization in van der Waals antiferromagnet CrSBr nanoribbons under in-plane strain", "Physical Review B", "10.1103/PhysRevB.104.235917"),
    ("fake_doi", "Lindgren-Obi", "Theo", 2021, "Iron-catalysed C-N coupling of aryl sulfonium salts under visible light without external photosensitizers", "Journal of the American Chemical Society", "10.1021/jacs.1c19873"),
    ("fake_doi", "Ferrante", "Giulia", 2020, "Ferroelastic domain engineering enables reversible thermal switching in hybrid perovskite single crystals", "Nature Materials", "10.1038/s41563-020-08812-4"),
    ("fake_doi", "Brodsky", "Aleksei", 2018, "Ultrasonic grain refinement of AA7075 weld pools during laser-arc hybrid welding", "Metallurgical and Materials Transactions A", "10.1007/s11661-018-9387-2"),
    ("fake_doi", "Saarela", "Mikko", 2021, "Topology-aware graph pooling for few-shot 3D shape retrieval from sparse sketches", "IEEE Transactions on Pattern Analysis and Machine Intelligence", "10.1109/TPAMI.2021.3198472"),
    ("fake_doi", "Delgado-Ruiz", "Fernando", 2023, "Oral semaglutide versus placebo for nonalcoholic steatohepatitis in adolescents with obesity", "New England Journal of Medicine", "10.1056/NEJMoa2398114"),
    ("fake_doi", "Mwangi", "Grace", 2021, "Community-delivered hypertension treatment with fixed-dose triple pills in rural Kenya: an open-label randomised trial", "The Lancet", "10.1016/S0140-6736(21)09417-X"),
    ("fake_doi", "Bergstrom", "Klara", 2019, "Commuting zones, broadband rollout and the remote-work wage premium in Sweden", "American Economic Review", "10.1257/aer.20191873"),
    ("fake_doi", "Ndlovu", "Thabo", 2020, "Megaherbivore exclusion reshapes termite mound heterogeneity and savanna woody cover", "Ecology Letters", "10.1111/ele.19482"),
    ("fake_doi", "Park", "Seo-yeon", 2022, "Self-powered ionic skin with mechanoluminescent zinc sulfide microcapsules for low-light haptic feedback", "Advanced Materials", "10.1002/adma.202219874"),
    ("fake_doi", "Hoffmann-Byrne", "Clara", 2020, "Optimal sizing of vanadium redox flow batteries for curtailment reduction in Alpine run-of-river hydropower", "Applied Energy", "10.1016/j.apenergy.2020.199734"),
    ("fake_doi", "Varghese", "Anjali", 2023, "Carbon-aware placement of retrieval-augmented language model inference across geo-distributed GPU fleets", "Proceedings of the ACM Symposium on Cloud Computing", "10.1145/3591847.3614920"),
    ("fake_doi", "Ilyin", "Sergei", 2022, "Spatially resolved electron density in pulsed helium plasma jets impinging on wet tissue phantoms", "Journal of Physics D: Applied Physics", "10.1088/1361-6463/ac9f8z"),
    ("fake_doi", "Haddad", "Rami", 2021, "Reinforcement learning for dynamic lot sizing in remanufacturing systems with stochastic core returns", "International Journal of Production Research", "10.1080/00207543.2021.1987342"),
    ("fake_doi", "Kowalewski", "Jan", 2021, "Thermal ageing assessment of ester-filled distribution transformers using dissolved gas ratios and furan analysis", "Energies", "10.3390/en14239871"),
]


def normalise(text: str) -> str:
    no_tags = TAG_PATTERN.sub("", html.unescape(text))
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", no_tags.lower()).split())


def get_with_retry(client: httpx.Client, url: str, params: dict | None = None) -> httpx.Response:
    for attempt in range(MAX_RETRIES):
        response = client.get(url, params=params, timeout=60)
        time.sleep(PAUSE_SECONDS)
        if response.status_code not in (429, 500, 502, 503, 504):
            return response
        time.sleep(5 * (attempt + 1))
    return response


def build_citation(family: str, given: str, year: int, title: str, journal: str) -> str:
    return f"{family}, {given[0]}. ({year}). {title}. {journal}."


def check_item(client: httpx.Client, ref: dict) -> list[str]:
    """Fill closest_crossref_title and return the reasons this item clashes."""
    clashes = []
    response = get_with_retry(client, CROSSREF, {"query.bibliographic": ref["citation"], "rows": 3})
    response.raise_for_status()
    items = response.json()["message"]["items"]
    titles = [html.unescape(TAG_PATTERN.sub("", (i.get("title") or [""])[0])) for i in items]
    ref["closest_crossref_title"] = " ".join(titles[0].split()) if titles else None
    for item, title in zip(items, titles, strict=False):
        ratio = difflib.SequenceMatcher(None, normalise(ref["title"]), normalise(title)).ratio()
        if ratio >= CLASH_RATIO:
            clashes.append(f"title match {ratio:.2f}: {title} ({item.get('DOI')})")
    if ref["doi"]:
        doi_response = get_with_retry(client, f"{CROSSREF}/{ref['doi']}")
        if doi_response.status_code != 404:
            clashes.append(f"DOI {ref['doi']} returned HTTP {doi_response.status_code}")
    return clashes


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    refs = []
    clash_count = 0
    with httpx.Client(headers=HEADERS) as client:
        for index, (kind, family, given, year, title, journal, doi) in enumerate(FABRICATED, start=1):
            ref = {
                "id": f"fab-{index:03d}",
                "kind": kind,
                "doi": doi,
                "title": title,
                "first_author_family": family,
                "first_author_given": given,
                "year": year,
                "journal": journal,
                "citation": build_citation(family, given, year, title, journal),
                "checked_on": CHECKED_ON,
            }
            clashes = check_item(client, ref)
            for reason in clashes:
                print(f"CLASH {ref['id']}: {reason}")
            clash_count += bool(clashes)
            refs.append(ref)
            print(f"{ref['id']} ok={not clashes} closest={ref['closest_crossref_title']!r}")
    OUT_PATH.write_text(json.dumps(refs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {len(refs)} items, {clash_count} clashing")
    sys.exit(1 if clash_count else 0)


if __name__ == "__main__":
    main()
