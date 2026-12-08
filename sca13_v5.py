"""SCA13 V5b: common protocols. Units ms, mV, pA, nS, pF.
Original CP rate coefficients from supplied 23C/35C Het sources; remaining V5 implementation unchanged.
Current clamp: NEST. Voltage/AP clamp: analytic first-order gate updates, ideal voltage command.
"""
from pathlib import Path
import os, re, json
from functools import lru_cache
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.optimize import brentq
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'results'; OUT.mkdir(exist_ok=True)
G_KV2=[0,5,10,15,20,25,30,37]
G_LT=[24,26,28,30]
DT=.005; T0=20.; HOLD=-60.; REST=-64.2
GATES=['n','p','n31','q31','n33','q33','l','r','m','h','m2','h2']
CURRENTS=['I_native','I_Kv31','I_Kv33','I_Kv2','I_LT','I_Na','I_Leak']
GENOS=['WT','KO31','KO33','TEA']
TRAPZ=getattr(np,'trapezoid',None) or np.trapz

def defaults(T):
    """Read literal model parameters from source (not from a different kernel)."""
    src=(ROOT/f'hh_neuron_sca13_{T}C_V5b.nestml').read_text().split('    parameters:')[1].split('    equations:')[0]
    return {k:float(v) for k,v in re.findall(r'^\s+(\w+)\s+\w+\s*=\s*([-+\d.eE]+)',src,re.M)}

def gate_rates(p,V):
    """Returns x_inf and effective tau in ms, using exactly the NESTML equations."""
    V=np.asarray(V); u=V-p['dV_l']; w=V-p['dV_Kv2']
    ex=np.exp
    raw={'n':(.2719*ex(.04*V),.1974),'p':(.00713*ex(-.1942*V),.0935*ex(.0058*V)),
         'l':(1.2*ex(.03512*u),.2248*ex(-.0319*u)), 'r':(.0438*ex(-.0053*V),.0562*ex(-.0047*V)),
         'm':(76.4*ex(.037*V),6.93*ex(-.043*V)), 'h':(.00013*ex(-.1216*V),1.999*ex(.0384*V))}
    for x in ['n31','q31','n33','q33']:
        v=V-p['dV_n' if x[0]=='n' else 'dV_q']; raw[x]=(p['k_a_'+x]*ex(p['e_a_'+x]*v),p['k_b_'+x]*ex(p['e_b_'+x]*v))
    inf={k:a/(a+b) for k,(a,b) in raw.items()}; tau={k:1/((a+b)*p.get('phi_'+k,1.)) for k,(a,b) in raw.items()}
    inf.update(m2=1/(1+ex(-(w+9.2)/9)),h2=1/(1+ex((w+35.9)/10.8)))
    tau.update(m2=(1003/(.0301*ex((w+95.2)/11)+99*ex((w+39.7)/-10.9))+4.19)/p['phi_m2'],h2=900/p['phi_h2'])
    return np.array([np.broadcast_to(inf[k],V.shape) for k in GATES]),np.array([np.broadcast_to(tau[k],V.shape) for k in GATES])

def currents(p,V,X):
    n,q,n31,q31,n33,q33,l,r,m,h,m2,h2=X; dk=V-p['E_K']; g=p['g_Kv3']; f=p['f_Kv33']
    return dict(I_native=p['s_native']*g*n**3*(.8+.2*q)*dk,
       I_Kv31=p['s_Kv31']*(1-f)*g*n31**3*(p['r_Kv31']+(1-p['r_Kv31'])*q31)*dk,
       I_Kv33=p['s_Kv33']*f*g*n33**3*(p['r_Kv33']+(1-p['r_Kv33'])*q33)*dk,
       I_Kv2=p['s_Kv2']*p['g_Kv2']*m2*h2*dk,I_LT=p['g_LT']*l*r*dk,
       I_Na=p['g_Na']*m**3*h*(V-p['E_Na']),I_Leak=p['g_L']*(V-p['E_L']))

