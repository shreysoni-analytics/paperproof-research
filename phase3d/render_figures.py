"""Generate publication figures from computed results and crops from sealed PDFs."""
from pathlib import Path
import json
import argparse

from evaluate import ARMS, PREDICTION, WORK, sha, verify_seal, write

HERE=Path(__file__).resolve().parent
OUT=HERE/'figures'
NAMES={'default':'Default print','screen':'Screen media','blanket':'Blanket','adaptive':'Adaptive'}
COLORS={'default':'#6B7280','screen':'#477C9C','blanket':'#A65531','adaptive':'#006F68'}


def format_axes(ax):
    ax.spines[['top','right','left']].set_visible(False)
    ax.spines['bottom'].set_color('#D1D5DB')
    ax.tick_params(axis='both',length=0)
    ax.grid(axis='x',color='#E5E7EB',linewidth=.7)
    ax.set_axisbelow(True)


def save(fig,name,pdf=False):
    fig.savefig(OUT/f'{name}.png',dpi=280,facecolor='white')
    if pdf:
        fig.savefig(OUT/f'{name}.pdf',facecolor='white')
    plt.close(fig)


def performance(result):
    specs=[('recovery','Required content recovered',.90),('excluded_restoration','Excluded content restored',.05),
           ('retention','Baseline required content retained',.99),('usable_links','Required usable links preserved',.95)]
    metrics={(r['metric'],r['arm']):r for r in result['metrics']
             if r['baseline']=='experimental_default' and r['scope']=='all'}
    fig,axes=plt.subplots(2,2,figsize=(11,6.8))
    fig.subplots_adjust(left=.15,right=.97,bottom=.15,top=.82,wspace=.48,hspace=.68)
    fig.text(.055,.94,'Exploratory holdout outcomes',fontsize=22,fontweight='bold',color='#152A3A')
    fig.text(.055,.89,'18 documents · Frozen Chromium default defines opportunities for recovery, exclusion and retention',fontsize=10)
    for ax,(key,title,target) in zip(axes.flat,specs):
        ax.set_title(title,loc='left',fontweight='bold',pad=10)
        ax.axvline(target,color='#374151',ls=(0,(3,3)),linewidth=1)
        for i,arm in enumerate(ARMS):
            r=metrics[key,arm]
            if r['rate'] is None:
                ax.text(.03,i,'N/A',va='center')
            else:
                ax.barh(i,r['rate'],height=.56,color=COLORS[arm])
                ax.text(1.03,i,f'{r["numerator"]}/{r["denominator"]}',va='center',fontsize=9)
        ax.set_yticks(range(4),[NAMES[a] for a in ARMS])
        ax.invert_yaxis()
        ax.set_xlim(0,1.22)
        ax.set_xticks([0,.25,.50,.75,1])
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        format_axes(ax)
    fig.text(.055,.065,'Dashed lines show prospective targets. These counts describe the exploratory sample.',fontsize=9,color='#374151')
    save(fig,'01-exploratory-outcomes',True)


def paired(result):
    fig,ax=plt.subplots(figsize=(9,4.1))
    fig.subplots_adjust(left=.28,right=.96,bottom=.28,top=.74)
    fig.text(.045,.91,'Adaptive versus blanket recovery',fontsize=21,fontweight='bold',color='#152A3A')
    fig.text(.045,.83,'Paired change with descriptive 95% document-bootstrap intervals',fontsize=10)
    ax.axvline(0,color='#374151',linewidth=1)
    for i,(key,title) in enumerate([('recovery','Required recovery'),('excluded_restoration','Excluded restoration')]):
        result_arm=result['paired']['all']['comparisons'][f'adaptive_minus_blanket/{key}']
        value=result_arm['rate']
        ax.errorbar(value,i,xerr=[[value-result_arm['bootstrap_lower']],[result_arm['bootstrap_upper']-value]],
                    fmt='o',color=COLORS['adaptive'],capsize=4,markersize=7,elinewidth=2)
        ax.text(.06,i,f'{result_arm["delta_numerator"]:+d}/{result_arm["denominator"]}',va='center',fontsize=10)
    ax.set_yticks([0,1],['Required recovery','Excluded restoration'])
    ax.set_ylim(1.5,-.5)
    ax.set_xlim(-1.08,.23)
    ax.set_xticks([-1,-.75,-.5,-.25,0])
    ax.set_xticklabels(['−100','−75','−50','−25','0'])
    ax.set_xlabel('Adaptive minus blanket (percentage points)')
    format_axes(ax)
    fig.text(.045,.085,'Negative values mean fewer recovered or restored units. They favor exclusion control, but reduce recovery.',fontsize=9,color='#374151')
    save(fig,'02-paired-tradeoff',True)


