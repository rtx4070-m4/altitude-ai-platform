import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Brain, Activity, AlertTriangle, CheckCircle2, Loader2, ChevronDown, Info } from 'lucide-react'
import { api } from '../api/client'

const CONDITIONS = [
  {id:'ams',   label:'AMS',        desc:'Acute Mountain Sickness'},
  {id:'hape',  label:'HAPE',       desc:'High-Altitude Pulmonary Edema'},
  {id:'hace',  label:'HACE',       desc:'High-Altitude Cerebral Edema'},
  {id:'cvd',   label:'CVD Risk',   desc:'Cardiovascular Disease'},
  {id:'hypoxemia',label:'Hypoxemia',desc:'Oxygen Desaturation'},
]

const RISK_CONFIG: Record<string, {bar:string, text:string, bg:string}> = {
  very_low: {bar:'bg-emerald-500', text:'text-emerald-400', bg:'bg-emerald-500/10'},
  low:      {bar:'bg-green-500',   text:'text-green-400',   bg:'bg-green-500/10'},
  moderate: {bar:'bg-yellow-500',  text:'text-yellow-400',  bg:'bg-yellow-500/10'},
  high:     {bar:'bg-orange-500',  text:'text-orange-400',  bg:'bg-orange-500/10'},
  very_high:{bar:'bg-red-500',     text:'text-red-400',     bg:'bg-red-500/10'},
}