def total(p,V): return sum(currents(p,V,gate_rates(p,V)[0]).values())

def weights(branch,geno):
    # Native branch is effective WT I_HT; Het assumes preserved total g in KO, not measured assembly.
    if geno=='TEA': return dict(s_native=0.,s_Kv31=0.,s_Kv33=0.,f_Kv33=.5)
    if branch=='Wang': return dict(s_native={'WT':1.,'PMA':.665,'KO31':.5,'KO33':.5}[geno],s_Kv31=0.,s_Kv33=0.,f_Kv33=.5)
    if branch=='CP': return dict(s_native=0.,s_Kv31=0. if geno=='KO31' else .33 if geno=='PMA' else 1.,s_Kv33=0. if geno=='KO33' else 1.,f_Kv33=.5)
    if branch=='Het':
        if geno in ('WT','PMA'): return weights('Wang',geno)
        return dict(s_native=0.,s_Kv31=float(geno=='KO33'),s_Kv33=float(geno=='KO31'),f_Kv33=float(geno=='KO31'))
    raise ValueError(branch)

def make_params(T,branch='Wang',glt=26.,g2=0.,geno='WT',q10g=True,cm=10.,size_scale=1.,extra=None):
    """Same E_L across T/genotypes, computed for WT at 23°C per candidate. Conductance Q10 mix.
    CP rates are the original temperature-specific fits extracted from the supplied Het sources.
    """
    def raw(temp,condition):
        p=defaults(temp); p.update(weights(branch,condition)); p.update(g_LT=float(glt),g_Kv2=float(g2),C_m=float(cm))
        if q10g:
            for k,q in {'g_LT':2.,'g_Na':1.64,'g_L':1.85,'g_Kv3':1.}.items(): p[k]*=q**((temp-23)/10)
        for k in ['g_LT','g_Na','g_L','g_Kv3','g_Kv2']: p[k]*=size_scale
        return p
    b=raw(23,'WT'); b['E_L']=REST; el=REST+total(b,REST)/b['g_L']
    p=raw(T,geno); p['E_L']=el
    if extra: p.update(extra)
    return p

def equilibrium(p):
    return _equilibrium(tuple(sorted(p.items())))

@lru_cache(maxsize=2048)
def _equilibrium(items):
    p=dict(items)
    v=np.linspace(-95,-45,201); f=np.array([total(p,x) for x in v]); roots=[]
    for a,b,fa,fb in zip(v[:-1],v[1:],f[:-1],f[1:]):
        if fa*fb<=0:
            x=brentq(lambda z:total(p,z),a,b)
            if total(p,x+.01)>total(p,x-.01): roots.append(x)
    if not roots: raise RuntimeError('No locally positive steady-state I–V slope root found in [-95,-45] mV')
    return min(roots,key=lambda x:abs(x-REST))

def init(p,hold=None):
    v=equilibrium(p) if hold is None else float(hold)
    x=gate_rates(p,v)[0]
    return {**p,**dict(zip(GATES,map(float,x))),'V_m':float(v),'V_m_old':float(v),'I_e':0. if hold is None else float(total(p,v)),'refr_t':0.}

def rt(t): return round(round(t/DT)*DT,6)

def train(f,amp=1400.,dur=.25,n=40): return [(T0+k*1000/f,T0+k*1000/f+dur,amp) for k in range(n)]

def crossings(t,v):
    up=np.flatnonzero((v[:-1]<=-10)&(v[1:]>-10))+1
    down=np.flatnonzero((v[:-1]>-10)&(v[1:]<=-10))+1
    pk=[]
    for i in up:
        j=np.searchsorted(down,i,side='right'); end=down[j] if j<len(down) else len(v)
        pk.append(i+np.argmax(v[i:end]))
    return up,np.asarray(pk,dtype=int)

