import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Cpu, CheckCircle2, Clock, Activity } from 'lucide-react'
import { api } from '../api/client'

const DEMO_MODELS = [
  {name:'apex_risk_v2',version:'2.1.0',status:'deployed',auc:0.9312,type:'Multi-Omics Transformer',params:'2.4M',champion:true},
  {name:'ams_risk_v1',version:'1.3.0',status:'deployed',auc:0.8944,type:'Gradient Boosting',params:'—',champion:false},
  {name:'survival_cox',version:'1.0.0',status:'deployed',auc:0.881,type:'Cox PH (R)',params:'—',champion:false},
  {name:'federated_v3',version:'3.0.0',status:'training',auc:null,type:'FedProx (in progress)',params:'2.4M',champion:false},
]

export default function ModelRegistry() {
  const { data } = useQuery({queryKey:['models'],queryFn:async()=>{try{return(await api.predictions.models()).data.models}catch{return null}}})
  const models = data ?? DEMO_MODELS

  return (
    <div className="p-6 min-h-screen bg-slate-950 space-y-6">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}}>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><Cpu size={22} className="text-purple-400"/>Model Registry</h1>
        <p className="text-slate-400 text-sm mt-0.5">Deployed and in-training ML model versions</p>
      </motion.div>
      <div className="grid grid-cols-1 gap-4">
        {DEMO_MODELS.map((m,i) => (
          <motion.div key={m.name} initial={{opacity:0,y:8}} animate={{opacity:1,y:0}} transition={{delay:i*.05}}
            className="bg-slate-900 border border-slate-800 rounded-xl p-5 flex items-center gap-5">
            <div className={`w-12 h-12 rounded-xl flex items-center justify-center flex-shrink-0 ${m.status==='deployed'?'bg-green-500/10':'bg-yellow-500/10'}`}>
              {m.status==='deployed' ? <CheckCircle2 size={22} className="text-green-400"/> : <Clock size={22} className="text-yellow-400"/>}
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <span className="font-mono text-sm text-white font-semibold">{m.name}</span>
                <span className="text-xs text-slate-500">v{m.version}</span>
                {m.champion && <span className="text-xs bg-cyan-500/10 text-cyan-400 border border-cyan-500/30 rounded-full px-2 py-0.5">Champion</span>}
              </div>
              <div className="text-xs text-slate-500 mt-0.5">{m.type} · {m.params} parameters</div>
            </div>
            <div className="text-right flex-shrink-0">
              <div className={`text-lg font-bold ${m.auc ? 'text-cyan-400' : 'text-slate-600'}`}>
                {m.auc ? m.auc.toFixed(4) : 'In training'}
              </div>
              <div className="text-xs text-slate-500">AUC-ROC</div>
            </div>
            <span className={`px-2.5 py-1 rounded-full text-xs font-medium flex-shrink-0 ${m.status==='deployed'?'bg-green-500/10 text-green-400':'bg-yellow-500/10 text-yellow-400'}`}>
              {m.status}
            </span>
          </motion.div>
        ))}
      </div>
    </div>
  )
}
