"""Read-only retained seed-registry audit; never generate an experiment profile.

Only identifiers are reserved. No random generator, MATLAB, ANSYS, simulator,
controller-selection code, or task-metadata file is imported or executed.
"""
from pathlib import Path
import sys, os, json, re, hashlib, subprocess, datetime
from collections import defaultdict
sys.dont_write_bytecode = True
D34 = Path(__file__).resolve().parents[1]
ROOT = D34.parent
BASE = ROOT.parent
R34 = ROOT / "reports/g34_repair_20261113_v1"
OUT = R34 / "g4_seed_registry_audit_v1.json"
assert not OUT.exists(), "Refuse overwrite of an executed audit result"
assert Path(os.environ["TEMP"]).is_relative_to(Path("E:/B_G34_20261113_v1"))

def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for part in iter(lambda: stream.read(1048576), b""):
            h.update(part)
    return h.hexdigest()

def discover(root, patterns):
    if not root.is_dir():
        return []
    command = ["rg", "--files", str(root)]
    for pattern in patterns:
        command.extend(["--iglob", pattern])
    run = subprocess.run(command, check=False, capture_output=True, encoding="utf-8")
    assert run.returncode in (0, 1), run.stderr
    return [Path(line) for line in run.stdout.splitlines() if line]

def ranges(numbers):
    values = sorted(set(numbers))
    answer = []
    for x in values:
        if answer and x == answer[-1][1] + 1:
            answer[-1][1] = x
        else:
            answer.append([x, x])
    return answer

def is_integer(x):
    return isinstance(x, int) and not isinstance(x, bool)

retention = json.loads((ROOT / "config/data_retention_current_20261112.json").read_text(encoding="utf-8-sig"))
eroot = Path(retention["latest_round"]).parents[1]
support = Path(retention["support_root"])
json_paths = set((ROOT / "config").glob("*.json"))
json_paths.update(discover(BASE, ["*seed*.json", "*registry*.json", "*execution_freeze*.json"]))
json_paths.update(discover(eroot, ["*seed*.json", "*registry*.json", "*manifest*.json", "*execution_freeze*.json"]))
json_paths.update(discover(support, ["*registry*.json", "*manifest*.json", "*seed*.json", "*execution_freeze*.json"]))
json_paths.discard(OUT)
source_paths = {
    "export_inputs": ROOT / "src/+g1v37/export_inputs.m",
    "sample": BASE / "G1_控制性能修复_20261109_v3/source_g0/dependency/week3_matlab/+bweek3/sample.m",
    "stress_case": BASE / "G1_控制性能修复_20261109_v3/src/+g1final/stress_case.m",
}
missing_optional = BASE / "G1_控制性能修复_20261109_v3/source_g0/dependency/week3_matlab/+bweek3/config.m"

all_scalar = set()
plants, noises, declared_bases, untyped = set(), set(), set(), set()
pair_rows = []
reservations = []
source_reports = []
parse_failures = []
metadata_exclusions = re.compile(r"count|checked|size|number|disjoint|before|available|remain|excluded", re.I)

