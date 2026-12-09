function week1_peak_event_localization()
%WEEK1_PEAK_EVENT_LOCALIZATION  Week-1 deliverable of route B (read-only).
% analysis_version: week1_peak_localization_v1
%
% Scope: localize ACTUAL BRANCH TORQUE (tau) peak events on the 400 already
% observed frozen trajectories of stage 1 (200 paired tasks x 2 methods,
% 3 branches each). Pure offline postprocessing:
%   - no new simulation, no re-run of N200
%   - no tuning, no controller change, no motor design
%   - no bootstrap / independent confirmation claims
% Sampling unit is the PAIRED TASK (200 pairs). Branch records (1200) and
% time samples are NOT independent samples.
%
% Definitions reused from stage 1 (unchanged):
%   Te    : electromagnetic torque of the motor side, N*m
%   Uact  : N*Te, realized equivalent drive torque referred to branch side
%   tau   : actual branch torque transmitted through the flexible branch, N*m
%   beta  : blade angle, rad ; omega : motor speed, rad/s
% Peaks include the terminal state. tau/Te are on the n+1 grid of r.t.
%
% Outputs (written to ../data):
%   week1_tau_peak_events.csv     1200 rows, one per case x method x branch
%   week1_peak_case_summary.csv   400 rows, one per case x method
%   week1_peak_pair_comparison.csv 200 rows, static vs dynamic paired tasks
%   week1_peak_summary.json       aggregates + stage-1 reproduction check

analysis_version='week1_peak_localization_v1';
taskOut=fileparts(mfilename('fullpath'));
outdir=fullfile(taskOut,'..','data');
if ~isfolder(outdir),mkdir(outdir);end
inputdir='D:/Three motors journal/results/s6_formal_20261008_153032_765';
method_ids={'static_capacity_ladrc','dynamic_capacity_ladrc'};
tstart=tic;

branchCells={};caseCells={};
pairStatic=zeros(200,1);pairDynamic=zeros(200,1);
pairStaticMean=zeros(200,1);pairDynamicMean=zeros(200,1);
pairClass=zeros(200,1);
done=0;

