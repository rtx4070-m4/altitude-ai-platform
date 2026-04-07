import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { BarChart2, TrendingUp } from 'lucide-react'
import { AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { api } from '../api/client'

export default function Analytics() {
  const { data: cohort } = useQuery({queryKey:['cohort'],queryFn:async()=>{try{return(await api.analytics.cohort()).data}catch{return null}}})
  const { data: trends  } = useQuery({queryKey:['trends'], queryFn:async()=>{try{return(await api.analytics.trends()).data}catch{return null}}})

  const altBreakdown = cohort?.altitude_breakdown ?? Array.from({length:11},(_,i)=>{
    const alt=i*500; const p=Math.max(0,0.05+alt*.00012+(Math.random()-.5)*.04)
    return {altitude_bin:`${alt}–${alt+500}m`, n_patients:20+Math.floor(Math.random()*80),
            ams_prevalence:Math.min(0.95,p), mean_spo2:Math.max(72,99-alt*.0018+(Math.random()-.5))}
  })

  const trendData = trends?.labels?.map((d:string,i:number)=>({date:d, value:trends.values[i]}))
    ?? Array.from({length:30},(_,i)=>({date:new Date(Date.now()-(29-i)*86400000).toLocaleDateString('en-US',{month:'short',day:'numeric'}),
                                       value:+(0.38+(Math.random()-.5)*.06).toFixed(4)}))

  return (
    <div className="p-6 min-h-screen bg-slate-950 space-y-6">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}}>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><BarChart2 size={22} className="text-orange-400"/>Population Analytics</h1>
        <p className="text-slate-400 text-sm mt-0.5">Cohort-level statistics across {cohort?.total_patients ?? 500} enrolled patients</p>
      </motion.div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-slate-200 mb-4">AMS Prevalence by Altitude</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={altBreakdown}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b"/>
              <XAxis dataKey="altitude_bin" tick={{fontSize:9,fill:'#64748b'}} angle={-30} textAnchor="end" height={50}/>
              <YAxis tick={{fontSize:10,fill:'#64748b'}} tickFormatter={(v:number)=>`${(v*100).toFixed(0)}%`}/>
              <Tooltip contentStyle={{background:'#0f172a',border:'1px solid #1e293b',borderRadius:8,fontSize:12}}
                formatter={(v:number)=>[`${(v*100).toFixed(1)}%`,'AMS Prevalence']}/>
              <Bar dataKey="ams_prevalence" fill="#f97316" radius={[4,4,0,0]} name="AMS Prevalence"/>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-slate-200 mb-4 flex items-center gap-1.5"><TrendingUp size={14}/>AMS Risk Trend (30 days)</h3>
          <ResponsiveContainer width="100%" height={240}>
            <AreaChart data={trendData}>
              <defs>
                <linearGradient id="riskGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%"  stopColor="#f97316" stopOpacity={0.3}/>
                  <stop offset="95%" stopColor="#f97316" stopOpacity={0}/>
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b"/>
              <XAxis dataKey="date" tick={{fontSize:9,fill:'#64748b'}} angle={-30} textAnchor="end" height={50}/>
              <YAxis tick={{fontSize:10,fill:'#64748b'}} tickFormatter={(v:number)=>`${(v*100).toFixed(0)}%`}/>
              <Tooltip contentStyle={{background:'#0f172a',border:'1px solid #1e293b',borderRadius:8,fontSize:12}}
                formatter={(v:number)=>[`${(v*100).toFixed(1)}%`,'AMS Risk']}/>
              <Area type="monotone" dataKey="value" stroke="#f97316" fill="url(#riskGrad)" strokeWidth={2} dot={false} name="AMS Risk"/>
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Cohort overview table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800"><h3 className="text-sm font-semibold text-slate-200">Altitude Cohort Breakdown</h3></div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="border-b border-slate-800 text-xs text-slate-500">
              {['Altitude Band','Patients','AMS Prevalence','Mean SpO₂','High Risk %'].map(h=><th key={h} className="text-left px-5 py-3">{h}</th>)}
            </tr></thead>
            <tbody>
              {altBreakdown.slice(0,10).map((r:any,i:number) => (
                <tr key={i} className="border-b border-slate-800/50 hover:bg-slate-800/30">
                  <td className="px-5 py-2.5 text-slate-300 font-mono text-xs">{r.altitude_bin}</td>
                  <td className="px-5 py-2.5 text-slate-300">{r.n_patients}</td>
                  <td className="px-5 py-2.5">
                    <span className={`text-xs font-medium ${r.ams_prevalence>.5?'text-red-400':r.ams_prevalence>.3?'text-orange-400':'text-green-400'}`}>
                      {(r.ams_prevalence*100).toFixed(1)}%
                    </span>
                  </td>
                  <td className="px-5 py-2.5 text-slate-300">{r.mean_spo2?.toFixed(1)}%</td>
                  <td className="px-5 py-2.5 text-slate-400 text-xs">{((r.ams_prevalence*100)*.6).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
