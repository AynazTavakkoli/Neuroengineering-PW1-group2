"""Numerical regression checks without NEST."""
import numpy as np
import sca13_v5 as s
for T in [23,35]:
    p=s.make_params(T,'Wang',30,0)
    v=s.equilibrium(p)
    assert abs(s.total(p,v))<1e-6
    x,tau=s.gate_rates(p,v); assert np.all((x>=0)&(x<=1)) and np.all(tau>0)
    for branch in ['Wang','CP','Het']:
        for geno in ['WT','PMA','KO31','KO33','TEA']:
            q=s.make_params(T,branch,26,37,geno)
            I=s.currents(q,-60,s.gate_rates(q,-60)[0])
            if geno=='TEA': assert I['I_native']==I['I_Kv31']==I['I_Kv33']==0
            if geno=='KO31': assert I['I_Kv31']==0
            if geno=='KO33': assert I['I_Kv33']==0
            assert abs(q['E_L']-s.make_params(23,branch,26,37,'WT')['E_L'])<1e-10
v=s.ref3_vc('Wang',30,0).set_index('genotype').I_tot_peak200_nA
np.testing.assert_allclose(v.loc[['WT','KO31','KO33','TEA']], [7.02,5.03,5.03,3.05],atol=.02)
p=s.make_params(35,'Het',26,25); q=s.make_params(35,'Het',26,25,cm=42,size_scale=4.2)
t,I=s.vc(p,10); t,J=s.vc(q,10); np.testing.assert_allclose(J['I_tot']/4.2,I['I_tot'],atol=1e-8)
# AP clamp at constant V should preserve all steady-state currents.
t=np.arange(0,3,.005); V=np.full_like(t,-60.); I=s.ap_clamp(p,t,V)
for k,val in s.currents(p,-60,s.gate_rates(p,-60)[0]).items(): np.testing.assert_allclose(I[k],val,atol=1e-8)
# A prolonged falling phase produces only one crossing.
u,pk=s.crossings(np.arange(7.),np.array([-64,-5,20,40,20,-5,-60])); assert len(u)==1 and pk[0]==3
print('PASS: steady state, genotype switches, Q10g VC regression, size scaling, AP clamp, spike crossing.')
print(v)

# Direct comparison with the original Het source at each temperature.
import re
for T in [23,35]:
    src=(s.ROOT/f'hh_neuron_sca13_{T}C_Het.nestml').read_text()
    p=s.defaults(T); V=np.linspace(-90,60,101); inf,tau=s.gate_rates(p,V)
    for x in ['n31','q31','n33','q33']:
        rates=[]
        for ab in ['alpha','beta']:
            k,e=map(float,re.search(rf'inline {ab}_{x} real\s*=\s*([\d.eE+-]+)\s*\*\s*exp\(([\d.eE+-]+)\s*\*\s*V_m / mV\)',src).groups())
            rates.append(k*np.exp(e*V))
        a,b=rates; i=s.GATES.index(x)
        np.testing.assert_allclose(inf[i],a/(a+b),rtol=1e-12)
        np.testing.assert_allclose(tau[i],1/(a+b),rtol=1e-12)
print('PASS: original Het CP gate steady states and time constants at both temperatures.')
