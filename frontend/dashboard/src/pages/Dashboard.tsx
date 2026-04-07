import React, { useState } from 'react';
import { motion } from 'framer-motion';
import {
  Activity, Users, Brain, Server, TrendingUp, TrendingDown,
  AlertTriangle, CheckCircle2, RefreshCw, Layers
} from 'lucide-react';
import {
  AreaChart, Area, LineChart, Line, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend, RadarChart, Radar, PolarGrid, PolarAngleAxis
} from 'recharts';
import { useQuery } from '@tanstack/react-query';

import StatCard from '../components/ui/StatCard';
import RiskBadge from '../components/ui/RiskBadge';
import { apexApi } from '../api/client';

// ─── Types ────────────────────────────────────────────────────────

interface DashboardStats {
  totalPatients: number;
  activeAlerts: number;
  modelsDeployed: number;
  federatedNodes: number;
  avgSpO2: number;
  highRiskCount: number;
  predictionsToday: number;
  trainingRounds: number;
}

// ─── Mock data generators ─────────────────────────────────────────

function generateSpO2Trend() {
  const altitudes = [0, 1000, 2000, 3000, 3500, 4000, 4200, 4500, 4800, 5000, 5500];
  return altitudes.map(alt => ({
    altitude: alt,
    typical:  Math.max(70, 99 - alt * 0.0018),
    adapted:  Math.max(75, 99 - alt * 0.0012),
    lowerBound: Math.max(65, 95 - alt * 0.0022),
  }));
}

function generateRiskDistribution() {
  return [
    { risk: 'Very Low', ams: 142, hape: 180, hace: 195, fill: '#22c55e' },
    { risk: 'Low',      ams: 108, hape: 130, hace: 148, fill: '#84cc16' },
    { risk: 'Moderate', ams: 85,  hape: 62,  hace: 45,  fill: '#f59e0b' },
    { risk: 'High',     ams: 48,  hape: 25,  hace: 18,  fill: '#f97316' },
    { risk: 'Critical', ams: 17,  hape: 8,   hace: 4,   fill: '#ef4444' },
  ];
}

function generateFedTraining() {
  let auc = 0.72;
  return Array.from({ length: 30 }, (_, i) => {
    auc = Math.min(0.97, auc + Math.max(0, 0.008 + (Math.random() - 0.5) * 0.006));
    return {
      round: i + 1,
      auc:   +auc.toFixed(4),
      loss:  +(2.0 - i * 0.047 + (Math.random() - 0.5) * 0.04).toFixed(4),
      nodes: 3 + Math.floor(Math.random() * 5),
    };
  });
}

function generateRecentAlerts() {
  return [
    { id: '1', patient: 'APX-0042', condition: 'HAPE', severity: 'critical', time: '2m ago', spo2: 79 },
    { id: '2', patient: 'APX-0187', condition: 'AMS',  severity: 'high',     time: '14m ago', spo2: 86 },
    { id: '3', patient: 'APX-0301', condition: 'AMS',  severity: 'moderate', time: '1h ago',  spo2: 91 },
    { id: '4', patient: 'APX-0055', condition: 'Hypoxemia', severity: 'high', time: '2h ago', spo2: 83 },
    { id: '5', patient: 'APX-0211', condition: 'HACE', severity: 'high',     time: '3h ago',  spo2: 85 },
  ];
}

const STATS_CARDS = [
  { title: 'Total Patients',       value: '500',   delta: '+12 this week', icon: Users,      color: 'blue'   },
  { title: 'Active High-Risk',     value: '65',    delta: '+3 today',      icon: AlertTriangle, color: 'red' },
  { title: 'Models Deployed',      value: '7',     delta: '3 champion',    icon: Brain,      color: 'purple' },
  { title: 'Federated Nodes',      value: '8',     delta: '3 countries',   icon: Layers,     color: 'green'  },
  { title: 'Predictions Today',    value: '1,284', delta: '+8.4%',         icon: TrendingUp, color: 'cyan'   },
  { title: 'Avg. SpO₂ (all cohort)', value: '91.2%', delta: '-0.3% vs yesterday', icon: Activity, color: 'orange' },
];

// ─── Dashboard ────────────────────────────────────────────────────