for sample=1:200
    for mi=1:2
        method_index=mi+3;
        label=sprintf('test_s%03d_m%d',sample,method_index);
        sourcepath=fullfile(inputdir,[label '.mat']);
        assert(isfile(sourcepath),'peak:missing','Missing source %s',sourcepath);
        bundle=load(sourcepath);names=fieldnames(bundle);r=[];
        for kk=1:numel(names)
            v=bundle.(names{kk});
            if isstruct(v)&&isscalar(v)&&isfield(v,'tau')&&isfield(v,'motion'),r=v;break;end
        end
        assert(~isempty(r),'peak:format','No trajectory struct in %s',label);
        p=r.cfg.plant;dt=r.cfg.numerics.Ts;
        t=r.t(:);n=size(r.Ud,1);
        assert(abs(n*dt-6)<1e-9,'peak:duration','Unexpected duration in %s',label);
        X=r.x;omega=X(:,2:4:12);
        Te=r.Te;tau=r.tau;beta=r.beta(:);beta_ref=r.beta_ref(:);
        rpm=omega*30/pi;
        assert(size(tau,1)==numel(t)&&size(Te,1)==numel(t),...
            'peak:shape','tau/Te grid mismatch in %s',label);
        Nvec=p.N(:);Kt=r.cfg.controller.Kt(:);
        case_id=char(r.cfg.scenario.name);
        method_id=char(r.cfg.method_id);
        cls=r.cfg.sample.class;

        % reference-rate context (descriptive only, not a requirement)
        dref=diff(beta_ref)/dt;
        dref_ext=[dref;dref(end)];
        ref_rev=false(numel(t),1);
        rev_idx=find(dref_ext(1:end-1).*dref_ext(2:end)<0);
        halfw=round(0.05/dt);
        for q=1:numel(rev_idx)
            lo=max(1,rev_idx(q)-halfw);hi=min(numel(t),rev_idx(q)+halfw+1);
            ref_rev(lo:hi)=true;
        end

        brec=cell(1,3);
        casePeak=-inf;caseBranch=0;casePeakTime=NaN;caseNearRev=0;
        branchPeaks=zeros(3,1);
        for b=1:3
            N_b=Nvec(min(b,numel(Nvec)));
            tau_b=tau(:,b);Te_b=Te(:,b);
            [tp,it]=max(abs(tau_b));
            sgn=sign(tau_b(it));if sgn==0,sgn=1;end
            Uact_b=N_b*Te_b;
            uact_peak=max(abs(Uact_b));
            % sign changes of tau before the peak instant
            sb=sign(tau_b(1:it));sb(sb==0)=1;
            n_cross=sum(abs(diff(sb))>0);
            % rise rates on the 0.1 ms grid
            dtau=diff(tau_b)/dt;
            slope_idx=max(1,it-round(0.02/dt));
            pre_slope=(tau_b(it)-tau_b(slope_idx))/max((it-slope_idx)*dt,dt);
            [te_peak,it_te]=max(abs(Te_b));
            iq_at_te=r.x(it_te,4*(b-1)+4);
            brec{b}=struct(...
                'case_id',case_id,'method_id',method_id,'sample_index',sample,...
                'scenario_class',cls,'branch',b,...
                'tau_abs_peak_Nm',tp,'tau_peak_time_s',t(it),'tau_peak_sign',sgn,...
                'tau_positive_peak_Nm',max(tau_b),'tau_negative_peak_Nm',min(tau_b),...
                'tau_rms_6s_Nm',sqrt(mean(tau_b(1:n).^2)),...
                'tau_crest_factor',tp/max(sqrt(mean(tau_b(1:n).^2)),eps),...
                'Uact_abs_peak_Nm',uact_peak,...
                'tau_peak_over_Uact_peak',tp/max(uact_peak,eps),...
                'tau_peak_over_Uact_at_peak',tau_b(it)/max(abs(Uact_b(it)),eps),...
                'Uact_at_tau_peak_Nm',Uact_b(it),...
                'Te_abs_peak_Nm',te_peak,'Te_peak_time_s',t(it_te),...
                'tau_peak_minus_Te_peak_time_s',t(it)-t(it_te),...
                'iq_at_Te_peak_A',iq_at_te,...
                'Te_peak_over_Kt_iq',te_peak/max(abs(Kt(min(b,end))*iq_at_te),eps),...
                'tau_initial_Nm',tau_b(1),...
                'tau_rise_rate_abs_peak_Nms',max(abs(dtau)),...
                'tau_prepeak_slope_20ms_Nms',pre_slope,...
                'beta_at_peak_deg',beta(it)*180/pi,...
                'beta_ref_at_peak_deg',beta_ref(it)*180/pi,...
                'err_at_peak_deg',(beta(it)-beta_ref(it))*180/pi,...
                'omega_at_peak_rpm',rpm(it,b),...
                'beta_ref_rate_at_peak_deg_s',dref_ext(it)*180/pi,...
                'near_ref_reversal_50ms',double(ref_rev(it)),...
                'tau_sign_changes_before_peak',n_cross,...
                'tau_zero_crossed_before_peak',double(n_cross>0),...
                'peak_time_bin_0p5s',floor(t(it)/0.5)*0.5);
            branchPeaks(b)=tp;
            if tp>casePeak,casePeak=tp;caseBranch=b;casePeakTime=t(it);caseNearRev=double(ref_rev(it));end
        end
        branchCells=[branchCells,brec]; %#ok<AGROW>
        caseCells{end+1}=struct(...
            'case_id',case_id,'method_id',method_id,'sample_index',sample,...
            'scenario_class',cls,...
            'case_tau_abs_peak_Nm',casePeak,'branch_at_case_peak',caseBranch,...
            'case_tau_peak_time_s',casePeakTime,...
            'case_tau_spread_Nm',max(branchPeaks)-min(branchPeaks),...
            'case_tau_mean_branch_peak_Nm',mean(branchPeaks),...
            'case_Uact_abs_peak_Nm',Nvec(1)*max(abs(Te(:))),...
            'case_peak_over_Uact_peak',casePeak/max(Nvec(1)*max(abs(Te(:))),eps),...
            'case_near_ref_reversal_50ms',caseNearRev);
        if mi==1
            pairStatic(sample)=casePeak;pairStaticMean(sample)=mean(branchPeaks);
            pairClass(sample)=cls;
        else
            pairDynamic(sample)=casePeak;pairDynamicMean(sample)=mean(branchPeaks);
        end
        done=done+1;
        if mod(done,20)==0||done==1
            fprintf('PEAK READ %d/400, elapsed %.1f s, %s\n',done,toc(tstart),label);
        end
    end
