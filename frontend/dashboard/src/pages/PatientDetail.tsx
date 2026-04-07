import { useParams, useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import { ArrowLeft, Activity, Heart, Brain } from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts'

export default function PatientDetail() {
  const {id} = useParams(); const navigate = useNavigate()
  const vitals = Array.from({length:30}, (_,i) => ({
    t: `Day ${i+1}`, spo2: +(90+Math.random()*8).toFixed(1), hr: 80+Math.floor(Math.random()*40)
  }))

  return (
    <div className="p-6 min-h-screen bg-slate-950 space-y-6">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}} className="flex items-center gap-3">
        <button onClick={()=>navigate(-1)} className="text-slate-400 hover:text-white transition-colors"><ArrowLeft size={18}/></button>
        <div>
          <h1 className="text-xl font-bold text-white">Patient APX-{id?.padStart(4,'0')}</h1>
          <p className="text-slate-400 text-xs">Detailed clinical record</p>
        </div>
      </motion.div>
      <div className="grid grid-cols-3 gap-4">
        {[{l:'Latest SpO₂',v:'92.5%',c:'text-yellow-400',Icon:Activity},{l:'Heart Rate',v:'108 bpm',c:'text-cyan-400',Icon:Heart},{l:'AMS Risk',v:'42%',c:'text-orange-400',Icon:Brain}].map(({l,v,c,Icon}) => (
          <div key={l} className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="flex items-center gap-2 mb-1"><Icon size={14} className={c}/><span className="text-xs text-slate-500">{l}</span></div>
            <div className={`text-2xl font-bold ${c}`}>{v}</div>
          </div>
        ))}
      </div>
      <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
        <h3 className="text-sm font-semibold text-slate-200 mb-4">SpO₂ & Heart Rate History</h3>
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={vitals}>
            <CartesianGrid strokeDasharray="3 3" stroke="#1e293b"/>
            <XAxis dataKey="t" tick={{fontSize:9,fill:'#64748b'}} interval={4}/>
            <YAxis tick={{fontSize:10,fill:'#64748b'}}/>
            <Tooltip contentStyle={{background:'#0f172a',border:'1px solid #1e293b',borderRadius:8,fontSize:12}}/>
            <Line type="monotone" dataKey="spo2" stroke="#38bdf8" strokeWidth={2} dot={false} name="SpO₂ (%)"/>
            <Line type="monotone" dataKey="hr"   stroke="#a78bfa" strokeWidth={1.5} dot={false} name="HR (bpm)"/>
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