class NestRunner:
    def __init__(self,T):
        import nest
        from pynestml.frontend.pynestml_frontend import generate_nest_target
        self.nest=nest; self.T=T; src=ROOT/f'hh_neuron_sca13_{T}C_V5b.nestml'; name=src.stem
        self.name=name+'_nestml'; target=ROOT/('target_'+name); self.module=target/(name+'_module.so')
        if not self.module.exists():
            generate_nest_target(input_path=str(src),target_path=str(target),module_name=name+'_module',suffix='_nestml')
        self.reset()
        missing=set(defaults(T))|set(GATES); missing-=set(nest.GetDefaults(self.name))
        if missing: raise RuntimeError(f'Model parameters missing: {missing}')
    def reset(self):
        n=self.nest; n.ResetKernel(); n.set_verbosity('M_ERROR'); n.SetKernelStatus({'resolution':DT,'local_num_threads':min(4,os.cpu_count() or 1)})
        if self.name not in n.node_models: n.Install(str(self.module))
    def run(self,jobs,T,record=True,rec_vars=('V_m',)):
        """jobs=(parameter dict, hold voltage or None, pulse list)."""
        n=self.nest; self.reset(); nodes=[]; mms=[]
        for p,hold,stim in jobs:
            nd=n.Create(self.name,params=init(p,hold)); nodes.append(nd)
            if stim:
                times=[]; vals=[]
                for a,b,I in stim: times.extend([rt(a),rt(b)]); vals.extend([float(I),0.])
                gen=n.Create('step_current_generator',params={'amplitude_times':times,'amplitude_values':vals}); n.Connect(gen,nd,syn_spec={'delay':DT})
            if record:
                mm=n.Create('multimeter',params={'record_from':list(rec_vars),'interval':DT}); n.Connect(mm,nd); mms.append(mm)
        sr=n.Create('spike_recorder')
        for nd in nodes: n.Connect(nd,sr)
        n.Simulate(rt(T)); ev=sr.get('events'); ids={int(nd.global_id):i for i,nd in enumerate(nodes)}; sp=[[] for _ in jobs]
        for s,t in zip(ev['senders'],ev['times']): sp[ids[int(s)]].append(t)
        tr=[{k:np.asarray(v) for k,v in mm.get('events').items()} for mm in mms]
        return [np.sort(s) for s in sp],tr

def pulse_metrics(tr,stim,f):
    t=tr['times']; v=tr['V_m']; up,pk=crossings(t,v)
    edges=np.array([rt(x[0])+DT for x in stim]+[rt(stim[-1][0]+1000/f)+DT]); count=[]; lat=[]; peaks=[]
    for a,b in zip(edges[:-1],edges[1:]):
        j=np.flatnonzero((t[up]>=a-1e-8)&(t[up]<b-1e-8)); count.append(len(j))
        lat.append(t[pk[j[0]]]-a if len(j) else np.nan); peaks.append(v[pk[j[0]]] if len(j) else np.nan)
    count=np.asarray(count); lat=np.asarray(lat)
    return dict(failures=int((count==0).sum()),extra_spikes=int(np.maximum(count-1,0).sum()),success=float(np.mean(count>0)),jitter_ms=float(np.nanstd(lat)) if np.isfinite(lat).any() else np.nan,peak_mV=float(np.nanmean(peaks)) if np.isfinite(peaks).any() else np.nan),edges,lat

def savefig(fig,path):
    fig.tight_layout(); fig.savefig(path,dpi=180,bbox_inches='tight'); plt.show(); plt.close(fig)

