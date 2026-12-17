"""Streamlit replay of the UC03 held-out decisions."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent / 'data'
st.set_page_config(page_title='Shiftbook | Equipment reliability', page_icon='⚙', layout='wide')
st.markdown("""<style>
:root {--ink:#112f38;--green:#006a60;--slate:#567079}
.stApp {background:#f4f7f6;color:var(--ink)}
.block-container {padding:1.3rem 3.6% 3rem;max-width:1550px}
header[data-testid="stHeader"] {display:none!important;pointer-events:none!important}
[data-testid="stToolbar"] {visibility:hidden}
[data-testid="stVerticalBlock"] {gap:0.85rem}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stLayoutWrapper"] {border-color:#dce5e3}
[data-testid="stVerticalBlock"][style*="border:"] {background:#fff}
.stApp h1 {font-size:2rem;letter-spacing:-.04em;font-weight:700;line-height:1.15;padding:0 0 .24rem}
.stApp h2 {font-size:1.22rem;font-weight:650;letter-spacing:-.025em;padding:0 0 .1rem}
.stApp h3 {font-size:1rem;padding:.15rem 0}
.brand {display:flex;align-items:center;gap:11px;color:#17423e;font-weight:750;font-size:19px;letter-spacing:-.5px}
.brand svg {background:#006a60;border-radius:9px;padding:5px}
.tag {font-size:10px;font-weight:700;letter-spacing:1.25px;color:#54716f;padding-left:12px;border-left:1px solid #bfd4cf}
.sub {color:#536f73;font-size:14px;line-height:1.5;margin-bottom:6px}
.stat {border:1px solid #dce6e3;border-radius:13px;background:#fff;padding:12px 18px;min-height:112px;margin:4px 0 14px}
.stat strong {display:block;font-size:30px;letter-spacing:-1.2px;line-height:1.35;margin:3px 0}
.stat label,.eyebrow {font-size:11px;letter-spacing:.85px;text-transform:uppercase;font-weight:700;color:#52706e}
.stat small {font-size:12px;color:#597472}
.stat.dark {background:#083f3d;border-color:#083f3d;color:#fff}
.dark small,.dark label {color:#c2e2db}
.stat.warn strong {color:#a85b20}
.tip {margin:5px 0 12px;padding:12px 15px;background:#e2efea;color:#174a44;border-radius:9px;font-size:14px}
.caution {background:#fff1df;color:#864616}
.fact {display:flex;justify-content:space-between;gap:8px;font-size:14px;padding:6px 0;border-bottom:1px solid #e5ecea}
.fact span {color:#516b70}
@media(max-width:700px){.block-container{padding-top:1.4rem}.stat{min-height:96px}.tag{display:none}}
</style>""",unsafe_allow_html=True)

def html(text):
    st.markdown(text,unsafe_allow_html=True)

def title(text, desc):
    html(f'<h1>{text}</h1><div class="sub">{desc}</div>')

def heading(text, desc=''):
    html(f'<h2>{text}</h2><div class="sub">{desc}</div>')

def cards(items):
    for column,(label,value,detail,kind) in zip(st.columns(len(items)),items):
        with column:
            html(f'<div class="stat {kind}"><label>{label}</label><strong>{value}</strong><small>{detail}</small></div>')

def facts(items):
    html(''.join(f'<div class="fact"><span>{label}</span><b>{value}</b></div>' for label,value in items))

def note(text, warning=False):
    html(f'<div class="tip {"caution" if warning else ""}">{text}</div>')

def plot(fig, height=230):
    fig.update_layout(height=height,margin=dict(l=44,r=25,t=8,b=42 if height>180 else 23),showlegend=False,
                      font=dict(family='Arial',size=12,color='#476269'),
                      paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
                      hoverlabel=dict(bgcolor='#103d3b',font_color='white'))
    fig.update_xaxes(showgrid=False,zeroline=False)
    fig.update_yaxes(gridcolor='#e2ebe8',zeroline=False)
    st.plotly_chart(fig,theme=None,config={'displayModeBar':False},width='stretch')

@st.cache_data(show_spinner=False)
def read(name, stamp):
    return pd.read_csv(ROOT/name)

def data(name):
    return read(name,(ROOT/name).stat().st_mtime_ns)

if not (ROOT/'test_decisions.csv.gz').is_file():
    st.error('Missing decision files. Include the data folder from this repository.')
    st.stop()
q = data('test_decisions.csv.gz')
winner = json.loads((ROOT/'selection.json').read_text())['winner']
a,b = st.columns([1,1.2],vertical_alignment='center')
with a:
    html("""<div class="brand"><svg width="34" height="34" viewBox="0 0 24 24"><path d="M2 13h4l3-9 5 16 3-10 2 3h3" fill="none" stroke="#fff" stroke-width="2.1" stroke-linejoin="round" stroke-linecap="round"/></svg>Shiftbook <span class="tag">EQUIPMENT RELIABILITY</span></div>""")
with b:
    pages = ['Inspection queue','Model evidence','Data quality']
    page = st.segmented_control('Workspace',pages,default=pages[0],
                                label_visibility='collapsed',width='stretch')

nice = {'temperature_c':'Temperature','vibration_mm_s':'Vibration','pressure_bar':'Pressure',
        'load_pct':'Load','operating_hours':'Operating hours'}
units = ['°C','mm/s','bar','%','h']

@st.cache_data(show_spinner=False)
def history(stamp):
    return pd.read_csv(ROOT/'history.csv.gz',usecols=['equipment_id','observed_at',*nice]).set_index('equipment_id').sort_index()

@st.cache_data(show_spinner=False)
def patch_index(stamp):
    return pd.read_csv(ROOT/'patches.csv.gz',index_col='row').inspection_patch.dropna()

def detail(row):
    heading(row.equipment_id,f"{row.plant_id} &nbsp; / &nbsp; {row.equipment_family.title()} &nbsp; / &nbsp; {row.record_id}")
    if row.review:
        flags = []
        if row.missing_sensors: flags.append('sensor gap')
        if row.equipment_family == 'unknown': flags.append('unknown family')
        if row.gap_days != 1: flags.append('gap in history')
        if row.note == 'blocked': flags.append('blocked note')
        if row.patch_status == 'malformed': flags.append('invalid patch')
        note('Review evidence · '+', '.join(flags), True)
    if row.near_cutoff:
        note('Near the capacity limit. Small ranking changes can move this reading in or out.',True)
    facts([('Stop risk in 24 h',f'{row.risk:.1%}'),('Expected downtime',f'{row.expected_h:.2f} h'),
           ('90% target range',f'{row.lower_h:.1f} – {row.upper_h:.1f} h'),('Operating group',row.group)])
    sensor = row.sensitive_sensor
    trend = history((ROOT/'history.csv.gz').stat().st_mtime_ns).loc[[row.equipment_id]]
    trend = trend[trend.observed_at.str[:10] <= row.date].tail(8)
    idx = list(nice).index(sensor)
    st.markdown(f'**{nice[sensor]}**  ·  {units[idx]}')
    f = go.Figure(go.Scatter(x=pd.to_datetime(trend.observed_at),y=trend[sensor],mode='lines+markers',
        line=dict(color='#007867',width=2.5), marker=dict(size=7),fill='tozeroy',fillcolor='rgba(0,121,107,.08)',
        hovertemplate='%{x|%d %b} · %{y:.2f}<extra></extra>'))
    f.update_xaxes(tickformat='%d %b',nticks=5)
    f.update_yaxes(rangemode="tozero",nticks=4)
    plot(f,155)
    st.caption(f"Resetting {nice[sensor].lower()} to its training median changes raw risk by "
               f"{-row.change_pp:+.1f} percentage points. This check holds history fixed.")
    with st.expander('Readings and inspection evidence'):
        facts([(label, 'Missing' if pd.isna(row[key]) else f'{row[key]:,.2f} {u}')
               for (key,label),u in zip(nice.items(),units)])
        facts([('Note category',row.note),('Inspection patch',row.patch_status),('Delivery',f'{row.delivery:,}')])
        if row.patch_status == 'valid':
            tile = patch_index((ROOT/'patches.csv.gz').stat().st_mtime_ns).loc[row.delivery-1]
            st.image(np.array(json.loads(tile),dtype='uint8').repeat(12,0).repeat(12,1),caption='8 × 8 synthetic patch')
        st.caption('The selected GRU uses sensors, equipment family and history. Images and notes are for review only.')
    with st.expander('Reveal historical outcome'):
        if pd.isna(row.stop):
            st.write('Unverified outcome · '+row.label_status)
        else:
            st.write(f'{"Stop" if row.stop else "No stop"} · {row.hours:.2f} h of downtime')
        st.caption('Future outcomes were withheld when building the queue.')

if page in (None,pages[0]):
    title('Inspection queue','Historical replay &nbsp; / &nbsp; 16 Feb – 5 Mar 2026 &nbsp; / &nbsp; Simulated readings at 00:00 UTC')
    c1,c2,c3,c4 = st.columns([1.1,1.1,1.25,1.35])
    day = c1.selectbox('Shift date',q.date.unique(),format_func=lambda s:pd.Timestamp(s).strftime('%d %b %Y'))
    site = c2.selectbox('Plant',['All plants',*sorted(q.plant_id.unique())])
    pct = c3.selectbox('Daily inspection limit',[10,8,5,2],format_func=lambda p:f'{p}% of readings')
    view = c4.selectbox('Show',['Inspection list','Review flags','All readings','Outside queue'])
    today = q[q.date.eq(day)].copy()
    cap = len(today)*pct//100
    today['selected'] = today['rank'].le(cap) & today.risk.gt(6/105)
    today['near_cutoff'] = (today['rank']-cap).abs() <= max(1,.05*cap)
    scope = today if site == 'All plants' else today[today.plant_id.eq(site)]
    picks = scope[scope.selected]
    cards([('Eligible readings',f'{len(scope):,}',site,''),
           ('Inspections',f'{len(picks):,}',f'{today.selected.sum():,} of {cap:,} fleet slots used','dark'),
           ('Expected downtime',f'{picks.expected_h.sum():,.1f} h','Across selected readings',''),
           ('Review flags',f'{int(picks.review.sum()):,}','Selected with evidence issues','warn')])
    if site != 'All plants':
        st.caption('The daily limit applies across all plants. Filtering keeps the original fleet ranks.')
    shown = {'Inspection list':picks,'Review flags':scope[scope.review],
             'All readings':scope,'Outside queue':scope[~scope.selected]}[view]
    left,right = st.columns([1.72,1],gap='medium')
    with left, st.container(border=True):
        heading(f'{view} · {len(shown):,}','Select a row to inspect its sensor history. Ranks are fleet-wide.')
        if not shown.empty:
            table = shown[['rank','equipment_id','plant_id','risk','expected_h','review','selected']].copy()
            table['risk'] *= 100
            table['review'] = np.where(table.review,'Review','—')
            table['selected'] = np.where(table.selected,'Inspect','Hold')
            table.columns = ['Rank','Machine','Plant','Risk','Hours','Evidence','Action']
            event = st.dataframe(table,hide_index=True,height=388,width='stretch',
                on_select='rerun',selection_mode='single-row',key=f'rows-{day}-{site}-{pct}-{view}',
                column_config={'Risk':st.column_config.ProgressColumn('24 h risk',format='%.1f%%',min_value=0,max_value=100),
                               'Hours':st.column_config.NumberColumn('Exp. h',format='%.2f')})
            index = event.selection.rows[0] if event.selection.rows else 0
            export = shown[['date','rank','record_id','equipment_id','plant_id','selected','risk','expected_h',
                            'lower_h','upper_h','group','review','near_cutoff','sensitive_sensor','change_pp']]
            st.download_button('Download visible rows',export.to_csv(index=False),f'inspections_{day}_{pct}pct.csv','text/csv',icon=':material/download:')
        else:
            note('No readings match these filters. Choose another plant or view.')
    with right, st.container(border=True):
        if not shown.empty:
            detail(shown.iloc[index])
        else:
            heading('No reading selected')

elif page == pages[1]:
    val = data('validation.csv').set_index('model')
    results = data('test_metrics.csv').set_index('model')
    r = results.loc[winner]
    known = q[q.stop.notna()]
    title('Model evidence',f'{winner} &nbsp; / &nbsp; All 18 test days &nbsp; / &nbsp; 10% daily limit &nbsp; / &nbsp; {len(known):,} verified outcomes')
    cards([('Queue precision',f'{r.precision:.1%}',f'{known.stop.mean():.1%} across all verified readings','dark'),
           ('Stop recall',f'{r.recall:.1%}',f'{r.captured:,.0f} stops captured',''),
           ('Missed stops',f'{r.missed:,.0f}',f'{r.false_alerts:,.0f} false alerts','warn'),
           ('Downtime RMSE',f'{r.RMSE_h:.2f} h',f'{r.MAE_h:.2f} h mean absolute error','')])
    note('Shadow trial only. Keep routine inspections in place. Most stops fall outside the queue.',True)
    l,rcol = st.columns(2)
    with l, st.container(border=True):
        heading('Does risk match the stop rate?','Each point represents one tenth of verified readings.')
        rates = data('reliability.csv')
        fig = go.Figure(go.Scatter(x=[0,.55],y=[0,.55],mode='lines',line=dict(dash='dot',color='#90a6a7'),hoverinfo='skip'))
        fig.add_trace(go.Scatter(x=rates.predicted,y=rates.observed,mode='lines+markers',
                      line=dict(color='#007568',width=3),marker=dict(size=9),
                      hovertemplate='Predicted %{x:.1%}<br>Observed %{y:.1%}<extra></extra>'))
        fig.update_xaxes(tickformat='.0%',title='Predicted risk')
        fig.update_yaxes(tickformat='.0%',title='Observed rate')
        plot(fig)
    with rcol, st.container(border=True):
        heading('Where do stops concentrate?','Verified stop rate by operating condition.')
        groups = data('operating_groups.csv').sort_values('stop_rate')
        fig = go.Figure(go.Bar(x=groups.stop_rate,y=groups.group,orientation='h',text=groups.stop_rate,
                      texttemplate='%{text:.1%}',textposition='outside',marker_color=['#82b9af','#42877d','#99a9b1','#c37739'],
                      hovertemplate='%{y} · %{x:.1%}<extra></extra>'))
        fig.update_xaxes(tickformat='.0%',range=[0,.42])
        fig.update_yaxes(automargin=True)
        plot(fig)
    heading('Evidence comparison','Selected on validation cost. Runtime is the median of seven warm CPU batches of 4,096 readings.')
    comparison = results[['precision','recall','AP','AUROC','Brier','RMSE_h','cost']].copy()
    comparison.insert(0,'Validation cost',val.cost)
    comparison.insert(1,'Batch ms',val.ms_per_4096)
    st.dataframe(comparison.rename(columns={'cost':'Test cost','RMSE_h':'RMSE (h)'}).round(4),width='stretch')
    note(f"History reduced validation cost by {val.loc['MLP','cost']-val.loc[winner,'cost']:,.0f} units versus current readings alone. "
         f"Adding images and notes to history improved cost by just {val.loc[winner,'cost']-val.loc['All inputs','cost']:,.0f} units.")
    with st.expander('Inspection budgets and unknown outcomes'):
        st.dataframe(data('capacity_scenarios.csv'),hide_index=True,width='stretch')
        st.write('100 units per miss, 5 extra per false alert and 1 per inspection. Bounds use the best and worst outcomes for unverified rows.')
        st.caption('Test cost in the comparison table is the lower bound. Simulated costs do not establish savings.')
    with st.expander('Downtime error and uncertainty'):
        note(f"The 90% target range covers {known.covered.mean():.1%} of readings but only "
             f"{known.loc[known.stop.eq(1),'covered'].mean():.1%} of stops. A zero forecast has MAE "
             f"{known.hours.mean():.2f} h and RMSE {np.sqrt((known.hours**2).mean()):.2f} h.",True)
        st.write('95% bootstrap intervals across machines')
        st.dataframe(data('uncertainty.csv').rename(columns={'Unnamed: 0':'Measure'}).round(4),hide_index=True)
    with st.expander('Investigate missed stops and false alerts'):
        category = st.selectbox('Outcome',['Missed','False alert','Unknown'])
        sample = q[q.result.eq(category)].sort_values('hours' if category=='Missed' else 'risk',ascending=False)
        st.dataframe(sample[['date','record_id','equipment_id','rank','capacity','risk','expected_h','hours','review']].head(100).round(3),hide_index=True)
else:
    title('Data quality','Delivery audit &nbsp; / &nbsp; All dates &nbsp; / &nbsp; JSON source')
    audit = data('reconciliation.csv').set_index('status').rows
    summary = json.loads((ROOT/'summary.json').read_text())
    cards([('Delivered',f'{audit.sum():,}','Raw JSON objects',''),
           ('Eligible',f'{summary["rows"]:,}',f'{summary["machines"]:,} machines','dark'),
           ('Excluded',f'{audit.sum()-summary["rows"]:,}','Traceable to source delivery',''),
           ('Unverified outcomes',f'{summary["unknown"]:,}','Excluded from fitting and metrics','warn')])
    left,right = st.columns(2)
    with left, st.container(border=True):
        heading('Why deliveries were excluded','Each excluded delivery appears once.')
        reasons = audit.drop('eligible').sort_values()
        f = go.Figure(go.Bar(y=reasons.index,x=reasons,orientation='h',marker_color='#157c72',
                  text=reasons,texttemplate='%{text:,}',textposition='outside',hoverinfo='skip'))
        f.update_yaxes(automargin=True)
        f.update_xaxes(range=[0,reasons.max()*1.25],tickformat=',')
        plot(f,215)
    with right, st.container(border=True):
        heading('Evidence checks','Eligible observations only')
        facts([('Incomplete sensor set',f'{summary["gaps"]:,}'),
               ('Blocked operator notes',f'{summary["blocked"]:,}'),
               ('Valid image patches',f'{summary["valid"]:,}'),
               ('Malformed patches',f'{summary["malformed"]:,}'),
               ('Missing patches',f'{summary["missing"]:,}'),
               ('Unverified label pairs',f'{summary["unknown"]:,}')])
    note('Only recognised note categories enter experiments. Invalid patches are masked. An unverified outcome never changes eligibility.')
    heading('Excluded deliveries','Search by record or machine ID. The delivery number is the one-based JSON position.')
    ledger = data('excluded_deliveries.csv')
    col1,col2 = st.columns(2)
    reason = col1.selectbox('Reason',['All exclusions',*ledger.status.unique()])
    query = col2.text_input('Search IDs',placeholder='M0000013').strip().upper()
    if reason != 'All exclusions':
        ledger = ledger[ledger.status.eq(reason)]
    if query:
        ledger = ledger[ledger.record_id.str.contains(query,regex=False)|ledger.equipment_id.str.contains(query,regex=False)]
    st.dataframe(ledger,hide_index=True,height=275,width='stretch')
    st.download_button('Download filtered exclusions',ledger.to_csv(index=False),'excluded.csv','text/csv')
st.caption('UC03   /   AI-assisted reference   /   Simulated data   /   Planner review only')