for path in sorted(json_paths, key=lambda p: str(p).lower()):
    digest_before = sha(path)
    try:
        obj = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        parse_failures.append(dict(path=str(path), sha256=digest_before, error=repr(exc)))
        continue
    local = defaultdict(set)
    local_pairs = []
    local_plans = []

    def add(value, kind, pointer):
        if isinstance(value, str) and value.isdigit():
            value = int(value)
        if not is_integer(value):
            return
        local[kind].add(value)
        all_scalar.add(value)
        {"plant": plants, "noise": noises, "base": declared_bases, "untyped": untyped}[kind].add(value)

    def walk(node, pointer="", context=None):
        if isinstance(node, dict):
            paired = is_integer(node.get("plant_seed")) and is_integer(node.get("noise_seed"))
            if paired:
                plant, noise = node["plant_seed"], node["noise_seed"]
                index = node.get("index")
                index_origin = "explicit_index"
                if not is_integer(index):
                    index = noise % 1000
                    index_origin = "derived_from_recorded_noise_mod1000"
                base = node.get("base", plant-index)
                item = dict(source=str(path), pointer=pointer, plant_seed=plant, noise_seed=noise,
                    index=index, base=base, index_origin=index_origin,
                    stage=node.get("stage",node.get("split", "unspecified")),
                    matches_generation_rule=bool(is_integer(base) and index>=1 and index<1000 and plant==base+index and noise==base*1000+index))
                pair_rows.append(item)
                local_pairs.append(item)
                declared_bases.add(base)
                local["base"].add(base)
            for key, value in node.items():
                label = key.lower()
                child = pointer + "/" + key.replace("~", "~0").replace("/", "~1")
                if label == "planned" and isinstance(value, list):
                    for k, row in enumerate(value):
                        if isinstance(row,list) and len(row)>=4 and isinstance(row[0],str) and is_integer(row[1]) and 0<row[1]<1000 and is_integer(row[-1]):
                            item = dict(source=str(path),pointer=child+"/"+str(k),prefix=row[0],count=row[1],stage=row[2],base=row[-1],
                                plant_interval=[row[-1]+1,row[-1]+row[1]],noise_interval=[row[-1]*1000+1,row[-1]*1000+row[1]],
                                disposition="historical execution reservation; exclusion does not claim its raw data still exists")
                            reservations.append(item); local_plans.append(item)
                            declared_bases.add(row[-1]);local["base"].add(row[-1])
                next_context = context
                if "seed" in label:
                    if metadata_exclusions.search(label):
                        next_context = None
                    elif "noise" in label:
                        next_context = "noise"
                    elif "plant" in label:
                        next_context = "plant"
                    elif any(word in label for word in ["base", "locked", "reserved", "original", "next_unused", "still_locked"]):
                        next_context = "base"
                    else:
                        next_context = "untyped"
                elif label == "base" and paired:
                    next_context = "base"
                walk(value, child, next_context)
        elif isinstance(node, list):
            for i, value in enumerate(node):
                walk(value,pointer+"/"+str(i),context)
        elif context:
            add(node,context,pointer)

    walk(obj)
    # Historical generic 'seeds' arrays in the retained retirement records are
    # base anchors; treating other hundred-aligned references the same way is
    # a conservative exclusion, not a claim that all1000 profiles were run.
    conservative_base_references = {v for v in local["untyped"] if 1000000<=v<10000000 and v%100==0}
    declared_bases.update(conservative_base_references)
    local["base"].update(conservative_base_references)
    source_reports.append(dict(path=str(path),sha256=digest_before,
        selected_seed_fields_present=bool(local),
        plant_seed_count=len(local["plant"]),plant_intervals=ranges(local["plant"]),
        noise_seed_count=len(local["noise"]),noise_intervals=ranges(local["noise"]),
        declared_or_conservatively_excluded_bases=sorted(local["base"]),
        untyped_seed_references=sorted(local["untyped"]),recorded_pairs=len(local_pairs),
        all_pairs_match_rule=all(x["matches_generation_rule"] for x in local_pairs),
        planned_reservations=local_plans))

source_evidence = []
source_text = {}
for label,path in source_paths.items():
    text = path.read_text(encoding="utf-8-sig")
    source_text[label] = text
    if label == "export_inputs":
        patterns = ["plant_seed", "noise_seed", "RandStream", "stress_case", "bweek3.sample", "seedbases"]
    elif label == "sample":
        patterns = ["seeds=struct", "RandStream", "cls=", "cls==3", "measurement.seed", "sample=struct"]
    else:
        patterns = ["group=", "group==", "load_schedule=", "stress_group", "maximum_report_delay"]
    matches = [dict(line=i,text=line) for i,line in enumerate(text.splitlines(),1) if any(p in line for p in patterns)]
    source_evidence.append(dict(role=label,path=str(path),sha256=sha(path),matched_lines=matches))

