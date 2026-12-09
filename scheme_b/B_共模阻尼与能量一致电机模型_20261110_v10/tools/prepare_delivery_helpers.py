from common import *
p=ROOT/'src/read_legacy_output.m';assert not p.exists();p.write_text((PARENT/'src/read_csim_output.m').read_text(encoding='utf-8').replace('function a=read_csim_output(path)','function a=read_legacy_output(path)',1),encoding='utf-8')
p=ROOT/'tools/verify_original_preservation.py';assert not p.exists();p.write_text((OLD/'tools/verify_original_frozen_evidence_final.py').read_text(encoding='utf-8'),encoding='utf-8')
write(ROOT/'reports/cached_profile_disposition.json',dict(status='REJECTED_TIMING_PROFILE_NOT_ADOPTED',utc=utc(),numeric_176_equivalence_pass=True,
 cached_max_ms=read(ROOT/'reports/cached_timer_paired_benchmark.json')['summaries']['cached']['maximum_ms'],cached_one_ms_pass=False,
 optional_cached_MATLAB_session_run=False,reason_not_run='Ccyclic timing gate already failed; regularB10 has two complete accepted MATLAB sessions and is retained',
 no_root_cause_for_the_latency_increase_proven=True,constant_frequency_caching_is_API_valid_but_performance_benefit_not_demonstrated=True,
 official_API_reference='https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancefrequency',samples_or_failed_profiles_not_removed=True))
print('DELIVERY_HELPERS_PREPARED')
