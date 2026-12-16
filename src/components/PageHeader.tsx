
export default function PageHeader({title,description,action}:{title:string;description:string;action?:React.ReactNode}){return <div className="page-heading"><div><div className="eyebrow">INTELLIGENCE MODULE</div><h2>{title}</h2><p>{description}</p></div>{action&&<div>{action}</div>}</div>}