source_rule_verified = all(token in source_text["export_inputs"] for token in ["'plant_seed',seedbases(group)+index", "'noise_seed',seedbases(group)*1000+index"])
uint32_guard_verified = "cfg.measurement.seed=seeds.(split)*1000+index;assert(cfg.measurement.seed<2^32)" in source_text["sample"]
default_seeds = re.search(r"seeds=struct\('calibration',(\d+),'validation',(\d+)\)",source_text["sample"])
assert default_seeds, "Cannot identify historical generator default base declarations"
source_declared = [int(x) for x in default_seeds.groups()]
declared_bases.update(source_declared)

UINT32_MAX = 2**32-1
# No RNG is instantiated. Sets below contain identifier integers only.
historical_all = all_scalar | plants | noises | declared_bases
for row in reservations:
    historical_all.update(range(*[row["plant_interval"][0],row["plant_interval"][1]+1]))
    historical_all.update(range(*[row["noise_interval"][0],row["noise_interval"][1]+1]))

allocations = []
new_plants, new_noises = set(),set()
for prefix,count,stage,base in [("D",32,"development",3401100),("C",24,"calibration",3402100),("V",80,"formal_validation",3403100),("S",16,"named_stress",3404100)]:
    p = {base+i for i in range(1,count+1)}
    n = {base*1000+i for i in range(1,count+1)}
    exact_overlap = sorted((p|n) & historical_all)
    block_overlaps = []
    for old_base in sorted(declared_bases):
        if any(old_base < x < old_base+1000 for x in p) or any(old_base*1000 < x < old_base*1000+1000 for x in n):
            block_overlaps.append(old_base)
    internal_overlap = sorted((p|n) & (new_plants|new_noises))
    row = dict(prefix=prefix,stage=stage,count=count,base=base,index_first=1,index_last=count,
        plant_seed_interval=[min(p),max(p)],noise_seed_interval=[min(n),max(n)],
        plant_formula="base + i",noise_formula="base * 1000 + i",i_inclusive=[1,count],
        exact_prior_seed_intersection=exact_overlap,conservative_old_base_1_to999_block_intersections=block_overlaps,
        earlier_new_group_intersection=internal_overlap,
        all_plant_and_noise_in_uint32_range=all(0<=x<=UINT32_MAX for x in p|n),
        maximum_allowed_base_for_this_count=(UINT32_MAX-count)//1000,
        uint32_noise_headroom=UINT32_MAX-max(n),
        available_and_reserved_in_this_report=not(exact_overlap or block_overlaps or internal_overlap) and all(0<=x<=UINT32_MAX for x in p|n))
    allocations.append(row);new_plants.update(p);new_noises.update(n)

