import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import { Search, Filter, Download, Plus, AlertTriangle, CheckCircle2, Users } from 'lucide-react'
import { api } from '../api/client'

const RISK_COLORS: Record<string, string> = {
  very_low: 'text-emerald-400 bg-emerald-400/10',
  low:      'text-green-400  bg-green-400/10',
  moderate: 'text-yellow-400 bg-yellow-400/10',
  high:     'text-orange-400 bg-orange-400/10',
  very_high:'text-red-400    bg-red-400/10',
  critical: 'text-red-400    bg-red-500/20 animate-pulse',
}

function generateMockPatients(n = 40) {
  const levels = ['very_low','low','moderate','high','very_high']
  const countries = ['NP','CN','IN','BO','PE']
  const genders   = ['Male','Female']
  return Array.from({length: n}, (_, i) => ({
    id:        `${i+1}`,
    studyId:   `APX-${(1000+i+1).toString().padStart(4,'0')}`,
    age:       20 + Math.floor(Math.random()*55),
    gender:    genders[i%2],
    altitudeM: [0,1000,2000,3000,3500,4000,4200,4500,5000,5500][i%10],
    country:   countries[i%5],
    spo2:      (72 + Math.random()*27).toFixed(1),
    heartRate: 60 + Math.floor(Math.random()*80),
    riskLevel: levels[Math.floor(Math.random()*5)],
    enrolled:  new Date(Date.now() - Math.random()*1e10).toLocaleDateString(),
  }))
}

export default function Patients() {
  const [search, setSearch] = useState('')
  const [riskFilter, setRiskFilter] = useState('all')

  const { data: patients = generateMockPatients(40), isLoading } = useQuery({
    queryKey: ['patients', search, riskFilter],
    queryFn:  async () => {
      try { const r = await api.patients.list({q: search}); return r.data.data }
      catch { return generateMockPatients(40) }
    },
    staleTime: 30000,
  })

  const filtered = patients.filter((p: any) => {
    const matchSearch = !search ||
      p.studyId?.toLowerCase().includes(search.toLowerCase()) ||
      p.country?.toLowerCase().includes(search.toLowerCase())
    const matchRisk = riskFilter === 'all' || p.riskLevel === riskFilter
    return matchSearch && matchRisk
  })

  return (
    <div className="p-6 space-y-6 min-h-screen bg-slate-950">
      <motion.div initial={{opacity:0,y:-16}} animate={{opacity:1,y:0}} className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-white">Patient Registry</h1>
          <p className="text-slate-400 text-sm mt-0.5">{patients.length} enrolled patients</p>
        </div>
        <div className="flex gap-2">
          <button className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-slate-800 border border-slate-700 text-slate-300 rounded-lg hover:bg-slate-700 transition-colors">
            <Download size={13}/> Export CSV
          </button>
          <button className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-cyan-500 text-white rounded-lg hover:bg-cyan-400 transition-colors">
            <Plus size={13}/> Add Patient
          </button>
        </div>
      </motion.div>

      {/* Filters */}
      <div className="flex gap-3 flex-wrap">
        <div className="relative flex-1 min-w-48">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500"/>
          <input value={search} onChange={e=>setSearch(e.target.value)}
            placeholder="Search study ID, country…"
            className="w-full pl-9 pr-4 py-2 bg-slate-800 border border-slate-700 text-slate-200 text-sm rounded-lg focus:outline-none focus:border-cyan-500"/>
        </div>
        <select value={riskFilter} onChange={e=>setRiskFilter(e.target.value)}
          className="px-3 py-2 bg-slate-800 border border-slate-700 text-slate-300 text-sm rounded-lg focus:outline-none">
          <option value="all">All Risk Levels</option>
          <option value="critical">Critical</option>
          <option value="very_high">Very High</option>
          <option value="high">High</option>
          <option value="moderate">Moderate</option>
          <option value="low">Low</option>
          <option value="very_low">Very Low</option>
        </select>
      </div>

      {/* Table */}
      <motion.div initial={{opacity:0}} animate={{opacity:1}} className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-800 text-slate-500 text-xs">
                {['Study ID','Age','Gender','Altitude','Country','SpO₂','HR','Risk Level','Enrolled'].map(h => (
                  <th key={h} className="text-left px-4 py-3 font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((p: any, i: number) => (
                <motion.tr key={p.id}
                  initial={{opacity:0,x:-8}} animate={{opacity:1,x:0}} transition={{delay:i*0.02}}
                  className="border-b border-slate-800/60 hover:bg-slate-800/40 cursor-pointer transition-colors">
                  <td className="px-4 py-3 text-cyan-400 font-mono text-xs">{p.studyId}</td>
                  <td className="px-4 py-3 text-slate-300">{p.age}</td>
                  <td className="px-4 py-3 text-slate-400">{p.gender}</td>
                  <td className="px-4 py-3 text-slate-300">{p.altitudeM?.toLocaleString()}m</td>
                  <td className="px-4 py-3 text-slate-400">{p.country}</td>
                  <td className="px-4 py-3">
                    <span className={`font-medium ${parseFloat(p.spo2)<90?'text-red-400':parseFloat(p.spo2)<95?'text-yellow-400':'text-green-400'}`}>
                      {p.spo2}%
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{p.heartRate}</td>
                  <td className="px-4 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${RISK_COLORS[p.riskLevel]??'text-slate-400'}`}>
                      {p.riskLevel?.replace('_',' ')}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-slate-500 text-xs">{p.enrolled}</td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
        {filtered.length === 0 && (
          <div className="text-center py-12 text-slate-500">
            <Users size={32} className="mx-auto mb-2 opacity-40" />
            No patients match your filters.
          </div>
        )}
      </motion.div>
    </div>
  )
}