def plans():
    return [
        ('03-s07-disclosure','s07','Disclosure recovery', 'Two required instructions become visible.', [
            ('default',(8,22,373,213),'Closed disclosure'),
            ('adaptive',(8,22,373,213),'Expanded disclosure')]),
        ('04-p02-citation','p02','Public snapshot: citation visibility', 'The printed citation remains readable in the retained adaptive PDF.', [
            ('default',(10,391,585,514),'Readable citation'),
            ('blanket',(10,505,585,628),'Opaque footer covers citation'),
            ('adaptive',(10,391,585,514),'Default PDF retained')]),
        ('05-s09-counter','s09','Excluded preference restored', 'Adaptive prints a device preference and still omits the required Counter B instructions.', [
            ('default',(8,20,388,222),'Counter B details missing'),
            ('blanket',(8,20,388,222),'Tabs and preference restored'),
            ('adaptive',(8,20,388,222),'Preference restored, details missing')]),
        ('06-s10-overlay','s10','Two required units remain covered', 'Adaptive retained the default PDF while blanket exposed the lot and receiver.', [
            ('default',(9,21,438,185),'Diagnostics overlay'),
            ('blanket',(9,21,438,185),'Lot and receiver visible'),
            ('adaptive',(9,21,438,185),'Default PDF retained')]),
        ('07-s11-timing','s11','Schedule cue remains unresolved', 'The correct 14:45 cue is visible only in the blanket output among these panels.', [
            ('default',(7,25,405,214),'Cue omitted'),
            ('blanket',(7,25,405,214),'Settled cue visible'),
            ('adaptive',(7,25,405,214),'Pending cue displayed')]),
    ]


def rasterize(predictions):
    import pymupdf
    crops=OUT/'source_crops'
    crops.mkdir(exist_ok=True)
    trace={}
    for name,case,_,_,panels in plans():
        trace[name]=[]
        for arm,box,_ in panels:
            row=predictions['cases'][case]['arms'][arm]
            path=WORK/'phase3b/sealed-run'/row['pdf']
            assert sha(path)==row['pdf_sha256']
            output=crops/f'{case}-{arm}.png'
            with pymupdf.open(path) as pdf:
                pdf[0].get_pixmap(clip=pymupdf.Rect(box),dpi=185,alpha=False).save(output)
            trace[name].append({'case':case,'arm':arm,'page':1,'crop_pdf_points':list(box),'pdf':row['pdf'],
                                'sha256':row['pdf_sha256'],'rasterization_dpi':185,
                                'crop':output.relative_to(OUT).as_posix(),'crop_sha256':sha(output)})
    write(OUT/'EVIDENCE_SOURCES.json',trace)


def evidence():
    trace=json.loads((OUT/'EVIDENCE_SOURCES.json').read_text(encoding='utf8'))
    for name,case,title,subtitle,panels in plans():
        fig,axes=plt.subplots(1,len(panels),figsize=(4.8*len(panels),3.6),squeeze=False)
        fig.subplots_adjust(left=.03,right=.97,bottom=.14,top=.73,wspace=.09)
        fig.text(.035,.91,title,fontsize=20,fontweight='bold',color='#152A3A')
        fig.text(.035,.83,subtitle,fontsize=10)
        for ax,(arm,_,note),record in zip(axes[0],panels,trace[name]):
            path=OUT/record['crop']
            assert record['case']==case and record['arm']==arm and sha(path)==record['crop_sha256']
            ax.imshow(plt.imread(path),interpolation='none')
            ax.set_title(NAMES[arm],loc='left',color=COLORS[arm],fontweight='bold',fontsize=10)
            ax.set_xticks([]); ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_color('#D1D5DB')
            ax.text(0,-.085,note,transform=ax.transAxes,fontsize=8.5,va='top')
        fig.text(.035,.035,f'{case} · Page 1 crops from sealed PDFs',fontsize=8,color='#4B5563')
        save(fig,name)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--crops-only',action='store_true')
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    _,predictions=verify_seal(WORK/'phase3b/sealed-run',PREDICTION)
    if args.crops_only:
        rasterize(predictions)
    else:
        import matplotlib
        matplotlib.use('Agg')
        from matplotlib import pyplot as plt
        from matplotlib.ticker import PercentFormatter
        plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42})
        results=json.loads((HERE/'ANALYSIS_RESULTS.json').read_text(encoding='utf8'))
        performance(results)
        paired(results)
        evidence()
