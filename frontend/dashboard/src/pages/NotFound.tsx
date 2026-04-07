import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Home, Activity } from 'lucide-react'
export default function NotFound() {
  return (
    <div className="min-h-screen bg-slate-950 flex items-center justify-center">
      <motion.div initial={{opacity:0,y:20}} animate={{opacity:1,y:0}} className="text-center">
        <Activity size={48} className="text-cyan-500/30 mx-auto mb-4"/>
        <h1 className="text-6xl font-black text-slate-800 mb-2">404</h1>
        <p className="text-slate-400 mb-6">Page not found</p>
        <Link to="/" className="flex items-center gap-2 justify-center text-sm text-cyan-400 hover:text-cyan-300"><Home size={15}/>Return to Dashboard</Link>
      </motion.div>
    </div>
  )
}