def macica(runner,branch,glt,g2,q10g=True,folder=None,full=False,cm=10.,size_scale=1.):
    rows=[]; jobs=[]; meta=[]
    for cond in ['WT','PMA']:
        p=make_params(23,branch,glt,g2,cond,q10g,cm,size_scale)
        for f in ([100,300,310,320,330,340,350,360,370,380,390,400,410] if full else [300,350,360,410]):
            s=train(f,amp=1400*size_scale); jobs.append((p,None,s)); meta.append(('Fig9',cond,f,s))
        for a in [-50,0,50,100,150]:
            s=[(T0,T0+100,a*size_scale)]; jobs.append((p,None,s)); meta.append(('Fig7b',cond,a,s))
    _,tr=runner.run(jobs,T=T0+410+5 if full else T0+150,rec_vars=('V_m',))
    for (prot,c,x,s),r in zip(meta,tr):
        row=dict(branch=branch,g_LT=glt,g_Kv2=g2,q10g=q10g,protocol=prot,condition=c,x=x)
        if prot=='Fig7b':
            t=r['times']; up,_=crossings(t,r['V_m']); row['APs']=int(((t[up]>=T0+DT)&(t[up]<T0+100+DT)).sum())
        else: row.update(pulse_metrics(r,s,x)[0])
        rows.append(row)
    if folder:
        folder.mkdir(parents=True,exist_ok=True)
        for prot in ['Fig9','Fig7b']:
            sel=[i for i,m in enumerate(meta) if m[0]==prot and (prot!='Fig9' or m[2] in [350,360,410])]; cols=2; fig,ax=plt.subplots((len(sel)+1)//2,cols,figsize=(11,2.4*((len(sel)+1)//2)),squeeze=False)
            for a,i in zip(ax.flat,sel):
                _,c,x,s=meta[i]; r=tr[i]; t=r['times']; v=r['V_m']; color='tab:red' if c=='PMA' else 'tab:blue' if c=='TEA' else 'black'
                if prot=='Fig9':
                    _,edges,_=pulse_metrics(r,s,x)
                    for l,h in zip(edges[:-1],edges[1:]):
                        m=(t>=l)&(t<min(h,l+2.5)); a.plot(t[m]-l,v[m],alpha=.25,color=color)
                else:
                    m=(t>=T0-2)&(t<=s[-1][1]+5); a.plot(t[m]-T0,v[m],color=color,lw=.8)
                a.set(title=f'{c} {x} '+('pA' if prot=='Fig7b' else 'Hz'),xlabel='Time from stimulus (ms)',ylabel='Vm (mV)')
            for a in list(ax.flat)[len(sel):]: a.axis('off')
            savefig(fig,folder/(prot+'.png'))
        fig,ax=plt.subplots(1,3,figsize=(13,4),sharey=True); pulse_rows=[]
        for (prot,c,f,stim),r in zip(meta,tr):
            if prot!='Fig9': continue
            m,edges,lat=pulse_metrics(r,stim,f)
            for j,d in enumerate(lat): pulse_rows.append(dict(condition=c,frequency=f,pulse=j+1,latency_ms=d,failed=not np.isfinite(d)))
            if f in [350,360,410]:
                a=ax[[350,360,410].index(f)]; xx=np.arange(1,len(lat)+1); a.plot(xx,lat,'o-',ms=2,label=c); a.scatter(xx[~np.isfinite(lat)],np.full(sum(~np.isfinite(lat)),2.35),marker='x',s=14); a.set(title=f'{f} Hz',xlabel='Pulse number',ylabel='Peak latency (ms)'); a.legend()
        savefig(fig,folder/'Fig9_latency.png'); pd.DataFrame(pulse_rows).to_csv(folder/'Fig9_pulse_latency.csv',index=False)
    return pd.DataFrame(rows)

def vc(p,V,dt=.05):
    """Ideal voltage clamp, exactly integrated at fixed V. Same reconstructed REF3 protocol as V4."""
    x=gate_rates(p,-60)[0]
    for u,dur in [(-60,100),(-90,200),(-40,20)]:
        z,tau=gate_rates(p,u); x=z+(x-z)*np.exp(-dur/tau)
    t=np.arange(0,200+dt/2,dt); z,tau=gate_rates(p,V); X=z[:,None]+(x-z)[:,None]*np.exp(-t[None,:]/tau[:,None]); I=currents(p,V,X)
    I['I_Kv3']=I['I_native']+I['I_Kv31']+I['I_Kv33']; I['I_ionic']=I['I_Kv3']+I['I_Kv2']+I['I_LT']; I['I_tot']=I['I_ionic']+I['I_Leak']; I.pop('I_Na')
    return t,I

def ref3_vc(branch,glt,g2,q10g=True,folder=None,full=False,cm=10.,size_scale=1.):
    rows=[]; vs=np.arange(-90,41,10) if full else [10]; traces={}
    for c in GENOS:
        p=make_params(35,branch,glt,g2,c,q10g,cm,size_scale)
        for v in vs:
            t,I=vc(p,v); traces[c,v]=(t,I); row=dict(branch=branch,g_LT=glt,g_Kv2=g2,q10g=q10g,genotype=c,V=v)
            for k in ['I_tot','I_ionic','I_Kv3','I_native','I_Kv31','I_Kv33','I_Kv2','I_LT']:
                row[k+'_peak200_nA']=float(I[k][1:].max()/1000); row[k+'_peak20_nA']=float(I[k][(t>0)&(t<=20)].max()/1000); row[k+'_sust_nA']=float(I[k][t>=190].mean()/1000)
            rows.append(row)
    d=pd.DataFrame(rows)
    if folder:
        folder.mkdir(exist_ok=True,parents=True); fig,ax=plt.subplots(2,2,figsize=(11,7))
        for j,c in enumerate(['WT','TEA']):
            for v in vs:
                t,I=traces[c,v]; ax[0,j].plot(t,I['I_tot']/1000,lw=.8)
            ax[0,j].set(title=f'{c} raw outward',xlabel='Step time (ms)',ylabel='Current (nA)')
        for c in GENOS:
            z=d[d.genotype==c]; ax[1,0].plot(z.V,z.I_tot_peak200_nA,'o-',label=c); ax[1,1].plot(z.V,z.I_ionic_peak200_nA,'o-',label=c)
        ax[1,0].errorbar([10],[11.9],yerr=[1.2],fmt='D',color='k',label='REF3 WT'); ax[1,0].axhspan(5.6,6.1,color='gray',alpha=.15,label='KO+TEA mean range')
        for a,title in zip(ax[1],['Raw I/V','Leak-subtracted I/V']): a.set(title=title,xlabel='Voltage (mV)',ylabel='Peak current (nA)'); a.legend(fontsize=7)
        savefig(fig,folder/'Fig1_7.png')
    return d

def ap_metrics(tr,hold=HOLD):
    t=tr['times']; v=tr['V_m']; up,pk=crossings(t,v); ix=np.flatnonzero(t[up]>=T0+DT)
    result=dict(hw_ms=np.nan,peak_mV=np.nan,dvmax=np.nan,dvmin=np.nan,threshold_mV=np.nan,rise10_90_ms=np.nan,hw_thr_ms=np.nan,amplitude_thr_mV=np.nan)
    if not len(ix): return result,None
    k=pk[ix[0]]; dv=np.gradient(v,t); lo=max(0,np.searchsorted(t,t[k]-2)); hi=min(len(t),np.searchsorted(t,t[k]+3)); half=hold+(v[k]-hold)/2
    left=np.flatnonzero(v[lo:k]<half); right=np.flatnonzero(v[k:hi]<half)
    result.update(peak_mV=float(v[k]),dvmax=float(dv[lo:k+1].max()),dvmin=float(dv[k:hi].min()))
    # dV/dt threshold: first point of the contiguous fast upstroke, optional secondary definition
    j=lo+int(np.argmax(dv[lo:k+1])); z=j
    while z>lo and dv[z-1]>=50: z-=1
    if dv[z]>=50 and z>lo:
        thr=v[z]; result['threshold_mV']=float(thr); result['amplitude_thr_mV']=float(v[k]-thr)
        def rising(level):
            a=np.flatnonzero((v[z:k]<level)&(v[z+1:k+1]>=level))
            if not len(a): return np.nan
            i=z+a[-1]; return np.interp(level,v[i:i+2],t[i:i+2])
        result['rise10_90_ms']=rising(thr+.9*(v[k]-thr))-rising(thr+.1*(v[k]-thr))
        level=(thr+v[k])/2; rr=np.flatnonzero(v[k:hi]<level)
        if len(rr) and rr[0]>0:
            b=k+rr[0]; result['hw_thr_ms']=np.interp(level,[v[b],v[b-1]],[t[b],t[b-1]])-rising(level)
    window=None
    if len(left) and len(right) and right[0]>0:
        a=lo+left[-1]; b=k+right[0]; tl=np.interp(half,v[a:a+2],t[a:a+2]); th=np.interp(half,[v[b],v[b-1]],[t[b],t[b-1]])
        result['hw_ms']=float(th-tl); window=(t[k],th)
    return result,window

def ref3_cc(runner,branch,glt,g2,q10g=True,folder=None,cm=10.,size_scale=1.,named_params=None,fixed_amp=None):
    ps=named_params or {c:make_params(35,branch,glt,g2,c,q10g,cm,size_scale) for c in GENOS}; names=list(ps); plist=list(ps.values()); dur=200.
    def jobs(amps): return [(p,HOLD,[(T0,T0+dur,float(a))]) for p,a in zip(plist,amps)]
    lo=np.zeros(len(ps)); hi=np.full(len(ps),2000.*size_scale)
    def fired(sp): return np.array([np.any((s>=T0+DT)&(s<T0+dur+DT)) for s in sp])
    valid=fired(runner.run(jobs(hi),T=T0+dur+5,record=False)[0]); zero=fired(runner.run(jobs(lo),T=T0+dur+5,record=False)[0]); valid &= ~zero
    for _ in range(10):
        mid=(lo+hi)/2; ok=fired(runner.run(jobs(mid),T=T0+dur+5,record=False)[0]); hi=np.where(ok,mid,hi); lo=np.where(ok,lo,mid)
    amps=2*hi if fixed_amp is None else np.full(len(ps),fixed_amp)
    _,tr=runner.run(jobs(amps)+jobs(np.full(len(ps),-20.*size_scale)),T=T0+dur+5,rec_vars=('V_m',)+tuple(CURRENTS)+('I_HT',))
    rows=[]; aps={}; fig=None
    if folder: folder.mkdir(parents=True,exist_ok=True); fig,ax=plt.subplots(2,2,figsize=(11,7))
    for i,c in enumerate(names):
        r=tr[i]; t=r['times']; v=r['V_m']; m,win=ap_metrics(r); rr=tr[len(names)+i]; tt=rr['times']-T0; rin=(rr['V_m'][(tt>190)&(tt<200)].mean()-rr['V_m'][tt<0].mean())/(-20*size_scale)*1000
        row=dict(branch=branch,g_LT=glt,g_Kv2=g2,q10g=q10g,genotype=c,C_m=cm,scale=size_scale,rheobase_pA=float(hi[i]) if valid[i] else np.nan,stim_pA=float(amps[i]),R_in_MOhm=float(rin),tau_RC_ms=float(rin*cm/1000),**m)
        if win:
            a,b=win; z=(t>=a)&(t<=b); charges={k:float(TRAPZ(np.maximum(r[k][z],0),t[z])/1000) for k in ['I_HT','I_LT','I_Kv2','I_Leak']}; tot=sum(charges.values()); row.update({k+'_out_pC':v for k,v in charges.items()}); row.update({k+'_share':v/tot if tot>0 else np.nan for k,v in charges.items()}); row['I_Na_in_pC']=float(TRAPZ(np.minimum(r['I_Na'][z],0),t[z])/1000)
            sel=(t>=a-2)&(t<=a+3); aps[c]=dict(times=t[sel]-a,V_m=v[sel],**{k:r[k][sel] for k in CURRENTS+['I_HT']})
            if folder:
                ax[0,0].plot(t[sel]-a,v[sel],label=c); ax[0,1].plot(v[sel],np.gradient(v,t)[sel],label=c)
                if c=='WT':
                    for k in ['I_HT','I_LT','I_Kv2','I_Leak','I_Na']: ax[1,0].plot(t[sel]-a,r[k][sel]/1000,label=k)
                    ax[1,0].axvspan(0,b-a,color='gray',alpha=.2)
        rows.append(row)
    d=pd.DataFrame(rows)
    if folder:
        ax[0,0].set(xlabel='Time from peak (ms)',ylabel='Vm (mV)'); ax[0,1].set(xlabel='Vm (mV)',ylabel='dV/dt (mV/ms)'); ax[1,0].set(xlabel='Time from peak (ms)',ylabel='WT current (nA)')
        bottom=np.zeros(len(d));
        for k in ['I_HT','I_LT','I_Kv2','I_Leak']:
            y=d.get(k+'_share',pd.Series(np.nan,index=d.index)).fillna(0).to_numpy(); ax[1,1].bar(d.genotype,y,bottom=bottom,label=k); bottom+=y
        ax[1,1].set(ylabel='Fraction of outward charge',ylim=(0,1)); ax[1,1].tick_params(axis='x',rotation=20)
        for a in ax.flat: a.legend(fontsize=7)
        savefig(fig,folder/'Fig6_charge.png')
    return d,aps

def ap_clamp(p,t,V,hold=HOLD):
    """Fixed measured model-WT voltage, midpoint rate, exact update within each dt."""
    x=gate_rates(p,hold)[0]; X=[x.copy()]
    for a,b,u,v in zip(t[:-1],t[1:],V[:-1],V[1:]):
        inf,tau=gate_rates(p,(u+v)/2); x=inf+(x-inf)*np.exp(-(b-a)/tau); X.append(x.copy())
    I=currents(p,V,np.array(X).T); I['I_HT']=I['I_native']+I['I_Kv31']+I['I_Kv33']; return I

def summary(mac,iv,cc):
    key=['branch','g_LT','g_Kv2','q10g']; rows=[]
    for k,d in mac.groupby(key):
        row=dict(zip(key,k)); z=iv
        for name,val in row.items(): z=z[z[name]==val]
        z=z[z.V==10].set_index('genotype'); a=cc
        for name,val in row.items(): a=a[a[name]==val]
        a=a.set_index('genotype')
        for c in ['WT','PMA']:
            for f in [300,350,360,410]:
                y=d[(d.protocol=='Fig9')&(d.condition==c)&(d.x==f)]; row[f'{c}_{f}_fail']=float(y.failures.iloc[0]) if len(y) else np.nan
        # target is project reconstruction, not experimental cell-by-cell measurements
        y=d[d.protocol=='Fig7b']; row['step_mismatches']=int(sum(y.APs!=y.x.map({-50:0,0:0,50:1,100:1,150:1})))
        row.update(WT_nA=z.loc['WT','I_tot_peak200_nA'],TEA_nA=z.loc['TEA','I_tot_peak200_nA'],WT_hw=a.loc['WT','hw_ms'],Rin=a.loc['WT','R_in_MOhm'])
        for c in ['KO31','KO33']:
            row[c+'_hw_ratio']=a.loc[c,'hw_ms']/row['WT_hw']; row[c+'_I_ratio']=z.loc[c,'I_tot_peak200_nA']/row['WT_nA']
        row['loss_train']=float(row['WT_350_fail']==0)+row['PMA_350_fail']+row['PMA_360_fail']+row['WT_300_fail']+row['PMA_300_fail'] # qualitative Fig9 target
        row['loss_VC']=abs(row['WT_nA']-11.9)/11.9+abs(row['TEA_nA']-5.85)/5.85
        row['loss_AP']=abs(row['WT_hw']-.31)/.31+abs(row['KO31_hw_ratio']-1.39)/1.39+abs(row['KO33_hw_ratio']-1.42)/1.42
        rows.append(row)
    d=pd.DataFrame(rows); objs=['loss_train','step_mismatches','loss_VC','loss_AP']; a=d[objs].to_numpy(float); valid=np.isfinite(a).all(axis=1); d['pareto']=[bool(valid[i] and not np.any(valid & np.all(a<=x,axis=1)&np.any(a<x,axis=1))) for i,x in enumerate(a)]
    return d

def save_tables(folder,**tables):
    folder.mkdir(parents=True,exist_ok=True)
    for k,d in tables.items(): d.to_csv(folder/(k+'.csv'),index=False)

def load_selection():
    p=OUT/'selection.json'
    if not p.exists():
        raise FileNotFoundError('Run notebook 02 and save a candidate in its last cell first.')
    a=json.loads(p.read_text()); return float(a['g_LT']),float(a['g_Kv2'])

def train_compare(runner,ps,frequencies=(100,200,500),amp=1400.,dur=.25,n=40,folder=None):
    jobs=[]; meta=[]
    for c,p in ps.items():
        for f in frequencies:
            s=train(f,amp,dur,n); jobs.append((p,HOLD,s)); meta.append((c,f,s))
    _,tr=runner.run(jobs,T=T0+n*1000/min(frequencies)+5,rec_vars=('V_m','h','I_Kv2','I_HT'))
    rows=[]
    if folder: folder.mkdir(parents=True,exist_ok=True); fig,ax=plt.subplots(len(ps),len(frequencies),figsize=(12,2.1*len(ps)),squeeze=False)
    for i,((c,f,s),r) in enumerate(zip(meta,tr)):
        m,edges,lat=pulse_metrics(r,s,f); rows.append(dict(genotype=c,frequency=f,**m))
        if folder:
            a=ax.flat[i]; t=r['times']; v=r['V_m']
            for l,h in zip(edges[:-1],edges[1:]):
                z=(t>=l)&(t<min(h,l+2.5)); a.plot(t[z]-l,v[z],color='black',alpha=.25,lw=.8)
            a.set(title=f'{c} {f} Hz: {m["success"]:.1%}',xlabel='Time from pulse (ms)',ylabel='Vm (mV)')
    if folder: savefig(fig,folder/'train_overlays.png')
    return pd.DataFrame(rows)

def add_leak(p,delta_g,erev=None):
    """Extra ohmic resting conductance, represented exactly by an effective leak."""
    q=p.copy(); e=equilibrium(p) if erev is None else erev; g=p['g_L']; q['g_L']=g+delta_g; q['E_L']=(g*p['E_L']+delta_g*e)/(g+delta_g); return q

def preflight(runner):
    T=runner.T; p=make_params(T,'Wang',30,0); v=equilibrium(p); _,tr=runner.run([(p,None,[])],T=20,rec_vars=('V_m',)+tuple(CURRENTS))
    r=tr[0]; err=float(np.max(np.abs(r['V_m']-v))); print(f'{T} C native WT rest {v:.4f} mV, max drift {err:.5g} mV')
    assert err<.1,'Rest drift: check gate initialization, model version, and units.'
    expected=currents(p,v,gate_rates(p,v)[0]); print('Max rest-current error pA:',max(abs(r[k][-1]-val) for k,val in expected.items()))
    assert max(abs(r[k][-1]-val) for k,val in expected.items())<.2,'NESTML/Python current mismatch'