end

branchTbl=struct2table([branchCells{:}]);
caseTbl=struct2table([caseCells{:}]);
pairTbl=table((1:200)',pairClass,pairStatic,pairDynamic,...
    pairDynamic-pairStatic,100*(pairDynamic-pairStatic)./pairStatic,...
    double(pairDynamic>pairStatic),pairStaticMean,pairDynamicMean,...
    100*(pairDynamicMean-pairStaticMean)./pairStaticMean,...
    'VariableNames',{'sample_index','scenario_class','static_case_tau_peak_Nm',...
    'dynamic_case_tau_peak_Nm','diff_Nm','pct_diff','dynamic_greater',...
    'static_branch_mean_peak_Nm','dynamic_branch_mean_peak_Nm','mean_pct_diff'});
writetable(branchTbl,fullfile(outdir,'week1_tau_peak_events.csv'));
writetable(caseTbl,fullfile(outdir,'week1_peak_case_summary.csv'));
writetable(pairTbl,fullfile(outdir,'week1_peak_pair_comparison.csv'));

% ---------------- summary ----------------
S=struct();
S.analysis_version=analysis_version;
S.generated=datestr(now,'yyyy-mm-dd HH:MM:SS');
S.matlab=version;
S.scope=['Read-only postprocessing of the 400 already observed frozen trajectories. ',...
    'No new simulation, no tuning, no motor design. Paired task (200) is the sample unit; ',...
    'branch records and time samples are not independent samples.'];
S.sampling='Peaks include the terminal state; tau/Te live on the n+1 grid (0.1 ms).';
S.definitions=['Te electromagnetic torque (motor side); Uact=N*Te realized equivalent drive ',...
    'torque referred to branch side; tau actual branch torque from the flexible mechanical state.'];
S.counts=struct('trajectories',done,'branch_records',height(branchTbl),'paired_tasks',200);

for mi=1:2
    m=method_ids{mi};
    c=caseTbl(strcmp(caseTbl.method_id,m),:);
    b=branchTbl(strcmp(branchTbl.method_id,m),:);
    st=struct();
    st.case_peak_mean_Nm=mean(c.case_tau_abs_peak_Nm);
    st.case_peak_median_Nm=median(c.case_tau_abs_peak_Nm);
    st.case_peak_p95_Nm=pct(c.case_tau_abs_peak_Nm,95);
    st.case_peak_max_Nm=max(c.case_tau_abs_peak_Nm);
    [~,ix]=max(c.case_tau_abs_peak_Nm);
    st.case_peak_max_case_id=char(c.case_id(ix));
    st.branch_peak_mean_Nm=mean(b.tau_abs_peak_Nm);
    st.branch_crest_factor_mean=mean(b.tau_crest_factor);
    st.branch_crest_factor_max=max(b.tau_crest_factor);
    st.amplified_branches=sum(b.tau_abs_peak_Nm>b.Uact_abs_peak_Nm);
    st.tau_over_Uact_peak_mean=mean(b.tau_peak_over_Uact_peak);
    st.tau_over_Uact_peak_p95=pct(b.tau_peak_over_Uact_peak,95);
    st.tau_over_Uact_peak_max=max(b.tau_peak_over_Uact_peak);
    st.tau_over_Uact_at_peak_median=median(b.tau_peak_over_Uact_at_peak);
    st.tau_initial_abs_mean_Nm=mean(abs(b.tau_initial_Nm));
    st.tau_initial_abs_max_Nm=max(abs(b.tau_initial_Nm));
    st.prepeak_slope_abs_mean_Nms=mean(abs(b.tau_prepeak_slope_20ms_Nms));
    st.prepeak_slope_abs_p95_Nms=pct(abs(b.tau_prepeak_slope_20ms_Nms),95);
    st.peak_near_ref_reversal_share=mean(b.near_ref_reversal_50ms);
    st.peak_after_zero_crossing_share=mean(b.tau_zero_crossed_before_peak);
    st.Te_peak_minus_Kt_iq_median=median(b.Te_peak_over_Kt_iq);
    st.branch_at_case_peak_counts=[sum(c.branch_at_case_peak==1),...
        sum(c.branch_at_case_peak==2),sum(c.branch_at_case_peak==3)];
    hc=histcounts(c.case_tau_peak_time_s,0:0.25:6);
    st.case_peak_time_hist_0p25s=hc;
    byc=struct();
    for cls=1:4
        cc=c(c.scenario_class==cls,:);
        byc.(sprintf('class_%d',cls))=struct('label',class_label(cls),...
            'cases',height(cc),...
            'case_peak_mean_Nm',mean(cc.case_tau_abs_peak_Nm),...
            'case_peak_p95_Nm',pct(cc.case_tau_abs_peak_Nm,95),...
            'case_peak_max_Nm',max(cc.case_tau_abs_peak_Nm),...
            'case_peak_time_mean_s',mean(cc.case_tau_peak_time_s),...
            'case_peak_time_max_s',max(cc.case_tau_peak_time_s));
    end
    st.by_scenario_class=byc;
    [~,order]=sort(c.case_tau_abs_peak_Nm,'descend');
    top=cell(1,10);
    for k=1:10
        row=c(order(k),:);
        top{k}=struct('case_id',char(row.case_id),'branch',row.branch_at_case_peak,...
            'tau_peak_Nm',row.case_tau_abs_peak_Nm,'peak_time_s',row.case_tau_peak_time_s,...
            'scenario_class',row.scenario_class);
    end
    st.top10_cases=top;
    S.(m)=st;