export default function Dashboard() {
  const spO2Trend = generateSpO2Trend();
  const riskDist  = generateRiskDistribution();
  const fedTraining = generateFedTraining();
  const alerts    = generateRecentAlerts();

  const containerVariants = {
    hidden: { opacity: 0 },
    show: { opacity: 1, transition: { staggerChildren: 0.07 } },
  };
  const itemVariants = {
    hidden: { opacity: 0, y: 20 },
    show:   { opacity: 1, y: 0, transition: { duration: 0.4 } },
  };

  const COLORS = {
    blue:   { bg: 'bg-blue-500/10',   text: 'text-blue-400',   border: 'border-blue-500/30' },
    red:    { bg: 'bg-red-500/10',    text: 'text-red-400',    border: 'border-red-500/30' },
    purple: { bg: 'bg-purple-500/10', text: 'text-purple-400', border: 'border-purple-500/30' },
    green:  { bg: 'bg-green-500/10',  text: 'text-green-400',  border: 'border-green-500/30' },
    cyan:   { bg: 'bg-cyan-500/10',   text: 'text-cyan-400',   border: 'border-cyan-500/30' },
    orange: { bg: 'bg-orange-500/10', text: 'text-orange-400', border: 'border-orange-500/30' },
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6 space-y-6">

      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -20 }}
        animate={{ opacity: 1, y: 0 }}
        className="flex items-center justify-between"
      >
        <div>
          <h1 className="text-3xl font-bold bg-gradient-to-r from-cyan-400 to-blue-500 bg-clip-text text-transparent">
            APEX Command Center
          </h1>
          <p className="text-slate-400 text-sm mt-1">
            High-Altitude Health Intelligence Platform · {new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
          </p>
        </div>
        <button className="flex items-center gap-2 px-4 py-2 bg-slate-800 border border-slate-700 rounded-lg text-sm hover:bg-slate-700 transition-colors">
          <RefreshCw size={14} />
          Refresh
        </button>
      </motion.div>

      {/* Stats Grid */}
      <motion.div
        variants={containerVariants}
        initial="hidden"
        animate="show"
        className="grid grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4"
      >
        {STATS_CARDS.map((card, i) => {
          const c = COLORS[card.color as keyof typeof COLORS];
          const Icon = card.icon;
          return (
            <motion.div
              key={card.title}
              variants={itemVariants}
              className={`p-4 rounded-xl border ${c.border} ${c.bg} backdrop-blur`}
            >
              <div className="flex items-center justify-between mb-2">
                <span className="text-xs text-slate-400 font-medium">{card.title}</span>
                <Icon size={16} className={c.text} />
              </div>
              <div className={`text-2xl font-bold ${c.text}`}>{card.value}</div>
              <div className="text-xs text-slate-500 mt-1">{card.delta}</div>
            </motion.div>
          );
        })}
      </motion.div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

        {/* SpO2 vs Altitude */}
        <motion.div
          variants={itemVariants}
          initial="hidden"
          animate="show"
          className="bg-slate-900 border border-slate-800 rounded-xl p-5"
        >
          <div className="flex justify-between items-center mb-4">
            <div>
              <h3 className="text-sm font-semibold text-slate-200">SpO₂ vs. Altitude</h3>
              <p className="text-xs text-slate-500">Population-level oxygen saturation curves</p>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={220}>
            <AreaChart data={spO2Trend}>
              <defs>
                <linearGradient id="typical" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
                </linearGradient>
                <linearGradient id="adapted" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#34d399" stopOpacity={0.3} />
                  <stop offset="95%" stopColor="#34d399" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="altitude" tick={{ fontSize: 10, fill: '#64748b' }} tickFormatter={v => `${v/1000}km`} />
              <YAxis domain={[70, 100]} tick={{ fontSize: 10, fill: '#64748b' }} tickFormatter={v => `${v}%`} />
              <Tooltip
                contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 8, fontSize: 12 }}
                formatter={(v: number, n: string) => [`${v.toFixed(1)}%`, n]}
                labelFormatter={v => `${v}m altitude`}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
              <Area type="monotone" dataKey="typical"    stroke="#38bdf8" fill="url(#typical)"  strokeWidth={2} name="Typical" />
              <Area type="monotone" dataKey="adapted"    stroke="#34d399" fill="url(#adapted)"  strokeWidth={2} name="Altitude-Adapted" />
              <Line  type="monotone" dataKey="lowerBound" stroke="#f87171" strokeDasharray="4 2" strokeWidth={1.5} name="High Risk Threshold" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </motion.div>

        {/* Risk Distribution */}
        <motion.div
          variants={itemVariants}
          initial="hidden"
          animate="show"
          className="bg-slate-900 border border-slate-800 rounded-xl p-5"
        >
          <div className="mb-4">
            <h3 className="text-sm font-semibold text-slate-200">Risk Distribution by Condition</h3>
            <p className="text-xs text-slate-500">Current cohort stratification</p>
          </div>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={riskDist} barGap={3}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="risk" tick={{ fontSize: 10, fill: '#64748b' }} />
              <YAxis tick={{ fontSize: 10, fill: '#64748b' }} />
              <Tooltip
                contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 8, fontSize: 12 }}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
              <Bar dataKey="ams"  fill="#38bdf8" name="AMS"  radius={[3,3,0,0]} />
              <Bar dataKey="hape" fill="#a78bfa" name="HAPE" radius={[3,3,0,0]} />
              <Bar dataKey="hace" fill="#fb923c" name="HACE" radius={[3,3,0,0]} />
            </BarChart>
          </ResponsiveContainer>
        </motion.div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

        {/* Federated Learning Progress */}
        <motion.div
          variants={itemVariants}
          initial="hidden"
          animate="show"
          className="lg:col-span-2 bg-slate-900 border border-slate-800 rounded-xl p-5"
        >
          <div className="mb-4 flex justify-between items-start">
            <div>
              <h3 className="text-sm font-semibold text-slate-200">Federated Learning Progress</h3>
              <p className="text-xs text-slate-500">AUC-ROC across training rounds (FedProx)</p>
            </div>
            <span className="text-xs px-2 py-1 bg-green-500/10 text-green-400 border border-green-500/30 rounded-full">
              AUC 0.9312
            </span>
          </div>
          <ResponsiveContainer width="100%" height={200}>
            <LineChart data={fedTraining}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="round" tick={{ fontSize: 10, fill: '#64748b' }} label={{ value: 'Round', position: 'insideBottom', offset: -2, fontSize: 10, fill: '#64748b' }} />
              <YAxis domain={[0.7, 1.0]} tick={{ fontSize: 10, fill: '#64748b' }} tickFormatter={v => v.toFixed(2)} />
              <Tooltip
                contentStyle={{ background: '#0f172a', border: '1px solid #1e293b', borderRadius: 8, fontSize: 12 }}
                formatter={(v: number, n: string) => [v.toFixed(4), n]}
              />
              <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
              <Line type="monotone" dataKey="auc"  stroke="#38bdf8" strokeWidth={2} dot={false} name="Global AUC" />
              <Line type="monotone" dataKey="loss" stroke="#f87171" strokeWidth={1.5} dot={false} name="Global Loss" />
            </LineChart>
          </ResponsiveContainer>
        </motion.div>

        {/* Active Alerts */}
        <motion.div
          variants={itemVariants}
          initial="hidden"
          animate="show"
          className="bg-slate-900 border border-slate-800 rounded-xl p-5"
        >
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold text-slate-200">Active Alerts</h3>
            <span className="text-xs bg-red-500/10 text-red-400 border border-red-500/30 rounded-full px-2 py-0.5">
              {alerts.filter(a => a.severity === 'critical' || a.severity === 'high').length} urgent
            </span>
          </div>
          <div className="space-y-3">
            {alerts.map(alert => (
              <div key={alert.id} className="flex items-center gap-3 p-2 rounded-lg bg-slate-800/50 hover:bg-slate-800 transition-colors cursor-pointer">
                <div className={`w-2 h-2 rounded-full flex-shrink-0 ${
                  alert.severity === 'critical' ? 'bg-red-500 animate-pulse' :
                  alert.severity === 'high'     ? 'bg-orange-500' :
                  'bg-yellow-500'
                }`} />
                <div className="flex-1 min-w-0">
                  <div className="text-xs font-medium text-slate-200">{alert.patient}</div>
                  <div className="text-xs text-slate-500">{alert.condition} · SpO₂ {alert.spo2}%</div>
                </div>
                <div className="text-xs text-slate-600 flex-shrink-0">{alert.time}</div>
              </div>
            ))}
          </div>
          <button className="w-full mt-3 text-xs text-cyan-400 hover:text-cyan-300 transition-colors py-1">
            View all alerts →
          </button>
        </motion.div>
      </div>
    </div>
  );
}
