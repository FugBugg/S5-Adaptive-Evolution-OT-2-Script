"""Nominal volume audit of Annotated_code.py. No robot connection."""
import math
SUBS=('SUBSTRATE_1','SUBSTRATE_2','SUBSTRATE_3')
CONDS=('increment_1_concentrations','increment_2_concentrations','SUBSTRATE_1_ONLY_concentrations')
SLOTS=('SOURCE_PLATE_SLOT','STEP_1_DESTINATION_PLATE_SLOT','STEP_2_DESTINATION_PLATE_SLOT','MEDIA_RESERVOIR_SLOT','COMBINED_RESERVOIR_SLOT','NORMALIZATION_PLATE_SLOT','MULTI_TIP_SLOT','MULTI_TIP_SLOT_2','MULTI_TIP_SLOT_3','SINGLE_TIP_SLOT')
def targets_for(g,key):
    return g[key] if key==CONDS[2] else g['increment_concentrations'][key.removesuffix('_concentrations')]

def plan(g):
    errors=[];warnings=[];stage=0;stage_errors=[[],[],[]]
    def error(msg):
        errors.append(msg);stage_errors[stage].append(msg)
    def req(ok,msg):
        if not ok:error(msg)
    def num(v,name,positive=False):
        try:
            v=float(v)
            if not math.isfinite(v) or v<0 or (positive and v==0):raise ValueError()
            return v
        except (ValueError,TypeError):error(name+' must be finite and '+('positive' if positive else 'non-negative'));return 0.0
    def well(w,rows='ABCDEFGH'):return isinstance(w,str) and len(w)>1 and w[0] in rows and w[1:] in [str(i) for i in range(1,13)]
    parents=g['parent_layout'];n=len(parents);cols=sum(len(p['columns']) for p in parents);cc=math.ceil((n+1)/4)
    req(1<=n<=9,'Select 1–9 parents.');req(cols+cc<=12,'Experimental columns plus controls exceed plate capacity.')
    req([p['parent'] for p in parents]==list(range(1,n+1)),'Parent IDs must be sequential.')
    req([c for p in parents for c in p['columns']]==list(range(1,cols+1)) and all(p['columns'] for p in parents),'Each parent needs contiguous sequential columns.')
    src=[p['source_well'] for p in parents];req(all(well(w) for w in src) and len(set(src))==n,'Source wells must be valid and unique.')
    V=num(g['destination_volume_ul'],'Destination volume',True);M=num(g['media_volume_per_destination_well_ul'],'Calculated media volume',True);L=num(g['cell_volume_per_destination_well_ul'],'Calculated cell volume',True)
    am=g['MEDIA_VOLUME_PER_WELL_UL'];al=g['CELL_VOLUME_PER_WELL_UL'];av=am+al
    req(V==100,'Current protocol requires 100 µL destination volume.');req(abs(M+L-V)<1e-7,'Calculated media and cell volumes must sum to final volume.')
    req(abs(M-am)<1e-7 and abs(L-al)<1e-7,'Calculation volumes must match the annotated protocol’s fixed 80/20 µL transfers.')
    u=num(g['target_od600'],'Target OD600',True);sm=num(g['SAFETY_MEDIA'],'Media safety',True);sc=num(g['SAFETY_CELLS'],'Cell safety',True)
    req(sm>=1 and sc>=1,'Safety factors must be at least 1.')
    req(set(g['increment_concentrations'])=={'increment_1','increment_2'},'Exactly two increments are required.')
    stage=2
    lo=num(g['pipette_min_volume_ul'],'Pipette minimum',True);hi=num(g['PIPETTE_MAX_VOLUME_UL'],'Pipette maximum',True);req(lo==20 and hi==300,'Only P300 GEN2 20–300 µL is supported.')
    req(g['MULTI_PIPETTE_NAME']=='p300_multi_gen2' and g['SINGLE_PIPETTE_NAME']=='p300_single_gen2','Use the original P300 GEN2 pair.')
    req({g['MULTI_MOUNT'],g['SINGLE_MOUNT']}=={'left','right'},'Pipette mounts must differ.')
    req(g['RESERVOIR_LABWARE']=='4ti0131_12_reservoir_21000ul' and g['PLATE_LABWARE']==g['NORMALIZATION_PLATE_LABWARE']=='costar3370flatbottomtransparent_96_wellplate_200ul','Capacity checks apply only to the original labware definitions.')
    req(g['MULTI_TIP_LABWARE']==g['SINGLE_TIP_LABWARE']=='opentrons_96_tiprack_300ul','Use the original 300 µL tip racks.')
    slots=[str(g[k]) for k in SLOTS];req(len(set(slots))==len(slots) and all(s in [str(j) for j in range(1,12)] for s in slots),'Deck slots must be unique in 1–11; all three multichannel racks are required by the annotated protocol.')
    multi_racks=sum(g[k] is not None for k in ('MULTI_TIP_SLOT','MULTI_TIP_SLOT_2','MULTI_TIP_SLOT_3'))
    req(n+3<=12*multi_racks and 2*n+3<=96,'Not enough tip racks for this run.')
    for label,keys,mp in [('Stock',set((*SUBS,'BUFFER')),g['MEDIA_RESERVOIR_WELLS']),('Combined',{'CARBON_STEP_1','CARBON_STEP_2','SUBSTRATE_1_ONLY'},g['COMBINED_RESERVOIR_WELLS'])]:
        req(set(mp)==keys and all(well(w,'A') for w in mp.values()) and len(set(mp.values()))==len(mp),label+' reservoir assignments must be valid and distinct.')
    cap=num(g['reservoir_capacity_ul'],'Reservoir capacity',True);req(cap==21000,'Original reservoir channel capacity is 21,000 µL.')
    dead=num(g['reservoir_residual_ul'],'Combined residual');sd=num(g['stock_residual_ul'],'Stock residual')
    for k in ('ASPIRATE_RATE','ASPIRATE_RATE_FOR_POOLING','DISPENSE_RATE','MIX_RATE','RESERVOIR_MIX_VOLUME_UL','MIX_REPETITIONS_RESERVOIR','MIX_FACTOR','ASPIRATE_DEPTH_96PLATE','ASPIRATE_DEPTH_RESERVOIR','DISPENSE_HEIGHT_MM','TOUCH_TIP_SPEED'):
        num(g[k],k,True)
    req(isinstance(g['MIX_REPETITIONS_RESERVOIR'],int) and g['MIX_REPETITIONS_RESERVOIR']>=1,'Mix repetitions must be a positive integer.')
    req(0<g['MIX_FACTOR']<=1,'Mix factor must be in (0, 1].')
    req(lo<=g['RESERVOIR_MIX_VOLUME_UL']<=hi,'Reservoir mix stroke must be in pipette range.')
    def stroke(v,label,split=False,minimum=None,maximum=None):
        low=lo if minimum is None else minimum;high=hi if maximum is None else maximum
        if v<=0:return
        if split and high>0:v/=math.ceil(v/high)
        req(low-1e-7<=v<=high+1e-7,f'{label}: {v:.2f} µL outside {low:g}–{high:g} µL pipette range.')
    stage=1
    stocks={s:num(g['stock_inputs'][s]['concentration_mol_per_l'],s+' stock',True) for s in SUBS}
    mixes={};totals={s:0.0 for s in (*SUBS,'BUFFER')}
    for i,key in enumerate(CONDS):
        tar={s:num(targets_for(g,key)[s],key+' '+s) for s in SUBS}
        if i==2:req(tar[SUBS[1]]==tar[SUBS[2]]==0,'Positive controls must contain only substrate 1.')
        count=cols*8+2 if i<2 else n*4;batch=count*M*(sm if i<2 else 3)
        per={s:tar[s]*V/stocks[s] if stocks[s] else 0 for s in SUBS};per['BUFFER']=M-sum(per.values());req(per['BUFFER']>=-1e-7,key+': concentrations exceed available media volume.')
        amounts={s:max(0,v)*batch/M if M else 0 for s,v in per.items()};actual={s:amounts[s]/batch*am if batch else 0 for s in amounts}
        # The P300 multi aspirates one eighth of the total per channel and splits equal strokes.
        transfer_counts={s:math.ceil(v/8/300) if v>0 else 0 for s,v in amounts.items()}
        transfer_strokes={s:v/8/transfer_counts[s] if transfer_counts[s] else 0 for s,v in amounts.items()}
        mixes[key]={'well_count':count,'batch_ul':batch,'per_well':actual,'amounts':amounts,'targets':tar,'per_channel_stroke_ul':transfer_strokes,'transfer_counts':transfer_counts}
        stage=2
        req(batch<=cap,key+' exceeds reservoir capacity.');req(batch-count*am>=dead-1e-7,key+' does not cover dispensed media plus residual allowance.')
        req(batch>=8*g['RESERVOIR_MIX_VOLUME_UL']-1e-7,f'{key}: {batch:.2f} µL batch is smaller than 8 × the reservoir mixing stroke ({8*g["RESERVOIR_MIX_VOLUME_UL"]:.2f} µL).')
        stage=1
        for s,v in amounts.items():totals[s]+=v;stroke(v/8,key+' '+s+' per channel',True,20,300)
    stage=0
    norms=[];norm_od=u*V/L if L else 0
    for i,p in enumerate(parents):
        od=num(p['od600'],f'Parent {i+1} OD600',True);available=num(g.get('source_volume_ul',100),f'Parent {i+1} source volume',True);recover=available
        req(available<=g['MAX_SOURCE_WELL_VOLUME_UL'],f'Parent {i+1}: source volume exceeds well capacity.')
        c=len(p['columns']);count=2*(8*c+2);batch=count*al*sc;raw=norm_od*batch/od if od else 0;buffer=batch-raw;per=batch/8;remaining=per-2*c*al
        req(buffer>=-1e-7,f'Parent {i+1}: desired normalized OD cannot be achieved.');req(raw<=recover+1e-7,f'Parent {i+1}: needs {raw:.2f} µL culture; {recover:.2f} µL available.')
        req(per<=200,f'Parent {i+1}: normalization well volume exceeds 200 µL.');req(remaining>=al-1e-7,f'Parent {i+1}: pooling withdraws {al} µL but only {remaining:.2f} µL remains per well.')
        req(remaining+7*al<=200+1e-7,f'Parent {i+1}: pooling exceeds normalization well capacity.');req(remaining+7*al>=4*al-1e-7,f'Parent {i+1}: insufficient pooled suspension for controls.')
        stroke(raw,f'Parent {i+1} source aspiration',minimum=20,maximum=300);stroke(max(0,buffer)/8,f'Parent {i+1} normalization buffer per channel',minimum=20,maximum=300)
        stage=2
        stroke(per*g['MIX_FACTOR'],f'Parent {i+1} normalization mixing');stroke(4*al*g['MIX_FACTOR'],f'Parent {i+1} pooled mixing')
        stage=0
        if raw>0 and raw/8<lo:warnings.append(f'Parent {i+1}: individual source aliquots {raw/8:.2f} µL are below nominal P300 range (multi-dispense accuracy unverified).')
        totals['BUFFER']+=max(0,buffer)
        # Theoretical maxima are volume-only, not a promise of robotic feasibility.
        def maximum(j):
            if not od or not V or not u or not sc:return 0
            return max(0,min(12-cc,math.floor((recover*od/(u*V*sc*j)-2)/8+1e-9)))
        norms.append({'parent':i+1,'source_well':p['source_well'],'normalization_well':f'A{i+1}:H{i+1}','columns':p['columns'],'count':count,'theoretical_ul':count*V*u/od if od else 0,'batch_ul':batch,'parent_ul':raw,'buffer_ul':buffer,'recoverable_ul':recover,'normalized_od':norm_od,'per_normalization_well_ul':per,'remaining_per_well_ul':remaining,'pooled_ul':remaining+7*al,'possible_columns':maximum(2),'theoretical_by_increment':{str(j):maximum(j) for j in range(1,6)}})
    stage=2
    totals['BUFFER']+=4*al;loading={s:v+sd if v else 0 for s,v in totals.items()}
    for s,v in loading.items():req(v<=cap,s+' stock channel exceeds capacity.')
    warnings+=['Source-volume checks assume the shared entered source-well volume is accessible; verify aspiration and dead volume experimentally.', 'All protocol code outside GUI_CONFIG is unchanged. Shared tips across stocks, conditions and reservoir mixing may cause carryover; nominal fluorescence assumes none.', 'Pooling leaves very little liquid in normalization wells before aspiration for small allocations. Check recovery and geometry on the robot.', 'Combined-reservoir residual is a planning check only; source code does not add residual volume. Stock loading allowance is not transferred.', 'Normalization is in a 96-well plate, one column per parent. NORMALIZATION_WELLS is an unused legacy reservoir key.', 'No OT-2 simulation or physical validation has been performed. The original final pause message is preserved; a new export is required for changed settings.']
    plate={f'{r}{j}':'Unused' for j in range(1,13) for r in 'ABCDEFGH'}
    for p in parents:
        for j in p['columns']:
            for r in 'ABCDEFGH':
                if f'{r}{j}' in plate:plate[f'{r}{j}']='P'+str(p['parent'])
    free=[f'{r}{j}' for j in range(cols+1,13) for r in 'ABCDEFGH']
    for i,lab in enumerate(['Negative']+[f'Positive P{j}' for j in range(1,n+1)]):
        for w in free[2*i:2*i+2]:plate[w]=lab
    # Physical setup summary uses the same calculation and slot data as export.
    active_subs=SUBS[:g.get('substrate_count',3)]
    stock_rows=[]
    for key in (*active_subs,'BUFFER'):
        label='Buffer' if key=='BUFFER' else g.get(f'substrate_{SUBS.index(key)+1}_name') or f'Substrate {SUBS.index(key)+1}'
        stock_rows.append({'key':key,'name':label,'slot':g['MEDIA_RESERVOIR_SLOT'],'well':g['MEDIA_RESERVOIR_WELLS'][key],'required_ul':totals[key],'loading_ul':loading[key]})
    roles=('Source plate','Destination plate 1','Destination plate 2','Stock reservoir','Combined reservoir','Normalization plate','Multichannel tip rack 1','Multichannel tip rack 2','Multichannel tip rack 3','Single-channel tip rack')
    summary={'substrate_count':len(active_subs),'multi_tip_sets':n+3,'multi_tips':8*(n+3),'single_tips':2*n+3,'total_tips':8*(n+3)+2*n+3,'minimum_multi_racks':math.ceil((n+3)/12),'minimum_single_racks':math.ceil((2*n+3)/96),'configured_multi_racks':multi_racks,'configured_single_racks':1,'plate_count':4,'reservoir_count':2,'stock_residual_ul':sd,'stock_rows':stock_rows,'deck':[{'slot':str(g[k]),'role':role} for k,role in zip(SLOTS,roles) if g[k] is not None]}
    return {'summary':summary,'errors':errors,'stage_errors':stage_errors,'warnings':warnings,'mixes':mixes,'normalization':norms,'stock_totals':totals,'stock_loading':loading,'plate':plate,'columns':cols,'control_columns':cc,'occupied':8*cols+2*(n+1),'max_equal_columns':(12-cc)//max(n,1),'available_columns':12-cc,'normalized_od':norm_od,'multi_tip_sets':n+3,'multi_tip_capacity':12*multi_racks,'multi_tip_racks':multi_racks,'single_tips':2*n+3,'actual_media_ul':am,'actual_cell_ul':al,'actual_final_ul':av}
