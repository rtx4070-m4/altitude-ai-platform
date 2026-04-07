import { motion } from 'framer-motion'
import { Settings as SettingsIcon, Bell, Shield, Database, Cpu } from 'lucide-react'

export default function Settings() {
  const sections = [
    {icon:Bell, title:'Notifications', desc:'Alert thresholds and notification preferences', items:['SpO₂ alert threshold: 90%','AMS risk alert: >50%','Email notifications: enabled']},
    {icon:Shield, title:'Privacy & Security', desc:'Data handling and security settings', items:['Differential privacy: ε=1.0','Data residency: local','Audit logging: enabled']},
    {icon:Database, title:'Data Sources', desc:'Connected data feeds and integrations', items:['PostgreSQL: connected','InfluxDB (vitals): connected','FHIR R4 endpoint: configured']},
    {icon:Cpu, title:'ML Configuration', desc:'Model and inference settings', items:['Active model: apex_risk_v2','Inference device: CPU','Cache TTL: 5 minutes']},
  ]

  return (
    <div className="p-6 min-h-screen bg-slate-950 space-y-6">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}}>
        <h1 className="text-2xl font-bold text-white flex items-center gap-2"><SettingsIcon size={22} className="text-slate-400"/>Settings</h1>
      </motion.div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {sections.map(({icon:Icon, title, desc, items}) => (
          <div key={title} className="bg-slate-900 border border-slate-800 rounded-xl p-5">
            <div className="flex items-center gap-2.5 mb-3">
              <Icon size={16} className="text-cyan-400"/>
              <div><div className="text-sm font-semibold text-white">{title}</div><div className="text-xs text-slate-500">{desc}</div></div>
            </div>
            <div className="space-y-2">
              {items.map(item=><div key={item} className="text-xs text-slate-400 flex items-center gap-1.5 before:content-['·'] before:text-slate-600">{item}</div>)}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