after_changes = [x["path"] for x in source_reports if sha(x["path"])!=x["sha256"]]
after_changes += [x["path"] for x in source_evidence if sha(x["path"])!=x["sha256"]]
unique_pairs = sorted({(x["plant_seed"],x["noise_seed"]) for x in pair_rows})
pair_failures = [x for x in pair_rows if not x["matches_generation_rule"]]
old_uint32_violations = [x for x in pair_rows if not (0<=x["plant_seed"]<=UINT32_MAX and 0<=x["noise_seed"]<=UINT32_MAX)]
all_pass = not(parse_failures or pair_failures or after_changes or old_uint32_violations) and source_rule_verified and uint32_guard_verified and all(x["available_and_reserved_in_this_report"] for x in allocations)
report = dict(material_passport=dict(origin_skill="academic-research-suite/experiment-agent",mode="validate/read-only seed registry",status="ANALYZED",version_label="g4_seed_registry_audit_v1",permitted_use="reserve seed identifiers only; no controller, profile or acceptance freeze"),
    utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    status="SEED_IDENTIFIERS_RESERVED_NO_TASKS_GENERATED" if all_pass else "SEED_AUDIT_NEEDS_ATTENTION_RETAINED",
    all_collision_and_source_checks_pass=all_pass,
    allocations=allocations,
    generator_rule=dict(verified_in_export_source=source_rule_verified,verified_uint32_assert_in_sample_source=uint32_guard_verified,
        plant="plant_seed = base + i; i=1..N",noise="noise_seed = base * 1000 + i; integer arithmetic before any cast",
        uint32_required_integer_interval=[0,UINT32_MAX],source_guard="assert(cfg.measurement.seed<2^32)",
        derived_base_guard="base <= floor((2^32-1-N)/1000); also verify nonnegative plant/noise identifiers",
        maximum_base_with_N80=(UINT32_MAX-80)//1000,
        no_modulo_wrap_or_cast_permitted=True,
        default_base_declarations_from_sample_source=source_declared,
        recorded_pair_rows_checked=len(pair_rows),unique_recorded_pairs_checked=len(unique_pairs),pair_failures=pair_failures,
        recorded_pair_uint32_violations=old_uint32_violations),
    existing_inventory=dict(json_sources_scanned=len(source_reports),parse_failures=parse_failures,
        unique_explicit_plant_seed_count=len(plants),explicit_plant_seed_intervals=ranges(plants),
        unique_explicit_noise_seed_count=len(noises),explicit_noise_seed_intervals=ranges(noises),
        all_seed_references_including_declared_bases_count=len(historical_all),declared_or_conservatively_excluded_bases=sorted(declared_bases),
        historical_planned_reservations=reservations,
        exclusion_rule="Also exclude complete i=1..999 plant/noise blocks around retained declared seed bases. This intentionally overexcludes identifiers and does not assert all such tasks were executed.",
        source_input_changes_during_audit=after_changes),
    source_evidence=source_evidence,json_sources=source_reports,
    heavy_group_source_audit=dict(generator_class_rule="class = mod(index-1,4)+1",primary_heavy_class=3,
        source_heavy_modification="sample.m class3 adds a180000 Nm load interval; indices3,7,11,...",
        proposed_D32_class3_count=8,proposed_C24_class3_count=6,proposed_V80_class3_count=20,
        stress_group_rule="stress_case.m group=floor((index-1)/4)+1; four groups of4 for S16",
        stress_source_distinction="stress_case.m overrides all16 load schedules with180000 Nm at2.55..3.20s while inherited sample.class labels remain modulo4. Therefore four inherited class3 labels and16 physical high-load schedules are different definitions.",
        evaluator_metric_mask_status="NOT_READ_OR_FROZEN_BY_THIS_AUDIT; generator source alone does not establish the statistical heavy-group mask",
        optional_config_path=str(missing_optional),optional_config_exists=missing_optional.exists()),
    fairness_boundaries=[
        "Only identifiers are reserved; no new development, calibration, validation or stress profile has been generated, imported, viewed or scored by this audit.",
        "D32/C24/V80/S16 plant and noise identifiers are mutually disjoint and disjoint from the retained sources and conservative old-base exclusions audited here.",
        "This is a retained-registry bounded collision audit; absent/deleted records are not reconstructed and no absolute historical-completeness claim is made.",
        "Observed old failed cohorts remain observed; a new integer seed by itself does not prove unbiased evaluation or a newly frozen controller.",
        "Future baseline/candidate comparisons must pair the same profile and noise identifiers; actual profile, policy, evaluator and calibration freezes remain separate later artifacts.",
        "This report grants no G3 real thermal rating, G4 release, or controller-selection freeze."
    ],
    execution_scope=dict(random_generators_instantiated=False,formal_profiles_generated=False,formal_profiles_viewed=False,
        controller_selection_frozen=False,acceptance_gate_modified=False,ANSYS_started=False,MATLAB_started=False,control_simulation_started=False,
        old_sources_or_results_modified=False,temp=os.environ["TEMP"],script=str(Path(__file__).resolve()),script_sha256=sha(__file__)),
    discovery_scope=dict(ROOT_config=str(ROOT/"config"),BASE_json_name_patterns=["*seed*.json","*registry*.json","*execution_freeze*.json"],
        retained_E_registry_manifest_roots=[str(eroot),str(support)],missing_or_deleted_data_restored=False))
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
print(json.dumps(dict(status=report["status"],all_checks_pass=all_pass,json_sources_scanned=len(source_reports),
    unique_prior_pairs=len(unique_pairs),allocations=allocations,report=str(OUT)),ensure_ascii=False),flush=True)
if not all_pass:
    raise SystemExit("Seed audit needs attention; failures retained in JSON")