export default function RiskPrediction() {
  const [form, setForm] = useState({spo2:92.5, heartRate:105, systolicBp:138, diastolicBp:86,
    amsScore:3, temperature:36.8, age:35, gender:'male', altitudeM:4500, bmi:23.4, smoking:'never'})
  const [result, setResult]   = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [showShap, setShowShap] = useState(false)

  const handlePredict = async () => {
    setLoading(true)
    try {
      const payload = {
        vitals:   {spo2:form.spo2, heart_rate:form.heartRate, systolic_bp:form.systolicBp, diastolic_bp:form.diastolicBp, ams_score:form.amsScore, temperature:form.temperature},
        clinical: {age:form.age, gender:form.gender, altitude_m:form.altitudeM, bmi:form.bmi, smoking:form.smoking, comorbidities:[], medications:[]},
        return_shap: true,
      }
      const res = await api.predictions.risk(payload)
      setResult(res.data)
    } catch {
      // Demo fallback
      setResult({
        prediction_id: 'demo-123', predicted_at: new Date().toISOString(),
        model_version: 'mock_v1.0.0', processing_time_ms: 42.1,
        composite_score: 0.42, overall_risk_level: 'moderate',
        risks: CONDITIONS.map(c => ({
          condition: c.label, risk_level: ['low','moderate','high','very_low','moderate'][CONDITIONS.indexOf(c)],
          probability: [0.18,0.42,0.08,0.04,0.31][CONDITIONS.indexOf(c)]
        })),
        top_risk_factors: ['Elevated AMS score (3/12)','Low SpO₂ (92.5%)','High altitude (4500m)'],
        recommendations: ['AMS management: rest, hydration, acetazolamide 250mg BID','SpO₂ monitoring q1h','Acclimatize gradually — 300m/day above 3000m'],
        shap_explanations: [{feature:'ams_score',shap_value:0.18,direction:'increases'},{feature:'altitude_m',shap_value:0.12,direction:'increases'},{feature:'spo2',shap_value:-0.15,direction:'decreases'}],
      })
    } finally { setLoading(false) }
  }

  const setF = (k: string) => (e: any) => setForm(f => ({...f, [k]: parseFloat(e.target.value)||e.target.value}))

  return (
    <div className="p-6 min-h-screen bg-slate-950 space-y-6">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}}>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Brain size={22} className="text-cyan-400"/>Multi-Omics Risk Prediction</h1>
        <p className="text-slate-400 text-sm mt-0.5">AI-powered risk scoring for AMS, HAPE, HACE, CVD, and hypoxemia</p>
      </motion.div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Input form */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-5">
          <h3 className="text-sm font-semibold text-white">Patient Input</h3>

          <div>
            <h4 className="text-xs text-slate-500 uppercase tracking-wider mb-3">Vital Signs</h4>
            <div className="grid grid-cols-2 gap-3">
              {[
                {label:'SpO₂ (%)',      key:'spo2',       min:60,  max:100, step:0.1},
                {label:'Heart Rate',    key:'heartRate',  min:30,  max:250, step:1},
                {label:'Systolic BP',   key:'systolicBp', min:70,  max:250, step:1},
                {label:'AMS Score',     key:'amsScore',   min:0,   max:12,  step:1},
              ].map(({label,key,min,max,step}) => (
                <div key={key}>
                  <label className="text-xs text-slate-400 mb-1 block">{label}</label>
                  <input type="number" min={min} max={max} step={step}
                    value={(form as any)[key]}
                    onChange={setF(key)}
                    className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-cyan-500"/>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className="text-xs text-slate-500 uppercase tracking-wider mb-3">Clinical Data</h4>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-xs text-slate-400 mb-1 block">Age</label>
                <input type="number" min={0} max={120} value={form.age} onChange={setF('age')}
                  className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-cyan-500"/>
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1 block">Altitude (m)</label>
                <input type="number" min={0} max={9000} step={100} value={form.altitudeM} onChange={setF('altitudeM')}
                  className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-cyan-500"/>
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1 block">Gender</label>
                <select value={form.gender} onChange={setF('gender')}
                  className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2 focus:outline-none">
                  <option value="male">Male</option><option value="female">Female</option>
                </select>
              </div>
              <div>
                <label className="text-xs text-slate-400 mb-1 block">Smoking</label>
                <select value={form.smoking} onChange={setF('smoking')}
                  className="w-full bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg px-3 py-2 focus:outline-none">
                  <option value="never">Never</option><option value="former">Former</option><option value="current">Current</option>
                </select>
              </div>
            </div>
          </div>

          <button onClick={handlePredict} disabled={loading}
            className="w-full flex items-center justify-center gap-2 bg-gradient-to-r from-cyan-500 to-blue-600 text-white py-2.5 rounded-lg text-sm font-semibold hover:from-cyan-400 hover:to-blue-500 transition-all disabled:opacity-50">
            {loading ? <><Loader2 size={15} className="animate-spin"/>Running prediction…</> : <><Brain size={15}/>Predict Risk</>}
          </button>
        </div>

        {/* Results */}
        <AnimatePresence>
          {result && (
            <motion.div initial={{opacity:0,x:16}} animate={{opacity:1,x:0}} className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">Prediction Results</h3>
                <span className="text-xs text-slate-500">{result.processing_time_ms?.toFixed(1)}ms · {result.model_version}</span>
              </div>

              {/* Overall risk */}
              <div className={`p-3 rounded-lg border ${RISK_CONFIG[result.overall_risk_level]?.bg} border-current/20`}>
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400">Composite Risk Score</span>
                  <span className={`text-sm font-bold ${RISK_CONFIG[result.overall_risk_level]?.text}`}>
                    {result.overall_risk_level?.replace('_',' ').toUpperCase()}
                  </span>
                </div>
                <div className="text-2xl font-bold text-white mt-1">{(result.composite_score*100).toFixed(1)}%</div>
              </div>

              {/* Per-condition scores */}
              <div className="space-y-2.5">
                {result.risks?.map((r: any) => {
                  const cfg = RISK_CONFIG[r.risk_level] ?? RISK_CONFIG.low
                  return (
                    <div key={r.condition}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="text-slate-300 font-medium">{r.condition}</span>
                        <span className={cfg.text}>{(r.probability*100).toFixed(1)}% — {r.risk_level?.replace('_',' ')}</span>
                      </div>
                      <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                        <div className={`h-full ${cfg.bar} rounded-full transition-all`} style={{width:`${r.probability*100}%`}}/>
                      </div>
                    </div>
                  )
                })}
              </div>

              {/* Top factors */}
              {result.top_risk_factors?.length > 0 && (
                <div>
                  <h4 className="text-xs text-slate-500 uppercase tracking-wider mb-2">Key Risk Factors</h4>
                  {result.top_risk_factors.map((f: string) => (
                    <div key={f} className="flex items-start gap-2 text-xs text-slate-300 mb-1">
                      <AlertTriangle size={11} className="text-orange-400 mt-0.5 flex-shrink-0"/>
                      {f}
                    </div>
                  ))}
                </div>
              )}

              {/* Recommendations */}
              {result.recommendations?.length > 0 && (
                <div>
                  <h4 className="text-xs text-slate-500 uppercase tracking-wider mb-2">Clinical Recommendations</h4>
                  {result.recommendations.map((r: string) => (
                    <div key={r} className="flex items-start gap-2 text-xs text-slate-300 mb-1">
                      <CheckCircle2 size={11} className="text-green-400 mt-0.5 flex-shrink-0"/>
                      {r}
                    </div>
                  ))}
                </div>
              )}
            </motion.div>
          )}
          {!result && !loading && (
            <motion.div initial={{opacity:0}} animate={{opacity:1}}
              className="bg-slate-900 border border-slate-800 rounded-xl p-10 flex flex-col items-center justify-center text-center">
              <Brain size={40} className="text-slate-700 mb-3"/>
              <p className="text-slate-500 text-sm">Enter patient data and click "Predict Risk" to run the multi-omics AI model.</p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}
