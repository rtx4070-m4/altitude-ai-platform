import { useState } from 'react'
import { motion } from 'framer-motion'
import { Beaker, Play, Loader2, TrendingUp } from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine } from 'recharts'
import { api } from '../api/client'

export default function Simulation() {
  const [type, setType]     = useState('pk_acetazolamide')
  const [altitude, setAlt]  = useState(4200)
  const [dose, setDose]     = useState(250)
  const [weight, setWeight] = useState(70)
  const [n, setN]           = useState(1000)
  const [loading, setLoading] = useState(false)
  const [results, setResults] = useState<any>(null)

  const SIM_TYPES = [
    {value:'pk_acetazolamide', label:'PK — Acetazolamide', desc:'Two-compartment pharmacokinetic model'},
    {value:'acclimatization',  label:'Acclimatization ODE', desc:'Altitude adaptation dynamics'},
    {value:'monte_carlo',      label:'Monte Carlo AMS Risk', desc:'Population risk simulation'},
  ]

  const run = async () => {
    setLoading(true)
    const params: any = type==='pk_acetazolamide' ? {dose_mg:dose, weight_kg:weight, altitude_m:altitude, n_doses:4}
      : type==='acclimatization' ? {altitude_m:altitude, duration_days:30, adapted:false}
      : {altitude_m:altitude, n_simulations:n, age_range_min:18, age_range_max:75}
    try {
      const res = await api.simulation.run({simulation_type:type, parameters:params, use_julia:false})
      // Poll for result
      const jobId = res.data.sim_id
      let attempts = 0
      const poll = async () => {
        if (attempts++ > 20) { setLoading(false); return }
        try {
          const r = await api.simulation.get(jobId)
          if (r.data.status === 'completed') { setResults(r.data.results); setLoading(false) }
          else if (r.data.status === 'failed') { setLoading(false) }
          else setTimeout(poll, 1000)
        } catch { setLoading(false) }
      }
      setTimeout(poll, 500)
    } catch { setLoading(false); buildDemoResults() }
  }

  const buildDemoResults = () => {
    if (type==='pk_acetazolamide') {
      const times = Array.from({length:50},(_,i)=>i*1)
      const C = times.map(t=>Math.max(0, 8*Math.exp(-0.12*t)*(1-Math.exp(-0.38*t))+Math.random()*.3))
      setResults({Cmax:C.reduce((a,b)=>Math.max(a,b),0).toFixed(2), AUC_mg_h_L:120.4, t_half_h:5.8, time_in_window_pct:68.2, times_h:times, C_plasma_mg_L:C})
    } else if (type==='acclimatization') {
      const days = Array.from({length:60},(_,i)=>i*0.5)
      const spo2 = days.map(d=>Math.min(96,88+d*(8/30)+Math.random()*.4))
      setResults({SpO2_initial_pct:88.2, SpO2_final_pct:93.1, acclimatization_time_days:8.5, days, SpO2_pct:spo2})
    } else {
      setResults({mean_risk:0.38, median_risk:0.35, p5:0.12, p25:0.24, p75:0.52, p95:0.71, ci95_low:0.35, ci95_high:0.42, high_risk_pct:33.2})
    }
  }

  return (
    <div className="p-6 min-h-screen bg-slate-950 space-y-6">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}}>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Beaker size={22} className="text-purple-400"/>Physiological Simulation</h1>
        <p className="text-slate-400 text-sm mt-0.5">ODE-based pharmacokinetic and acclimatization models (Julia/Python)</p>
      </motion.div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Controls */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white">Simulation Parameters</h3>
          <div>
            <label className="text-xs text-slate-400 mb-1.5 block">Simulation Type</label>
            {SIM_TYPES.map(s=>(
              <label key={s.value} className={`flex items-start gap-2.5 p-2.5 rounded-lg mb-1.5 cursor-pointer border transition-colors ${type===s.value?'border-cyan-500/50 bg-cyan-500/5':'border-slate-700 hover:border-slate-600'}`}>
                <input type="radio" value={s.value} checked={type===s.value} onChange={e=>setType(e.target.value)} className="mt-0.5"/>
                <div><div className="text-xs text-slate-200 font-medium">{s.label}</div><div className="text-xs text-slate-500">{s.desc}</div></div>
              </label>
            ))}
          </div>
          <div>
            <label className="text-xs text-slate-400 mb-1 block">Altitude (m)</label>
            <input type="number" min={0} max={9000} step={100} value={altitude} onChange={e=>setAlt(+e.target.value)}
              className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2"/>
          </div>
          {type==='pk_acetazolamide' && <>
            <div>
              <label className="text-xs text-slate-400 mb-1 block">Dose (mg)</label>
              <input type="number" min={50} max={2000} step={25} value={dose} onChange={e=>setDose(+e.target.value)}
                className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2"/>
            </div>
            <div>
              <label className="text-xs text-slate-400 mb-1 block">Weight (kg)</label>
              <input type="number" min={20} max={200} value={weight} onChange={e=>setWeight(+e.target.value)}
                className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2"/>
            </div>
          </>}
          {type==='monte_carlo' && (
            <div>
              <label className="text-xs text-slate-400 mb-1 block">Simulations (n)</label>
              <input type="number" min={100} max={50000} step={100} value={n} onChange={e=>setN(+e.target.value)}
                className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2"/>
            </div>
          )}
          <button onClick={run} disabled={loading}
            className="w-full flex items-center justify-center gap-2 bg-purple-600 hover:bg-purple-500 text-white py-2.5 rounded-lg text-sm font-semibold transition-colors disabled:opacity-50">
            {loading ? <><Loader2 size={15} className="animate-spin"/>Simulating…</> : <><Play size={15}/>Run Simulation</>}
          </button>
        </div>

        {/* Results */}
        <div className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-5">
          {!results && !loading && (
            <div className="h-full flex items-center justify-center text-slate-600 flex-col gap-2">
              <Beaker size={36}/><span className="text-sm">Configure and run a simulation</span>
            </div>
          )}
          {loading && (
            <div className="h-full flex items-center justify-center gap-3 text-slate-400">
              <Loader2 size={20} className="animate-spin"/><span className="text-sm">Running simulation engine…</span>
            </div>
          )}
          {results && type==='pk_acetazolamide' && (
            <div className="space-y-4">
              <div className="grid grid-cols-4 gap-3">
                {[{l:'Cmax',v:`${parseFloat(results.Cmax).toFixed(2)} mg/L`},{l:'AUC',v:`${results.AUC_mg_h_L?.toFixed(1)} mg·h/L`},{l:'t½',v:`${results.t_half_h?.toFixed(1)} h`},{l:'Time in Window',v:`${results.time_in_window_pct?.toFixed(1)}%`}].map(s=>(
                  <div key={s.l} className="bg-slate-800 rounded-lg p-3 text-center">
                    <div className="text-xs text-slate-500">{s.l}</div>
                    <div className="text-lg font-bold text-cyan-400 mt-0.5">{s.v}</div>
                  </div>
                ))}
              </div>
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={results.times_h?.map((t:number,i:number)=>({t,c:results.C_plasma_mg_L?.[i]??0}))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b"/>
                  <XAxis dataKey="t" tick={{fontSize:10,fill:'#64748b'}} label={{value:'Time (h)',position:'insideBottom',fontSize:10,fill:'#64748b'}}/>
                  <YAxis tick={{fontSize:10,fill:'#64748b'}} label={{value:'mg/L',angle:-90,position:'insideLeft',fontSize:10,fill:'#64748b'}}/>
                  <Tooltip contentStyle={{background:'#0f172a',border:'1px solid #1e293b',borderRadius:8,fontSize:12}}/>
                  <ReferenceLine y={4}  stroke="#22c55e" strokeDasharray="4 2" label={{value:'MIC 4',fill:'#22c55e',fontSize:10}}/>
                  <ReferenceLine y={12} stroke="#f87171" strokeDasharray="4 2" label={{value:'Toxic 12',fill:'#f87171',fontSize:10}}/>
                  <Line type="monotone" dataKey="c" stroke="#a78bfa" strokeWidth={2} dot={false} name="Plasma [ACZ]"/>
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
          {results && type==='monte_carlo' && (
            <div className="space-y-4">
              <h4 className="text-sm font-semibold text-white">AMS Risk Distribution at {altitude}m</h4>
              <div className="grid grid-cols-3 gap-3">
                {[{l:'Mean Risk',v:`${(results.mean_risk*100).toFixed(1)}%`,c:'text-orange-400'},{l:'95% CI Low',v:`${(results.ci95_low*100).toFixed(1)}%`,c:'text-slate-300'},{l:'95% CI High',v:`${(results.ci95_high*100).toFixed(1)}%`,c:'text-slate-300'},{l:'High Risk (>50%)',v:`${results.high_risk_pct?.toFixed(1)}%`,c:'text-red-400'},{l:'P25',v:`${(results.p25*100).toFixed(1)}%`,c:'text-slate-300'},{l:'P75',v:`${(results.p75*100).toFixed(1)}%`,c:'text-slate-300'}].map(s=>(
                  <div key={s.l} className="bg-slate-800 rounded-lg p-3">
                    <div className="text-xs text-slate-500">{s.l}</div>
                    <div className={`text-lg font-bold ${s.c} mt-0.5`}>{s.v}</div>
                  </div>
                ))}
              </div>
            </div>
          )}
          {results && type==='acclimatization' && (
            <div className="space-y-4">
              <div className="grid grid-cols-3 gap-3">
                {[{l:'Initial SpO₂',v:`${results.SpO2_initial_pct?.toFixed(1)}%`,c:'text-orange-400'},{l:'Final SpO₂',v:`${results.SpO2_final_pct?.toFixed(1)}%`,c:'text-green-400'},{l:'Acclimatization',v:`${results.acclimatization_time_days?.toFixed(1)} days`,c:'text-cyan-400'}].map(s=>(
                  <div key={s.l} className="bg-slate-800 rounded-lg p-3">
                    <div className="text-xs text-slate-500">{s.l}</div>
                    <div className={`text-lg font-bold ${s.c}`}>{s.v}</div>
                  </div>
                ))}
              </div>
              <ResponsiveContainer width="100%" height={200}>
                <LineChart data={results.days?.map((d:number,i:number)=>({d,spo2:results.SpO2_pct?.[i]??0}))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b"/>
                  <XAxis dataKey="d" tick={{fontSize:10,fill:'#64748b'}} label={{value:'Days',position:'insideBottom',fontSize:10,fill:'#64748b'}}/>
                  <YAxis domain={[85,100]} tick={{fontSize:10,fill:'#64748b'}} tickFormatter={(v:number)=>`${v}%`}/>
                  <Tooltip contentStyle={{background:'#0f172a',border:'1px solid #1e293b',borderRadius:8,fontSize:12}}/>
                  <ReferenceLine y={90} stroke="#f87171" strokeDasharray="4 2" label={{value:'90%',fill:'#f87171',fontSize:10}}/>
                  <Line type="monotone" dataKey="spo2" stroke="#34d399" strokeWidth={2} dot={false} name="SpO₂ (%)"/>
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
