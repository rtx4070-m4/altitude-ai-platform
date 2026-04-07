import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Layers, Shield, Server, Play, RefreshCw, CheckCircle2, Clock, AlertTriangle } from 'lucide-react'
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from 'recharts'
import { api } from '../api/client'

function genHistory() {
  let auc = 0.72
  return Array.from({length:30}, (_,i) => {
    const imp = Math.max(0, 0.008 + (Math.random()-.5)*.006)
    auc = Math.min(0.97, auc + imp)
    return { round: i+1, auc: +auc.toFixed(4), loss: +(Math.max(0.1, 2.0-i*.05+(Math.random()-.5)*.04)).toFixed(4), nodes: 3+Math.floor(Math.random()*5) }
  })
}

const NODES = [
  {name:'Kathmandu Medical Center',country:'NP',patients:850,status:'active',epsilon:2.8},
  {name:'Tibet High Altitude Research',country:'CN',patients:1200,status:'active',epsilon:3.0},
  {name:'La Paz University Hospital',country:'BO',patients:600,status:'active',epsilon:2.2},
  {name:'Cusco Regional Hospital',country:'PE',patients:450,status:'active',epsilon:1.8},
  {name:'Lhasa General Hospital',country:'CN',patients:900,status:'idle',epsilon:2.5},
]

export default function FederatedLearning() {
  const [launching, setLaunching] = useState(false)
  const history = genHistory()
  const latestAUC = history[history.length-1].auc

  const handleLaunch = async () => {
    setLaunching(true)
    try {
      await api.federated.startSession({model_name:'apex_risk_v2',algorithm:'fedprox',target_rounds:50,min_clients:3})
    } catch {}
    setTimeout(() => setLaunching(false), 2000)
  }

  return (
    <div className="p-6 space-y-6 min-h-screen bg-slate-950">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}} className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2">
            <Layers size={22} className="text-cyan-400"/>Federated Learning
          </h1>
          <p className="text-slate-400 text-sm mt-0.5">Privacy-preserving distributed training across {NODES.length} hospital nodes</p>
        </div>
        <button onClick={handleLaunch} disabled={launching}
          className="flex items-center gap-2 px-4 py-2 bg-cyan-500 text-white rounded-lg text-sm font-medium hover:bg-cyan-400 transition-colors disabled:opacity-50">
          {launching ? <RefreshCw size={14} className="animate-spin"/> : <Play size={14}/>}
          {launching ? 'Launching…' : 'Launch New Round'}
        </button>
      </motion.div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-4">
        {[
          {label:'Active Nodes',   value:`${NODES.filter(n=>n.status==='active').length}/${NODES.length}`, color:'text-green-400'},
          {label:'Global AUC',     value:latestAUC.toFixed(4),  color:'text-cyan-400'},
          {label:'Training Rounds',value:'30',                  color:'text-purple-400'},
          {label:'Total Samples',  value:'74,200',              color:'text-orange-400'},
        ].map(s => (
          <div key={s.label} className="bg-slate-900 border border-slate-800 rounded-xl p-4">
            <div className="text-xs text-slate-500 mb-1">{s.label}</div>
            <div className={`text-2xl font-bold ${s.color}`}>{s.value}</div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-6">
        {/* Training curve */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <h3 className="text-sm font-semibold text-slate-200 mb-4">Global AUC Progress</h3>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={history}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b"/>
              <XAxis dataKey="round" tick={{fontSize:10,fill:'#64748b'}} label={{value:'Round',position:'insideBottom',offset:-2,fontSize:10,fill:'#64748b'}}/>
              <YAxis domain={[0.7,1.0]} tick={{fontSize:10,fill:'#64748b'}} tickFormatter={(v:number)=>v.toFixed(2)}/>
              <Tooltip contentStyle={{background:'#0f172a',border:'1px solid #1e293b',borderRadius:8,fontSize:12}}/>
              <Legend wrapperStyle={{fontSize:11}}/>
              <Line type="monotone" dataKey="auc"  stroke="#38bdf8" strokeWidth={2} dot={false} name="Global AUC"/>
              <Line type="monotone" dataKey="loss" stroke="#f87171" strokeWidth={1.5} dot={false} name="Loss"/>
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Privacy Budget */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-200 flex items-center gap-1.5"><Shield size={14} className="text-green-400"/>DP Privacy Budget</h3>
            <span className="text-xs text-slate-500">ε-limit = 10.0</span>
          </div>
          <div className="space-y-3">
            {NODES.map(n => (
              <div key={n.name}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-400 truncate">{n.name}</span>
                  <span className={`font-medium ${n.epsilon>8?'text-red-400':n.epsilon>6?'text-orange-400':'text-green-400'}`}>ε={n.epsilon}</span>
                </div>
                <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                  <div className={`h-full rounded-full transition-all ${n.epsilon>8?'bg-red-500':n.epsilon>6?'bg-orange-500':'bg-green-500'}`}
                       style={{width:`${(n.epsilon/10)*100}%`}}/>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Node table */}
      <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800">
          <h3 className="text-sm font-semibold text-slate-200">Registered Nodes</h3>
        </div>
        <table className="w-full text-sm">
          <thead><tr className="border-b border-slate-800 text-xs text-slate-500">
            {['Node','Country','Patients','Status','ε Budget Used'].map(h=><th key={h} className="text-left px-5 py-3">{h}</th>)}
          </tr></thead>
          <tbody>
            {NODES.map(n => (
              <tr key={n.name} className="border-b border-slate-800/50 hover:bg-slate-800/30">
                <td className="px-5 py-3 text-slate-200 font-medium">{n.name}</td>
                <td className="px-5 py-3 text-slate-400">{n.country}</td>
                <td className="px-5 py-3 text-slate-300">{n.patients.toLocaleString()}</td>
                <td className="px-5 py-3">
                  <span className={`flex items-center gap-1.5 text-xs ${n.status==='active'?'text-green-400':'text-slate-500'}`}>
                    <span className={`w-1.5 h-1.5 rounded-full ${n.status==='active'?'bg-green-400 animate-pulse':'bg-slate-600'}`}/>
                    {n.status}
                  </span>
                </td>
                <td className="px-5 py-3">
                  <span className={`text-xs ${n.epsilon>8?'text-red-400':n.epsilon>6?'text-orange-400':'text-green-400'}`}>
                    {n.epsilon} / 10.0
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