end

S.paired_comparison=struct(...
    'dynamic_greater_pairs',sum(pairTbl.dynamic_greater),...
    'pairs_total',200,...
    'static_mean_trajectory_peak_Nm',mean(pairTbl.static_case_tau_peak_Nm),...
    'dynamic_mean_trajectory_peak_Nm',mean(pairTbl.dynamic_case_tau_peak_Nm),...
    'mean_pct_diff',mean(pairTbl.pct_diff),...
    'median_pct_diff',median(pairTbl.pct_diff),...
    'p95_pct_diff',pct(pairTbl.pct_diff,95),...
    'worst_pct_diff',min(pairTbl.pct_diff),...
    'pairs_dynamic_lower_by_more_than_5pct',sum(pairTbl.pct_diff < -5));

% stage-1 reproduction check (planning_evidence_20261024 / frozen checks)
S.stage1_reproduction=struct(...
    'reference_static_mean_trajectory_tau_peak_Nm',57204.95405269266,...
    'reference_dynamic_mean_trajectory_tau_peak_Nm',58093.02740014753,...
    'reference_dynamic_greater_pairs',151,...
    'abs_error_static_mean',abs(mean(pairTbl.static_case_tau_peak_Nm)-57204.95405269266),...
    'abs_error_dynamic_mean',abs(mean(pairTbl.dynamic_case_tau_peak_Nm)-58093.02740014753),...
    'reproduced_dynamic_greater_pairs',sum(pairTbl.dynamic_greater),...
    'status','reproduced when all errors are numerically zero');

S.cautions=['Rows summarize different records; maxima need not be simultaneous and must not be ',...
    'combined into one rated operating point. Observed peaks are development/regression evidence ',...
    'of the frozen tasks only; they are not ratings, safety limits, field distributions or ',...
    'independent confirmation of any new method.'];

fid=fopen(fullfile(outdir,'week1_peak_summary.json'),'w','n','UTF-8');
fwrite(fid,jsonencode(S,'PrettyPrint',true),'char');fclose(fid);
fprintf('PEAK LOCALIZATION COMPLETE: %d trajectories, elapsed %.1f s\n',done,toc(tstart));
end

function v=pct(x,p)
%PCT Percentile by linear interpolation on sorted data (no toolbox needed).
x=sort(x(:));n=numel(x);
if n==0,v=NaN;return;end
k=1+(n-1)*p/100;
lo=floor(k);hi=ceil(k);
v=x(lo)+(k-lo)*(x(hi)-x(lo));
end

function s=class_label(cls)
labs={'normal','derated','heavy','late_report'};
if cls>=1&&cls<=4,s=labs{cls};else,s='unknown';end
end
