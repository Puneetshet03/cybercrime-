
import {ArrowDownRight,ArrowUpRight,Activity,ShieldAlert,ChartNoAxesCombined,Database} from 'lucide-react';
const icons=[Activity,ChartNoAxesCombined,ArrowUpRight,Database];
export default function StatCard({label,value,change,index=0}:{label:string;value:string|number;change?:number;index?:number}){const Icon=icons[index%icons.length];return <div className="panel stat"><div className="stat-top"><span>{label}</span><span className="icon-chip"><Icon size={18}/></span></div><div className="stat-value">{typeof value==='number'?value.toLocaleString('en-IN'):value}</div>{change!==undefined&&<div className={change>=0?'change up':'change down'}>{change>=0?<ArrowUpRight size={14}/>:<ArrowDownRight size={14}/>} {Math.abs(change)}% <span>vs previous period</span></div>}</div>}
